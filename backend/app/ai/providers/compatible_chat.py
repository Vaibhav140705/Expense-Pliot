"""OpenAI-compatible chat completion adapter shared by OpenAI and Groq."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import requests
from pydantic import ValidationError

from app.ai.providers.provider import (
    CategorizationInput, ProviderRateLimited, ProviderRequestError,
)
from app.ai.schemas import CategorizationResult, CATEGORY_TAXONOMY

logger = logging.getLogger("expensepilot.ai.provider")


class CompatibleChatProvider:
    name = "compatible_chat"

    def __init__(self, *, api_key: str, model: str, base_url: str, timeout: float):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def categorize(self, data: CategorizationInput) -> CategorizationResult:
        return await asyncio.to_thread(self._categorize_sync, data)

    def _categorize_sync(self, data: CategorizationInput) -> CategorizationResult:
        system_prompt = (
            "Classify this business receipt using only supplied evidence. Do not infer missing fields, "
            "currency, tax treatment, or jurisdiction. Return one JSON object with category, integer "
            "confidence 0-100, normalized_merchant (or null), brief explanation, and relevant_signals. "
            f"Allowed categories: {', '.join(CATEGORY_TAXONOMY)}."
        )
        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={
                    "model": self.model,
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": json.dumps(data.model_dump(exclude_none=True))},
                    ],
                },
                timeout=self.timeout,
            )
            if response.status_code == 429:
                raise ProviderRateLimited("AI provider rate limit reached")
            response.raise_for_status()
            content: Any = response.json()["choices"][0]["message"]["content"]
            if not isinstance(content, str):
                raise ValueError("Provider response content was not text")
            parsed = json.loads(content)
            result = CategorizationResult.model_validate(parsed)
            return result
        except ProviderRateLimited:
            raise
        except requests.Timeout as exc:
            raise ProviderRequestError("AI provider request timed out") from exc
        except requests.RequestException as exc:
            raise ProviderRequestError("AI provider request failed") from exc
        except (KeyError, IndexError, TypeError, ValueError, ValidationError, json.JSONDecodeError) as exc:
            logger.info("ai_provider_invalid_response provider=%s error_type=%s", self.name, type(exc).__name__)
            raise ProviderRequestError("AI provider returned an invalid response") from exc

