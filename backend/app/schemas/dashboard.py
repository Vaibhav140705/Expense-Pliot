from decimal import Decimal

from pydantic import BaseModel

from app.schemas.expense import ExpenseResponse
from app.schemas.reports import CurrencyTotal


class SpendingPoint(BaseModel):
    label: str
    currency_code: str | None
    amount: Decimal | None


class DashboardSummary(BaseModel):
    total_expenses: Decimal | None
    current_month_expenses: Decimal | None
    totals_by_currency: list[CurrencyTotal]
    current_month_totals_by_currency: list[CurrencyTotal]
    expense_count: int
    current_month_count: int
    monthly_totals: list[SpendingPoint]
    category_totals: list[SpendingPoint]
    top_merchants: list[SpendingPoint]
    recent_expenses: list[ExpenseResponse]
