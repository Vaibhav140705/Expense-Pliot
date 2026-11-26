from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.expense import ExpenseCreate, ExpenseCurrencyUpdate, ExpenseResponse, ExpenseUpdate
from app.services.expense_service import ExpenseService

router = APIRouter(prefix="/expenses", tags=["Expenses"])


@router.post("", response_model=ExpenseResponse, status_code=201)
async def create_expense(data: ExpenseCreate, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await ExpenseService.create(db, data, current_user, getattr(request.state, "request_id", None))


@router.get("", response_model=list[ExpenseResponse])
async def get_expenses(response: Response, q: str | None = Query(default=None, max_length=200), category: str | None = Query(default=None, max_length=100), merchant: str | None = Query(default=None, max_length=255), date_from: date | None = None, date_to: date | None = None, order_by: Literal["expense_date", "created_at", "amount", "merchant", "category"] = "expense_date", direction: Literal["asc", "desc"] = "desc", limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must be on or before date_to")
    rows, total = await ExpenseService.list(db, current_user, q=q, category=category, merchant=merchant, date_from=date_from, date_to=date_to, order_by=order_by, direction=direction, limit=limit, offset=offset)
    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Limit"] = str(limit)
    response.headers["X-Offset"] = str(offset)
    return rows


@router.get("/{expense_id}", response_model=ExpenseResponse)
async def get_expense(expense_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    row = await ExpenseService.get(db, expense_id, current_user)
    if row is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    return row


@router.put("/{expense_id}", response_model=ExpenseResponse)
async def update_expense(expense_id: int, data: ExpenseUpdate, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    row = await ExpenseService.update(db, expense_id, data, current_user, getattr(request.state, "request_id", None))
    if row is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    return row


@router.patch("/{expense_id}/currency", response_model=ExpenseResponse)
async def confirm_expense_currency(expense_id: int, data: ExpenseCurrencyUpdate, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    row = await ExpenseService.update_currency(db, expense_id, data.currency_code, current_user, getattr(request.state, "request_id", None))
    if row is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    return row


@router.delete("/{expense_id}", status_code=204)
async def delete_expense(expense_id: int, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not await ExpenseService.soft_delete(db, expense_id, current_user, getattr(request.state, "request_id", None)):
        raise HTTPException(status_code=404, detail="Expense not found")


@router.post("/{expense_id}/restore", status_code=204)
async def restore_expense(expense_id: int, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not await ExpenseService.restore(db, expense_id, current_user, getattr(request.state, "request_id", None)):
        raise HTTPException(status_code=404, detail="Deleted expense not found")
