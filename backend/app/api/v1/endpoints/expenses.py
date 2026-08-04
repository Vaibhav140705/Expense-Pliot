from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.schemas.expense import ExpenseCreate, ExpenseResponse
from app.services.expense_service import ExpenseService

router = APIRouter(
    prefix="/expenses",
    tags=["Expenses"],
)


@router.post(
    "",
    response_model=ExpenseResponse,
    status_code=201,
)
def create_expense(
    expense: ExpenseCreate,
    db: Session = Depends(get_db),
):
    return ExpenseService.create(db, expense)


@router.get(
    "",
    response_model=list[ExpenseResponse],
)
def get_expenses(
    db: Session = Depends(get_db),
):
    return ExpenseService.get_all(db)


@router.get(
    "/{expense_id}",
    response_model=ExpenseResponse,
)
def get_expense(
    expense_id: int,
    db: Session = Depends(get_db),
):
    expense = ExpenseService.get_by_id(db, expense_id)

    if expense is None:
        raise HTTPException(
            status_code=404,
            detail="Expense not found",
        )

    return expense