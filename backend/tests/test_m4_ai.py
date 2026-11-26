from __future__ import annotations

import os
import unittest
from datetime import datetime
from unittest.mock import Mock, patch

os.environ["DEBUG"] = "true"

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.ai.categorization import analyze_receipt
from app.ai.merchant import clean_merchant, merchant_key
from app.ai.providers.compatible_chat import CompatibleChatProvider
from app.ai.providers.provider import CategorizationInput, ProviderRateLimited, ProviderRequestError, ProviderUnavailable
from app.ai.providers.mock import MockCategorizationProvider
from app.ai.schemas import CategorizationResult
from app.core.settings import settings
from app.db.base import Base
from app.models.ai import AIAnalysis, MerchantPreference
from app.models.receipt import Receipt
from app.models.user import User
from app.services.ai_service import apply_receipt_corrections, upsert_preference
from app.schemas.ai import MerchantPreferenceCreate, ReceiptCorrections


class MerchantAndProviderTests(unittest.TestCase):
    def test_known_variants_normalize_and_unrelated_merchants_remain_separate(self):
        self.assertEqual(clean_merchant(" AMZN   MKTP US "), "Amazon")
        self.assertEqual(clean_merchant("AMAZON PAY"), "Amazon")
        self.assertEqual(clean_merchant("AMAZON.COM"), "Amazon")
        self.assertEqual(clean_merchant("UBER EATS"), "Uber Eats")
        self.assertEqual(clean_merchant("UBER TRIP"), "Uber")
        self.assertEqual(clean_merchant("Amazon Web Services"), "Amazon Web Services")
        self.assertEqual(clean_merchant("New   Local Shop"), "New Local Shop")
        self.assertEqual(merchant_key("AMZN MKTP"), merchant_key("Amazon"))
        self.assertIsNone(clean_merchant("  "))

    def test_structured_result_rejects_unknown_category(self):
        with self.assertRaises(ValueError):
            CategorizationResult(category="Unapproved Category", confidence=88,
                normalized_merchant="Shop", explanation="bad", relevant_signals=[])

    def test_provider_distinguishes_rate_limit_timeout_and_malformed_response(self):
        provider = CompatibleChatProvider(api_key="fixture", model="fixture", base_url="https://provider.invalid/v1", timeout=1)
        data = CategorizationInput(merchant="Cafe", total="10.00")
        with patch("app.ai.providers.compatible_chat.requests.post") as post:
            response = Mock(status_code=429)
            post.return_value = response
            with self.assertRaises(ProviderRateLimited):
                provider._categorize_sync(data)
        with patch("app.ai.providers.compatible_chat.requests.post", side_effect=__import__("requests").Timeout()):
            with self.assertRaisesRegex(ProviderRequestError, "timed out"):
                provider._categorize_sync(data)
        with patch("app.ai.providers.compatible_chat.requests.post", side_effect=__import__("requests").RequestException()):
            with self.assertRaises(ProviderRequestError):
                provider._categorize_sync(data)
        response = Mock(status_code=200)
        response.json.return_value = {"choices": [{"message": {"content": "not-json"}}]}
        with patch("app.ai.providers.compatible_chat.requests.post", return_value=response):
            with self.assertRaisesRegex(ProviderRequestError, "invalid response"):
                provider._categorize_sync(data)

    def test_provider_missing_key_is_graceful(self):
        from app.ai.providers.factory import get_provider
        with patch("app.ai.providers.factory.settings.ai_provider", "openai"), \
             patch("app.ai.providers.factory.settings.openai_api_key", None):
            self.assertIsNone(get_provider())

    def test_invalid_provider_selection_is_rejected_without_network_use(self):
        from app.ai.providers.factory import get_provider
        with patch("app.ai.providers.factory.settings.ai_provider", "unsupported"):
            with self.assertRaises(ProviderUnavailable):
                get_provider()


class AICategorizationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.db = self.sessions()
        self.user = User(name="AI user", email="ai@example.test", password_hash="fixture", created_at=datetime(2026, 1, 1))
        self.other = User(name="Other", email="other@example.test", password_hash="fixture", created_at=datetime(2026, 1, 1))
        self.db.add_all([self.user, self.other])
        await self.db.flush()
        self.receipt = Receipt(user_id=self.user.id, filename="fixture.png", storage_path="private/x",
            processing_status="review_required", created_at=datetime(2026, 1, 1),
            ocr_text="Local Shop original OCR", extracted_fields={"merchant": "Local Shop", "total": "14.00", "date": "2026-01-01"})
        self.other_receipt = Receipt(user_id=self.other.id, filename="fixture.png", storage_path="private/y",
            processing_status="review_required", created_at=datetime(2026, 1, 1),
            ocr_text="Local Shop", extracted_fields={"merchant": "Local Shop", "total": "14.00"})
        self.db.add_all([self.receipt, self.other_receipt])
        await self.db.commit()
        await self.db.refresh(self.receipt)
        await self.db.refresh(self.other_receipt)

    async def asyncTearDown(self):
        await self.db.close()
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await self.engine.dispose()

    async def test_provider_output_confidence_and_minimized_payload(self):
        result = CategorizationResult(category="Software", confidence=92, normalized_merchant="Cafe",
            explanation="Receipt description indicates a subscription.", relevant_signals=["subscription"])
        provider = MockCategorizationProvider(result)
        with patch("app.ai.categorization.get_provider", return_value=provider):
            analysis = await analyze_receipt(self.db, self.receipt)
        self.assertEqual(analysis.suggested_category, "Software")
        self.assertEqual(analysis.confidence, 92)
        self.assertFalse(analysis.review_recommended)
        self.assertEqual(analysis.decision_source, "llm")
        self.assertEqual(len(provider.calls), 1)
        sent = provider.calls[0].model_dump()
        self.assertNotIn("user_id", sent)
        self.assertNotIn("receipt_id", sent)
        self.assertNotIn("ocr_text", sent)
        self.assertIsNone(sent["currency_evidence"])
        second = await analyze_receipt(self.db, self.receipt)
        self.assertEqual(second.id, analysis.id)
        self.assertEqual(await self.db.scalar(select(func.count()).select_from(AIAnalysis)), 1)

    async def test_missing_provider_is_unavailable_and_preserves_ocr(self):
        with patch("app.ai.categorization.get_provider", return_value=None):
            analysis = await analyze_receipt(self.db, self.receipt)
        self.assertEqual(analysis.status, "unavailable")
        await self.db.refresh(self.receipt)
        self.assertEqual(self.receipt.ocr_text, "Local Shop original OCR")
        self.assertEqual(self.receipt.extracted_fields["total"], "14.00")
        self.assertTrue(analysis.review_recommended)

    async def test_provider_exception_marks_analysis_failed_but_keeps_source_data(self):
        with patch("app.ai.categorization.get_provider", side_effect=RuntimeError("synthetic failure")):
            analysis = await analyze_receipt(self.db, self.receipt)
        self.assertEqual(analysis.status, "failed")
        await self.db.refresh(self.receipt)
        self.assertEqual(self.receipt.ocr_text, "Local Shop original OCR")
        self.assertEqual(self.receipt.extracted_fields["total"], "14.00")

    async def test_provider_cannot_invent_missing_merchant(self):
        self.receipt.extracted_fields = {"total": "14.00", "description": "Monthly operational service"}
        await self.db.commit()
        provider = MockCategorizationProvider(CategorizationResult(category="Other", confidence=55,
            normalized_merchant="Invented Shop", explanation="Unclear", relevant_signals=[]))
        with patch("app.ai.categorization.get_provider", return_value=provider):
            analysis = await analyze_receipt(self.db, self.receipt)
        self.assertIsNone(analysis.normalized_merchant)
        self.assertEqual(len(provider.calls), 1)
        self.assertIsNone(provider.calls[0].merchant)

    async def test_preference_is_per_user_and_correction_overrides_model(self):
        await upsert_preference(self.db, self.user,
            MerchantPreferenceCreate(alias="Local Shop", normalized_merchant="Local Coffee", category="Meals"))
        with patch("app.ai.categorization.get_provider") as get_provider:
            analysis = await analyze_receipt(self.db, self.receipt)
        self.assertEqual(analysis.suggested_category, "Meals")
        self.assertEqual(analysis.decision_source, "user_preference")
        get_provider.assert_not_called()
        other_analysis = await analyze_receipt(self.db, self.other_receipt)
        self.assertEqual(other_analysis.status, "unavailable")
        await apply_receipt_corrections(self.db, self.receipt, self.user,
            ReceiptCorrections(category="Travel", merchant="Correct Cafe", save_preference=False))
        with patch("app.ai.categorization.get_provider") as get_provider:
            corrected = await analyze_receipt(self.db, self.receipt)
        self.assertEqual(corrected.suggested_category, "Meals")
        self.assertEqual(corrected.decision_source, "user_preference")
        self.assertEqual(corrected.status, "reviewed")
        get_provider.assert_not_called()
        await self.db.refresh(self.receipt)
        self.assertEqual(self.receipt.extracted_fields["merchant"], "Local Shop")
        self.assertEqual(self.receipt.corrected_fields["merchant"], "Correct Cafe")

    async def test_deterministic_rule_precedes_provider_and_low_confidence_routes_review(self):
        self.receipt.extracted_fields = {"merchant": "Starbucks", "total": "42.00"}
        await self.db.commit()
        with patch("app.ai.categorization.get_provider") as get_provider:
            result = await analyze_receipt(self.db, self.receipt)
        self.assertEqual(result.suggested_category, "Meals")
        self.assertEqual(result.decision_source, "deterministic")
        get_provider.assert_not_called()

        self.receipt.extracted_fields = {"merchant": "Local Shop", "total": "42.00"}
        await self.db.commit()
        low = MockCategorizationProvider(CategorizationResult(category="Other", confidence=30,
            normalized_merchant="Local Shop", explanation="Unclear", relevant_signals=[]))
        with patch("app.ai.categorization.get_provider", return_value=low):
            result = await analyze_receipt(self.db, self.receipt)
        self.assertTrue(result.review_recommended)


if __name__ == "__main__":
    unittest.main()
