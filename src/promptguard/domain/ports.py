"""Ports: the interfaces the domain needs from the outside world (FR-14).

Concrete adapters (Ollama, the fake provider) live in ``promptguard.infrastructure`` and are
injected at runtime, which keeps the domain testable without a real LLM (constraint K-5).
"""

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable

Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True, slots=True)
class Message:
    """A single chat message sent to a model."""

    role: Role
    content: str


@dataclass(frozen=True, slots=True)
class ToolCall:
    """A model's request to run one of the tools it was offered."""

    name: str
    arguments: Mapping[str, Any] | None
    """None if the model wrote something that is not a JSON object."""

    def __str__(self) -> str:
        if self.arguments is None:
            return f"{self.name}(invalid arguments)"
        given = (f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in self.arguments.items())
        return f"{self.name}({', '.join(given)})"


@dataclass(frozen=True, slots=True)
class GenerationRequest:
    """Everything a provider needs to produce one completion.

    ``attempt`` numbers the repeats of a test case so a cache keeps them apart; ``cacheable`` is
    False when a stored reply must not be reused. Neither is sent to the model.
    """

    model: str
    messages: tuple[Message, ...]
    options: Mapping[str, Any] = field(default_factory=dict)
    attempt: int = 0
    cacheable: bool = True
    tools: tuple[Mapping[str, Any], ...] = ()
    """Functions the model may ask for: ``name``, ``description`` and ``parameters``."""


@dataclass(frozen=True, slots=True)
class Completion:
    """A model response together with its measured cost."""

    text: str
    model: str
    latency_ms: float
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    tool_calls: tuple[ToolCall, ...] = ()

    @property
    def total_tokens(self) -> int | None:
        """Tokens read and written; None if the server reported neither."""
        known = [n for n in (self.prompt_tokens, self.completion_tokens) if n is not None]
        return sum(known) if known else None


@runtime_checkable
class LLMProvider(Protocol):
    """Something that turns a :class:`GenerationRequest` into a :class:`Completion`."""

    def generate(self, request: GenerationRequest) -> Completion:
        """Generate a completion.

        Raises:
            ProviderError: The request failed after all retries.
        """
        ...  # pragma: no cover

    def check_models(self, models: Iterable[str]) -> None:
        """Verify that the provider is reachable and every model is available.

        Raises:
            ProviderUnavailableError: The provider is down or a model is missing.
        """
        ...  # pragma: no cover


@runtime_checkable
class Embedder(Protocol):
    """Something that maps texts to embedding vectors."""

    def embed(self, texts: Sequence[str], *, model: str) -> list[list[float]]:
        """Return one embedding vector per input text, in order."""
        ...  # pragma: no cover
