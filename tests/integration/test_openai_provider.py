"""OpenAI-compatible adapter against a mocked HTTP server (FR-39, NFR-31)."""

import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
import respx
from pydantic import ValidationError

from promptguard.domain.models import ProviderConfig
from promptguard.domain.ports import Embedder, GenerationRequest, LLMProvider, Message
from promptguard.errors import ConfigError, ProviderError, ProviderUnavailableError
from promptguard.infrastructure.providers import OpenAICompatibleProvider, create_provider

BASE = "http://llm.test/v1"
KEY = "test-key-123"
REQUEST = GenerationRequest(
    model="m",
    messages=(Message("system", "Be brief."), Message("user", "Hi")),
    options={"temperature": 0, "num_predict": 20, "model": "other", "stream": True},
)
REPLY = {
    "choices": [{"message": {"role": "assistant", "content": "Hello!"}}],
    "usage": {"prompt_tokens": 12, "completion_tokens": 3},
}

pytestmark = pytest.mark.req("FR-39")


@pytest.fixture
def provider() -> Iterator[OpenAICompatibleProvider]:
    with OpenAICompatibleProvider(BASE, api_key=KEY, max_retries=1, sleep=lambda _: None) as p:
        yield p


@respx.mock
def test_generate_translates_request_and_reply(provider: OpenAICompatibleProvider) -> None:
    route = respx.post(f"{BASE}/chat/completions").respond(json=REPLY)

    completion = provider.generate(REQUEST)

    assert (completion.text, completion.prompt_tokens, completion.completion_tokens) == (
        "Hello!",
        12,
        3,
    )
    sent = route.calls.last.request
    assert sent.headers["Authorization"] == f"Bearer {KEY}"
    assert json.loads(sent.content) == {
        "model": "m",  # options can not override the model or enable streaming
        "stream": False,
        "temperature": 0,
        "max_tokens": 20,
        "messages": [
            {"role": "system", "content": "Be brief."},
            {"role": "user", "content": "Hi"},
        ],
    }


@respx.mock
def test_no_key_sends_no_authorization_header() -> None:
    route = respx.post(f"{BASE}/chat/completions").respond(
        json={"choices": [{"message": {"content": None}}]}
    )

    with OpenAICompatibleProvider(BASE) as provider:
        completion = provider.generate(REQUEST)

    assert "Authorization" not in route.calls.last.request.headers
    assert completion.text == ""
    assert completion.prompt_tokens is None


@pytest.mark.parametrize("body", [{}, {"choices": []}, {"choices": [{"message": None}]}])
@respx.mock
def test_malformed_chat_reply(provider: OpenAICompatibleProvider, body: dict[str, Any]) -> None:
    respx.post(f"{BASE}/chat/completions").respond(json=body)

    with pytest.raises(ProviderError, match="Unexpected response from /chat/completions"):
        provider.generate(REQUEST)


@pytest.mark.req("NFR-12")
@respx.mock
def test_rate_limit_is_retried(provider: OpenAICompatibleProvider) -> None:
    respx.post(f"{BASE}/chat/completions").mock(
        side_effect=[httpx.Response(429, json={}), httpx.Response(200, json=REPLY)]
    )

    assert provider.generate(REQUEST).text == "Hello!"


@pytest.mark.req("NFR-31")
@respx.mock
def test_rejected_key_is_reported_without_leaking_it(provider: OpenAICompatibleProvider) -> None:
    route = respx.post(f"{BASE}/chat/completions").respond(
        401, json={"error": {"message": "invalid key", "code": "auth"}}
    )

    with pytest.raises(ProviderError, match=r"HTTP 401\): invalid key") as info:
        provider.generate(REQUEST)

    assert KEY not in str(info.value)
    assert route.call_count == 1


@respx.mock
def test_embeddings_are_returned_in_input_order(provider: OpenAICompatibleProvider) -> None:
    respx.post(f"{BASE}/embeddings").respond(
        json={"data": [{"index": 1, "embedding": [0, 1]}, {"index": 0, "embedding": [1, 0]}]}
    )

    assert provider.embed(["a", "b"], model="e") == [[1.0, 0.0], [0.0, 1.0]]


@pytest.mark.parametrize("body", [{}, {"data": []}, {"data": [{"index": 0}]}])
@respx.mock
def test_malformed_embeddings(provider: OpenAICompatibleProvider, body: dict[str, Any]) -> None:
    respx.post(f"{BASE}/embeddings").respond(json=body)

    with pytest.raises(ProviderError, match="Unexpected response from /embeddings"):
        provider.embed(["a"], model="e")


@respx.mock
def test_check_models_names_missing_models(provider: OpenAICompatibleProvider) -> None:
    respx.get(f"{BASE}/models").respond(json={"data": [{"id": "m"}]})

    provider.check_models(["m"])
    with pytest.raises(ProviderUnavailableError, match="not offered by the server: x") as info:
        provider.check_models(["m", "x"])

    assert info.value.hint == "Available: m"


@respx.mock
def test_check_models_accepts_servers_without_a_model_list(
    provider: OpenAICompatibleProvider,
) -> None:
    respx.get(f"{BASE}/models").respond(404, json={"error": "no such route"})

    provider.check_models(["m"])


@respx.mock
def test_check_models_reports_a_rejected_key(provider: OpenAICompatibleProvider) -> None:
    respx.get(f"{BASE}/models").respond(401, json={"error": "bad key"})

    with pytest.raises(ProviderError, match="HTTP 401"):
        provider.check_models(["m"])


@pytest.mark.req("NFR-31")
class TestApiKey:
    CONFIG = ProviderConfig(type="openai", base_url=BASE, api_key_env="PG_TEST_KEY")

    @respx.mock
    def test_key_is_read_from_the_environment(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PG_TEST_KEY", KEY)
        route = respx.post(f"{BASE}/chat/completions").respond(json=REPLY)

        provider = create_provider(self.CONFIG)
        assert isinstance(provider, OpenAICompatibleProvider)
        assert isinstance(provider, LLMProvider)
        assert isinstance(provider, Embedder)
        with provider:
            provider.generate(REQUEST)

        assert route.calls.last.request.headers["Authorization"] == f"Bearer {KEY}"

    @pytest.mark.parametrize("value", [None, "  "])
    def test_missing_key_explains_what_to_set(
        self, monkeypatch: pytest.MonkeyPatch, value: str | None
    ) -> None:
        monkeypatch.delenv("PG_TEST_KEY", raising=False)
        if value is not None:
            monkeypatch.setenv("PG_TEST_KEY", value)

        with pytest.raises(ConfigError, match="PG_TEST_KEY is not set") as info:
            create_provider(self.CONFIG)

        assert info.value.hint is not None

    def test_a_pasted_key_is_not_a_variable_name(self) -> None:
        with pytest.raises(ValidationError, match="api_key_env"):
            ProviderConfig(type="openai", base_url=BASE, api_key_env="sk-not-a-name")


def test_base_url_is_mandatory() -> None:
    with pytest.raises(ValidationError, match="`base_url` is required"):
        ProviderConfig(type="openai")


def test_api_key_is_rejected_for_other_providers() -> None:
    with pytest.raises(ValidationError, match="only supported for type `openai`"):
        ProviderConfig(type="ollama", api_key_env="X")
