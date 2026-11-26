from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.expense import Expense
from app.models.user import User
from app.schemas.expense import ExpenseCreate, ExpenseUpdate
from app.repositories.expense_repository import ExpenseRepository
from app.services.audit_service import record_audit, utcnow


class ExpenseService:
    @staticmethod
    async def create(db: AsyncSession, data: ExpenseCreate, user: User, request_id: str | None = None) -> Expense:
        row = Expense(user_id=user.id, **data.model_dump())
        db.add(row)
        try:
            await db.flush()
            record_audit(db, actor_id=user.id, action="expense.create", resource_type="expense", resource_id=row.id, request_id=request_id, metadata={"fields": list(data.model_fields_set)})
            await db.commit()
            await db.refresh(row)
        except Exception:
            await db.rollback()
            raise
        return row

    @staticmethod
    @staticmethod
    async def list(db: AsyncSession, user: User, *, q: str | None = None, category: str | None = None, merchant: str | None = None, date_from: date | None = None, date_to: date | None = None, order_by: str = "expense_date", direction: str = "desc", limit: int = 50, offset: int = 0) -> tuple[list[Expense], int]:
        return await ExpenseRepository.list_active(db, user.id, q=q, category=category, merchant=merchant, date_from=date_from, date_to=date_to, order_by=order_by, direction=direction, limit=limit, offset=offset)

    @staticmethod
    async def get(db: AsyncSession, expense_id: int, user: User) -> Expense | None:
        return await ExpenseRepository.get_active(db, user.id, expense_id)

    @staticmethod
    async def update(db: AsyncSession, expense_id: int, data: ExpenseUpdate, user: User, request_id: str | None = None) -> Expense | None:
        row = await ExpenseService.get(db, expense_id, user)
        if row is None:
            return None
        for key, value in data.model_dump().items():
            setattr(row, key, value)
        row.updated_at = utcnow()
        record_audit(db, actor_id=user.id, action="expense.update", resource_type="expense", resource_id=row.id, request_id=request_id, metadata={"fields": list(data.model_fields_set)})
        await db.commit()
        await db.refresh(row)
        return row

    @staticmethod
    async def update_currency(db: AsyncSession, expense_id: int, currency_code: str, user: User, request_id: str | None = None) -> Expense | None:
        row = await ExpenseService.get(db, expense_id, user)
        if row is None:
            return None
        row.currency_code = currency_code
        row.updated_at = utcnow()
        record_audit(db, actor_id=user.id, action="expense.currency_confirm", resource_type="expense", resource_id=row.id, request_id=request_id, metadata={"field": "currency_code"})
        await db.commit()
        await db.refresh(row)
        return row

    @staticmethod
    async def soft_delete(db: AsyncSession, expense_id: int, user: User, request_id: str | None = None) -> bool:
        row = await ExpenseService.get(db, expense_id, user)
        if row is None:
            return False
        now = utcnow()
        row.deleted_at = now
        row.updated_at = now
        record_audit(db, actor_id=user.id, action="expense.soft_delete", resource_type="expense", resource_id=row.id, request_id=request_id)
        await db.commit()
        return True

    @staticmethod
    async def restore(db: AsyncSession, expense_id: int, user: User, request_id: str | None = None) -> bool:
        row = await ExpenseRepository.get_deleted(db, user.id, expense_id)
        if row is None:
            return False
        row.deleted_at = None
        row.updated_at = utcnow()
        record_audit(db, actor_id=user.id, action="expense.restore", resource_type="expense", resource_id=row.id, request_id=request_id)
        await db.commit()
        return True
