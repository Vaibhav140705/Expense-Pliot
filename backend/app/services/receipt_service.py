"""Receipt upload, ownership, review and dispatch operations."""
from __future__ import annotations

import asyncio
import hashlib
import logging
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import settings
from app.models.expense import Expense
from app.models.receipt import Receipt, ReceiptProcessingJob
from app.models.user import User
from app.schemas.receipt import ReceiptReview
from app.services.audit_service import record_audit, utcnow
from app.services.receipt_validation import validate_receipt_upload
from app.services.storage_service import StorageService

logger = logging.getLogger("expensepilot.receipts")


async def dispatch_receipt(receipt_id: int) -> bool:
    """Best-effort broker publish; the database job remains the recovery source."""
    try:
        from app.workers.celery_app import celery_app
        await asyncio.to_thread(celery_app.send_task, "expensepilot.process_receipt", args=[receipt_id])
        return True
    except Exception as exc:
        logger.warning("receipt_dispatch_deferred receipt_id=%s error_type=%s", receipt_id, type(exc).__name__)
        return False


class ReceiptService:
    @staticmethod
    async def upload(db: AsyncSession, file: UploadFile, current_user: User, idempotency_key: str | None = None, request_id: str | None = None) -> Receipt:
        if idempotency_key is not None and (not idempotency_key.strip() or len(idempotency_key) > 128):
            raise HTTPException(status_code=422, detail="Idempotency-Key must contain 1 to 128 characters.")
        validated = await validate_receipt_upload(file, settings.max_receipt_upload_bytes)
        content_hash = hashlib.sha256(validated.content).hexdigest()
        if idempotency_key:
            prior = await db.scalar(select(Receipt).where(Receipt.user_id == current_user.id, Receipt.idempotency_key == idempotency_key))
            if prior:
                return prior

        duplicate = await db.scalar(select(Receipt).where(Receipt.user_id == current_user.id, Receipt.content_sha256 == content_hash).order_by(Receipt.id).limit(1))
        file_path = await asyncio.to_thread(StorageService.save_receipt, validated.content, validated.extension)
        receipt = Receipt(
            user_id=current_user.id,
            filename=validated.filename,
            storage_path=file_path,
            processing_status="review_required" if duplicate else "pending",
            content_sha256=content_hash,
            byte_size=len(validated.content),
            media_type="image/png",
            idempotency_key=idempotency_key,
            duplicate_of_id=duplicate.id if duplicate else None,
        )
        db.add(receipt)
        try:
            await db.flush()
            job = ReceiptProcessingJob(receipt_id=receipt.id, status="completed" if duplicate else "pending")
            db.add(job)
            record_audit(db, actor_id=current_user.id, action="receipt.upload", resource_type="receipt", resource_id=receipt.id, request_id=request_id, metadata={"status": receipt.processing_status, "duplicate": bool(duplicate)})
            await db.commit()
            await db.refresh(receipt)
        except IntegrityError:
            await db.rollback()
            await ReceiptService._cleanup_unpersisted_file(db, file_path)
            if idempotency_key:
                prior = await db.scalar(select(Receipt).where(Receipt.user_id == current_user.id, Receipt.idempotency_key == idempotency_key))
                if prior:
                    return prior
            raise HTTPException(status_code=409, detail="Receipt upload conflicts with an existing request.") from None
        except Exception:
            await db.rollback()
            await ReceiptService._cleanup_unpersisted_file(db, file_path)
            raise
        if not duplicate:
            # Receipt/job commit is the durable outbox. The worker claims the
            # job and changes status; never write after publishing (the worker
            # could already have completed by then).
            await dispatch_receipt(receipt.id)
        return receipt

    @staticmethod
    async def list_for_user(db: AsyncSession, user: User, *, limit: int = 50, offset: int = 0) -> list[Receipt]:
        return list((await db.scalars(select(Receipt).where(Receipt.user_id == user.id).order_by(Receipt.created_at.desc(), Receipt.id.desc()).limit(limit).offset(offset))).all())

    @staticmethod
    async def get_for_user(db: AsyncSession, receipt_id: int, user: User) -> Receipt | None:
        return await db.scalar(select(Receipt).where(Receipt.id == receipt_id, Receipt.user_id == user.id))

    @staticmethod
    async def retry(db: AsyncSession, receipt: Receipt, user: User, request_id: str | None = None) -> Receipt:
        if receipt.processing_status not in {"failed", "pending"}:
            raise HTTPException(status_code=409, detail="Only failed or pending receipt processing can be retried.")
        job = await db.scalar(select(ReceiptProcessingJob).where(ReceiptProcessingJob.receipt_id == receipt.id))
        if not job:
            raise HTTPException(status_code=409, detail="Receipt processing state is unavailable.")
        job.status = "pending"
        job.attempts = 0
        job.updated_at = utcnow()
        receipt.processing_status = "pending"
        receipt.last_error_code = None
        await db.commit()
        record_audit(db, actor_id=user.id, action="receipt.retry", resource_type="receipt", resource_id=receipt.id, request_id=request_id)
        await db.commit()
        await dispatch_receipt(receipt.id)
        await db.refresh(receipt)
        return receipt

    @staticmethod
    async def review(db: AsyncSession, receipt: Receipt, data: ReceiptReview, user: User, request_id: str | None = None) -> Receipt:
        if receipt.processing_status not in {"review_required", "completed"}:
            raise HTTPException(status_code=409, detail="Receipt extraction is not ready for review.")
        corrections = dict(receipt.corrected_fields or {})
        changes = data.model_dump(exclude_unset=True)
        keep_as_separate = changes.pop("keep_as_separate", None)
        for key, value in changes.items():
            if value is not None:
                corrections[key] = str(value)
        receipt.corrected_fields = corrections
        if keep_as_separate:
            receipt.duplicate_of_id = None
        receipt.reviewed_at = utcnow()
        if not receipt.duplicate_of_id:
            receipt.processing_status = "completed"
        record_audit(db, actor_id=user.id, action="receipt.review", resource_type="receipt", resource_id=receipt.id, request_id=request_id, metadata={"fields": sorted(changes)})
        await db.commit()
        await db.refresh(receipt)
        return receipt

    @staticmethod
    async def associate(db: AsyncSession, receipt: Receipt, expense_id: int, user: User, request_id: str | None = None) -> Receipt:
        if receipt.processing_status != "completed" or receipt.duplicate_of_id:
            raise HTTPException(status_code=409, detail="Review the receipt and resolve duplicate warnings before linking it.")
        from app.models.ai import AIAnalysis
        analysis = await db.scalar(select(AIAnalysis).where(
            AIAnalysis.receipt_id == receipt.id,
            AIAnalysis.user_id == user.id,
        ))
        if analysis is not None and analysis.status != "reviewed":
            raise HTTPException(status_code=409, detail="Confirm or correct the AI category before linking this receipt.")
        expense = await db.scalar(select(Expense).where(Expense.id == expense_id, Expense.user_id == user.id, Expense.deleted_at.is_(None)))
        if not expense:
            raise HTTPException(status_code=404, detail="Expense not found.")
        conflict = await db.scalar(select(Receipt.id).where(Receipt.expense_id == expense_id, Receipt.id != receipt.id))
        if conflict:
            raise HTTPException(status_code=409, detail="An expense can have only one receipt.")
        confirmed_currency = (receipt.corrected_fields or {}).get("currency")
        currency_confirmed = False
        if confirmed_currency:
            if expense.currency_code is None:
                expense.currency_code = confirmed_currency
                currency_confirmed = True
            elif expense.currency_code != confirmed_currency:
                raise HTTPException(status_code=409, detail="Receipt currency does not match the linked expense currency.")
        receipt.expense_id = expense_id
        if currency_confirmed:
            record_audit(db, actor_id=user.id, action="expense.currency_confirm", resource_type="expense", resource_id=expense.id, request_id=request_id, metadata={"currency_code": confirmed_currency, "source": "receipt_review"})
        record_audit(db, actor_id=user.id, action="receipt.associate", resource_type="receipt", resource_id=receipt.id, request_id=request_id, metadata={"expense_id": expense_id})
        await db.commit()
        await db.refresh(receipt)
        return receipt

    @staticmethod
    async def _cleanup_unpersisted_file(db: AsyncSession, file_path: str) -> None:
        try:
            existing = await db.scalar(select(Receipt.id).where(Receipt.storage_path == file_path).limit(1))
            if existing is None:
                await asyncio.to_thread(StorageService.delete_receipt, file_path)
        except Exception as exc:
            logger.warning("receipt_upload_cleanup_failed error_type=%s", type(exc).__name__)
