"""Decide which changes between two runs are more than chance (FR-44, FR-45).

Two questions are asked, each with the test that fits it:

* Did *one case* change? Its repeats are compared with Fisher's exact test.
* Did *a variant* change as a whole? The per-case differences go through a paired permutation test.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from promptguard.domain.results import CaseResult
from promptguard.domain.statistics import fisher_drop_p, holm, repeats_needed, sign_flip_p

Change = Literal[
    "regression", "improvement", "unchanged", "inconclusive", "edited", "error", "new", "removed"
]
Pair = tuple[CaseResult, CaseResult]
"""The same case in the baseline and in the current run."""

_EPSILON = 1e-9
_FAMILIES = 2  # per-case tests and per-variant tests share one false-alarm budget


@dataclass(frozen=True, slots=True)
class VariantDiff:
    """How the mean pass rate of one variant changed over the cases both runs share (FR-45)."""

    variant: str
    change: Change
    cases: int
    baseline_rate: float
    current_rate: float
    p_value: float


def classify(
    delta: float, tolerance: float, p_value: float | None = None, alpha: float | None = None
) -> Change:
    """Name a change of the pass rate; with ``alpha`` it must also be significant."""
    if abs(delta) <= tolerance + _EPSILON:
        return "unchanged"
    if alpha is not None and (p_value is None or p_value > alpha):
        return "inconclusive"
    return "regression" if delta < 0 else "improvement"


def _directed_p_values(drops: list[float], rises: list[float], deltas: list[float]) -> list[float]:
    """Adjust both directions for multiple testing and pick the one that was observed.

    Holm covers the tests within a family. The factor covers the two families (cases and
    variants), so the false-alarm limit holds for the comparison as a whole.
    """
    return [
        min(1.0, _FAMILIES * (drop if delta < 0 else rise))
        for drop, rise, delta in zip(holm(drops), holm(rises), deltas, strict=True)
    ]


def case_p_values(pairs: list[Pair]) -> dict[str, float]:
    """Is the change of a single case more than re-run noise?

    Repeats at temperature 0 are copies of one answer, not evidence, so those cases only take part
    in the per-variant test.
    """
    sampled = _sampled(pairs)
    adjusted = _directed_p_values(
        [fisher_drop_p(old.sample(), new.sample()) for old, new in sampled],
        [fisher_drop_p(new.sample(), old.sample()) for old, new in sampled],
        [float(exact_rate(new) - exact_rate(old)) for old, new in sampled],
    )
    return {new.key: p for (_, new), p in zip(sampled, adjusted, strict=True)}


def variant_diffs(pairs: list[Pair], alpha: float) -> tuple[VariantDiff, ...]:
    """Did a variant get worse over all of its cases together?"""
    by_variant: dict[str, list[Pair]] = {}
    for old, new in pairs:
        by_variant.setdefault(new.variant, []).append((old, new))
    changes = [
        [new - old for old, new in _rates_by_question(group)] for group in by_variant.values()
    ]
    adjusted = _directed_p_values(
        [sign_flip_p(c) for c in changes],
        [sign_flip_p([-d for d in c]) for c in changes],
        [float(sum(c)) for c in changes],
    )
    return tuple(
        _variant_diff(name, group, p_value, alpha)
        for (name, group), p_value in zip(by_variant.items(), adjusted, strict=True)
    )


def _variant_diff(name: str, group: list[Pair], p_value: float, alpha: float) -> VariantDiff:
    rates = _rates_by_question(group)
    before = float(sum(old for old, _ in rates) / len(rates))
    after = float(sum(new for _, new in rates) / len(rates))
    change = classify(after - before, 0.0, p_value, alpha)
    return VariantDiff(name, change, len(group), before, after, p_value)


def _rates_by_question(group: list[Pair]) -> list[tuple[Fraction, Fraction]]:
    """Average a case with its variations: they rise and fall together, so they count once."""
    old = rates_by_question([old for old, _ in group])
    new = rates_by_question([new for _, new in group])
    return [(old[question], new[question]) for question in old]


def rates_by_question(cases: Iterable[CaseResult]) -> dict[str, Fraction]:
    """Mean pass rate of every question over the case itself and its variations."""
    rates: dict[str, list[Fraction]] = {}
    for case in cases:
        rates.setdefault(case.question, []).append(exact_rate(case))
    return {question: sum(r, Fraction()) / len(r) for question, r in rates.items()}


def _sampled(pairs: list[Pair]) -> list[Pair]:
    return [(old, new) for old, new in pairs if not (old.deterministic or new.deterministic)]


def exact_rate(case: CaseResult) -> Fraction:
    """Pass rate of the answers without rounding, so that equal sums compare as equal."""
    passed, total = case.sample()
    return Fraction(passed, max(1, total))


def evidence_warnings(pairs: list[Pair], alpha: float) -> list[str]:
    """Say when the runs are too small to prove anything, instead of silently passing."""
    warnings: list[str] = []
    sampled = _sampled(pairs)
    if len(sampled) < len(pairs):
        warnings.append(
            f"{len(pairs) - len(sampled)} case(s) ran at temperature 0, where repeats are copies; "
            "they only count towards the per-variant result"
        )
    if sampled:
        needed = repeats_needed(alpha / (_FAMILIES * len(sampled)))
        fewest = min(c.sample()[1] for pair in sampled for c in pair)
        if fewest < needed:
            warnings.append(
                f"repeat: {fewest} is too low to prove that a single case got worse; "
                f"use repeat: {needed} or more in both runs"
            )
    if any(len(old.attempts) != len(new.attempts) for old, new in pairs):
        warnings.append(
            "the runs use different repeat counts; per-variant p-values are approximate"
        )
    return warnings
