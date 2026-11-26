from datetime import date as DateValue, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.currency import validate_currency_code


class ReceiptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    filename: str
    processing_status: str
    created_at: datetime
    ocr_text: str | None = None
    ocr_provider: str | None = None
    ocr_provider_version: str | None = None
    extracted_fields: dict[str, Any] | None = None
    corrected_fields: dict[str, Any] | None = None
    field_confidence: dict[str, float] | None = None
    duplicate_of_id: int | None = None
    expense_id: int | None = None
    last_error_code: str | None = None


class ReceiptReview(BaseModel):
    merchant: str | None = Field(default=None, max_length=255)
    date: DateValue | None = None
    subtotal: Decimal | None = Field(default=None, ge=0)
    tax: Decimal | None = Field(default=None, ge=0)
    total: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    keep_as_separate: bool | None = None

    @field_validator("currency")
    @classmethod
    def supported_currency(cls, value: str | None) -> str | None:
        return validate_currency_code(value) if value is not None else None


class ReceiptExpenseAssociation(BaseModel):
    expense_id: int = Field(gt=0)


class ReceiptStatusResponse(BaseModel):
    id: int
    processing_status: str
    attempts: int
    last_error_code: str | None = None
