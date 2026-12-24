"""Tool calling as Ollama and OpenAI-compatible servers write it (FR-58)."""

import json
from collections.abc import Mapping
from typing import Any

from promptguard.domain.ports import GenerationRequest, ToolCall


def offered_tools(request: GenerationRequest) -> dict[str, Any]:
    """The ``tools`` part of a request body; empty if the prompt offers none."""
    if not request.tools:
        return {}
    return {"tools": [{"type": "function", "function": dict(t)} for t in request.tools]}


def read_tool_calls(message: Mapping[str, Any]) -> tuple[ToolCall, ...]:
    """The tools a reply asks for."""
    functions = [call.get("function") or {} for call in message.get("tool_calls") or []]
    return tuple(ToolCall(str(f.get("name")), _arguments(f.get("arguments"))) for f in functions)


def _arguments(value: Any) -> dict[str, Any] | None:
    """Ollama sends an object, OpenAI its JSON text; models may get the text wrong."""
    if isinstance(value, str):
        try:
            value = json.loads(value or "{}")
        except json.JSONDecodeError:
            return None
    return value if isinstance(value, dict) else None
