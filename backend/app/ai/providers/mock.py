from app.ai.providers.provider import CategorizationInput
from app.ai.schemas import CategorizationResult


class MockCategorizationProvider:
    name = "mock"
    model = "test-fixture"

    def __init__(self, result: CategorizationResult | None = None):
        self.result = result or CategorizationResult(category="Other", confidence=50,
            normalized_merchant=None, explanation="Mock classification", relevant_signals=[])
        self.calls: list[CategorizationInput] = []

    async def categorize(self, data: CategorizationInput) -> CategorizationResult:
        self.calls.append(data)
        return self.result

