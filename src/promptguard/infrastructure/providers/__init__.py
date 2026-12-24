"""LLM provider adapters and the factory that picks one from a suite's configuration."""

import os
from pathlib import Path

from promptguard.domain.models import ProviderConfig
from promptguard.errors import ConfigError
from promptguard.infrastructure.providers.caching import CachingProvider, FullProvider
from promptguard.infrastructure.providers.fake import FakeProvider
from promptguard.infrastructure.providers.ollama import OllamaProvider
from promptguard.infrastructure.providers.openai_compatible import OpenAICompatibleProvider

__all__ = [
    "CachingProvider",
    "FakeProvider",
    "FullProvider",
    "OllamaProvider",
    "OpenAICompatibleProvider",
    "create_provider",
    "with_cache",
]


def create_provider(config: ProviderConfig) -> FullProvider:
    """Build the provider described by ``config``.

    Raises:
        ConfigError: ``api_key_env`` names an environment variable that is not set.
    """
    if config.type == "fake":
        return FakeProvider(config.responses, default_response=config.default_response)
    if config.type == "openai":
        return OpenAICompatibleProvider(
            config.base_url,
            api_key=_api_key(config.api_key_env),
            timeout_s=config.timeout_s,
            max_retries=config.max_retries,
        )
    return OllamaProvider(
        config.base_url, timeout_s=config.timeout_s, max_retries=config.max_retries
    )


def with_cache(provider: FullProvider, config: ProviderConfig, directory: Path) -> CachingProvider:
    """Wrap ``provider`` in a disk cache that is separate for every server."""
    # The fake provider answers from the suite itself, so its answers are part of the identity.
    namespace = config.model_dump_json(
        include={"type", "base_url", "responses", "default_response"}
    )
    return CachingProvider(provider, directory, namespace=namespace)


def _api_key(variable: str | None) -> str | None:
    if variable is None:
        return None
    key = os.environ.get(variable, "").strip()
    if not key:
        raise ConfigError(
            f"Environment variable {variable} is not set (provider.api_key_env)",
            hint=f"Set {variable} to your API key; never write the key into the suite file.",
        )
    return key
