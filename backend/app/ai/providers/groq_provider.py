from app.ai.providers.compatible_chat import CompatibleChatProvider
from app.core.settings import settings


class GroqProvider(CompatibleChatProvider):
    name = "groq"

    def __init__(self):
        super().__init__(api_key=settings.groq_api_key or "", model=settings.groq_model,
                         base_url=settings.groq_base_url, timeout=settings.ai_request_timeout_seconds)

