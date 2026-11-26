"""Idempotent Celery dispatchers for the database-backed receipt outbox."""
from __future__ import annotations

import logging
from datetime import timedelta

from app.workers.celery_app import celery_app
from app.workers.async_runner import run_async_task

logger = logging.getLogger("expensepilot.receipt_worker")


@celery_app.task(name="expensepilot.process_receipt", acks_late=True)
def process_receipt(receipt_id: int) -> None:
    from app.services.receipt_processing import process_receipt_job
    try:
        run_async_task(process_receipt_job(receipt_id))
    except Exception as exc:
        logger.warning("receipt_ocr_failed receipt_id=%s error_type=%s", receipt_id, type(exc).__name__)
        raise


@celery_app.task(name="expensepilot.dispatch_pending_receipts")
def dispatch_pending_receipts() -> int:
    return run_async_task(_dispatch_pending_receipts())


async def _dispatch_pending_receipts() -> int:
    from sqlalchemy import select
    from app.db.session import AsyncSessionLocal
    from app.models.receipt import Receipt, ReceiptProcessingJob
    from app.services.audit_service import utcnow

    now = utcnow()
    async with AsyncSessionLocal() as db:
        stale_before = now - timedelta(minutes=15)
        stale = (await db.scalars(select(ReceiptProcessingJob).where(ReceiptProcessingJob.status == "processing", ReceiptProcessingJob.updated_at < stale_before).limit(100))).all()
        for job in stale:
            job.status = "failed" if job.attempts >= 3 else "pending"
            job.updated_at = now
            receipt = await db.get(Receipt, job.receipt_id)
            if receipt:
                receipt.processing_status = "failed" if job.attempts >= 3 else "pending"
                if job.attempts >= 3:
                    receipt.last_error_code = "WorkerLost"
        await db.commit()
        pending = (await db.scalars(select(ReceiptProcessingJob.receipt_id).where((ReceiptProcessingJob.status == "pending") | ((ReceiptProcessingJob.status == "retrying") & (ReceiptProcessingJob.attempts < 3))).order_by(ReceiptProcessingJob.created_at).limit(100))).all()
    sent = 0
    for receipt_id in pending:
        try:
            celery_app.send_task("expensepilot.process_receipt", args=[receipt_id])
            sent += 1
        except Exception as exc:
            logger.warning("receipt_outbox_dispatch_failed receipt_id=%s error_type=%s", receipt_id, type(exc).__name__)
            break
    return sent
