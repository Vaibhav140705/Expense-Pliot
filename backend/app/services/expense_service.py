from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.expense import Expense
from app.schemas.expense import ExpenseCreate, ExpenseUpdate
from app.models.user import User



class ExpenseService:
    @staticmethod
    def create(
        db: Session,
        expense: ExpenseCreate,
        current_user: User,
    ) -> Expense:
            db_expense = Expense(
                user_id=current_user.id,    
                merchant=expense.merchant,
                category=expense.category,
                amount=expense.amount,
                expense_date=expense.expense_date,
                notes=expense.notes,
            )

            db.add(db_expense)
            db.commit()
            db.refresh(db_expense)

            return db_expense

    @staticmethod
    def get_all(
        db: Session,
        current_user: User,
    ) -> list[Expense]:
            return db.query(Expense).filter(Expense.user_id == current_user.id).all()

    @staticmethod
    def get_by_id(
        db: Session,
        expense_id: int,
        current_user: User,
    ) -> Expense | None:
        return db.query(Expense).filter(and_(Expense.id == expense_id, Expense.user_id == current_user.id))
    
    @staticmethod
    def update(
        db: Session,
        expense_id: int,
        expense: ExpenseUpdate,
        current_user: User,
    ) -> Expense | None:

        db_expense = (
            db.query(Expense)
            .filter(
                Expense.id == expense_id,
                Expense.user_id == current_user.id,
            )
            .first()
        )

        if db_expense is None:
            return None

        db_expense.merchant = expense.merchant
        db_expense.category = expense.category
        db_expense.amount = expense.amount
        db_expense.expense_date = expense.expense_date
        db_expense.notes = expense.notes

        db.commit()
        db.refresh(db_expense)

        return db_expense
    
    @staticmethod
    def delete(
        db: Session,
        expense_id: int,
        current_user: User,
    ) -> bool:

        db_expense = (
            db.query(Expense)
            .filter(
                Expense.id == expense_id,
                Expense.user_id == current_user.id,
            )
            .first()
        )

        if db_expense is None:
            return False

        db.delete(db_expense)
        db.commit()

        return True