from pathlib import Path

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.models.receipt import ReceiptProcessingJob
from app.models.user import User
from app.schemas.receipt import ReceiptExpenseAssociation, ReceiptResponse, ReceiptReview, ReceiptStatusResponse
from app.services.receipt_service import ReceiptService
from app.services.storage_service import StorageService

router = APIRouter(prefix="/receipts", tags=["Receipts"])


async def _owned(receipt_id: int, user: User, db: AsyncSession):
    receipt = await ReceiptService.get_for_user(db, receipt_id, user)
    if receipt is None:
        raise HTTPException(status_code=404, detail="Receipt not found.")
    return receipt


@router.post("/upload", response_model=ReceiptResponse, status_code=202)
async def upload_receipt(
    request: Request,
    file: UploadFile = File(...),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await ReceiptService.upload(db, file, current_user, idempotency_key, getattr(request.state, "request_id", None))


@router.get("", response_model=list[ReceiptResponse])
async def list_receipts(limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await ReceiptService.list_for_user(db, current_user, limit=limit, offset=offset)


@router.get("/{receipt_id}", response_model=ReceiptResponse)
async def get_receipt(receipt_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await _owned(receipt_id, current_user, db)


@router.get("/{receipt_id}/status", response_model=ReceiptStatusResponse)
async def get_receipt_status(receipt_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    receipt = await _owned(receipt_id, current_user, db)
    job = await db.scalar(select(ReceiptProcessingJob).where(ReceiptProcessingJob.receipt_id == receipt_id))
    return ReceiptStatusResponse(id=receipt.id, processing_status=receipt.processing_status, attempts=job.attempts if job else 0, last_error_code=receipt.last_error_code)


@router.get("/{receipt_id}/file")
async def get_receipt_file(receipt_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    receipt = await _owned(receipt_id, current_user, db)
    try:
        path = StorageService.resolve_receipt(receipt.storage_path)
    except (ValueError, FileNotFoundError):
        raise HTTPException(status_code=404, detail="Receipt file not found.") from None
    return FileResponse(path, media_type=receipt.media_type or "application/octet-stream", filename=Path(receipt.filename).name, headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/{receipt_id}/retry", response_model=ReceiptResponse, status_code=202)
async def retry_receipt(receipt_id: int, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    receipt = await _owned(receipt_id, current_user, db)
    return await ReceiptService.retry(db, receipt, current_user, getattr(request.state, "request_id", None))


@router.patch("/{receipt_id}/review", response_model=ReceiptResponse)
async def review_receipt(receipt_id: int, data: ReceiptReview, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    receipt = await _owned(receipt_id, current_user, db)
    return await ReceiptService.review(db, receipt, data, current_user, getattr(request.state, "request_id", None))


@router.post("/{receipt_id}/associate", response_model=ReceiptResponse)
async def associate_receipt(receipt_id: int, data: ReceiptExpenseAssociation, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    receipt = await _owned(receipt_id, current_user, db)
    return await ReceiptService.associate(db, receipt, data.expense_id, current_user, getattr(request.state, "request_id", None))
