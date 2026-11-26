from __future__ import annotations

import os
import unittest
from datetime import datetime
from unittest.mock import AsyncMock, patch

os.environ["DEBUG"] = "true"

from sqlalchemy import select

from test_m0_api_integration import ExpenseApiIntegrationMixin, asgi_request
from app.models.ai import AIAnalysis, MerchantPreference
from app.models.receipt import Receipt


class AIAPIIntegrationMixin:
    async def test_analysis_owner_scope_correction_learning_and_preference_crud(self):
        self.assertEqual((await self.register("AI owner", "ai-owner@example.com"))[0], 201)
        self.assertEqual((await self.register("Other owner", "ai-other@example.com"))[0], 201)
        owner = (await self.login("ai-owner@example.com"))[1]["access_token"]
        other = (await self.login("ai-other@example.com"))[1]["access_token"]
        async with self.sessions() as db:
            user = await db.scalar(select(__import__("app.models.user", fromlist=["User"]).User).where(
                __import__("app.models.user", fromlist=["User"]).User.email == "ai-owner@example.com"))
            receipt = Receipt(user_id=user.id, filename="ai.png", storage_path="private/fixture.png",
                processing_status="completed", created_at=datetime(2026, 11, 24),
                ocr_text="Private raw receipt text", extracted_fields={"merchant": "AMZN MKTP", "total": "12.00"})
            db.add(receipt)
            await db.commit()
            await db.refresh(receipt)
            receipt_id = receipt.id

        with patch("app.api.v1.endpoints.ai._dispatch", new=AsyncMock(return_value=True)):
            queued_status, queued, _ = await asgi_request("POST", f"/api/v1/receipts/{receipt_id}/analyze", token=owner)
        self.assertEqual(queued_status, 202)
        self.assertEqual(queued["status"], "pending")
        self.assertEqual((await asgi_request("GET", f"/api/v1/receipts/{receipt_id}/analysis", token=other))[0], 404)
        self.assertEqual((await asgi_request("POST", f"/api/v1/receipts/{receipt_id}/associate", token=owner,
            json_body={"expense_id": 1}))[0], 409)

        correction_status, corrected, _ = await asgi_request("PATCH", f"/api/v1/receipts/{receipt_id}/corrections", token=owner,
            json_body={"merchant": "Amazon", "category": "Office Supplies"})
        self.assertEqual(correction_status, 200)
        self.assertEqual(corrected["status"], "reviewed")
        async with self.sessions() as db:
            receipt = await db.get(Receipt, receipt_id)
            self.assertEqual(receipt.ocr_text, "Private raw receipt text")
            self.assertEqual(receipt.extracted_fields["merchant"], "AMZN MKTP")
            self.assertEqual(receipt.corrected_fields["category"], "Office Supplies")
            preference = await db.scalar(select(MerchantPreference).where(MerchantPreference.user_id == receipt.user_id))
            self.assertEqual(preference.merchant_key, "amazon")
            self.assertEqual(preference.category, "Office Supplies")

        other_list_status, other_preferences, _ = await asgi_request("GET", "/api/v1/merchant-preferences", token=other)
        self.assertEqual(other_list_status, 200)
        self.assertEqual(other_preferences, [])
        pref_id = preference.id
        self.assertEqual((await asgi_request("PATCH", f"/api/v1/merchant-preferences/{pref_id}", token=other,
            json_body={"alias": "AMZN MKTP", "normalized_merchant": "Amazon", "category": "Meals"}))[0], 404)
        self.assertEqual((await asgi_request("DELETE", f"/api/v1/merchant-preferences/{pref_id}", token=other))[0], 404)

        expense_status, expense = await self.create_expense(owner, "Confirmed receipt expense")
        self.assertEqual(expense_status, 201)
        linked_status, _, _ = await asgi_request("POST", f"/api/v1/receipts/{receipt_id}/associate", token=owner,
            json_body={"expense_id": expense["id"]})
        self.assertEqual(linked_status, 200)

    async def test_ai_status_and_category_contract_do_not_expose_secrets(self):
        self.assertEqual((await self.register("Status user", "ai-status@example.com"))[0], 201)
        token = (await self.login("ai-status@example.com"))[1]["access_token"]
        status, body, _ = await asgi_request("GET", "/api/v1/ai/status", token=token)
        self.assertEqual(status, 200)
        self.assertIn("configured", body)
        self.assertNotIn("api_key", body)
        self.assertNotIn("secret", body)
        category_status, categories, _ = await asgi_request("GET", "/api/v1/ai/categories", token=token)
        self.assertEqual(category_status, 200)
        self.assertIn("Office Supplies", categories)
        invalid_status, _, _ = await asgi_request("PATCH", "/api/v1/receipts/1/corrections", token=token,
            json_body={"category": "Made Up Category"})
        self.assertEqual(invalid_status, 422)
        self.assertEqual((await asgi_request("GET", "/api/v1/admin/ai/metrics", token=token))[0], 403)
        async with self.sessions() as db:
            user = await db.scalar(select(__import__("app.models.user", fromlist=["User"]).User).where(
                __import__("app.models.user", fromlist=["User"]).User.email == "ai-status@example.com"))
            user.role = "admin"
            receipt = Receipt(user_id=user.id, filename="metric.png", storage_path="private/metric.png",
                processing_status="completed", created_at=datetime(2026, 11, 24), extracted_fields={"merchant": "Metrics shop"})
            db.add(receipt)
            await db.flush()
            db.add(AIAnalysis(user_id=user.id, receipt_id=receipt.id, status="reviewed", suggested_category="Other",
                confidence=76, normalized_merchant="Shop", explanation="fixture", relevant_signals=[],
                provider="fixture", model="fixture", decision_source="llm", review_recommended=True,
                was_corrected=True,
                created_at=datetime(2026, 11, 24), updated_at=datetime(2026, 11, 24), reviewed_at=datetime(2026, 11, 24)))
            await db.commit()
        metrics_status, metrics, _ = await asgi_request("GET", "/api/v1/admin/ai/metrics", token=token)
        self.assertEqual(metrics_status, 200)
        self.assertEqual(metrics["total_analyses"], 1)
        self.assertEqual(metrics["reviewed_count"], 1)
        self.assertEqual(metrics["correction_rate"], 1.0)

    async def test_owner_can_create_update_and_remove_preference(self):
        self.assertEqual((await self.register("Preference owner", "preference-owner@example.com"))[0], 201)
        token = (await self.login("preference-owner@example.com"))[1]["access_token"]
        create_status, created, _ = await asgi_request("POST", "/api/v1/merchant-preferences", token=token,
            json_body={"alias": "Corner Mkt", "normalized_merchant": "Corner Market", "category": "Meals"})
        self.assertEqual(create_status, 201)
        update_status, updated, _ = await asgi_request("PATCH", f"/api/v1/merchant-preferences/{created['id']}", token=token,
            json_body={"alias": "Corner Mkt", "normalized_merchant": "Corner Market", "category": "Office Supplies"})
        self.assertEqual(update_status, 200)
        self.assertEqual(updated["category"], "Office Supplies")
        delete_status, _, _ = await asgi_request("DELETE", f"/api/v1/merchant-preferences/{created['id']}", token=token)
        self.assertEqual(delete_status, 204)
        list_status, preferences, _ = await asgi_request("GET", "/api/v1/merchant-preferences", token=token)
        self.assertEqual(list_status, 200)
        self.assertEqual(preferences, [])


class AIAPIIntegrationTests(AIAPIIntegrationMixin, ExpenseApiIntegrationMixin, unittest.IsolatedAsyncioTestCase):
    pass


if __name__ == "__main__":
    unittest.main()
