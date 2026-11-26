from __future__ import annotations

import logging
from difflib import SequenceMatcher
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.merchant import clean_merchant, merchant_key
from app.ai.providers.factory import get_provider
from app.ai.providers.provider import CategorizationInput, ProviderUnavailable
from app.ai.schemas import CATEGORY_TAXONOMY, CategorizationResult
from app.core.settings import settings
from app.models.ai import AIAnalysis, MerchantPreference
from app.models.receipt import Receipt

logger = logging.getLogger("expensepilot.ai")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _deterministic_category(text: str) -> str | None:
    value = text.casefold()
    if "uber eats" in value:
        return "Meals"
    rules = (
        ("Software", ("software", "subscription", "hosting", "cloud service", "saas", "adobe", "microsoft 365", "github")),
        ("Travel", ("airline", "hotel", "uber", "taxi", "rideshare", "railway", "parking")),
        ("Meals", ("restaurant", "cafe", "coffee", "food", "dining", "starbucks")),
        ("Shipping", ("shipping", "courier", "ups", "fedex", "dhl", "postage")),
        ("Office Supplies", ("office supplies", "stationery", "staples", "printer paper")),
        ("Utilities", ("electricity", "internet", "water utility", "telephone bill")),
        ("Bank Fees", ("bank fee", "service charge", "transaction fee")),
        ("Professional Services", ("accounting", "legal service", "consulting", "law office")),
        ("Advertising", ("advertising", "ad campaign", "marketing service")),
        ("Insurance", ("insurance premium", "insurance policy")),
        ("Rent", ("rent payment", "lease payment")),
        ("Equipment", ("equipment", "laptop", "computer hardware")),
        ("Contractors", ("contractor", "freelance service")),
        ("Taxes & Licenses", ("tax payment", "business license", "permit fee")),
    )
    matches = [category for category, terms in rules if any(term in value for term in terms)]
    return matches[0] if len(matches) == 1 else None


def _receipt_input(receipt: Receipt, merchant: str | None) -> CategorizationInput:
    fields = receipt.corrected_fields or {}
    extracted = receipt.extracted_fields or {}
    # Only send named fields required for categorization. Raw OCR text and image
    # bytes are intentionally excluded, as are every internal/user identifier.
    line_items = extracted.get("line_items")
    safe_lines = [str(line)[:160] for line in line_items[:12] if isinstance(line, str)] if isinstance(line_items, list) else []
    return CategorizationInput(
        merchant=merchant,
        description=fields.get("description") or extracted.get("description"),
        line_items=safe_lines,
        total=fields.get("total") or extracted.get("total"),
        date=fields.get("date") or extracted.get("date"),
        payment_method=fields.get("payment_method") or extracted.get("payment_method"),
        currency_evidence=fields.get("currency") or extracted.get("currency"),
    )


async def analyze_receipt(db: AsyncSession, receipt: Receipt) -> AIAnalysis:
    now = _utcnow()
    raw_fields: dict[str, Any] = receipt.extracted_fields or {}
    corrected: dict[str, Any] = receipt.corrected_fields or {}
    original_merchant = raw_fields.get("merchant")
    selected_merchant = corrected.get("merchant") or original_merchant
    normalized = clean_merchant(selected_merchant)
    key = merchant_key(selected_merchant)
    original_key = merchant_key(original_merchant)
    prior = await db.scalar(select(AIAnalysis).where(AIAnalysis.receipt_id == receipt.id, AIAnalysis.user_id == receipt.user_id))
    row = prior or AIAnalysis(user_id=receipt.user_id, receipt_id=receipt.id, status="processing", created_at=now, updated_at=now)
    if prior is None:
        db.add(row)

    result: CategorizationResult | None = None
    provider_name: str | None = None
    model_name: str | None = None
    decision_source = "manual_review"
    corrected_category = corrected.get("category")
    if corrected_category in CATEGORY_TAXONOMY:
        row.status = "reviewed"
        row.review_recommended = False
        row.reviewed_at = row.reviewed_at or now
        row.decision_source = row.decision_source or "user_correction"
        row.normalized_merchant = row.normalized_merchant or normalized
        row.updated_at = now
        await db.commit()
        await db.refresh(row)
        return row
    elif not key and not raw_fields.get("description") and not raw_fields.get("line_items"):
        row.status = "unavailable"
        row.decision_source = "manual_review"
        row.normalized_merchant = None
        row.review_recommended = True
        row.updated_at = now
        await db.commit()
        await db.refresh(row)
        return row

    preference = None
    if corrected_category not in CATEGORY_TAXONOMY:
        for preference_key in dict.fromkeys(candidate for candidate in (original_key, key) if candidate):
            preference = await db.scalar(select(MerchantPreference).where(
                MerchantPreference.user_id == receipt.user_id,
                MerchantPreference.merchant_key == preference_key,
            ))
            if preference:
                break

    if preference and preference.category:
        result = CategorizationResult(category=preference.category, confidence=100,
            normalized_merchant=preference.normalized_merchant,
            explanation="Applied your saved merchant preference.", relevant_signals=["user_preference"])
        decision_source = "user_preference"
        provider_name = "local"
        model_name = "merchant-preference-v1"
    else:
        if preference:
            normalized = preference.normalized_merchant
        evidence_text = " ".join(str(value) for value in (
            selected_merchant, raw_fields.get("description"), raw_fields.get("total"),
            *(raw_fields.get("line_items") or [] if isinstance(raw_fields.get("line_items"), list) else []),
        ) if value)
        deterministic = _deterministic_category(evidence_text)
        if deterministic:
            result = CategorizationResult(category=deterministic, confidence=80,
                normalized_merchant=normalized,
                explanation="Matched a deterministic bookkeeping rule; review before posting.",
                relevant_signals=["merchant_or_description_rule"])
            decision_source = "deterministic"
            provider_name = "local"
            model_name = "rules-v1"
        else:
            try:
                provider = get_provider()
                if provider is None:
                    raise ProviderUnavailable("No AI provider is configured")
                result = await provider.categorize(_receipt_input(receipt, normalized))
                # A provider cannot fill in a merchant when OCR/user data omitted it.
                if not selected_merchant:
                    result = result.model_copy(update={"normalized_merchant": None})
                elif result.normalized_merchant:
                    suggestion = clean_merchant(result.normalized_merchant)
                    # Accept an LLM rename only when it is a known deterministic
                    # alias or closely resembles the source. Never merge a
                    # distant merchant based on an unsupported model guess.
                    if suggestion and normalized and (
                        merchant_key(suggestion) == merchant_key(normalized)
                        or SequenceMatcher(None, suggestion.casefold(), normalized.casefold()).ratio() >= 0.72
                    ):
                        result = result.model_copy(update={"normalized_merchant": suggestion})
                    else:
                        result = result.model_copy(update={"normalized_merchant": normalized})
                decision_source = "llm"
                provider_name = provider.name
                model_name = provider.model
            except ProviderUnavailable:
                row.status = "unavailable"
                row.decision_source = "manual_review"
                row.normalized_merchant = normalized
                row.review_recommended = True
                row.updated_at = now
                await db.commit()
                await db.refresh(row)
                return row
            except Exception as exc:
                logger.warning("ai_categorization_failed receipt_id=%s error_type=%s", receipt.id, type(exc).__name__)
                row.status = "failed"
                row.decision_source = "manual_review"
                row.normalized_merchant = normalized
                row.review_recommended = True
                row.updated_at = now
                await db.commit()
                await db.refresh(row)
                return row

    # Defensive validation for injected adapters and alternate implementations.
    result = CategorizationResult.model_validate(result.model_dump())
    row.status = "completed"
    row.suggested_category = result.category if result.category in CATEGORY_TAXONOMY else "Other"
    row.confidence = result.confidence
    row.normalized_merchant = result.normalized_merchant or normalized
    row.explanation = result.explanation
    row.relevant_signals = result.relevant_signals
    row.provider = provider_name
    row.model = model_name
    row.decision_source = decision_source
    row.review_recommended = result.confidence < settings.ai_review_confidence_threshold
    row.updated_at = now
    await db.commit()
    await db.refresh(row)
    return row

