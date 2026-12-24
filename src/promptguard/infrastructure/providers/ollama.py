"""Ollama adapter for the :class:`LLMProvider` and :class:`Embedder` ports (FR-10..FR-13)."""

import time
from collections.abc import Iterable, Sequence
from typing import Self

from promptguard.domain.ports import Completion, GenerationRequest
from promptguard.errors import ProviderError, ProviderUnavailableError
from promptguard.infrastructure.providers.http import JsonHttpClient, Sleeper
from promptguard.infrastructure.providers.tools import offered_tools, read_tool_calls


def normalise_model_name(name: str) -> str:
    """Ollama treats ``bge-m3`` and ``bge-m3:latest`` as the same model."""
    return name if ":" in name else f"{name}:latest"


class OllamaProvider:
    """Talks to an Ollama server over its REST API.

    Transient failures (connection errors, timeouts, HTTP 429 and 5xx) are retried with exponential
    backoff; client errors such as an unknown model are reported immediately.

    Args:
        base_url: Server URL, e.g. ``http://localhost:11434``.
        timeout_s: Per-request timeout in seconds.
        max_retries: Retries after the first attempt for transient failures.
        backoff_s: Delay before the first retry; doubled for each further retry.
        sleep: Sleep function (injected in tests to avoid real waiting).
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        *,
        timeout_s: float = 120,
        max_retries: int = 3,
        backoff_s: float = 0.5,
        sleep: Sleeper = time.sleep,
    ) -> None:
        self._http = JsonHttpClient(
            "Ollama",
            base_url,
            timeout_s=timeout_s,
            max_retries=max_retries,
            backoff_s=backoff_s,
            unreachable_hint=(
                "Is Ollama running? Start it with `ollama serve` or check `provider.base_url`."
            ),
            sleep=sleep,
        )
        self.base_url = self._http.base_url
        self.max_retries = self._http.max_retries

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        """Release the underlying HTTP connections."""
        self._http.close()

    # ------------------------------------------------------------------ ports

    def generate(self, request: GenerationRequest) -> Completion:
        """Send a chat request and return the reply with its wall-clock latency."""
        payload = {
            "model": request.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "stream": False,
            "options": dict(request.options),
            **offered_tools(request),
        }
        started = time.perf_counter()
        data = self._http.request("POST", "/api/chat", json=payload)
        latency_ms = (time.perf_counter() - started) * 1000
        try:
            message = data["message"]
            text = message["content"] if not message.get("tool_calls") else message.get("content")
        except (KeyError, TypeError, AttributeError) as exc:
            raise ProviderError(
                f"Unexpected response from Ollama /api/chat: {data!r:.200}"
            ) from exc
        return Completion(
            text=str(text or ""),
            model=request.model,
            latency_ms=latency_ms,
            prompt_tokens=data.get("prompt_eval_count"),
            completion_tokens=data.get("eval_count"),
            tool_calls=read_tool_calls(message),
        )

    def embed(self, texts: Sequence[str], *, model: str) -> list[list[float]]:
        """Return one embedding per text using ``/api/embed``."""
        data = self._http.request("POST", "/api/embed", json={"model": model, "input": list(texts)})
        embeddings = data.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise ProviderError(f"Unexpected response from Ollama /api/embed for model {model!r}")
        return [[float(x) for x in vector] for vector in embeddings]

    def check_models(self, models: Iterable[str]) -> None:
        """Make sure the server answers and every model is installed.

        Raises:
            ProviderUnavailableError: The server is unreachable or models are missing.
        """
        data = self._http.request("GET", "/api/tags")
        installed = {normalise_model_name(m.get("name", "")) for m in data.get("models", [])}
        missing = sorted({m for m in models if normalise_model_name(m) not in installed})
        if missing:
            raise ProviderUnavailableError(
                f"Model(s) not available in Ollama: {', '.join(missing)}",
                hint="Install them with: " + " && ".join(f"ollama pull {m}" for m in missing),
            )
