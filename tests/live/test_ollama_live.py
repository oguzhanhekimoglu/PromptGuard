"""Smoke tests against a real Ollama server. Run with ``uv run pytest -m live``.

Set ``PROMPTGUARD_LIVE_MODEL`` (default ``llama3.2:1b``) and ``PROMPTGUARD_LIVE_EMBED``
(default ``bge-m3``) to choose models; tests are skipped when the server or models are missing.
"""

import os
from collections.abc import Iterator

import pytest

from promptguard.domain.assertions.semantic import cosine_similarity
from promptguard.domain.ports import GenerationRequest, Message
from promptguard.errors import ProviderUnavailableError
from promptguard.infrastructure.providers.ollama import OllamaProvider
from promptguard.infrastructure.providers.openai_compatible import OpenAICompatibleProvider

pytestmark = pytest.mark.live

MODEL = os.environ.get("PROMPTGUARD_LIVE_MODEL", "llama3.2:1b")
EMBED = os.environ.get("PROMPTGUARD_LIVE_EMBED", "bge-m3")
BASE_URL = os.environ.get("PROMPTGUARD_OLLAMA_URL", "http://localhost:11434")


@pytest.fixture(scope="module")
def ollama() -> Iterator[OllamaProvider]:
    provider = OllamaProvider(BASE_URL, max_retries=0, timeout_s=300)
    try:
        provider.check_models([MODEL, EMBED])
    except ProviderUnavailableError as exc:
        provider.close()
        pytest.skip(f"Ollama not ready: {exc.message}")
    yield provider
    provider.close()


@pytest.mark.req("FR-10")
def test_generate(ollama: OllamaProvider) -> None:
    completion = ollama.generate(
        GenerationRequest(
            model=MODEL,
            messages=(Message("user", "Reply with the single word: pong"),),
            options={"temperature": 0, "seed": 1},
        )
    )

    # Smoke test of the integration, not of model quality: small models may ignore the prompt.
    assert completion.text.strip()
    assert completion.model == MODEL
    assert completion.latency_ms > 0
    assert completion.completion_tokens


@pytest.mark.req("FR-19")
def test_embeddings_rank_paraphrase_higher(ollama: OllamaProvider) -> None:
    refund, paraphrase, unrelated = ollama.embed(
        ["I want a refund", "Please give my money back", "The weather is sunny"], model=EMBED
    )

    assert cosine_similarity(refund, paraphrase) > cosine_similarity(refund, unrelated)


@pytest.mark.req("FR-39")
def test_openai_compatible_endpoint(ollama: OllamaProvider) -> None:
    """Ollama also speaks the OpenAI protocol, so it doubles as a real server for that adapter."""
    with OpenAICompatibleProvider(f"{ollama.base_url}/v1", max_retries=0, timeout_s=300) as server:
        server.check_models([MODEL])
        completion = server.generate(
            GenerationRequest(
                model=MODEL,
                messages=(Message("user", "Say hello."),),
                options={"temperature": 0, "num_predict": 20},
            )
        )
        (vector,) = server.embed(["hello"], model=EMBED)

    assert completion.text.strip()
    assert completion.prompt_tokens
    assert vector
