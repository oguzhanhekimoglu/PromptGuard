"""Assertion registry and extension mechanism (FR-23)."""

from typing import Literal

import pytest

from promptguard.domain.assertions import (
    Assertion,
    EvalContext,
    Verdict,
    register,
    registered_types,
)
from promptguard.domain.assertions.text import Contains

BUILT_IN = {
    "equals",
    "contains",
    "icontains",
    "not_contains",
    "starts_with",
    "regex",
    "min_length",
    "max_length",
    "is_json",
    "json_schema",
    "latency",
    "similar",
    "judge",
}


@pytest.mark.req("FR-23")
def test_all_built_in_types_registered() -> None:
    assert set(registered_types()) >= BUILT_IN


@pytest.mark.req("FR-23")
def test_registering_same_class_twice_is_idempotent() -> None:
    assert register(Contains) is Contains


@pytest.mark.req("FR-23")
def test_name_clash_is_rejected() -> None:
    class Impostor(Assertion):
        type: Literal["contains"] = "contains"

        def check(self, ctx: EvalContext) -> Verdict:
            return Verdict(True, "")

    with pytest.raises(ValueError, match="already registered"):
        register(Impostor)


@pytest.mark.req("FR-23")
def test_type_field_is_required() -> None:
    class Nameless(Assertion):
        def check(self, ctx: EvalContext) -> Verdict:
            return Verdict(True, "")

    with pytest.raises(TypeError, match="default string `type`"):
        register(Nameless)


def test_registered_types_is_a_copy() -> None:
    view = dict(registered_types())
    view.clear()

    assert registered_types()
