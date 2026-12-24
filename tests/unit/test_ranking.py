"""Ranking the variants of one run (FR-52)."""

import random
from datetime import UTC, datetime

import pytest

from promptguard.application.ranking import rank
from promptguard.domain.results import AssertionResult, AttemptResult, CaseResult, RunResult

pytestmark = pytest.mark.req("FR-52")


def _case(variant: str, name: str, passed: int, total: int = 5) -> CaseResult:
    return CaseResult(
        case=name,
        variant=variant,
        model=variant,
        prompt="p",
        pass_threshold=1,
        attempts=tuple(
            AttemptResult(
                index=i, assertions=(AssertionResult(type="x", passed=i < passed, reason=""),)
            )
            for i in range(total)
        ),
    )


def _run(table: dict[str, list[int]]) -> RunResult:
    return RunResult(
        promptguard_version="1",
        suite="s",
        started_at=datetime(2026, 12, 24, tzinfo=UTC),
        duration_s=1,
        cases=[_case(v, f"c{i}", n) for v, row in table.items() for i, n in enumerate(row)],
    )


def test_orders_variants_and_marks_only_proven_gaps() -> None:
    ranking = rank(_run({"weak": [0] * 10, "good": [5] * 10, "close": [5] * 9 + [4]}))

    assert [(v.variant, v.rate, v.behind) for v in ranking.variants] == [
        ("good", 1.0, False),
        ("close", 0.98, False),
        ("weak", 0.0, True),
    ]
    assert ranking.cases == 10
    assert ranking.alpha == 0.05


def test_p_values_are_two_sided_and_corrected_for_all_pairs() -> None:
    ranking = rank(_run({"a": [5] * 10, "b": [5] * 9 + [4], "c": [0] * 10}))

    exact = 2 / 2**10  # every one of ten cases moved the same way, in either direction
    assert ranking.variants[0].p_value is None
    assert ranking.p_values[frozenset("ac")] == pytest.approx(3 * exact)
    assert ranking.p_values[frozenset("bc")] == pytest.approx(3 * exact)
    assert ranking.p_values[frozenset("ab")] == 1.0
    assert ranking.variants[1].p_value == ranking.p_values[frozenset("ab")]


def test_alpha_is_inclusive() -> None:
    run = _run({"a": [5] * 6, "b": [0] * 6})  # p = 2 / 2**6

    assert rank(run, alpha=2 / 2**6).variants[1].behind
    assert not rank(run, alpha=0.031).variants[1].behind


def test_only_shared_cases_count() -> None:
    run = _run({"a": [5, 5, 0], "b": [5, 0]})

    ranking = rank(run)

    assert ranking.cases == 2
    assert [v.rate for v in ranking.variants] == [1.0, 0.5]


def test_can_be_limited_to_some_variants() -> None:
    ranking = rank(_run({"a": [5], "b": [4], "c": [3]}), variants=["c", "a"])

    assert [v.variant for v in ranking.variants] == ["a", "c"]
    assert set(ranking.p_values) == {frozenset("ac")}


@pytest.mark.parametrize(
    ("table", "variants", "message"),
    [
        ({"a": [5]}, None, "^need at least two variants to rank$"),
        ({"a": [5], "b": [5]}, ["a", "z", "x"], "^not in this run: x, z$"),
    ],
)
def test_rejects_unusable_input(
    table: dict[str, list[int]], variants: list[str] | None, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        rank(_run(table), variants=variants)


def test_rejects_variants_without_a_shared_case() -> None:
    run = _run({"a": [5]})
    run.cases.append(_case("b", "other", 5))

    with pytest.raises(ValueError, match=r"^the variants have no answered test case in common$"):
        rank(run)


def test_equal_models_are_rarely_called_different() -> None:
    rng = random.Random(3)  # noqa: S311 - simulation, not cryptography
    false_alarms = 0
    for _ in range(200):
        difficulty = [rng.random() for _ in range(12)]
        table = {v: [sum(rng.random() < p for _ in range(5)) for p in difficulty] for v in "abcd"}
        false_alarms += any(p <= 0.05 for p in rank(_run(table)).p_values.values())

    assert false_alarms / 200 <= 0.08  # limit 5 %, plus room for 200 trials
