"""How many repeats are enough? (FR-59)."""

import random
from fractions import Fraction

import pytest

from promptguard.application.planning import POWER, case_power, plan, variant_power
from promptguard.domain.statistics import fisher_drop_p, sign_flip_p

pytestmark = pytest.mark.req("FR-59")


def test_case_power_equals_counting_every_outcome() -> None:
    before, after, repeat, limit = Fraction(9, 10), Fraction(3, 10), 8, 0.01

    def chance(k: int, rate: Fraction) -> Fraction:
        ways = 1
        for i in range(k):
            ways = ways * (repeat - i) // (i + 1)
        return ways * rate**k * (1 - rate) ** (repeat - k)

    expected = sum(
        chance(b, before) * chance(a, after)
        for b in range(repeat + 1)
        for a in range(repeat + 1)
        if fisher_drop_p((b, repeat), (a, repeat)) <= limit
    )
    assert case_power(0.9, 0.3, repeat, limit) == pytest.approx(float(expected))


@pytest.mark.parametrize("drop", [0.06, 0.1, 0.15])
def test_variant_power_is_close_to_simulation(drop: float) -> None:
    questions, repeat, limit, trials = 20, 10, 0.025, 400
    rng = random.Random(7)  # noqa: S311 - simulation

    def rate(p: float) -> Fraction:
        return Fraction(sum(rng.random() < p for _ in range(repeat)), repeat)

    proven = sum(
        sign_flip_p([rate(0.9 - drop) - rate(0.9) for _ in range(questions)]) <= limit
        for _ in range(trials)
    )
    assert variant_power(0.9, 0.9 - drop, questions, repeat, limit) == pytest.approx(
        proven / trials, abs=0.1
    )


def test_too_few_questions_prove_nothing_about_a_variant() -> None:
    assert variant_power(0.9, 0.0, 4, 100, 0.025) == 0
    assert variant_power(1.0, 0.0, 6, 1, 0.025) == 1


def test_plan_counts_requests_and_finds_the_smallest_drop() -> None:
    few, many = plan(10, 2, [5, 40], baseline_rate=0.9, alpha=0.05, copies=3)

    assert (few.repeat, few.calls, many.calls) == (5, 300, 2400)
    assert few.case_drop is None
    assert many.case_drop is not None
    assert many.variant_drop is not None
    assert few.variant_drop is not None
    assert many.variant_drop < few.variant_drop
    limit = 0.05 / (2 * 60)
    assert case_power(0.9, 0.9 - many.case_drop, 40, limit) >= POWER
    assert case_power(0.9, 0.91 - many.case_drop, 40, limit) < POWER


def test_nothing_can_be_proven_about_a_suite_that_already_fails() -> None:
    [row] = plan(10, 1, [40], baseline_rate=0.001)

    assert (row.case_drop, row.variant_drop) == (None, None)
