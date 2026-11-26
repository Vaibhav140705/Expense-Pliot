"""Provider-independent receipt worker business operation."""
from __future__ import annotations

import asyncio
import logging

logger = logging.getLogger("expensepilot.receipts")


async def process_receipt_job(receipt_id: int, sessions=None) -> None:
    from sqlalchemy import select
    from app.db.session import AsyncSessionLocal
    from app.models.receipt import Receipt, ReceiptProcessingJob
    from app.models.ai import AIAnalysis
    from app.services.ocr.factory import OCRFactory
    from app.services.receipt_extraction import extract_fields, requires_review
    from app.services.storage_service import StorageService
    from app.services.audit_service import record_audit, utcnow
    from app.core.settings import settings

    session_factory = sessions or AsyncSessionLocal
    async with session_factory() as db:
        try:
            job = await db.scalar(select(ReceiptProcessingJob).where(ReceiptProcessingJob.receipt_id == receipt_id).with_for_update())
            receipt = await db.scalar(select(Receipt).where(Receipt.id == receipt_id))
            if not job or not receipt or job.status in {"processing", "failed", "completed"} or receipt.processing_status in {"completed", "review_required"}:
                await db.rollback()
                return
            job.status = "processing"
            job.attempts += 1
            job.updated_at = utcnow()
            receipt.processing_status = "processing"
            receipt.last_error_code = None
            await db.commit()

            provider = await asyncio.to_thread(OCRFactory.get_provider)
            path = StorageService.resolve_receipt(receipt.storage_path)
            result = await asyncio.to_thread(provider.extract_text, str(path))
            fields, confidence = extract_fields(result.raw_text, result.line_confidences)

            receipt.ocr_text = result.raw_text
            receipt.ocr_provider = result.provider
            receipt.ocr_provider_version = result.provider_version
            receipt.extracted_fields = fields
            receipt.field_confidence = confidence
            if not receipt.duplicate_of_id:
                candidates = (await db.scalars(select(Receipt).where(Receipt.user_id == receipt.user_id, Receipt.id != receipt.id, Receipt.extracted_fields.is_not(None)))).all()
                def normalize(values):
                    fields = values or {}
                    return ((fields.get("merchant") or "").casefold().strip(), fields.get("date"), fields.get("total"))
                current = normalize(fields)
                semantic = next((candidate for candidate in candidates if current[0] and current[1] and current[2] and normalize(candidate.extracted_fields) == current), None)
                if semantic:
                    receipt.duplicate_of_id = semantic.id
            receipt.processing_status = "review_required" if requires_review(confidence, settings.ocr_review_confidence_threshold) or receipt.duplicate_of_id else "completed"
            job.status = "completed"
            job.updated_at = utcnow()
            ai_row = await db.scalar(select(AIAnalysis).where(AIAnalysis.receipt_id == receipt.id))
            if ai_row is None:
                db.add(AIAnalysis(user_id=receipt.user_id, receipt_id=receipt.id, status="pending",
                                  review_recommended=True, created_at=utcnow(), updated_at=utcnow()))
            record_audit(db, actor_id=receipt.user_id, action="receipt.ocr.completed", resource_type="receipt", resource_id=receipt.id, metadata={"status": receipt.processing_status, "provider": result.provider})
            await db.commit()
            # OCR is already durable. AI analysis failure must not turn a
            # successful receipt extraction into a failed OCR job.
            try:
                from app.services.ai_service import run_analysis
                await run_analysis(db, receipt)
            except Exception as ai_exc:
                await db.rollback()
                logger.warning("receipt_ai_analysis_failed receipt_id=%s error_type=%s", receipt.id, type(ai_exc).__name__)
        except Exception as exc:
            await db.rollback()
            receipt = await db.scalar(select(Receipt).where(Receipt.id == receipt_id))
            job = await db.scalar(select(ReceiptProcessingJob).where(ReceiptProcessingJob.receipt_id == receipt_id))
            if receipt:
                receipt.processing_status = "failed"
                if isinstance(exc, FileNotFoundError):
                    receipt.last_error_code = "RECEIPT_FILE_UNAVAILABLE"
                elif type(exc).__name__ == "OCRProviderConfigurationError":
                    receipt.last_error_code = "OCR_PROVIDER_UNAVAILABLE"
                else:
                    receipt.last_error_code = "OCR_PROCESSING_FAILED"
            if job:
                job.status = "retrying" if job.attempts < 3 else "failed"
                job.updated_at = utcnow()
            await db.commit()
            raise
