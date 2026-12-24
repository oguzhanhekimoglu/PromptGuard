"""How much quality is lost when users type carelessly? (FR-54)."""

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction

from promptguard.application.significance import exact_rate
from promptguard.domain.results import CaseResult, RunResult
from promptguard.domain.statistics import holm, sign_flip_p


@dataclass(frozen=True, slots=True)
class Robustness:
    """One variant on inputs rewritten in one way, against the same inputs as written."""

    variant: str
    variation: str
    cases: int
    original_rate: float
    varied_rate: float
    p_value: float
    """Could a drop this large be chance? Adjusted for all rows of the run."""


def robustness(result: RunResult) -> list[Robustness]:
    """Compare every variation with its original case; empty if the run has no variations."""
    groups = _pairs(result)
    p_values = holm(
        [sign_flip_p([exact_rate(b) - exact_rate(a) for a, b in g]) for g in groups.values()]
    )
    return [
        Robustness(
            variant=variant,
            variation=variation,
            cases=len(pairs),
            original_rate=_mean([a for a, _ in pairs]),
            varied_rate=_mean([b for _, b in pairs]),
            p_value=p_value,
        )
        for ((variant, variation), pairs), p_value in zip(groups.items(), p_values, strict=True)
    ]


def _pairs(result: RunResult) -> dict[tuple[str, str], list[tuple[CaseResult, CaseResult]]]:
    """``(variant, variation)`` -> each original case next to its rewritten copy."""
    originals = {(c.variant, c.case): c for c in result.cases if c.variation is None}
    groups: dict[tuple[str, str], list[tuple[CaseResult, CaseResult]]] = {}
    for case in result.cases:
        original = originals.get((case.variant, case.question))
        if case.variation is None or original is None:
            continue
        if case.measured_rate is not None and original.measured_rate is not None:
            groups.setdefault((case.variant, case.variation), []).append((original, case))
    return groups


def _mean(cases: Sequence[CaseResult]) -> float:
    return float(sum((exact_rate(c) for c in cases), Fraction()) / len(cases))
