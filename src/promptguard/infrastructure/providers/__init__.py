"""LLM provider adapters and the factory that picks one from a suite's configuration."""

from promptguard.domain.models import ProviderConfig
from promptguard.infrastructure.providers.fake import FakeProvider
from promptguard.infrastructure.providers.ollama import OllamaProvider

Provider = OllamaProvider | FakeProvider

__all__ = ["FakeProvider", "OllamaProvider", "Provider", "create_provider"]


def create_provider(config: ProviderConfig) -> Provider:
    """Build the provider described by ``config``."""
    if config.type == "fake":
        return FakeProvider(config.responses, default_response=config.default_response)
    return OllamaProvider(
        config.base_url, timeout_s=config.timeout_s, max_retries=config.max_retries
    )
