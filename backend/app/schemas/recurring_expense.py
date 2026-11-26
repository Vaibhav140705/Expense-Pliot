from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


RecurrenceInterval = Literal["weekly", "monthly", "quarterly", "yearly"]
RecurrenceStatus = Literal["suggested", "confirmed", "dismissed", "inactive"]


class RecurrenceCorrection(BaseModel):
    interval: RecurrenceInterval | None = None
    expected_amount: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)


class RecurrenceEvidenceItem(BaseModel):
    expense_id: int
    expense_date: date
    amount: Decimal
    currency_code: str


class RecurringExpenseResponse(BaseModel):
    id: int
    merchant: str
    interval: RecurrenceInterval
    status: RecurrenceStatus
    expected_amount: Decimal
    currency_code: str | None
    amount_variation_percent: Decimal
    evidence_level: Literal["moderate", "strong"]
    evidence_count: int
    first_expense_date: date | None
    last_expense_date: date | None
    confirmed_at: datetime | None
    explanation: str
    supporting_expenses: list[RecurrenceEvidenceItem]


class RecurrenceCollection(BaseModel):
    items: list[RecurringExpenseResponse]
    currency_status: Literal["configured", "mixed", "empty"]
    currency_note: str
