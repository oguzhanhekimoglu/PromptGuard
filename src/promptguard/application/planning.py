"""How many repeats does a suite need? (FR-59).

``--alpha`` keeps false alarms rare, but a run that is too small will also miss real regressions.
This module answers the question before any model is called: with this many cases and repeats, how
large must a drop be to be proven four times out of five?
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from statistics import NormalDist

from promptguard.domain.statistics import fisher_drop_p

POWER = 0.8
"""Wanted chance of proving a drop that is really there; the usual convention."""

_FAMILIES = 2  # as in `significance`: cases and variants share one false-alarm budget


@dataclass(frozen=True, slots=True)
class PlanRow:
    """What one choice of ``repeat`` can prove."""

    repeat: int
    calls: int
    """Requests to the tested models."""
    case_drop: float | None
    """Smallest provable fall of a single case's pass rate; None if even a total loss is missed."""
    variant_drop: float | None
    """Smallest provable fall that hits all cases of a variant alike."""


def plan(
    questions: int,
    variants: int,
    repeats: Sequence[int],
    *,
    baseline_rate: float = 0.9,
    alpha: float = 0.05,
    copies: int = 1,
) -> list[PlanRow]:
    """Evaluate every value of ``repeats``.

    Args:
        questions: Test cases, not counting variations.
        variants: Variants that are compared at the same time.
        repeats: Values of ``repeat`` to evaluate, the same in both runs.
        baseline_rate: Pass rate before the change.
        alpha: As given to ``--alpha``.
        copies: Versions of each question, 1 without ``vary``.
    """
    cases = questions * variants * copies
    case_limit = alpha / (_FAMILIES * cases)
    variant_limit = alpha / (_FAMILIES * variants)
    return [
        PlanRow(
            repeat=repeat,
            calls=cases * repeat,
            case_drop=_smallest_drop(
                baseline_rate, partial(case_power, baseline_rate, repeat=repeat, p_limit=case_limit)
            ),
            variant_drop=_smallest_drop(
                baseline_rate,
                partial(
                    variant_power,
                    baseline_rate,
                    questions=questions,
                    repeat=repeat * copies,
                    p_limit=variant_limit,
                ),
            ),
        )
        for repeat in repeats
    ]


def case_power(before: float, after: float, repeat: int, p_limit: float) -> float:
    """Chance that Fisher's test proves a fall from ``before`` to ``after``; exact."""
    passed_before = _binomial(repeat, before)
    passed_after = _binomial(repeat, after)
    power, most, below = 0.0, -1, 0.0
    # The more passes in the baseline, the more passes in the current run are still a proven drop.
    for passed, chance in enumerate(passed_before):
        while most < passed and _is_proven(passed, most + 1, repeat, p_limit):
            most += 1
            below += passed_after[most]
        power += chance * below
    return power


def _is_proven(before: int, after: int, repeat: int, p_limit: float) -> bool:
    return fisher_drop_p((before, repeat), (after, repeat)) <= p_limit


def _binomial(n: int, rate: float) -> list[float]:
    return [math.comb(n, k) * rate**k * (1 - rate) ** (n - k) for k in range(n + 1)]


def variant_power(
    before: float, after: float, questions: int, repeat: int, p_limit: float
) -> float:
    """Chance that the paired test proves an equal fall in every question; approximate.

    The permutation test is close to a z-test on the mean difference. With few questions it cannot
    reach a small p-value at all, whatever the data.
    """
    if 0.5**questions > p_limit:
        return 0.0
    variance = (before * (1 - before) + after * (1 - after)) / (repeat * questions)
    if variance == 0:
        return float(after < before)
    normal = NormalDist()
    return normal.cdf((before - after) / math.sqrt(variance) + normal.inv_cdf(p_limit))


def _smallest_drop(before: float, power_at: Callable[[float], float]) -> float | None:
    """Search in steps of one point; larger drops are always easier to prove."""
    points = round(before * 100)
    low, high = 1, points
    if points < 1 or power_at(0.0) < POWER:
        return None
    while low < high:
        middle = (low + high) // 2
        if power_at(max(0.0, before - middle / 100)) >= POWER:
            high = middle
        else:
            low = middle + 1
    return low / 100
