from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.recurring_expense import RecurrenceCollection, RecurrenceCorrection, RecurringExpenseResponse
from app.services import recurring_expense_service as service

router = APIRouter(prefix="/recurring-expenses", tags=["Recurring expenses"])


def request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


@router.get("", response_model=RecurrenceCollection)
async def list_recurring(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await service.list_recurring(db, user)


@router.post("/detect", response_model=RecurrenceCollection)
async def detect_recurring(request: Request, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await service.detect_recurring(db, user, request_id=request_id(request))


@router.post("/{recurring_id}/confirm", response_model=RecurringExpenseResponse)
async def confirm_recurring(
    recurring_id: int, correction: RecurrenceCorrection, request: Request,
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    try:
        result = await service.confirm_recurring(db, user, recurring_id, correction, request_id=request_id(request))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    if result is None:
        raise HTTPException(status_code=404, detail="Recurring expense not found.")
    return result


@router.post("/{recurring_id}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
async def dismiss_recurring(
    recurring_id: int, request: Request, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    try:
        found = await service.dismiss_recurring(db, user, recurring_id, request_id=request_id(request))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    if not found:
        raise HTTPException(status_code=404, detail="Recurring expense not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{recurring_id}", response_model=RecurringExpenseResponse)
async def update_recurring(
    recurring_id: int, correction: RecurrenceCorrection, request: Request,
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    try:
        result = await service.update_confirmed_recurring(db, user, recurring_id, correction, request_id=request_id(request))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    if result is None:
        raise HTTPException(status_code=404, detail="Recurring expense not found.")
    return result


@router.post("/{recurring_id}/deactivate", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_recurring(
    recurring_id: int, request: Request, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    try:
        found = await service.deactivate_recurring(db, user, recurring_id, request_id=request_id(request))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    if not found:
        raise HTTPException(status_code=404, detail="Recurring expense not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
