from app.ai.providers.provider import CategorizationProvider, ProviderUnavailable
from app.core.settings import settings


def get_provider() -> CategorizationProvider | None:
    selected = settings.ai_provider
    if selected == "none":
        return None
    if selected == "openai":
        if not settings.openai_api_key:
            return None
        from app.ai.providers.openai_provider import OpenAIProvider
        return OpenAIProvider()
    if selected == "groq":
        if not settings.groq_api_key:
            return None
        from app.ai.providers.groq_provider import GroqProvider
        return GroqProvider()
    raise ProviderUnavailable("Unsupported AI provider configuration")

