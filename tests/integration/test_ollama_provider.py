"""Ollama adapter against a mocked HTTP server (FR-10..FR-13, NFR-12)."""

from collections.abc import Iterator
from typing import ClassVar

import httpx
import pytest
import respx

from promptguard.domain.models import ProviderConfig
from promptguard.domain.ports import Embedder, GenerationRequest, LLMProvider, Message
from promptguard.errors import ProviderError, ProviderUnavailableError
from promptguard.infrastructure.providers import FakeProvider, OllamaProvider, create_provider
from promptguard.infrastructure.providers.ollama import normalise_model_name

BASE = "http://ollama.test"
REQUEST = GenerationRequest(
    model="llama3.1:8b",
    messages=(Message("system", "Be brief."), Message("user", "Hi")),
    options={"temperature": 0, "seed": 42},
)
CHAT_REPLY = {
    "model": "llama3.1:8b",
    "message": {"role": "assistant", "content": "Hello!"},
    "done": True,
    "prompt_eval_count": 12,
    "eval_count": 3,
}


@pytest.fixture
def sleeps() -> list[float]:
    return []


@pytest.fixture
def provider(sleeps: list[float]) -> Iterator[OllamaProvider]:
    with OllamaProvider(BASE, max_retries=3, backoff_s=0.5, sleep=sleeps.append) as p:
        yield p


@pytest.mark.req("FR-10")
@respx.mock
def test_generate_sends_chat_request_and_parses_reply(provider: OllamaProvider) -> None:
    route = respx.post(f"{BASE}/api/chat").mock(return_value=httpx.Response(200, json=CHAT_REPLY))

    completion = provider.generate(REQUEST)

    assert completion.text == "Hello!"
    assert completion.prompt_tokens == 12
    assert completion.completion_tokens == 3
    assert completion.latency_ms >= 0
    sent = route.calls.last.request
    body = httpx.Response(200, content=sent.content).json()
    assert body["model"] == "llama3.1:8b"
    assert body["stream"] is False
    assert body["messages"] == [
        {"role": "system", "content": "Be brief."},
        {"role": "user", "content": "Hi"},
    ]


@pytest.mark.req("FR-11")
@respx.mock
def test_generate_forwards_model_options(provider: OllamaProvider) -> None:
    route = respx.post(f"{BASE}/api/chat").mock(return_value=httpx.Response(200, json=CHAT_REPLY))

    provider.generate(REQUEST)

    body = httpx.Response(200, content=route.calls.last.request.content).json()
    assert body["options"] == {"temperature": 0, "seed": 42}


@pytest.mark.req("FR-12")
@pytest.mark.req("NFR-12")
@respx.mock
def test_retries_transient_failures_with_exponential_backoff(
    provider: OllamaProvider, sleeps: list[float]
) -> None:
    respx.post(f"{BASE}/api/chat").mock(
        side_effect=[
            httpx.ConnectError("refused"),
            httpx.Response(503, json={"error": "loading model"}),
            httpx.ReadTimeout("slow"),
            httpx.Response(200, json=CHAT_REPLY),
        ]
    )

    assert provider.generate(REQUEST).text == "Hello!"
    assert sleeps == [0.5, 1.0, 2.0]


@pytest.mark.req("FR-12")
@respx.mock
def test_gives_up_after_max_retries(provider: OllamaProvider, sleeps: list[float]) -> None:
    route = respx.post(f"{BASE}/api/chat").mock(return_value=httpx.Response(500, text="boom"))

    with pytest.raises(ProviderUnavailableError, match=r"after 4 attempt\(s\): HTTP 500: boom"):
        provider.generate(REQUEST)

    assert route.call_count == 4
    assert len(sleeps) == 3


@pytest.mark.req("FR-12")
@respx.mock
def test_client_errors_are_not_retried(provider: OllamaProvider) -> None:
    route = respx.post(f"{BASE}/api/chat").mock(
        return_value=httpx.Response(404, json={"error": "model 'x' not found"})
    )

    with pytest.raises(ProviderError, match=r"HTTP 404.*model 'x' not found"):
        provider.generate(REQUEST)

    assert route.call_count == 1


@respx.mock
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, json={"unexpected": True}),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json=["a", "list"]),
    ],
)
def test_malformed_responses_raise_provider_error(
    provider: OllamaProvider, response: httpx.Response
) -> None:
    respx.post(f"{BASE}/api/chat").mock(return_value=response)

    with pytest.raises(ProviderError, match="Ollama"):
        provider.generate(REQUEST)


@pytest.mark.req("FR-19")
@respx.mock
def test_embed(provider: OllamaProvider) -> None:
    route = respx.post(f"{BASE}/api/embed").mock(
        return_value=httpx.Response(200, json={"embeddings": [[0.1, 0.2], [0.3, 0.4]]})
    )

    vectors = provider.embed(["a", "b"], model="bge-m3")

    assert vectors == [[0.1, 0.2], [0.3, 0.4]]
    body = httpx.Response(200, content=route.calls.last.request.content).json()
    assert body == {"model": "bge-m3", "input": ["a", "b"]}


@respx.mock
def test_embed_rejects_wrong_count(provider: OllamaProvider) -> None:
    respx.post(f"{BASE}/api/embed").mock(
        return_value=httpx.Response(200, json={"embeddings": [[0.1]]})
    )

    with pytest.raises(ProviderError, match="/api/embed"):
        provider.embed(["a", "b"], model="bge-m3")


@pytest.mark.req("FR-13")
class TestCheckModels:
    TAGS: ClassVar[dict[str, list[dict[str, str]]]] = {
        "models": [{"name": "llama3.1:8b"}, {"name": "bge-m3:latest"}]
    }

    @respx.mock
    def test_all_installed(self, provider: OllamaProvider) -> None:
        respx.get(f"{BASE}/api/tags").mock(return_value=httpx.Response(200, json=self.TAGS))

        provider.check_models(["llama3.1:8b", "bge-m3"])

    @respx.mock
    def test_missing_models_suggest_pull(self, provider: OllamaProvider) -> None:
        respx.get(f"{BASE}/api/tags").mock(return_value=httpx.Response(200, json=self.TAGS))

        with pytest.raises(ProviderUnavailableError, match=r"qwen2\.5:14b") as info:
            provider.check_models(["llama3.1:8b", "qwen2.5:14b"])

        assert info.value.hint == "Install them with: ollama pull qwen2.5:14b"

    @respx.mock
    def test_server_down(self, provider: OllamaProvider) -> None:
        respx.get(f"{BASE}/api/tags").mock(side_effect=httpx.ConnectError("refused"))

        with pytest.raises(ProviderUnavailableError, match="Cannot reach Ollama") as info:
            provider.check_models(["llama3.1:8b"])

        assert info.value.hint is not None
        assert "ollama serve" in info.value.hint


@pytest.mark.parametrize(
    ("name", "expected"),
    [("bge-m3", "bge-m3:latest"), ("llama3.1:8b", "llama3.1:8b"), ("x:latest", "x:latest")],
)
def test_normalise_model_name(name: str, expected: str) -> None:
    assert normalise_model_name(name) == expected


@pytest.mark.req("FR-14")
def test_adapters_implement_the_ports() -> None:
    for adapter in (OllamaProvider(BASE), FakeProvider()):
        assert isinstance(adapter, LLMProvider)
        assert isinstance(adapter, Embedder)


@pytest.mark.req("FR-14")
def test_factory_builds_configured_provider() -> None:
    ollama = create_provider(ProviderConfig(base_url=BASE, max_retries=1))
    fake = create_provider(ProviderConfig(type="fake", responses={"Hi": "Hello"}))

    assert isinstance(ollama, OllamaProvider)
    assert ollama.base_url == BASE
    assert ollama.max_retries == 1
    assert isinstance(fake, FakeProvider)
    assert fake.generate(REQUEST).text == "Hello"
