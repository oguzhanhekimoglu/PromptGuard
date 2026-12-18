"""Deterministic text assertions (FR-15, FR-16, FR-21, FR-22, NFR-02)."""

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from promptguard.domain.assertions import EvalContext
from promptguard.domain.assertions.text import (
    Contains,
    Equals,
    IContains,
    MaxLength,
    MinLength,
    NotContains,
    Regex,
    StartsWith,
    fold,
)
from promptguard.domain.ports import Completion
from tests.conftest import MakeCtx

pytestmark = pytest.mark.req("FR-15")


def _ctx(text: str) -> EvalContext:
    return EvalContext(Completion(text=text, model="m", latency_ms=1))


class TestEquals:
    def test_passes_on_exact_match_ignoring_surrounding_whitespace(self, make_ctx: MakeCtx) -> None:
        assert Equals(value="yes").evaluate(make_ctx("  yes\n")).passed

    def test_fails_and_explains_mismatch(self, make_ctx: MakeCtx) -> None:
        result = Equals(value="yes").evaluate(make_ctx("no"))

        assert not result.passed
        assert "'yes'" in result.reason
        assert "'no'" in result.reason

    def test_strip_false_is_whitespace_sensitive(self, make_ctx: MakeCtx) -> None:
        assert not Equals(value="yes", strip=False).evaluate(make_ctx(" yes")).passed

    def test_ignore_case(self, make_ctx: MakeCtx) -> None:
        assert Equals(value="YES", ignore_case=True).evaluate(make_ctx("yes")).passed
        assert not Equals(value="YES").evaluate(make_ctx("yes")).passed


class TestContainsFamily:
    def test_contains_is_case_sensitive(self, make_ctx: MakeCtx) -> None:
        assert Contains(value="billing").evaluate(make_ctx('{"c": "billing"}')).passed
        assert not Contains(value="Billing").evaluate(make_ctx("billing")).passed

    def test_icontains_ignores_case(self, make_ctx: MakeCtx) -> None:
        assert IContains(value="BILLING").evaluate(make_ctx("billing issue")).passed
        assert not IContains(value="refund").evaluate(make_ctx("billing")).passed

    @pytest.mark.parametrize(
        ("needle", "haystack"),
        [("İSTANBUL", "istanbul"), ("ışık", "IŞIK"), ("Iğdır", "ığdır"), ("İzmir", "izmir")],
    )
    def test_icontains_handles_turkish_i(
        self, make_ctx: MakeCtx, needle: str, haystack: str
    ) -> None:
        assert IContains(value=needle).evaluate(make_ctx(haystack)).passed

    def test_not_contains(self, make_ctx: MakeCtx) -> None:
        assert NotContains(value="password").evaluate(make_ctx("no secrets here")).passed
        failed = NotContains(value="password").evaluate(make_ctx("the password is x"))
        assert not failed.passed
        assert "forbidden" in failed.reason

    def test_starts_with_ignores_leading_whitespace(self, make_ctx: MakeCtx) -> None:
        assert StartsWith(value="Dear").evaluate(make_ctx("\n Dear user")).passed
        assert not StartsWith(value="Dear").evaluate(make_ctx("Hi")).passed

    def test_empty_needle_is_rejected(self) -> None:
        with pytest.raises(ValidationError):
            Contains(value="")


class TestRegex:
    def test_search_anywhere(self, make_ctx: MakeCtx) -> None:
        result = Regex(pattern=r"\d{3}-\d{4}").evaluate(make_ctx("call 555-1234 now"))

        assert result.passed
        assert "555-1234" in result.reason

    def test_no_match(self, make_ctx: MakeCtx) -> None:
        assert not Regex(pattern=r"^\d+$").evaluate(make_ctx("abc")).passed

    def test_ignore_case(self, make_ctx: MakeCtx) -> None:
        assert Regex(pattern="hello", ignore_case=True).evaluate(make_ctx("HELLO")).passed

    @pytest.mark.req("FR-02")
    def test_invalid_pattern_is_a_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="invalid regular expression"):
            Regex(pattern="(unclosed")


@pytest.mark.req("FR-16")
class TestLength:
    # Boundary value analysis: limit - 1, limit, limit + 1
    @pytest.mark.parametrize(("length", "expected"), [(4, False), (5, True), (6, True)])
    def test_min_length_boundaries(self, make_ctx: MakeCtx, length: int, expected: bool) -> None:
        assert MinLength(value=5).evaluate(make_ctx("x" * length)).passed is expected

    @pytest.mark.parametrize(("length", "expected"), [(4, True), (5, True), (6, False)])
    def test_max_length_boundaries(self, make_ctx: MakeCtx, length: int, expected: bool) -> None:
        assert MaxLength(value=5).evaluate(make_ctx("x" * length)).passed is expected

    def test_length_ignores_surrounding_whitespace(self, make_ctx: MakeCtx) -> None:
        assert MaxLength(value=3).evaluate(make_ctx("  abc  \n")).passed

    def test_negative_limit_is_rejected(self) -> None:
        with pytest.raises(ValidationError):
            MinLength(value=-1)


@pytest.mark.req("FR-21")
def test_not_inverts_result_and_reason(make_ctx: MakeCtx) -> None:
    assertion = Contains.model_validate({"type": "contains", "value": "sorry", "not": True})

    result = assertion.evaluate(make_ctx("I am sorry"))

    assert not result.passed
    assert result.reason.startswith("NOT(")


@pytest.mark.req("FR-22")
def test_result_carries_type_and_reason(make_ctx: MakeCtx) -> None:
    result = Contains(value="a").evaluate(make_ctx("a"))

    assert result.type == "contains"
    assert result.reason


class TestProperties:
    """Invariants that must hold for any input (NFR-02)."""

    @pytest.mark.req("NFR-02")
    @given(st.text(min_size=1))
    def test_text_always_contains_itself(self, text: str) -> None:
        ctx = _ctx(text)
        assert Contains(value=text).evaluate(ctx).passed
        assert IContains(value=text).evaluate(ctx).passed
        assert not NotContains(value=text).evaluate(ctx).passed

    @pytest.mark.req("NFR-02")
    @given(st.text(), st.text(min_size=1))
    def test_evaluation_is_deterministic(self, output: str, needle: str) -> None:
        ctx = _ctx(output)
        assertion = IContains(value=needle)
        assert assertion.evaluate(ctx) == assertion.evaluate(ctx)

    @given(st.text())
    def test_fold_is_idempotent(self, text: str) -> None:
        assert fold(fold(text)) == fold(text)

    @given(st.text(), st.booleans())
    def test_not_contains_is_negation_of_contains(self, text: str, include: bool) -> None:
        needle = "XYZ"
        ctx = _ctx(text + (needle if include else ""))
        assert (
            Contains(value=needle).evaluate(ctx).passed
            != NotContains(value=needle).evaluate(ctx).passed
        )
