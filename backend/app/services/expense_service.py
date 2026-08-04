from sqlalchemy.orm import Session

from app.models.expense import Expense
from app.schemas.expense import ExpenseCreate


class ExpenseService:
    @staticmethod
    def create(db: Session, expense: ExpenseCreate) -> Expense:
        db_expense = Expense(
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
    def get_all(db: Session):
        return db.query(Expense).order_by(Expense.id.desc()).all()

    @staticmethod
    def get_by_id(db: Session, expense_id: int):
        return db.query(Expense).filter(
            Expense.id == expense_id
        ).first()