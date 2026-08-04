from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class ExpenseCreate(BaseModel):
    merchant: str
    category: str
    amount: Decimal
    expense_date: date
    notes: str | None = None


class ExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    merchant: str
    category: str
    amount: Decimal
    expense_date: date
    notes: str | None
    created_at: datetime

class ExpenseUpdate(BaseModel):
    merchant: str
    category: str
    amount: Decimal
    expense_date: date
    notes: str | None = None