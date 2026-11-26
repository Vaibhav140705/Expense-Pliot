from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.factory import get_provider
from app.ai.schemas import CATEGORY_TAXONOMY
from app.api.dependencies import get_current_user, get_db, require_roles
from app.core.settings import settings
from app.models.user import User
from app.models.ai import AIAnalysis
from app.schemas.ai import (AIAdminMetrics, AIAnalysisResponse, AIStatusResponse, MerchantPreferenceCreate,
    MerchantPreferenceResponse, MerchantPreferenceUpdate, ReceiptCorrections)
from app.services.ai_service import (apply_receipt_corrections, delete_preference,
    get_analysis, list_preferences, queue_analysis, update_preference, upsert_preference)
from app.services.receipt_service import ReceiptService

router = APIRouter(tags=["AI intelligence"])


async def _dispatch(receipt_id: int) -> bool:
    try:
        from app.workers.celery_app import celery_app
        import asyncio
        await asyncio.to_thread(celery_app.send_task, "expensepilot.analyze_receipt", args=[receipt_id])
        return True
    except Exception:
        return False


@router.get("/ai/status", response_model=AIStatusResponse)
async def ai_status(_: User = Depends(get_current_user)):
    configured = get_provider() is not None
    return AIStatusResponse(provider=settings.ai_provider, configured=configured)


@router.get("/ai/categories", response_model=list[str])
async def ai_categories(_: User = Depends(get_current_user)):
    return list(CATEGORY_TAXONOMY)


@router.get("/admin/ai/metrics", response_model=AIAdminMetrics)
async def ai_admin_metrics(_: User = Depends(require_roles("admin")), db: AsyncSession = Depends(get_db)):
    total, completed, failed, review, reviewed, corrected, mean_confidence = (await db.execute(select(
        func.count(AIAnalysis.id),
        func.sum(case((AIAnalysis.status.in_(["completed", "reviewed"]), 1), else_=0)),
        func.sum(case((AIAnalysis.status.in_(["failed", "unavailable"]), 1), else_=0)),
        func.sum(case((AIAnalysis.review_recommended.is_(True), 1), else_=0)),
        func.sum(case((AIAnalysis.status == "reviewed", 1), else_=0)),
        func.sum(case((AIAnalysis.was_corrected.is_(True), 1), else_=0)),
        func.avg(AIAnalysis.confidence),
    ))).one()
    total_count = int(total or 0)
    reviewed_count = int(reviewed or 0)
    correction_count = int(corrected or 0)
    return AIAdminMetrics(
        total_analyses=total_count,
        completed_analyses=int(completed or 0),
        failed_or_unavailable=int(failed or 0),
        review_recommended=int(review or 0),
        reviewed_count=reviewed_count,
        correction_rate=(correction_count / total_count) if total_count else None,
        mean_confidence=float(mean_confidence) if mean_confidence is not None else None,
    )


@router.post("/receipts/{receipt_id}/analyze", response_model=AIAnalysisResponse, status_code=202)
async def analyze_receipt(receipt_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    receipt = await ReceiptService.get_for_user(db, receipt_id, current_user)
    if receipt is None:
        raise HTTPException(status_code=404, detail="Receipt not found.")
    if receipt.processing_status not in {"completed", "review_required"}:
        raise HTTPException(status_code=409, detail="Receipt extraction is not ready for AI analysis.")
    analysis = await queue_analysis(db, receipt, current_user)
    await _dispatch(receipt_id)
    return analysis


@router.get("/receipts/{receipt_id}/analysis", response_model=AIAnalysisResponse)
async def read_analysis(receipt_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if await ReceiptService.get_for_user(db, receipt_id, current_user) is None:
        raise HTTPException(status_code=404, detail="Receipt not found.")
    analysis = await get_analysis(db, receipt_id, current_user.id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="AI analysis not found.")
    return analysis


@router.patch("/receipts/{receipt_id}/corrections", response_model=AIAnalysisResponse | None)
async def correct_analysis(receipt_id: int, data: ReceiptCorrections, request: Request,
                           current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    receipt = await ReceiptService.get_for_user(db, receipt_id, current_user)
    if receipt is None:
        raise HTTPException(status_code=404, detail="Receipt not found.")
    if not data.merchant and not data.category:
        raise HTTPException(status_code=422, detail="Provide a merchant or category correction.")
    analysis = await apply_receipt_corrections(db, receipt, current_user, data,
                                               getattr(request.state, "request_id", None))
    return analysis


@router.get("/merchant-preferences", response_model=list[MerchantPreferenceResponse])
async def get_merchant_preferences(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await list_preferences(db, current_user)


@router.post("/merchant-preferences", response_model=MerchantPreferenceResponse, status_code=201)
async def save_merchant_preference(data: MerchantPreferenceCreate, request: Request,
                                   current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await upsert_preference(db, current_user, data, getattr(request.state, "request_id", None))


@router.patch("/merchant-preferences/{preference_id}", response_model=MerchantPreferenceResponse)
async def patch_merchant_preference(preference_id: int, data: MerchantPreferenceUpdate, request: Request,
                                    current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await update_preference(db, current_user, preference_id, data, getattr(request.state, "request_id", None))


@router.delete("/merchant-preferences/{preference_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_merchant_preference(preference_id: int, request: Request,
                                     current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not await delete_preference(db, current_user, preference_id, getattr(request.state, "request_id", None)):
        raise HTTPException(status_code=404, detail="Merchant preference not found.")
