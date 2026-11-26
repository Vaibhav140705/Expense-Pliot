"""Async API integration tests using an isolated in-memory SQLite database."""
import asyncio
import json
import os
import struct
import uuid
from urllib.parse import urlsplit
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, Mock, patch
import zlib
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import select
from sqlalchemy.pool import StaticPool

os.environ["DEBUG"] = "true"
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = ""

from app.api.dependencies import get_db
from app.db.base import Base
from app.main import app
from app.core.settings import settings
from app.models import AuditLog, User
from jose import jwt


async def asgi_request(method: str, path: str, *, json_body: dict | None = None, raw_body: bytes | None = None, content_type: str | None = None, token: str | None = None, cookies: dict[str, str] | None = None, headers_extra: dict[str, str] | None = None):
    parsed_path = urlsplit(path)
    body = raw_body if raw_body is not None else json.dumps(json_body).encode() if json_body is not None else b""
    headers = [(b"host", b"testserver"), (b"content-length", str(len(body)).encode())]
    if json_body is not None or raw_body is not None:
        headers.append((b"content-type", (content_type or "application/json").encode()))
    if token:
        headers.append((b"authorization", f"Bearer {token}".encode()))
    if cookies:
        headers.append((b"cookie", "; ".join(f"{key}={value}" for key, value in cookies.items()).encode()))
    for key, value in (headers_extra or {}).items():
        headers.append((key.lower().encode(), value.encode()))
    incoming = iter([{"type": "http.request", "body": body, "more_body": False}, {"type": "http.disconnect"}])
    messages = []
    async def receive():
        return next(incoming, {"type": "http.disconnect"})
    async def send(message):
        messages.append(message)
    await app({"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1", "method": method, "scheme": "http", "path": parsed_path.path, "raw_path": parsed_path.path.encode(), "query_string": parsed_path.query.encode(), "root_path": "", "headers": headers, "client": ("testclient", 123), "server": ("testserver", 80), "state": {}}, receive, send)
    start = next(message for message in messages if message["type"] == "http.response.start")
    raw = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
    response_headers = {}
    for key, value in start.get("headers", []):
        name = key.decode().lower()
        response_headers[name] = f"{response_headers[name]};{value.decode()}" if name in response_headers else value.decode()
    try:
        payload = json.loads(raw) if raw else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        payload = raw
    return start["status"], payload, response_headers


class ExpenseApiIntegrationMixin:
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async def create_schema():
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        await create_schema()
        async def test_session():
            async with self.sessions() as session:
                yield session
        app.dependency_overrides[get_db] = test_session

    async def asyncTearDown(self):
        app.dependency_overrides.pop(get_db, None)
        async def close_db():
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
            await self.engine.dispose()
        await close_db()

    async def register(self, name, email):
        return (await asgi_request("POST", "/api/v1/auth/register", json_body={"name": name, "email": email, "password": "test-password-123"}))[:2]

    async def login(self, email, password="test-password-123"):
        status, body, headers = await asgi_request("POST", "/api/v1/auth/login", json_body={"email": email, "password": password})
        return status, body, headers

    async def create_expense(self, token, merchant):
        return (await asgi_request("POST", "/api/v1/expenses", token=token, json_body={"merchant": merchant, "category": "Office", "amount": "42.50", "currency_code": "USD", "expense_date": "2026-11-20", "notes": "isolated API test"}))[:2]

    async def test_registration_login_authentication_and_user_isolation(self):
        status, user_a = await self.register("Test User A", "user-a@example.com")
        self.assertEqual(status, 201)
        self.assertNotIn("password_hash", user_a)
        self.assertEqual((await self.register("Test User B", "user-b@example.com"))[0], 201)
        status, unauthenticated, _ = await asgi_request("GET", "/api/v1/expenses")
        self.assertEqual(status, 401)
        self.assertEqual(unauthenticated["error_code"], "UNAUTHENTICATED")
        status, login_a, _ = await self.login("user-a@example.com")
        self.assertEqual(status, 200)
        token_a = login_a["access_token"]
        self.assertEqual(login_a["token_type"], "bearer")
        token_b = (await self.login("user-b@example.com"))[1]["access_token"]
        expense_a = (await self.create_expense(token_a, "Merchant A"))[1]
        expense_b = (await self.create_expense(token_b, "Merchant B"))[1]
        status, owned_list, _ = await asgi_request("GET", "/api/v1/expenses", token=token_a)
        self.assertEqual([item["id"] for item in owned_list], [expense_a["id"]])
        self.assertEqual((await asgi_request("GET", f"/api/v1/expenses/{expense_b['id']}", token=token_a))[0], 404)
        foreign_data = {"merchant": "Tampered", "category": "Travel", "amount": "1.00", "currency_code": "USD", "expense_date": "2026-11-22", "notes": None}
        self.assertEqual((await asgi_request("PUT", f"/api/v1/expenses/{expense_b['id']}", token=token_a, json_body=foreign_data))[0], 404)
        self.assertEqual((await asgi_request("DELETE", f"/api/v1/expenses/{expense_b['id']}", token=token_a))[0], 404)
        self.assertEqual((await asgi_request("POST", f"/api/v1/expenses/{expense_b['id']}/restore", token=token_a))[0], 404)

    async def test_expense_crud_soft_delete_restore_search_and_audit(self):
        self.assertEqual((await self.register("CRUD User", "crud@example.com"))[0], 201)
        token = (await self.login("crud@example.com"))[1]["access_token"]
        created = (await self.create_expense(token, "Original Merchant"))[1]
        second = (await self.create_expense(token, "Second Merchant"))[1]
        filtered, listing, headers = await asgi_request("GET", "/api/v1/expenses?category=Office&date_from=2026-11-20&date_to=2026-11-20&order_by=merchant&direction=asc&limit=1&offset=0", token=token)
        self.assertEqual(filtered, 200)
        self.assertEqual(headers["x-total-count"], "2")
        self.assertEqual(len(listing), 1)
        self.assertEqual(listing[0]["merchant"], "Original Merchant")
        self.assertEqual((await asgi_request("GET", "/api/v1/expenses?date_from=2026-11-21&date_to=2026-11-20", token=token))[0], 422)
        self.assertEqual((await asgi_request("GET", f"/api/v1/expenses/{created['id']}", token=token))[1]["merchant"], "Original Merchant")
        updated = (await asgi_request("PUT", f"/api/v1/expenses/{created['id']}", token=token, json_body={"merchant": "Updated Merchant", "category": "Travel", "amount": "45.00", "expense_date": "2026-11-21", "notes": None}))[1]
        self.assertEqual(updated["merchant"], "Updated Merchant")
        self.assertEqual((await asgi_request("GET", "/api/v1/expenses?q=Updated", token=token))[0], 200)
        self.assertEqual((await asgi_request("DELETE", f"/api/v1/expenses/{created['id']}", token=token))[0], 204)
        self.assertEqual((await asgi_request("GET", f"/api/v1/expenses/{created['id']}", token=token))[0], 404)
        self.assertEqual((await asgi_request("POST", f"/api/v1/expenses/{created['id']}/restore", token=token))[0], 204)
        self.assertEqual((await asgi_request("GET", f"/api/v1/expenses/{created['id']}", token=token))[0], 200)
        async with self.sessions() as db:
            actions = set((await db.scalars(select(AuditLog.action))).all())
        self.assertTrue({"expense.create", "expense.update", "expense.soft_delete", "expense.restore"}.issubset(actions))

    async def test_auth_lifecycle_csrf_rotation_reuse_profile_password_and_roles(self):
        self.assertEqual((await self.register("Security User", "security@example.com"))[0], 201)
        self.assertEqual((await self.register("Security User", "SECURITY@example.com"))[0], 409)
        sensitive_value = "NeverEchoThisPassword123"
        invalid_status, invalid_body, invalid_headers = await asgi_request("POST", "/api/v1/auth/register", json_body={"name": "Invalid", "email": "invalid", "password": sensitive_value}, headers_extra={"X-Request-ID": "m1-test-request"})
        self.assertEqual(invalid_status, 422)
        self.assertEqual(invalid_body["error_code"], "VALIDATION_ERROR")
        self.assertEqual(invalid_body["request_id"], "m1-test-request")
        self.assertEqual(invalid_headers["x-request-id"], "m1-test-request")
        self.assertNotIn(sensitive_value, json.dumps(invalid_body))
        self.assertNotIn('"input"', json.dumps(invalid_body))
        self.assertEqual((await asgi_request("POST", "/api/v1/auth/login", json_body={"email": "security@example.com", "password": "wrong-password"}))[0], 401)
        status, login, headers = await self.login("security@example.com")
        self.assertEqual(status, 200)
        token = login["access_token"]
        self.assertEqual((await asgi_request("GET", "/api/v1/auth/me", token=token))[1]["email"], "security@example.com")
        self.assertEqual((await asgi_request("GET", "/api/v1/admin/health", token=token))[0], 403)
        csrf_cookie = headers["set-cookie"].split("expensepilot_csrf=", 1)[1].split(";", 1)[0]
        refresh_cookie = headers["set-cookie"].split("expensepilot_refresh=", 1)[1].split(";", 1)[0]
        self.assertIn("httponly", headers["set-cookie"].lower())
        self.assertIn("; path=/; samesite=lax", headers["set-cookie"].lower())
        self.assertEqual((await asgi_request("POST", "/api/v1/auth/refresh", cookies={"expensepilot_refresh": refresh_cookie}))[0], 403)
        status, rotated, rotated_headers = await asgi_request("POST", "/api/v1/auth/refresh", cookies={"expensepilot_refresh": refresh_cookie, "expensepilot_csrf": csrf_cookie}, headers_extra={"X-CSRF-Token": csrf_cookie})
        self.assertEqual(status, 200)
        self.assertNotEqual(rotated["access_token"], token)
        self.assertEqual((await asgi_request("POST", "/api/v1/auth/refresh", cookies={"expensepilot_refresh": refresh_cookie, "expensepilot_csrf": csrf_cookie}, headers_extra={"X-CSRF-Token": csrf_cookie}))[0], 401)
        new_refresh = rotated_headers["set-cookie"].split("expensepilot_refresh=", 1)[1].split(";", 1)[0]
        new_csrf = rotated_headers["set-cookie"].split("expensepilot_csrf=", 1)[1].split(";", 1)[0]
        self.assertEqual((await asgi_request("POST", "/api/v1/auth/refresh", cookies={"expensepilot_refresh": new_refresh, "expensepilot_csrf": new_csrf}, headers_extra={"X-CSRF-Token": new_csrf}))[0], 401)
        self.assertEqual((await asgi_request("PATCH", "/api/v1/auth/me", token=token, json_body={"name": "Changed Name"}))[1]["name"], "Changed Name")
        password_status, _, password_headers = await asgi_request("POST", "/api/v1/auth/password", token=token, json_body={"current_password": "test-password-123", "new_password": "new-password-456"})
        self.assertEqual(password_status, 204)
        self.assertIn("expensepilot_refresh=", password_headers["set-cookie"])
        self.assertIn("expensepilot_csrf=", password_headers["set-cookie"])
        self.assertGreaterEqual(password_headers["set-cookie"].lower().count("max-age=0"), 2)
        status, new_login, new_headers = await self.login("security@example.com", "new-password-456")
        self.assertEqual(status, 200)
        new_csrf = new_headers["set-cookie"].split("expensepilot_csrf=", 1)[1].split(";", 1)[0]
        new_refresh = new_headers["set-cookie"].split("expensepilot_refresh=", 1)[1].split(";", 1)[0]
        logout_status, _, logout_headers = await asgi_request("POST", "/api/v1/auth/logout", cookies={"expensepilot_refresh": new_refresh, "expensepilot_csrf": new_csrf}, headers_extra={"X-CSRF-Token": new_csrf})
        self.assertEqual(logout_status, 204)
        self.assertRegex(logout_headers["set-cookie"].lower(), r'expensepilot_csrf=(?:""|);')
        self.assertEqual((await asgi_request("POST", "/api/v1/auth/refresh", cookies={"expensepilot_refresh": new_refresh, "expensepilot_csrf": new_csrf}, headers_extra={"X-CSRF-Token": new_csrf}))[0], 401)
        expired = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)}, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
        self.assertEqual((await asgi_request("GET", "/api/v1/auth/me", token=expired))[0], 401)
        async with self.sessions() as db:
            user = await db.scalar(select(User).where(User.email == "security@example.com"))
            user.role = "admin"
            await db.commit()
            audit_actions = set((await db.scalars(select(AuditLog.action))).all())
        self.assertIn("auth.login_failed", audit_actions)
        self.assertIn("user.password_change", audit_actions)
        admin_token = (await self.login("security@example.com", "new-password-456"))[1]["access_token"]
        self.assertEqual((await asgi_request("GET", "/api/v1/admin/health", token=admin_token))[0], 200)

    @staticmethod
    def _png_1x1(pixel=b"\xff\x00\x00\xff"):
        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        header = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\x00" + pixel)) + chunk(b"IEND", b"")

    @staticmethod
    def _multipart_png(payload):
        boundary = "expensepilot-m3-test"
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"fixture.png\"\r\nContent-Type: image/png\r\n\r\n").encode() + payload + f"\r\n--{boundary}--\r\n".encode()
        return body, f"multipart/form-data; boundary={boundary}"

    async def test_receipt_queue_idempotency_duplicate_review_and_owner_access(self):
        self.assertEqual((await self.register("Receipt owner", "receipt-m3@example.com"))[0], 201)
        self.assertEqual((await self.register("Other owner", "receipt-m3-other@example.com"))[0], 201)
        owner_token = (await self.login("receipt-m3@example.com"))[1]["access_token"]
        other_token = (await self.login("receipt-m3-other@example.com"))[1]["access_token"]
        payload = self._png_1x1()
        body, content_type = self._multipart_png(payload)
        storage = Path(__file__).resolve().parents[1] / "uploads" / f"m3-test-{uuid.uuid4().hex}"
        storage.mkdir(parents=True)
        try:
            with patch("app.services.storage_service.UPLOAD_DIR", storage), patch("app.services.receipt_service.dispatch_receipt", new=AsyncMock(return_value=True)) as dispatch:
                status, created, _ = await asgi_request("POST", "/api/v1/receipts/upload", raw_body=body, content_type=content_type, token=owner_token, headers_extra={"Idempotency-Key": "request-one"})
                self.assertEqual(status, 202)
                self.assertEqual(created["processing_status"], "pending")
                self.assertNotIn("storage_path", created)
                dispatch.assert_awaited_once_with(created["id"])

                status, repeated, _ = await asgi_request("POST", "/api/v1/receipts/upload", raw_body=body, content_type=content_type, token=owner_token, headers_extra={"Idempotency-Key": "request-one"})
                self.assertEqual(status, 202)
                self.assertEqual(repeated["id"], created["id"])

                status, duplicate, _ = await asgi_request("POST", "/api/v1/receipts/upload", raw_body=body, content_type=content_type, token=owner_token)
                self.assertEqual(status, 202)
                self.assertEqual(duplicate["processing_status"], "review_required")
                self.assertEqual(duplicate["duplicate_of_id"], created["id"])

                self.assertEqual((await asgi_request("GET", "/api/v1/receipts", token=owner_token))[0], 200)
                self.assertEqual((await asgi_request("GET", f"/api/v1/receipts/{created['id']}/status", token=owner_token))[1]["processing_status"], "pending")
                self.assertEqual((await asgi_request("GET", f"/api/v1/receipts/{created['id']}", token=other_token))[0], 404)
                self.assertEqual((await asgi_request("GET", f"/api/v1/receipts/{created['id']}/status", token=other_token))[0], 404)
                file_status, file_bytes, file_headers = await asgi_request("GET", f"/api/v1/receipts/{created['id']}/file", token=owner_token)
                self.assertEqual(file_status, 200)
                self.assertEqual(file_bytes, payload)
                self.assertEqual(file_headers["cache-control"], "private, no-store")

                async with self.sessions() as db:
                    from app.models.receipt import Receipt
                    receipt = await db.get(Receipt, created["id"])
                    receipt.ocr_text = "ORIGINAL OCR TOTAL 15.00"
                    receipt.extracted_fields = {"merchant": "Store", "total": "15.00"}
                    receipt.processing_status = "review_required"
                    await db.commit()
                review_status, corrected, _ = await asgi_request("PATCH", f"/api/v1/receipts/{created['id']}/review", token=owner_token, json_body={"merchant": "Corrected Store", "total": "16.00"})
                self.assertEqual(review_status, 200)
                self.assertEqual(corrected["corrected_fields"]["merchant"], "Corrected Store")
                self.assertEqual(corrected["ocr_text"], "ORIGINAL OCR TOTAL 15.00")
                resolved_status, resolved, _ = await asgi_request("PATCH", f"/api/v1/receipts/{duplicate['id']}/review", token=owner_token, json_body={"keep_as_separate": True})
                self.assertEqual(resolved_status, 200)
                self.assertIsNone(resolved["duplicate_of_id"])
                self.assertEqual(resolved["processing_status"], "completed")
                expense_status, expense = await self.create_expense(owner_token, "Receipt match")
                self.assertEqual(expense_status, 201)
                link_status, linked, _ = await asgi_request("POST", f"/api/v1/receipts/{created['id']}/associate", token=owner_token, json_body={"expense_id": expense["id"]})
                self.assertEqual(link_status, 200)
                self.assertEqual(linked["expense_id"], expense["id"])
        finally:
            for stored in storage.iterdir():
                stored.unlink()
            storage.rmdir()

    async def test_receipt_worker_success_and_failure_are_idempotent_and_recoverable(self):
        from app.models.receipt import Receipt, ReceiptProcessingJob
        from app.services.ocr.base import OCRResult
        from app.services.ocr.factory import OCRFactory
        from app.services.receipt_processing import process_receipt_job

        self.assertEqual((await self.register("OCR owner", "receipt-worker@example.com"))[0], 201)
        token = (await self.login("receipt-worker@example.com"))[1]["access_token"]
        body, content_type = self._multipart_png(self._png_1x1())
        storage = Path(__file__).resolve().parents[1] / "uploads" / f"m3-worker-{uuid.uuid4().hex}"
        storage.mkdir(parents=True)
        try:
            with patch("app.services.storage_service.UPLOAD_DIR", storage), patch("app.services.receipt_service.dispatch_receipt", new=AsyncMock(return_value=True)):
                status, uploaded, _ = await asgi_request("POST", "/api/v1/receipts/upload", raw_body=body, content_type=content_type, token=token)
            self.assertEqual(status, 202)
            provider = Mock()
            provider.extract_text.return_value = OCRResult("fixture", "fixture-1", "Coffee Shop\n2026-11-24\nTotal $12.30", (0.95, 0.96, 0.98))
            with patch("app.services.storage_service.UPLOAD_DIR", storage), patch.object(OCRFactory, "get_provider", return_value=provider):
                await process_receipt_job(uploaded["id"], sessions=self.sessions)
            review_status, _, _ = await asgi_request("PATCH", f"/api/v1/receipts/{uploaded['id']}/review", token=token, json_body={"merchant": "User verified shop", "total": "13.10"})
            self.assertEqual(review_status, 200)
            with patch("app.services.storage_service.UPLOAD_DIR", storage), patch.object(OCRFactory, "get_provider", return_value=provider):
                await process_receipt_job(uploaded["id"], sessions=self.sessions)
            async with self.sessions() as db:
                receipt = await db.get(Receipt, uploaded["id"])
                job = await db.scalar(select(ReceiptProcessingJob).where(ReceiptProcessingJob.receipt_id == uploaded["id"]))
                from app.models.ai import AIAnalysis
                ai_analysis = await db.scalar(select(AIAnalysis).where(AIAnalysis.receipt_id == uploaded["id"]))
                self.assertEqual(receipt.processing_status, "completed")
                self.assertEqual(receipt.ocr_text, "Coffee Shop\n2026-11-24\nTotal $12.30")
                self.assertEqual(receipt.corrected_fields["merchant"], "User verified shop")
                self.assertEqual(receipt.corrected_fields["total"], "13.10")
                self.assertEqual(receipt.ocr_provider_version, "fixture-1")
                self.assertEqual(receipt.extracted_fields["total"], "12.30")
                self.assertGreaterEqual(receipt.field_confidence["total"], 0.70)
                self.assertEqual(job.status, "completed")
                self.assertIsNotNone(ai_analysis)
                self.assertEqual(ai_analysis.status, "completed")
                self.assertEqual(ai_analysis.suggested_category, "Meals")
                self.assertTrue(Path(receipt.storage_path).is_file())
            provider.extract_text.assert_called_once()

            failure_body, failure_type = self._multipart_png(self._png_1x1(b"\x00\x00\xff\xff"))
            with patch("app.services.storage_service.UPLOAD_DIR", storage), patch("app.services.receipt_service.dispatch_receipt", new=AsyncMock(return_value=True)):
                failed_status, failed_upload, _ = await asgi_request("POST", "/api/v1/receipts/upload", raw_body=failure_body, content_type=failure_type, token=token)
            self.assertEqual(failed_status, 202)
            failing_provider = Mock()
            failing_provider.extract_text.side_effect = RuntimeError("fixture OCR failure")
            with patch("app.services.storage_service.UPLOAD_DIR", storage), patch.object(OCRFactory, "get_provider", return_value=failing_provider):
                for _ in range(3):
                    with self.assertRaisesRegex(RuntimeError, "fixture OCR failure"):
                        await process_receipt_job(failed_upload["id"], sessions=self.sessions)
                await process_receipt_job(failed_upload["id"], sessions=self.sessions)
            async with self.sessions() as db:
                failed_receipt = await db.get(Receipt, failed_upload["id"])
                failed_job = await db.scalar(select(ReceiptProcessingJob).where(ReceiptProcessingJob.receipt_id == failed_upload["id"]))
                self.assertEqual(failed_receipt.processing_status, "failed")
                self.assertEqual(failed_job.status, "failed")
                self.assertEqual(failed_job.attempts, 3)
                self.assertEqual(failed_receipt.last_error_code, "OCR_PROCESSING_FAILED")
                self.assertTrue(Path(failed_receipt.storage_path).is_file())
            self.assertEqual(failing_provider.extract_text.call_count, 3)
            with patch("app.services.receipt_service.dispatch_receipt", new=AsyncMock(return_value=False)):
                retried_status, retried, _ = await asgi_request("POST", f"/api/v1/receipts/{failed_upload['id']}/retry", token=token)
            self.assertEqual(retried_status, 202)
            self.assertEqual(retried["processing_status"], "pending")
            async with self.sessions() as db:
                retried_job = await db.scalar(select(ReceiptProcessingJob).where(ReceiptProcessingJob.receipt_id == failed_upload["id"]))
                self.assertEqual(retried_job.status, "pending")
                self.assertEqual(retried_job.attempts, 0)
        finally:
            for stored in storage.iterdir():
                stored.unlink()
            storage.rmdir()


class SQLiteExpenseApiIntegrationTests(ExpenseApiIntegrationMixin, unittest.IsolatedAsyncioTestCase):
    pass


if __name__ == "__main__":
    unittest.main()
