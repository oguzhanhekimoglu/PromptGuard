"""Ollama adapter for the :class:`LLMProvider` and :class:`Embedder` ports (FR-10..FR-13)."""

import time
from collections.abc import Callable, Iterable, Sequence
from typing import Any, Self

import httpx

from promptguard.domain.ports import Completion, GenerationRequest
from promptguard.errors import ProviderError, ProviderUnavailableError

Sleeper = Callable[[float], None]


def normalise_model_name(name: str) -> str:
    """Ollama treats ``bge-m3`` and ``bge-m3:latest`` as the same model."""
    return name if ":" in name else f"{name}:latest"


class OllamaProvider:
    """Talks to an Ollama server over its REST API.

    Transient failures (connection errors, timeouts, HTTP 5xx) are retried with exponential
    backoff; client errors such as an unknown model are reported immediately.

    Args:
        base_url: Server URL, e.g. ``http://localhost:11434``.
        timeout_s: Per-request timeout in seconds.
        max_retries: Retries after the first attempt for transient failures.
        backoff_s: Delay before the first retry; doubled for each further retry.
        client: Pre-configured HTTP client (used in tests).
        sleep: Sleep function (injected in tests to avoid real waiting).
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        *,
        timeout_s: float = 120,
        max_retries: int = 3,
        backoff_s: float = 0.5,
        client: httpx.Client | None = None,
        sleep: Sleeper = time.sleep,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.max_retries = max_retries
        self.backoff_s = backoff_s
        self._sleep = sleep
        self._client = client or httpx.Client(base_url=self.base_url, timeout=timeout_s)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        """Release the underlying HTTP connections."""
        self._client.close()

    # ------------------------------------------------------------------ ports

    def generate(self, request: GenerationRequest) -> Completion:
        """Send a chat request and return the reply with its wall-clock latency."""
        payload = {
            "model": request.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "stream": False,
            "options": dict(request.options),
        }
        started = time.perf_counter()
        data = self._request("POST", "/api/chat", json=payload)
        latency_ms = (time.perf_counter() - started) * 1000
        try:
            text = data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise ProviderError(
                f"Unexpected response from Ollama /api/chat: {data!r:.200}"
            ) from exc
        return Completion(
            text=str(text),
            model=request.model,
            latency_ms=latency_ms,
            prompt_tokens=data.get("prompt_eval_count"),
            completion_tokens=data.get("eval_count"),
        )

    def embed(self, texts: Sequence[str], *, model: str) -> list[list[float]]:
        """Return one embedding per text using ``/api/embed``."""
        data = self._request("POST", "/api/embed", json={"model": model, "input": list(texts)})
        embeddings = data.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise ProviderError(f"Unexpected response from Ollama /api/embed for model {model!r}")
        return [[float(x) for x in vector] for vector in embeddings]

    def check_models(self, models: Iterable[str]) -> None:
        """Make sure the server answers and every model is installed.

        Raises:
            ProviderUnavailableError: The server is unreachable or models are missing.
        """
        data = self._request("GET", "/api/tags")
        installed = {normalise_model_name(m.get("name", "")) for m in data.get("models", [])}
        missing = sorted({m for m in models if normalise_model_name(m) not in installed})
        if missing:
            raise ProviderUnavailableError(
                f"Model(s) not available in Ollama: {', '.join(missing)}",
                hint="Install them with: " + " && ".join(f"ollama pull {m}" for m in missing),
            )

    # ------------------------------------------------------------------ internals

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        last_problem = ""
        for attempt in range(self.max_retries + 1):
            if attempt:
                self._sleep(self.backoff_s * 2 ** (attempt - 1))
            try:
                response = self._client.request(method, path, **kwargs)
            except httpx.TransportError as exc:  # connection refused, timeout, ...
                last_problem = f"{type(exc).__name__}: {exc}"
                continue
            if response.status_code >= httpx.codes.INTERNAL_SERVER_ERROR:
                last_problem = f"HTTP {response.status_code}: {_error_text(response)}"
                continue
            if response.status_code >= httpx.codes.BAD_REQUEST:
                raise ProviderError(
                    f"Ollama rejected {method} {path} (HTTP {response.status_code}): "
                    f"{_error_text(response)}"
                )
            return _json_object(response)
        raise ProviderUnavailableError(
            f"Cannot reach Ollama at {self.base_url} after {self.max_retries + 1} attempt(s): "
            f"{last_problem}",
            hint="Is Ollama running? Start it with `ollama serve` or check `provider.base_url`.",
        )


def _error_text(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:200] or response.reason_phrase
    if isinstance(body, dict) and "error" in body:
        return str(body["error"])
    return str(body)[:200]


def _json_object(response: httpx.Response) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError as exc:
        raise ProviderError(f"Ollama returned invalid JSON: {response.text[:200]!r}") from exc
    if not isinstance(body, dict):
        raise ProviderError(f"Ollama returned unexpected JSON: {body!r:.200}")
    return body
