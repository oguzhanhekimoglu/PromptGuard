"""Adapter for servers that speak the OpenAI chat-completions protocol (FR-39).

Works with local servers (LM Studio, llama.cpp, vLLM, LocalAI) and hosted APIs. The API key is
passed in by the factory, which reads it from an environment variable (NFR-31).
"""

import time
from collections.abc import Iterable, Sequence
from typing import Any, Self

import httpx

from promptguard.domain.ports import Completion, GenerationRequest
from promptguard.errors import ProviderError, ProviderUnavailableError
from promptguard.infrastructure.providers.http import JsonHttpClient, ProviderHTTPError, Sleeper
from promptguard.infrastructure.providers.tools import offered_tools, read_tool_calls

OPTION_ALIASES = {"num_predict": "max_tokens"}
"""Ollama option names translated so one suite can run on both kinds of server."""


class OpenAICompatibleProvider:
    """Talks to ``{base_url}/chat/completions``, ``/embeddings`` and ``/models``.

    Args:
        base_url: API root including the version, e.g. ``http://localhost:1234/v1``.
        api_key: Sent as a bearer token when given.
        timeout_s: Per-request timeout in seconds.
        max_retries: Retries after the first attempt for transient failures.
        backoff_s: Delay before the first retry; doubled for each further retry.
        sleep: Sleep function (injected in tests to avoid real waiting).
    """

    def __init__(
        self,
        base_url: str,
        *,
        api_key: str | None = None,
        timeout_s: float = 120,
        max_retries: int = 3,
        backoff_s: float = 0.5,
        sleep: Sleeper = time.sleep,
    ) -> None:
        self._http = JsonHttpClient(
            "the OpenAI-compatible server",
            base_url,
            timeout_s=timeout_s,
            max_retries=max_retries,
            backoff_s=backoff_s,
            headers={"Authorization": f"Bearer {api_key}"} if api_key else None,
            unreachable_hint="Is the server running? Check `provider.base_url`.",
            sleep=sleep,
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        """Release the underlying HTTP connections."""
        self._http.close()

    def generate(self, request: GenerationRequest) -> Completion:
        """Send a chat request and return the reply with its wall-clock latency."""
        payload: dict[str, Any] = {
            **{OPTION_ALIASES.get(k, k): v for k, v in request.options.items()},
            "model": request.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "stream": False,
            **offered_tools(request),
        }
        started = time.perf_counter()
        data = self._http.request("POST", "/chat/completions", json=payload)
        latency_ms = (time.perf_counter() - started) * 1000
        try:
            message = data["choices"][0]["message"]
            text = message["content"] if not message.get("tool_calls") else message.get("content")
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise ProviderError(
                f"Unexpected response from /chat/completions: {data!r:.200}"
            ) from exc
        usage = data.get("usage") or {}
        return Completion(
            text=text or "",  # null when the model returns no text
            model=request.model,
            latency_ms=latency_ms,
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            tool_calls=read_tool_calls(message),
        )

    def embed(self, texts: Sequence[str], *, model: str) -> list[list[float]]:
        """Return one embedding per text, in input order."""
        data = self._http.request(
            "POST", "/embeddings", json={"model": model, "input": list(texts)}
        )
        try:
            rows = sorted(data["data"], key=lambda row: row["index"])
            vectors = [[float(x) for x in row["embedding"]] for row in rows]
        except (KeyError, TypeError, ValueError) as exc:
            raise ProviderError(f"Unexpected response from /embeddings for {model!r}") from exc
        if len(vectors) != len(texts):
            raise ProviderError(f"Unexpected response from /embeddings for {model!r}")
        return vectors

    def check_models(self, models: Iterable[str]) -> None:
        """Make sure the server answers and offers every model.

        Servers without a model list (HTTP 404) are accepted; a wrong model name then fails on
        the first request.

        Raises:
            ProviderUnavailableError: The server is unreachable or models are missing.
        """
        try:
            data = self._http.request("GET", "/models")
        except ProviderHTTPError as exc:
            if exc.status_code == httpx.codes.NOT_FOUND:
                return
            raise
        offered = {str(m.get("id", "")) for m in data.get("data") or []}
        missing = sorted(set(models) - offered)
        if missing:
            raise ProviderUnavailableError(
                f"Model(s) not offered by the server: {', '.join(missing)}",
                hint=f"Available: {', '.join(sorted(offered)[:10]) or 'none'}",
            )
