from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.core.currency import validate_currency_code


class ExpenseFields(BaseModel):
    merchant: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    currency_code: str | None = Field(default=None, min_length=3, max_length=3)
    expense_date: date
    notes: str | None = Field(default=None, max_length=5000)

    @field_validator("merchant", "category")
    @classmethod
    def trim_required(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value cannot be blank")
        return value

    @field_validator("currency_code")
    @classmethod
    def normalize_currency_code(cls, value: str | None) -> str | None:
        return validate_currency_code(value) if value is not None else None


class ExpenseCreate(ExpenseFields):
    currency_code: str = Field(min_length=3, max_length=3)


class ExpenseUpdate(ExpenseFields):
    pass


class ExpenseCurrencyUpdate(BaseModel):
    currency_code: str = Field(min_length=3, max_length=3)

    @field_validator("currency_code")
    @classmethod
    def normalize_currency_code(cls, value: str) -> str:
        return validate_currency_code(value)


class ExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    merchant: str
    category: str
    amount: Decimal
    currency_code: str | None
    expense_date: date
    notes: str | None
    created_at: datetime
    updated_at: datetime | None = None
