"""Shared test fixtures."""

from collections.abc import Callable, Mapping
from typing import Any

import pytest

from promptguard.domain.assertions import EvalContext, Services
from promptguard.domain.ports import Completion

MakeCtx = Callable[..., EvalContext]


@pytest.fixture
def make_ctx() -> MakeCtx:
    """Build an :class:`EvalContext` around a fake completion."""

    def _make(
        text: str,
        *,
        latency_ms: float = 10.0,
        variables: Mapping[str, Any] | None = None,
        services: Services | None = None,
    ) -> EvalContext:
        return EvalContext(
            completion=Completion(text=text, model="test-model", latency_ms=latency_ms),
            variables=variables or {},
            services=services or Services(),
        )

    return _make


MINIMAL_SUITE = """
version: 1
defaults:
  model: llama3.1:8b
prompts:
  greet:
    system: You are terse.
    user: "Say hello to {{ name }}."
tests:
  - name: greets by name
    prompt: greet
    vars: { name: Ada }
    assert:
      - type: contains
        value: Ada
"""


@pytest.fixture
def minimal_suite_yaml() -> str:
    """A small valid suite."""
    return MINIMAL_SUITE
