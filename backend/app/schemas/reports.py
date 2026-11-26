from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ReportPeriod(BaseModel):
    period: str
    start_date: date
    end_date: date


class CurrencyTotal(BaseModel):
    currency_code: str | None
    amount: Decimal | None
    expense_count: int


class ReportOverview(ReportPeriod):
    total_amount: Decimal | None
    expense_count: int
    average_amount: Decimal | None
    highest_amount: Decimal | None
    lowest_amount: Decimal | None
    distinct_merchants: int
    distinct_categories: int
    previous_total: Decimal | None
    change_amount: Decimal | None
    change_percent: Decimal | None
    currency_code: str | None = None
    currency_status: Literal["configured", "unknown", "mixed", "empty"]
    totals_by_currency: list[CurrencyTotal]
    currency_note: str


class CategoryReportRow(BaseModel):
    category: str
    currency_code: str | None
    total_amount: Decimal | None
    expense_count: int
    average_amount: Decimal | None
    percentage: Decimal | None


class CategoryReport(BaseModel):
    period: str
    start_date: date
    end_date: date
    currency_status: Literal["configured", "unknown", "mixed", "empty"]
    categories: list[CategoryReportRow]
    highest_spending_category: str | None
    lowest_spending_category: str | None


class MerchantReportRow(BaseModel):
    merchant: str
    currency_code: str | None
    total_amount: Decimal | None
    transaction_count: int
    average_amount: Decimal | None
    highest_transaction: Decimal | None
    percentage: Decimal | None


class MerchantReport(BaseModel):
    period: str
    start_date: date
    end_date: date
    currency_status: Literal["configured", "unknown", "mixed", "empty"]
    merchants: list[MerchantReportRow]
    total_merchants: int


class TrendPoint(BaseModel):
    label: str
    start_date: date
    currency_code: str | None
    total_amount: Decimal | None
    expense_count: int


class TrendReport(ReportPeriod):
    granularity: Literal["day", "week", "month"]
    points: list[TrendPoint]
    previous_total: Decimal | None
    change_amount: Decimal | None
    change_percent: Decimal | None
    currency_code: str | None = None
    currency_status: Literal["configured", "unknown", "mixed", "empty"]


class ReportExpense(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    expense_date: date
    merchant: str
    normalized_merchant: str | None
    description: str | None
    category: str
    amount: Decimal
    currency_code: str | None
    receipt_available: bool
    receipt_status: str | None
    analysis_status: str | None
    review_recommended: bool


class ExpenseReportPage(BaseModel):
    period: str
    start_date: date
    end_date: date
    page: int
    page_size: int
    total: int
    total_amount: Decimal | None
    expenses: list[ReportExpense]
    currency_status: Literal["configured", "unknown", "mixed", "empty"]
    totals_by_currency: list[CurrencyTotal]


class TaxSummary(BaseModel):
    title: str = "Bookkeeping and tax-preparation summary"
    disclaimer: str = "Organizational summary only; not a tax return, tax advice, deductibility decision, or jurisdiction-specific calculation."
    period: str
    start_date: date
    end_date: date
    currency_status: Literal["configured", "unknown", "mixed", "empty"]
    total_amount: Decimal | None
    totals_by_currency: list[CurrencyTotal]
    expense_count: int
    receipt_count: int
    expenses_without_receipt: int
    uncategorized_count: int
    manual_review_count: int
    missing_information_count: int
    categories: list[CategoryReportRow]
    merchants: list[MerchantReportRow]


PeriodName = Literal["this_month", "last_month", "last_3_months", "last_6_months", "this_year", "last_year", "custom"]
