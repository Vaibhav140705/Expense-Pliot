"""Durable Celery dispatch for receipt categorization jobs."""
from __future__ import annotations

import logging
from datetime import timedelta

from app.workers.celery_app import celery_app
from app.workers.async_runner import run_async_task

logger = logging.getLogger("expensepilot.ai_worker")


@celery_app.task(name="expensepilot.analyze_receipt", acks_late=True)
def analyze_receipt(receipt_id: int) -> None:
    run_async_task(analyze_receipt_job(receipt_id))


async def analyze_receipt_job(receipt_id: int) -> None:
    from sqlalchemy import select
    from app.db.session import AsyncSessionLocal
    from app.models.ai import AIAnalysis
    from app.models.receipt import Receipt
    from app.services.ai_service import run_analysis
    from app.services.audit_service import utcnow

    async with AsyncSessionLocal() as db:
        row = await db.scalar(select(AIAnalysis).where(AIAnalysis.receipt_id == receipt_id).with_for_update())
        receipt = await db.scalar(select(Receipt).where(Receipt.id == receipt_id))
        if row is None or receipt is None or row.status != "pending":
            await db.rollback()
            return
        row.status = "processing"
        row.attempts += 1
        row.updated_at = utcnow()
        await db.commit()
        try:
            await run_analysis(db, receipt)
        except Exception as exc:
            await db.rollback()
            row = await db.scalar(select(AIAnalysis).where(AIAnalysis.receipt_id == receipt_id))
            if row:
                row.status = "pending" if row.attempts < 3 else "failed"
                row.review_recommended = row.status == "failed"
                row.updated_at = utcnow()
                await db.commit()
            logger.warning("ai_job_failed receipt_id=%s error_type=%s", receipt_id, type(exc).__name__)


@celery_app.task(name="expensepilot.dispatch_pending_ai")
def dispatch_pending_ai() -> int:
    return run_async_task(_dispatch_pending_ai())


async def _dispatch_pending_ai() -> int:
    from sqlalchemy import select
    from app.db.session import AsyncSessionLocal
    from app.models.ai import AIAnalysis
    from app.services.audit_service import utcnow

    now = utcnow()
    async with AsyncSessionLocal() as db:
        stale_rows = (await db.scalars(select(AIAnalysis).where(
            AIAnalysis.status == "processing",
            AIAnalysis.updated_at < now - timedelta(minutes=15),
        ).limit(100))).all()
        for row in stale_rows:
            row.status = "failed" if row.attempts >= 3 else "pending"
            row.updated_at = now
            if row.status == "failed":
                row.review_recommended = True
        await db.commit()
        ids = (await db.scalars(select(AIAnalysis.receipt_id).where(AIAnalysis.status == "pending")
                                .order_by(AIAnalysis.created_at).limit(100))).all()
    sent = 0
    for receipt_id in ids:
        try:
            celery_app.send_task("expensepilot.analyze_receipt", args=[receipt_id])
            sent += 1
        except Exception as exc:
            logger.warning("ai_outbox_dispatch_failed receipt_id=%s error_type=%s", receipt_id, type(exc).__name__)
            break
    return sent
