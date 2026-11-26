"""Optional API integration suite against isolated local PostgreSQL databases."""

import os
from pathlib import Path
import struct
from contextlib import contextmanager
from typing import Iterator
from datetime import date
import unittest
from unittest.mock import AsyncMock, Mock, patch
import zlib

os.environ["DEBUG"] = "true"
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = ""

import asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db
from app.db.base import Base
from app.main import app
from app.db.session import async_database_url
from app.models import AuditLog, Expense, Receipt, User
from app.services.ocr.factory import OCRFactory
from app.services.receipt_service import ReceiptService
from postgres_test_support import create_disposable_database, drop_disposable_database, get_admin_url
from test_m0_api_integration import ExpenseApiIntegrationMixin as _ApiIntegrationCases, asgi_request
from test_m4_ai_api import AIAPIIntegrationMixin
from test_m5_reports import ReportsAPIIntegrationMixin
from test_m8_recurring_expenses import RecurringExpenseAPIIntegrationMixin


class PostgresExpenseApiIntegrationTests(_ApiIntegrationCases, AIAPIIntegrationMixin, ReportsAPIIntegrationMixin, RecurringExpenseAPIIntegrationMixin, unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.admin_url = get_admin_url()
        if cls.admin_url is None:
            raise unittest.SkipTest(
                "Set EXPENSEPILOT_TEST_ADMIN_URL to a local PostgreSQL admin URL "
                "for opt-in disposable PostgreSQL API tests."
            )

    async def asyncSetUp(self) -> None:
        self.database_name, database_url = create_disposable_database(self.admin_url)
        try:
            self.engine = create_async_engine(async_database_url(database_url), echo=False, pool_pre_ping=True)
            self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        except Exception:
            if hasattr(self, "engine"):
                self.engine.dispose()
            drop_disposable_database(self.admin_url, self.database_name)
            raise

        async def test_session():
            async with self.sessions() as db:
                yield db

        app.dependency_overrides[get_db] = test_session

    async def asyncTearDown(self) -> None:
        app.dependency_overrides.pop(get_db, None)
        try:
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
            await self.engine.dispose()
        finally:
            drop_disposable_database(self.admin_url, self.database_name)

    @staticmethod
    def multipart(filename: str, content_type: str, payload: bytes) -> tuple[bytes, str]:
        boundary = "expensepilot-m1-test-boundary"
        header = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode()
        return header + payload + f"\r\n--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"

    @staticmethod
    def png_1x1() -> bytes:
        def chunk(kind: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

        header = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
        pixel = zlib.compress(b"\x00\xff\x00\x00\xff")
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixel) + chunk(b"IEND", b"")

    @contextmanager
    def temporary_receipt_storage(self) -> Iterator[Path]:
        storage = Path(__file__).resolve().parent / ".receipt-test-storage"
        storage.mkdir(exist_ok=True)
        existing = set(storage.iterdir())
        try:
            yield storage
        finally:
            for path in set(storage.iterdir()) - existing:
                if path.is_file():
                    path.unlink()

    async def test_receipt_upload_validation_and_successful_persistence(self) -> None:
        self.assertEqual((await self.register("Receipt owner", "receipt-owner@example.com"))[0], 201)
        owner_token = (await self.login("receipt-owner@example.com"))[1]["access_token"]
        png_1x1 = self.png_1x1()
        from app.services.receipt_validation import PNG_SIGNATURE

        with self.temporary_receipt_storage() as storage:
            with patch("app.services.storage_service.UPLOAD_DIR", storage):
                body, content_type = self.multipart("fixture.png", "image/png", png_1x1)
                with patch("app.services.receipt_service.dispatch_receipt", new=AsyncMock(return_value=True)) as dispatch:
                    status, payload, _ = await asgi_request("POST", "/api/v1/receipts/upload", raw_body=body, content_type=content_type, token=owner_token)
                self.assertEqual(status, 202)
                self.assertEqual(payload["processing_status"], "pending")
                dispatch.assert_awaited_once()
                async with self.sessions() as db:
                    receipt = await db.get(Receipt, payload["id"])
                    self.assertEqual(receipt.user_id, 1)
                    self.assertEqual(receipt.filename, "fixture.png")
                    self.assertEqual(receipt.media_type, "image/png")
                    self.assertEqual(receipt.byte_size, len(png_1x1))
                    retained_path = Path(receipt.storage_path)
                    self.assertTrue(retained_path.is_file())
                    self.assertIsNone(payload.get("storage_path"))

                initial_files = set(storage.iterdir())
                invalid_cases = (
                    ("not-a-receipt.txt", "text/plain", b"plain text", 415),
                    ("broken.png", "image/png", PNG_SIGNATURE + b"truncated", 422),
                    ("mismatched.jpg", "image/png", png_1x1, 415),
                )
                for filename, media_type, content, expected_status in invalid_cases:
                    body, content_type = self.multipart(filename, media_type, content)
                    rejected_status, rejected_payload, _ = await asgi_request("POST", "/api/v1/receipts/upload", raw_body=body, content_type=content_type, token=owner_token)
                    self.assertEqual(rejected_status, expected_status)
                    self.assertIn("error_code", rejected_payload)
                self.assertEqual(set(storage.iterdir()), initial_files)

                body, content_type = self.multipart("large.png", "image/png", png_1x1)
                with patch("app.services.receipt_service.settings.max_receipt_upload_bytes", len(png_1x1) - 1):
                    too_large_status, too_large_payload, _ = await asgi_request("POST", "/api/v1/receipts/upload", raw_body=body, content_type=content_type, token=owner_token)
                self.assertEqual(too_large_status, 413)
                self.assertEqual(too_large_payload["error_code"], "PAYLOAD_TOO_LARGE")
                self.assertEqual(set(storage.iterdir()), initial_files)

                async with self.sessions() as db:
                    await ReceiptService._cleanup_unpersisted_file(db, str(retained_path))
                    self.assertTrue(retained_path.is_file())

    async def test_receipt_dispatch_failure_keeps_durable_pending_receipt(self) -> None:
        self.assertEqual((await self.register("Receipt owner", "receipt-cleanup@example.com"))[0], 201)
        owner_token = (await self.login("receipt-cleanup@example.com"))[1]["access_token"]
        png_1x1 = self.png_1x1()
        with self.temporary_receipt_storage() as storage:
            with patch("app.services.storage_service.UPLOAD_DIR", storage):
                body, content_type = self.multipart("ocr-error.png", "image/png", png_1x1)
                with patch("app.services.receipt_service.dispatch_receipt", new=AsyncMock(return_value=False)):
                    error_status, error_payload, _ = await asgi_request("POST", "/api/v1/receipts/upload", raw_body=body, content_type=content_type, token=owner_token)
                self.assertEqual(error_status, 202)
                self.assertEqual(error_payload["processing_status"], "pending")
                self.assertEqual(len(list(storage.iterdir())), 1)
                async with self.sessions() as db:
                    receipt = await db.get(Receipt, error_payload["id"])
                    self.assertTrue(Path(receipt.storage_path).is_file())
                    self.assertIsNotNone(receipt.content_sha256)

    async def test_expense_and_audit_rollback_together_after_injected_flush_failure(self) -> None:
        self.assertEqual((await self.register("Rollback owner", "rollback@example.com"))[0], 201)
        token = (await self.login("rollback@example.com"))[1]["access_token"]
        async with self.sessions() as db:
            user = await db.scalar(select(User).where(User.email == "rollback@example.com"))
            owner_id = user.id

        async def flush_then_fail(session: AsyncSession) -> None:
            await session.flush()
            raise RuntimeError("injected failure after both rows flush")

        request = {"merchant": "Rollback test", "category": "Office", "amount": "9.99", "currency_code": "USD", "expense_date": "2026-11-23", "notes": None}
        with patch.object(AsyncSession, "commit", new=flush_then_fail):
            status, payload, _ = await asgi_request("POST", "/api/v1/expenses", token=token, json_body=request)
        self.assertEqual(status, 500)
        self.assertEqual(payload["error_code"], "INTERNAL_ERROR")
        async with self.sessions() as db:
            expense_count = await db.scalar(select(func.count()).select_from(Expense).where(Expense.user_id == owner_id, Expense.merchant == "Rollback test"))
            audit_count = await db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.actor_id == owner_id, AuditLog.action == "expense.create", AuditLog.resource_type == "expense"))
        self.assertEqual(expense_count, 0)
        self.assertEqual(audit_count, 0)

    async def test_dashboard_summary_is_real_owner_scoped_and_excludes_soft_deleted(self) -> None:
        self.assertEqual((await self.register("Dashboard owner", "dashboard-owner@example.com"))[0], 201)
        self.assertEqual((await self.register("Other owner", "dashboard-other@example.com"))[0], 201)
        owner_token = (await self.login("dashboard-owner@example.com"))[1]["access_token"]
        other_token = (await self.login("dashboard-other@example.com"))[1]["access_token"]
        today = date.today().isoformat()

        async def create(token: str, merchant: str, amount: str, category: str) -> int:
            status, data, _ = await asgi_request(
                "POST",
                "/api/v1/expenses",
                token=token,
                json_body={
                    "merchant": merchant,
                    "category": category,
                    "amount": amount,
                    "currency_code": "USD",
                    "expense_date": today,
                    "notes": None,
                },
            )
            self.assertEqual(status, 201)
            return data["id"]

        visible_id = await create(owner_token, "Owner Market", "12.50", "Food")
        deleted_id = await create(owner_token, "Deleted Shop", "99.00", "Other")
        await create(other_token, "Private Market", "500.00", "Private")
        deleted_status, _, _ = await asgi_request("DELETE", f"/api/v1/expenses/{deleted_id}", token=owner_token)
        self.assertEqual(deleted_status, 204)

        status, summary, _ = await asgi_request("GET", "/api/v1/dashboard/summary", token=owner_token)
        self.assertEqual(status, 200)
        self.assertEqual(float(summary["total_expenses"]), 12.5)
        self.assertEqual(summary["expense_count"], 1)
        self.assertEqual(float(summary["current_month_expenses"]), 12.5)
        self.assertEqual(summary["current_month_count"], 1)
        self.assertEqual([item["label"] for item in summary["category_totals"]], ["Food"])
        self.assertEqual([item["id"] for item in summary["recent_expenses"]], [visible_id])

        other_status, other_summary, _ = await asgi_request("GET", "/api/v1/dashboard/summary", token=other_token)
        self.assertEqual(other_status, 200)
        self.assertEqual(float(other_summary["total_expenses"]), 500.0)
        self.assertEqual(other_summary["expense_count"], 1)
