from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.schemas.expense import ExpenseCreate, ExpenseResponse
from app.services.expense_service import ExpenseService
from app.schemas.expense import ExpenseUpdate

from app.api.dependencies import (
    get_db,
    get_current_user,
)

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
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExpenseService.create(
        db,
        expense,
        current_user,
    )


@router.get(
    "",
    response_model=list[ExpenseResponse],
)
def get_expenses(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExpenseService.get_all(
        db,
        current_user,
    )


@router.get(
    "/{expense_id}",
    response_model=ExpenseResponse,
)
def get_expense(
    expense_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    expense = ExpenseService.get_by_id(
        db,
        expense_id,
        current_user,
    )

    if expense is None:
        raise HTTPException(
            status_code=404,
            detail="Expense not found",
        )

    return expense

@router.put(
    "/{expense_id}",
    response_model=ExpenseResponse,
)
def update_expense(
    expense_id: int,
    expense: ExpenseUpdate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):

    updated = ExpenseService.update(
        db,
        expense_id,
        expense,
        current_user,
    )

    if updated is None:
        raise HTTPException(
            status_code=404,
            detail="Expense not found",
        )

    return updated

@router.delete(
    "/{expense_id}",
    status_code=204,
)
def delete_expense(
    expense_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):

    deleted = ExpenseService.delete(
        db,
        expense_id,
        current_user,
    )

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Expense not found",
        )