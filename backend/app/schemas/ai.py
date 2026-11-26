from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.ai.schemas import CATEGORY_TAXONOMY


class AIStatusResponse(BaseModel):
    provider: str
    configured: bool


class AIAdminMetrics(BaseModel):
    total_analyses: int
    completed_analyses: int
    failed_or_unavailable: int
    review_recommended: int
    reviewed_count: int
    correction_rate: float | None
    mean_confidence: float | None


class AIAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    receipt_id: int
    status: str
    suggested_category: str | None
    confidence: int | None
    normalized_merchant: str | None
    explanation: str | None
    relevant_signals: list[str] | None
    provider: str | None
    model: str | None
    decision_source: str | None
    review_recommended: bool | None
    was_corrected: bool
    created_at: datetime
    updated_at: datetime
    reviewed_at: datetime | None


class ReceiptCorrections(BaseModel):
    merchant: str | None = Field(default=None, max_length=255)
    category: str | None = Field(default=None, max_length=100)
    save_preference: bool = True

    @field_validator("merchant")
    @classmethod
    def clean_merchant(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        if not value:
            raise ValueError("Merchant cannot be blank")
        return value

    @field_validator("category")
    @classmethod
    def category_must_be_supported(cls, value: str | None) -> str | None:
        if value is not None and value not in CATEGORY_TAXONOMY:
            raise ValueError("Select a supported expense category")
        return value


class MerchantPreferenceCreate(BaseModel):
    alias: str = Field(min_length=1, max_length=255)
    normalized_merchant: str = Field(min_length=1, max_length=255)
    category: str | None = None

    @field_validator("alias", "normalized_merchant")
    @classmethod
    def trim_text(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Value cannot be blank")
        return value

    @field_validator("category")
    @classmethod
    def category_must_be_supported(cls, value: str | None) -> str | None:
        if value is not None and value not in CATEGORY_TAXONOMY:
            raise ValueError("Select a supported expense category")
        return value


class MerchantPreferenceUpdate(MerchantPreferenceCreate):
    pass


class MerchantPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    alias: str
    normalized_merchant: str
    category: str | None
    created_at: datetime
    updated_at: datetime
