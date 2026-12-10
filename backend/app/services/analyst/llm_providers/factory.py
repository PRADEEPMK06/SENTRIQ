from app.core.config import Settings, settings
from app.services.analyst.llm_providers.base import LLMProvider
from app.services.analyst.llm_providers.openai import OpenAIProvider


class LLMNotConfiguredError(RuntimeError):
    """Raised when an analysis is requested without a configured LLM provider."""


def create_llm_provider(config: Settings = settings) -> LLMProvider:
    """Create the configured provider, or report a clear configuration error."""
    provider = config.llm_provider.strip().lower()
    api_key = config.llm_api_key or config.openai_api_key or config.anthropic_api_key
    if provider in {"openai", "openai-compatible", "ollama"}:
        if provider == "openai" and not api_key:
            raise LLMNotConfiguredError("LLM not configured")
        base_url = (
            config.llm_base_url
            if provider in {"openai-compatible", "ollama"}
            else config.openai_base_url
        )
        return OpenAIProvider(
            api_key=api_key or "ollama",
            base_url=base_url,
            model=config.llm_model,
        )
    if provider == "anthropic":
        if not api_key:
            raise LLMNotConfiguredError("LLM not configured")
        from app.services.analyst.llm_providers.anthropic import AnthropicProvider

        return AnthropicProvider(api_key=api_key, model=config.llm_model)
    raise LLMNotConfiguredError(f"Unsupported LLM provider: {provider}")
