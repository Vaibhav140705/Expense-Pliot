from app.ai.providers.compatible_chat import CompatibleChatProvider
from app.core.settings import settings


class OpenAIProvider(CompatibleChatProvider):
    name = "openai"

    def __init__(self):
        super().__init__(api_key=settings.openai_api_key or "", model=settings.openai_model,
                         base_url=settings.openai_base_url, timeout=settings.ai_request_timeout_seconds)

