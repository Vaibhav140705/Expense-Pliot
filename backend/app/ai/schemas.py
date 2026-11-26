from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator


CATEGORY_TAXONOMY = (
    "Advertising", "Bank Fees", "Contractors", "Equipment", "Insurance",
    "Meals", "Office Supplies", "Professional Services", "Rent", "Shipping",
    "Software", "Taxes & Licenses", "Travel", "Utilities", "Other",
)


class CategorizationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str
    confidence: int = Field(ge=0, le=100)
    normalized_merchant: str | None = Field(default=None, max_length=255)
    explanation: str = Field(min_length=1, max_length=500)
    relevant_signals: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        normalized = value.strip()
        if normalized not in CATEGORY_TAXONOMY:
            raise ValueError("Unsupported expense category")
        return normalized

    @field_validator("explanation")
    @classmethod
    def trim_explanation(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Explanation cannot be blank")
        return value

    @field_validator("relevant_signals")
    @classmethod
    def limit_signal_text(cls, values: list[str]) -> list[str]:
        if any(len(value) > 120 for value in values):
            raise ValueError("Signal text is too long")
        return [value.strip() for value in values if value.strip()]


class ProviderOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str
    confidence: int = Field(ge=0, le=100)
    normalized_merchant: str | None = Field(default=None, max_length=255)
    explanation: str = Field(min_length=1, max_length=500)
    relevant_signals: list[str] = Field(default_factory=list, max_length=8)

