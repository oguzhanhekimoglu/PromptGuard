"""Tool calling over HTTP: what is sent, what is read back, and the cache (FR-58)."""

import json
from pathlib import Path
from typing import Any

import pytest
import respx

from promptguard.domain.ports import Completion, GenerationRequest, Message, ToolCall
from promptguard.infrastructure.providers import CachingProvider, FakeProvider, OllamaProvider
from promptguard.infrastructure.providers.openai_compatible import OpenAICompatibleProvider

pytestmark = pytest.mark.req("FR-58")

BASE = "http://llm.test"
TOOL = {"name": "find", "description": "Finds.", "parameters": {"type": "object"}}
REQUEST = GenerationRequest("m", (Message("user", "Hi"),), tools=(TOOL,))
SENT = [{"type": "function", "function": TOOL}]


def _message(*arguments: Any) -> dict[str, Any]:
    """A reply without text, as some servers send it."""
    return {"tool_calls": [{"function": {"name": "find", "arguments": a}} for a in arguments]}


@respx.mock
def test_ollama() -> None:
    route = respx.post(f"{BASE}/api/chat").respond(json={"message": _message({"id": 17})})

    with OllamaProvider(BASE) as provider:
        reply = provider.generate(REQUEST)

    assert json.loads(route.calls.last.request.content)["tools"] == SENT
    assert (reply.text, reply.tool_calls) == ("", (ToolCall("find", {"id": 17}),))


@respx.mock
def test_openai_sends_arguments_as_text_which_may_be_broken() -> None:
    message = _message('{"id": 17}', "", '{"id": ', "[1]")
    route = respx.post(f"{BASE}/chat/completions").respond(json={"choices": [{"message": message}]})

    with OpenAICompatibleProvider(BASE) as provider:
        reply = provider.generate(REQUEST)

    assert json.loads(route.calls.last.request.content)["tools"] == SENT
    assert [c.arguments for c in reply.tool_calls] == [{"id": 17}, {}, None, None]


@respx.mock
def test_nothing_is_sent_without_tools() -> None:
    route = respx.post(f"{BASE}/api/chat").respond(json={"message": {"content": "x"}})

    with OllamaProvider(BASE) as provider:
        reply = provider.generate(GenerationRequest("m", REQUEST.messages))

    assert "tools" not in json.loads(route.calls.last.request.content)
    assert reply.tool_calls == ()


class ToolLLM(FakeProvider):
    def generate(self, request: GenerationRequest) -> Completion:
        self.requests.append(request)
        return Completion("", "m", 1, tool_calls=(ToolCall("find", {"id": 17}),))


def test_calls_survive_the_cache_and_tools_are_part_of_the_key(tmp_path: Path) -> None:
    inner = ToolLLM()
    cache = CachingProvider(inner, tmp_path, namespace="a")

    first, second = cache.generate(REQUEST), cache.generate(REQUEST)
    cache.generate(GenerationRequest("m", REQUEST.messages))

    assert first == second
    assert len(inner.requests) == 2
