from __future__ import annotations

import unittest
from datetime import date, timedelta
from decimal import Decimal

from app.models.expense import Expense
from app.services.recurring_expense_service import detect_candidates
from test_m0_api_integration import ExpenseApiIntegrationMixin, asgi_request


class RecurrenceDetectorTests(unittest.TestCase):
    def test_currency_groups_are_separate_and_unknown_currency_is_excluded(self):
        starts = date(2025, 1, 1)
        rows = [
            Expense(id=index + 1, user_id=1, merchant="Example Vendor", category="Other",
                    amount=Decimal("12.00"), currency_code=currency,
                    expense_date=starts + timedelta(days=7 * index))
            for index, currency in enumerate(("USD", "USD", "USD", "EUR", "EUR", "EUR", None))
        ]
        candidates = detect_candidates(rows)
        self.assertEqual({row.currency_code for row in candidates}, {"USD", "EUR"})
        self.assertEqual(len(candidates), 2)
        self.assertTrue(all(None not in {expense.currency_code for expense in row.expenses} for row in candidates))

    def test_requires_three_transactions_and_finds_supported_cadences(self):
        starts = date(2025, 1, 1)
        offsets = {
            "weekly": [0, 7, 14, 21],
            "monthly": [0, 30, 60, 90],
            "quarterly": [0, 90, 180, 270],
            "yearly": [0, 365, 730, 1095],
        }
        for expected_interval, days in offsets.items():
            rows = [Expense(id=index + 1, user_id=1, merchant="Example Vendor", category="Other",
                            amount=Decimal("12.00"), currency_code="USD", expense_date=starts + timedelta(days=offset))
                    for index, offset in enumerate(days)]
            candidates = detect_candidates(rows)
            self.assertEqual([item.interval for item in candidates], [expected_interval])
            self.assertEqual(len(candidates[0].expenses), 4)
        self.assertEqual(detect_candidates(rows[:2]), [])

    def test_rejects_inconsistent_amounts_and_nonmatching_dates(self):
        rows = [Expense(id=index + 1, user_id=1, merchant="Example Vendor", category="Other",
                        amount=Decimal(amount), currency_code="USD", expense_date=date.fromisoformat(day))
                for index, (amount, day) in enumerate([
                    ("10.00", "2026-01-01"), ("12.50", "2026-01-31"), ("10.00", "2026-03-02")
                ])]
        self.assertEqual(detect_candidates(rows), [])


class RecurringExpenseAPIIntegrationMixin:
    async def _add(self, token: str, merchant: str, amount: str, expense_date: str) -> int:
        status, body, _ = await asgi_request("POST", "/api/v1/expenses", token=token, json_body={
            "merchant": merchant, "category": "Software", "amount": amount, "currency_code": "USD",
            "expense_date": expense_date, "notes": "synthetic recurrence fixture",
        })
        self.assertEqual(status, 201, body)
        return body["id"]

    async def test_suggestions_are_idempotent_owner_scoped_and_never_create_expenses(self):
        self.assertEqual((await self.register("Recurrence A", "recurrence-a@example.com"))[0], 201)
        self.assertEqual((await self.register("Recurrence B", "recurrence-b@example.com"))[0], 201)
        owner = (await self.login("recurrence-a@example.com"))[1]["access_token"]
        other = (await self.login("recurrence-b@example.com"))[1]["access_token"]

        evidence_ids = [
            await self._add(owner, "CloudFlix", amount, day)
            for amount, day in [("14.00", "2026-07-25"), ("14.50", "2026-08-25"),
                                ("14.20", "2026-09-25"), ("14.00", "2026-10-25")]
        ]
        weekly_ids = [
            await self._add(owner, "Weekly Supply", "8.00", day)
            for day in ["2026-11-01", "2026-11-08", "2026-11-15"]
        ]
        await self._add(owner, "One Off", "50.00", "2026-09-01")
        await self._add(owner, "One Off", "50.00", "2026-10-01")
        deleted_ids = [
            await self._add(owner, "Removed Pattern", "20.00", day)
            for day in ["2026-07-01", "2026-08-01", "2026-09-01"]
        ]
        await asgi_request("DELETE", f"/api/v1/expenses/{deleted_ids[-1]}", token=owner)

        status, other_items, _ = await asgi_request("GET", "/api/v1/recurring-expenses", token=other)
        self.assertEqual(status, 200)
        self.assertEqual(other_items["items"], [])
        status, collection, _ = await asgi_request("POST", "/api/v1/recurring-expenses/detect", token=owner)
        self.assertEqual(status, 200, collection)
        self.assertEqual({item["interval"] for item in collection["items"]}, {"monthly", "weekly"})
        monthly = next(item for item in collection["items"] if item["interval"] == "monthly")
        weekly = next(item for item in collection["items"] if item["interval"] == "weekly")
        self.assertEqual(monthly["evidence_count"], 4)
        self.assertEqual([item["expense_id"] for item in monthly["supporting_expenses"]], evidence_ids)
        self.assertEqual(monthly["evidence_level"], "strong")
        self.assertIn("4 transactions", monthly["explanation"])
        self.assertEqual(weekly["supporting_expenses"][0]["expense_id"], weekly_ids[0])
        self.assertTrue(all(item["expense_id"] not in deleted_ids for item in monthly["supporting_expenses"]))

        status, repeated, _ = await asgi_request("POST", "/api/v1/recurring-expenses/detect", token=owner)
        self.assertEqual(status, 200)
        self.assertEqual({item["id"] for item in repeated["items"]}, {item["id"] for item in collection["items"]})

        status, confirmed, _ = await asgi_request("POST", f"/api/v1/recurring-expenses/{monthly['id']}/confirm",
            token=owner, json_body={"expected_amount": "14.25"})
        self.assertEqual(status, 200, confirmed)
        self.assertEqual(confirmed["status"], "confirmed")
        self.assertEqual(confirmed["expected_amount"], "14.25")
        self.assertEqual((await asgi_request("PATCH", f"/api/v1/recurring-expenses/{monthly['id']}", token=owner,
            json_body={"interval": "quarterly"}))[1]["interval"], "quarterly")

        self.assertEqual((await asgi_request("POST", f"/api/v1/recurring-expenses/{weekly['id']}/dismiss", token=owner))[0], 204)
        status, after, _ = await asgi_request("POST", "/api/v1/recurring-expenses/detect", token=owner)
        self.assertEqual(status, 200)
        self.assertEqual(len(after["items"]), 2)
        statuses = {item["id"]: item["status"] for item in after["items"]}
        self.assertEqual(statuses[monthly["id"]], "confirmed")
        self.assertEqual(statuses[weekly["id"]], "dismissed")
        self.assertEqual((await asgi_request("POST", f"/api/v1/recurring-expenses/{monthly['id']}/deactivate", token=owner))[0], 204)
        self.assertEqual((await asgi_request("GET", "/api/v1/recurring-expenses", token=other))[1]["items"], [])
        self.assertEqual((await asgi_request("PATCH", f"/api/v1/recurring-expenses/{monthly['id']}", token=other,
            json_body={"expected_amount": "1.00"}))[0], 404)


class SQLiteRecurringExpenseAPITests(
    RecurringExpenseAPIIntegrationMixin, ExpenseApiIntegrationMixin, unittest.IsolatedAsyncioTestCase
):
    pass


if __name__ == "__main__":
    unittest.main()
