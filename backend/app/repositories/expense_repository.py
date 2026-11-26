from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.expense import Expense


class ExpenseRepository:
    @staticmethod
    def active_query(user_id: int):
        return select(Expense).where(Expense.user_id == user_id, Expense.deleted_at.is_(None))

    @staticmethod
    async def get_active(db: AsyncSession, user_id: int, expense_id: int) -> Expense | None:
        return await db.scalar(ExpenseRepository.active_query(user_id).where(Expense.id == expense_id))

    @staticmethod
    async def get_deleted(db: AsyncSession, user_id: int, expense_id: int) -> Expense | None:
        return await db.scalar(select(Expense).where(Expense.id == expense_id, Expense.user_id == user_id, Expense.deleted_at.is_not(None)))

    @staticmethod
    async def list_active(db: AsyncSession, user_id: int, *, q: str | None, category: str | None, merchant: str | None, date_from: date | None, date_to: date | None, order_by: str, direction: str, limit: int, offset: int) -> tuple[list[Expense], int]:
        stmt = ExpenseRepository.active_query(user_id)
        if q:
            term = f"%{q.strip()}%"
            stmt = stmt.where(Expense.merchant.ilike(term) | Expense.category.ilike(term) | Expense.notes.ilike(term))
        if category:
            stmt = stmt.where(Expense.category.ilike(category))
        if merchant:
            stmt = stmt.where(Expense.merchant.ilike(f"%{merchant}%"))
        if date_from:
            stmt = stmt.where(Expense.expense_date >= date_from)
        if date_to:
            stmt = stmt.where(Expense.expense_date <= date_to)
        total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        columns = {"expense_date": Expense.expense_date, "created_at": Expense.created_at, "amount": Expense.amount, "merchant": Expense.merchant, "category": Expense.category}
        column = columns[order_by]
        stmt = stmt.order_by(column.asc() if direction == "asc" else column.desc(), Expense.id.desc()).limit(limit).offset(offset)
        return list((await db.scalars(stmt)).all()), total
