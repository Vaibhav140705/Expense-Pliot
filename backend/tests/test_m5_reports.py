from __future__ import annotations

import unittest
import asyncio
from datetime import date
from decimal import Decimal
from urllib.parse import urlsplit

from sqlalchemy import select

from app.models.expense import Expense
from app.models.receipt import Receipt
from app.models.user import User
from app.services.reporting_service import resolve_period
from app.api.v1.endpoints.reports import _pdf_document
from app.main import app
from test_m0_api_integration import ExpenseApiIntegrationMixin, asgi_request


async def asgi_stream_request(path: str, token: str):
    parsed = urlsplit(path)
    body = b""
    headers = [(b"host", b"testserver"), (b"content-length", b"0"), (b"authorization", f"Bearer {token}".encode())]
    request_sent = False
    response_finished = asyncio.Event()
    messages = []

    async def receive():
        nonlocal request_sent
        if not request_sent:
            request_sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        await response_finished.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)
        if message["type"] == "http.response.body" and not message.get("more_body", False):
            response_finished.set()

    await app({"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1",
        "method": "GET", "scheme": "http", "path": parsed.path, "raw_path": parsed.path.encode(),
        "query_string": parsed.query.encode(), "root_path": "", "headers": headers,
        "client": ("testclient", 123), "server": ("testserver", 80), "state": {}}, receive, send)
    start = next(item for item in messages if item["type"] == "http.response.start")
    content = b"".join(item.get("body", b"") for item in messages if item["type"] == "http.response.body")
    response_headers = {key.decode().lower(): value.decode() for key, value in start.get("headers", [])}
    return start["status"], content, response_headers


class ReportingRulesTests(unittest.TestCase):
    def test_period_resolution_and_invalid_custom_bounds(self):
        today = __import__("datetime").date(2026, 3, 31)
        self.assertEqual(resolve_period("this_month", None, None, today=today),
                         (__import__("datetime").date(2026, 3, 1), today))
        self.assertEqual(resolve_period("last_month", None, None, today=today),
                         (__import__("datetime").date(2026, 2, 1), __import__("datetime").date(2026, 2, 28)))
        with self.assertRaisesRegex(ValueError, "on or before"):
            resolve_period("custom", today, today.replace(day=1), today=today)
        with self.assertRaisesRegex(ValueError, "both"):
            resolve_period("custom", today, None, today=today)
        with self.assertRaisesRegex(ValueError, "ten years"):
            resolve_period("custom", __import__("datetime").date(2010, 1, 1),
                           __import__("datetime").date(2020, 1, 2), today=today)


class ReportsAPIIntegrationMixin:
    async def _make_expense(self, token: str, merchant: str, category: str, amount: str, day: str, currency_code: str = "USD") -> int:
        status, body, _ = await asgi_request("POST", "/api/v1/expenses", token=token, json_body={
            "merchant": merchant, "category": category, "amount": amount, "currency_code": currency_code, "expense_date": day,
            "notes": "synthetic report fixture",
        })
        self.assertEqual(status, 201, body)
        return body["id"]

    async def test_reports_owner_scope_period_filters_aggregates_and_soft_delete(self):
        self.assertEqual((await self.register("Report owner", "report-owner@example.com"))[0], 201)
        self.assertEqual((await self.register("Other report owner", "report-other@example.com"))[0], 201)
        token = (await self.login("report-owner@example.com"))[1]["access_token"]
        other = (await self.login("report-other@example.com"))[1]["access_token"]
        first = await self._make_expense(token, "North Market", "Meals", "10.00", "2026-05-01")
        await self._make_expense(token, "North Market", "Meals", "30.00", "2026-05-08")
        await self._make_expense(token, "Earlier Market", "Meals", "5.00", "2026-04-15")
        deleted = await self._make_expense(token, "Deleted Shop", "Travel", "100.00", "2026-05-15")
        await self._make_expense(other, "Private Merchant", "Private", "900.00", "2026-05-02")
        self.assertEqual((await asgi_request("DELETE", f"/api/v1/expenses/{deleted}", token=token))[0], 204)

        query = "period=custom&start_date=2026-05-01&end_date=2026-05-31"
        status, overview, _ = await asgi_request("GET", f"/api/v1/reports/overview?{query}", token=token)
        self.assertEqual(status, 200, overview)
        self.assertEqual(overview["total_amount"], "40.00")
        self.assertEqual(overview["expense_count"], 2)
        self.assertEqual(overview["average_amount"], "20.00")
        self.assertEqual(overview["highest_amount"], "30.00")
        self.assertEqual(overview["lowest_amount"], "10.00")
        self.assertEqual(overview["distinct_merchants"], 1)
        self.assertEqual(overview["previous_total"], "5.00")
        self.assertEqual(overview["change_amount"], "35.00")
        self.assertEqual(overview["change_percent"], "700.00")
        self.assertEqual(overview["currency_code"], "USD")
        self.assertEqual(overview["currency_status"], "configured")

        status, categories, _ = await asgi_request("GET", f"/api/v1/reports/categories?{query}", token=token)
        self.assertEqual(status, 200, categories)
        self.assertEqual(categories["categories"][0]["category"], "Meals")
        self.assertEqual(categories["categories"][0]["percentage"], "100.00")
        status, merchants, _ = await asgi_request("GET", f"/api/v1/reports/merchants?{query}&limit=5", token=token)
        self.assertEqual(status, 200, merchants)
        self.assertEqual(merchants["merchants"][0]["merchant"], "North Market")
        self.assertEqual(merchants["merchants"][0]["transaction_count"], 2)

        status, trends, _ = await asgi_request("GET", f"/api/v1/reports/trends?{query}", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(trends["granularity"], "day")
        self.assertEqual(sum(Decimal(item["total_amount"]) for item in trends["points"]), Decimal("40.00"))
        self.assertEqual(trends["change_percent"], "700.00")

        status, page, _ = await asgi_request("GET", f"/api/v1/reports/expenses?{query}&page=1&page_size=1&sort_by=amount&direction=desc", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(page["total"], 2)
        self.assertEqual(page["total_amount"], "40.00")
        self.assertEqual(page["expenses"][0]["amount"], "30.00")
        filtered, filtered_page, _ = await asgi_request("GET", f"/api/v1/reports/expenses?{query}&category=Meals&merchant=North&search=synthetic", token=token)
        self.assertEqual(filtered, 200)
        self.assertEqual(filtered_page["total"], 2)
        status, other_report, _ = await asgi_request("GET", f"/api/v1/reports/expenses?{query}", token=other)
        self.assertEqual(status, 200)
        self.assertEqual(other_report["total_amount"], "900.00")
        invalid, body, _ = await asgi_request("GET", "/api/v1/reports/overview?period=custom&start_date=2026-06-02&end_date=2026-06-01", token=token)
        self.assertEqual(invalid, 422)
        self.assertEqual(body["error_code"], "VALIDATION_ERROR")
        self.assertEqual((await asgi_request("GET", f"/api/v1/reports/overview?{query}"))[0], 401)

    async def test_empty_reports_return_zero_without_misleading_percentages(self):
        self.assertEqual((await self.register("Empty report owner", "report-empty@example.com"))[0], 201)
        token = (await self.login("report-empty@example.com"))[1]["access_token"]
        query = "period=custom&start_date=2026-05-01&end_date=2026-05-31"
        status, overview, _ = await asgi_request("GET", f"/api/v1/reports/overview?{query}", token=token)
        self.assertEqual(status, 200)
        self.assertIsNone(overview["total_amount"])
        self.assertEqual(overview["currency_status"], "empty")
        self.assertEqual(overview["expense_count"], 0)
        self.assertIsNone(overview["average_amount"])
        self.assertIsNone(overview["change_percent"])
        status, trend, _ = await asgi_request("GET", f"/api/v1/reports/trends?{query}", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(trend["points"], [])

    async def test_report_receipt_learning_and_tax_summary(self):
        self.assertEqual((await self.register("Tax owner", "report-tax@example.com"))[0], 201)
        token = (await self.login("report-tax@example.com"))[1]["access_token"]
        expense_id = await self._make_expense(token, "Receipt Shop", "Meals", "12.50", "2026-05-01")
        async with self.sessions() as db:
            expense = await db.get(Expense, expense_id)
            user_id = expense.user_id
            receipt = Receipt(user_id=user_id, filename="fixture.png", storage_path="private/report-fixture",
                processing_status="review_required", expense_id=expense_id, created_at=expense.created_at,
                corrected_fields={"merchant": "Reviewed Shop"})
            db.add(receipt)
            await db.commit()
        query = "period=custom&start_date=2026-05-01&end_date=2026-05-31"
        status, merchants, _ = await asgi_request("GET", f"/api/v1/reports/merchants?{query}&limit=0", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(merchants["merchants"][0]["merchant"], "Reviewed Shop")
        status, tax, _ = await asgi_request("GET", f"/api/v1/reports/tax-summary?{query}", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(tax["receipt_count"], 1)
        self.assertEqual(tax["expenses_without_receipt"], 0)
        self.assertEqual(tax["manual_review_count"], 1)
        self.assertIn("not a tax return", tax["disclaimer"])

    async def test_csv_formula_safety_and_pdf_export(self):
        self.assertEqual((await self.register("Export owner", "report-export@example.com"))[0], 201)
        self.assertEqual((await self.register("Other export owner", "report-export-other@example.com"))[0], 201)
        token = (await self.login("report-export@example.com"))[1]["access_token"]
        other_token = (await self.login("report-export-other@example.com"))[1]["access_token"]
        await self._make_expense(token, "=HYPERLINK(\"https://invalid\")", "Meals", "1.25", "2026-05-01")
        csv_status, csv_content, csv_headers = await asgi_stream_request("/api/v1/reports/export/csv?period=custom&start_date=2026-05-01&end_date=2026-05-31&kind=expenses", token)
        self.assertEqual(csv_status, 200)
        self.assertIn("text/csv", csv_headers["content-type"])
        decoded = csv_content.decode("utf-8-sig")
        self.assertIn("'=HYPERLINK", decoded)
        self.assertIn("Currency code (blank means unknown)", decoded)
        self.assertIn(",USD,", decoded)
        self.assertEqual((await asgi_stream_request("/api/v1/reports/export/csv?period=custom&start_date=2026-05-01&end_date=2026-05-31", other_token))[1].count(b"=HYPERLINK"), 0)
        pdf_status, pdf_content, pdf_headers = await asgi_stream_request("/api/v1/reports/export/pdf?period=custom&start_date=2026-05-01&end_date=2026-05-31", token)
        self.assertEqual(pdf_status, 200)
        self.assertEqual(pdf_headers["content-type"], "application/pdf")
        self.assertTrue(pdf_content.startswith(b"%PDF-1.4"))
        self.assertIn(b"Unknown-currency values are not summed", pdf_content)
        self.assertIn(b"not a tax return", pdf_content)
        multi_page = _pdf_document([f"Expense {index}" for index in range(100)])
        self.assertIn(b"/Count 3", multi_page)

    async def test_mixed_and_unknown_currency_amounts_are_never_combined(self):
        self.assertEqual((await self.register("Currency owner", "currency-report@example.com"))[0], 201)
        token = (await self.login("currency-report@example.com"))[1]["access_token"]
        await self._make_expense(token, "US Store", "Office", "10.00", "2026-05-01", "USD")
        await self._make_expense(token, "Euro Store", "Office", "20.00", "2026-05-02", "EUR")
        async with self.sessions() as db:
            user = await db.scalar(select(User).where(User.email == "currency-report@example.com"))
            row = Expense(user_id=user.id, merchant="Historical unknown", category="Office", amount=Decimal("900.00"),
                          currency_code=None, expense_date=date(2026, 5, 3))
            db.add(row)
            await db.commit()
        query = "period=custom&start_date=2026-05-01&end_date=2026-05-31"
        status, overview, _ = await asgi_request("GET", f"/api/v1/reports/overview?{query}", token=token)
        self.assertEqual(status, 200)
        self.assertIsNone(overview["total_amount"])
        self.assertEqual(overview["currency_status"], "mixed")
        totals = {item["currency_code"]: item for item in overview["totals_by_currency"]}
        self.assertEqual(totals["USD"]["amount"], "10.00")
        self.assertEqual(totals["EUR"]["amount"], "20.00")
        self.assertIsNone(totals[None]["amount"])
        self.assertEqual(totals[None]["expense_count"], 1)
        status, page, _ = await asgi_request("GET", f"/api/v1/reports/expenses?{query}", token=token)
        self.assertEqual(status, 200)
        self.assertIsNone(page["total_amount"])
        self.assertEqual({row["currency_code"] for row in page["expenses"]}, {"USD", "EUR", None})

    async def test_new_expense_currency_is_required_and_validated(self):
        self.assertEqual((await self.register("Currency input", "currency-input@example.com"))[0], 201)
        token = (await self.login("currency-input@example.com"))[1]["access_token"]
        payload = {"merchant": "Store", "category": "Office", "amount": "1.00", "expense_date": "2026-05-01"}
        self.assertEqual((await asgi_request("POST", "/api/v1/expenses", token=token, json_body=payload))[0], 422)
        self.assertEqual((await asgi_request("POST", "/api/v1/expenses", token=token, json_body={**payload, "currency_code": "XXX"}))[0], 422)
        created = (await asgi_request("POST", "/api/v1/expenses", token=token, json_body={**payload, "currency_code": "usd"}))[1]
        self.assertEqual(created["currency_code"], "USD")


class SQLiteReportsAPITests(ReportsAPIIntegrationMixin, ExpenseApiIntegrationMixin, unittest.IsolatedAsyncioTestCase):
    pass
