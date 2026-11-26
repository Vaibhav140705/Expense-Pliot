from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.categorization import analyze_receipt
from app.ai.merchant import clean_merchant, merchant_key
from app.ai.schemas import CATEGORY_TAXONOMY
from app.models.ai import AIAnalysis, MerchantPreference
from app.models.receipt import Receipt
from app.models.user import User
from app.schemas.ai import MerchantPreferenceCreate, MerchantPreferenceUpdate, ReceiptCorrections
from app.services.audit_service import record_audit


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


async def list_preferences(db: AsyncSession, user: User) -> list[MerchantPreference]:
    return list((await db.scalars(select(MerchantPreference).where(
        MerchantPreference.user_id == user.id,
    ).order_by(MerchantPreference.normalized_merchant, MerchantPreference.id))).all())


async def upsert_preference(db: AsyncSession, user: User, data: MerchantPreferenceCreate,
                            request_id: str | None = None) -> MerchantPreference:
    key = merchant_key(data.alias)
    if not key:
        raise HTTPException(status_code=422, detail="Merchant alias is required.")
    row = await db.scalar(select(MerchantPreference).where(
        MerchantPreference.user_id == user.id,
        MerchantPreference.merchant_key == key,
    ))
    now = _now()
    if row is None:
        row = MerchantPreference(user_id=user.id, merchant_key=key, alias=data.alias,
            normalized_merchant=clean_merchant(data.normalized_merchant) or data.normalized_merchant,
            category=data.category, created_at=now, updated_at=now)
        db.add(row)
    else:
        row.alias = data.alias
        row.normalized_merchant = clean_merchant(data.normalized_merchant) or data.normalized_merchant
        row.category = data.category
        row.updated_at = now
    await db.flush()
    record_audit(db, actor_id=user.id, action="merchant_preference.save", resource_type="merchant_preference",
                 resource_id=row.id, request_id=request_id, metadata={"category": data.category})
    await db.commit()
    await db.refresh(row)
    return row


async def update_preference(db: AsyncSession, user: User, preference_id: int,
                            data: MerchantPreferenceUpdate, request_id: str | None = None) -> MerchantPreference:
    row = await db.scalar(select(MerchantPreference).where(
        MerchantPreference.id == preference_id,
        MerchantPreference.user_id == user.id,
    ))
    if row is None:
        raise HTTPException(status_code=404, detail="Merchant preference not found.")
    new_key = merchant_key(data.alias)
    conflict = await db.scalar(select(MerchantPreference.id).where(
        MerchantPreference.user_id == user.id,
        MerchantPreference.merchant_key == new_key,
        MerchantPreference.id != preference_id,
    ))
    if conflict:
        raise HTTPException(status_code=409, detail="A preference already exists for this alias.")
    row.merchant_key = new_key or row.merchant_key
    row.alias = data.alias
    row.normalized_merchant = clean_merchant(data.normalized_merchant) or data.normalized_merchant
    row.category = data.category
    row.updated_at = _now()
    record_audit(db, actor_id=user.id, action="merchant_preference.update", resource_type="merchant_preference",
                 resource_id=row.id, request_id=request_id, metadata={"category": data.category})
    await db.commit()
    await db.refresh(row)
    return row


async def delete_preference(db: AsyncSession, user: User, preference_id: int,
                            request_id: str | None = None) -> bool:
    row = await db.scalar(select(MerchantPreference).where(
        MerchantPreference.id == preference_id,
        MerchantPreference.user_id == user.id,
    ))
    if row is None:
        return False
    record_audit(db, actor_id=user.id, action="merchant_preference.delete", resource_type="merchant_preference",
                 resource_id=row.id, request_id=request_id)
    await db.delete(row)
    await db.commit()
    return True


async def apply_receipt_corrections(db: AsyncSession, receipt: Receipt, user: User,
                                    data: ReceiptCorrections, request_id: str | None = None) -> AIAnalysis | None:
    corrections = dict(receipt.corrected_fields or {})
    if data.merchant is not None:
        corrections["merchant"] = data.merchant
    if data.category is not None:
        corrections["category"] = data.category
    receipt.corrected_fields = corrections
    now = _now()
    analysis = await db.scalar(select(AIAnalysis).where(
        AIAnalysis.receipt_id == receipt.id,
        AIAnalysis.user_id == user.id,
    ))
    if analysis:
        if data.category is not None and data.category != analysis.suggested_category:
            analysis.was_corrected = True
        if data.merchant is not None and data.merchant != analysis.normalized_merchant:
            analysis.was_corrected = True
        if data.category:
            analysis.status = "reviewed"
            analysis.reviewed_at = now
            analysis.review_recommended = False
    if data.save_preference and (data.merchant is not None or data.category is not None):
        original = (receipt.extracted_fields or {}).get("merchant")
        alias = str(original or corrections.get("merchant") or "").strip()
        chosen_category = data.category or corrections.get("category") or (analysis.suggested_category if analysis else None)
        chosen_merchant = data.merchant or (analysis.normalized_merchant if analysis else None) or alias
        if alias and (chosen_category in CATEGORY_TAXONOMY or data.merchant is not None):
            preference_key = merchant_key(alias)
            preference = await db.scalar(select(MerchantPreference).where(
                MerchantPreference.user_id == user.id,
                MerchantPreference.merchant_key == preference_key,
            ))
            if preference is None:
                preference = MerchantPreference(user_id=user.id, merchant_key=preference_key,
                    alias=alias, normalized_merchant=clean_merchant(chosen_merchant) or chosen_merchant,
                    category=chosen_category if chosen_category in CATEGORY_TAXONOMY else None,
                    created_at=now, updated_at=now)
                db.add(preference)
            else:
                preference.alias = alias
                preference.normalized_merchant = clean_merchant(chosen_merchant) or chosen_merchant
                preference.category = chosen_category if chosen_category in CATEGORY_TAXONOMY else None
                preference.updated_at = now
    record_audit(db, actor_id=user.id, action="receipt.ai_correction", resource_type="receipt",
                 resource_id=receipt.id, request_id=request_id,
                 metadata={"fields": [field for field in ("merchant", "category") if getattr(data, field) is not None]})
    await db.commit()
    if analysis:
        await db.refresh(analysis)
    return analysis


async def get_analysis(db: AsyncSession, receipt_id: int, user_id: int) -> AIAnalysis | None:
    return await db.scalar(select(AIAnalysis).where(
        AIAnalysis.receipt_id == receipt_id,
        AIAnalysis.user_id == user_id,
    ))


async def queue_analysis(db: AsyncSession, receipt: Receipt, user: User) -> AIAnalysis:
    analysis = await get_analysis(db, receipt.id, user.id)
    now = _now()
    if analysis is None:
        analysis = AIAnalysis(user_id=user.id, receipt_id=receipt.id, status="pending",
                              created_at=now, updated_at=now, review_recommended=True)
        db.add(analysis)
    else:
        analysis.status = "pending"
        analysis.attempts = 0
        analysis.updated_at = now
    await db.commit()
    await db.refresh(analysis)
    return analysis


async def run_analysis(db: AsyncSession, receipt: Receipt) -> AIAnalysis:
    return await analyze_receipt(db, receipt)
