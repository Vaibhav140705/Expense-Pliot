from __future__ import annotations

from typing import Annotated, Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.ai.schemas import CategorizationResult


class CategorizationInput(BaseModel):
    """Minimized text-only receipt data. Never include user/database identifiers."""
    model_config = ConfigDict(extra="forbid")

    merchant: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=500)
    line_items: list[Annotated[str, Field(max_length=160)]] = Field(default_factory=list, max_length=12)
    total: str | None = Field(default=None, max_length=32)
    date: str | None = Field(default=None, max_length=32)
    payment_method: str | None = Field(default=None, max_length=80)
    currency_evidence: str | None = Field(default=None, max_length=20)


class CategorizationProvider(Protocol):
    name: str
    model: str

    async def categorize(self, data: CategorizationInput) -> CategorizationResult: ...


class ProviderUnavailable(RuntimeError):
    pass


class ProviderRequestError(RuntimeError):
    pass


class ProviderRateLimited(ProviderRequestError):
    pass

