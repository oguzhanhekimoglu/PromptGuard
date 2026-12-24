"""Shared HTTP client for providers: JSON requests with retries (FR-12, NFR-12)."""

import time
from collections.abc import Callable, Mapping
from typing import Any

import httpx

from promptguard.errors import ProviderError, ProviderUnavailableError

Sleeper = Callable[[float], None]


class ProviderHTTPError(ProviderError):
    """The server rejected a request with a 4xx status that a retry cannot fix.

    Args:
        message: What went wrong.
        status_code: The HTTP status returned by the server.
    """

    def __init__(self, message: str, *, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


class JsonHttpClient:
    """Sends requests to one server and returns the JSON object it answers with.

    Transient failures (connection errors, timeouts, HTTP 429 and 5xx) are retried with
    exponential backoff; other client errors are reported immediately.

    Args:
        service: Server name used in error messages, e.g. ``Ollama``.
        base_url: Prefix of every request path.
        timeout_s: Per-request timeout in seconds.
        max_retries: Retries after the first attempt for transient failures.
        backoff_s: Delay before the first retry; doubled for each further retry.
        headers: Headers sent with every request; never included in error messages.
        unreachable_hint: Suggestion shown when the server cannot be reached.
        sleep: Sleep function (injected in tests to avoid real waiting).
    """

    def __init__(
        self,
        service: str,
        base_url: str,
        *,
        timeout_s: float,
        max_retries: int,
        backoff_s: float,
        headers: Mapping[str, str] | None = None,
        unreachable_hint: str,
        sleep: Sleeper = time.sleep,
    ) -> None:
        self.service = service
        self.base_url = base_url.rstrip("/")
        self.max_retries = max_retries
        self.backoff_s = backoff_s
        self.unreachable_hint = unreachable_hint
        self._sleep = sleep
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout_s, headers=headers)

    def close(self) -> None:
        """Release the underlying HTTP connections."""
        self._client.close()

    def request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        """Send one request and return the decoded JSON object.

        Raises:
            ProviderHTTPError: The server rejected the request (4xx).
            ProviderUnavailableError: Every attempt failed with a transient error.
            ProviderError: The reply is not a JSON object.
        """
        last_problem = ""
        for attempt in range(self.max_retries + 1):
            if attempt:
                self._sleep(self.backoff_s * 2 ** (attempt - 1))
            try:
                response = self._client.request(method, path, **kwargs)
            except httpx.TransportError as exc:  # connection refused, timeout, ...
                last_problem = f"{type(exc).__name__}: {exc}"
                continue
            if _is_transient(response.status_code):
                last_problem = f"HTTP {response.status_code}: {_error_text(response)}"
                continue
            if response.status_code >= httpx.codes.BAD_REQUEST:
                raise ProviderHTTPError(
                    f"{self.service} rejected {method} {path} (HTTP {response.status_code}): "
                    f"{_error_text(response)}",
                    status_code=response.status_code,
                )
            return self._json_object(response)
        raise ProviderUnavailableError(
            f"Cannot reach {self.service} at {self.base_url} after "
            f"{self.max_retries + 1} attempt(s): {last_problem}",
            hint=self.unreachable_hint,
        )

    def _json_object(self, response: httpx.Response) -> dict[str, Any]:
        try:
            body = response.json()
        except ValueError as exc:
            raise ProviderError(
                f"{self.service} returned invalid JSON: {response.text[:200]!r}"
            ) from exc
        if not isinstance(body, dict):
            raise ProviderError(f"{self.service} returned unexpected JSON: {body!r:.200}")
        return body


def _is_transient(status_code: int) -> bool:
    return (
        status_code == httpx.codes.TOO_MANY_REQUESTS
        or status_code >= httpx.codes.INTERNAL_SERVER_ERROR
    )


def _error_text(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:200] or response.reason_phrase
    if isinstance(body, dict) and "error" in body:
        error = body["error"]
        # Ollama sends a string, OpenAI-compatible servers an object with a `message`.
        return str(error.get("message", error) if isinstance(error, dict) else error)
    return str(body)[:200]
