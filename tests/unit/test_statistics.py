"""Latency percentiles and token totals per variant (FR-40)."""

from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from promptguard.domain.results import AttemptResult, CaseResult, RunResult, percentile

pytestmark = pytest.mark.req("FR-40")


def _case(name: str, variant: str, *attempts: AttemptResult) -> CaseResult:
    return CaseResult(
        case=name, variant=variant, model="m", prompt="p", pass_threshold=1, attempts=attempts
    )


def _run(*cases: CaseResult) -> RunResult:
    return RunResult(
        promptguard_version="0",
        suite="s",
        started_at=datetime(2026, 1, 1, tzinfo=UTC),
        duration_s=1,
        cases=list(cases),
    )


@pytest.mark.parametrize(
    ("values", "percent", "expected"),
    [
        ([], 50, None),
        ([7], 95, 7),
        ([3, 1, 2], 50, 2),
        ([1, 2, 3, 4], 50, 2),
        (list(range(1, 21)), 95, 19),
        (list(range(1, 22)), 95, 20),
        ([1, 2], 0, 1),
        ([1, 2], 100, 2),
    ],
)
def test_nearest_rank(values: list[float], percent: int, expected: float | None) -> None:
    assert percentile(values, percent) == expected


@given(st.lists(st.floats(0, 1e6), min_size=1), st.integers(0, 100))
def test_percentile_is_an_observed_value(values: list[float], percent: int) -> None:
    result = percentile(values, percent)

    assert result in values
    assert min(values) <= result <= max(values)


def test_attempts_are_aggregated_per_variant() -> None:
    result = _run(
        _case(
            "a",
            "big",
            AttemptResult(index=0, latency_ms=100, prompt_tokens=10, completion_tokens=1),
            AttemptResult(index=1, latency_ms=300, prompt_tokens=10, completion_tokens=2),
        ),
        _case("a", "small", AttemptResult(index=0, latency_ms=5)),
        _case("b", "big", AttemptResult(index=0, error="down")),
    )

    big, small = result.variant_stats()

    assert (big.variant, big.passed, big.total, big.pass_rate) == ("big", 1, 2, 0.5)
    assert (big.p50_latency_ms, big.p95_latency_ms) == (100, 300)
    assert (big.prompt_tokens, big.completion_tokens) == (20, 3)
    assert (small.variant, small.pass_rate, small.p50_latency_ms) == ("small", 1.0, 5)
    assert (small.prompt_tokens, small.completion_tokens) == (None, None)


def test_empty_run_has_no_stats() -> None:
    assert _run().variant_stats() == []
