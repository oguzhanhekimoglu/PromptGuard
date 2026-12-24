"""Rank the variants of one run and say which differences are more than chance (FR-52)."""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations

from promptguard.application.significance import rates_by_question
from promptguard.domain.results import CaseResult, RunResult
from promptguard.domain.statistics import holm, sign_flip_p


@dataclass(frozen=True, slots=True)
class RankedVariant:
    """One variant and how it compares with the best one."""

    variant: str
    rate: float
    """Mean pass rate over the shared cases."""
    p_value: float | None
    """Adjusted p-value of the difference to the best variant; ``None`` for the best itself."""
    behind: bool
    """True if it is significantly worse than the best variant."""


@dataclass(frozen=True, slots=True)
class Ranking:
    """Variants from best to worst, with the p-value of every pair."""

    alpha: float
    cases: int
    variants: tuple[RankedVariant, ...]
    p_values: Mapping[frozenset[str], float]
    unanswered: int = 0
    """Attempts left out because they ended in an error (FR-62)."""


def rank(
    result: RunResult, *, alpha: float = 0.05, variants: Collection[str] | None = None
) -> Ranking:
    """Compare the variants of ``result`` pairwise on the cases all of them ran.

    Every pair gets a two-sided paired permutation test, and Holm's correction covers all pairs.
    That includes the pairs with the best variant, which was only picked after seeing the data.

    Args:
        result: The run to analyse.
        alpha: Accepted chance of calling any two equally good variants different.
        variants: Only compare these; default is every variant of the run.

    Raises:
        ValueError: Fewer than two variants, an unknown variant, or no shared case.
    """
    table = _cases_by_variant(result, variants)
    shared = set.intersection(*(set(cases) for cases in table.values()))
    if not shared:
        raise ValueError("the variants have no answered test case in common")
    questions = {
        name: rates_by_question(cases[c] for c in sorted(shared)) for name, cases in table.items()
    }
    rates = {name: sum(q.values()) / len(q) for name, q in questions.items()}
    pairs = list(combinations(table, 2))
    adjusted = holm([_two_sided_p(questions[a], questions[b]) for a, b in pairs])
    p_values = {frozenset(pair): p for pair, p in zip(pairs, adjusted, strict=True)}
    order = sorted(table, key=lambda name: rates[name], reverse=True)
    ranked = [RankedVariant(order[0], float(rates[order[0]]), None, behind=False)]
    for name in order[1:]:
        p_value = p_values[frozenset((order[0], name))]
        ranked.append(RankedVariant(name, float(rates[name]), p_value, behind=p_value <= alpha))
    return Ranking(alpha, len(shared), tuple(ranked), p_values, _unanswered(result, table))


def _unanswered(result: RunResult, variants: Collection[str]) -> int:
    return sum(c.unanswered for c in result.cases if c.variant in variants)


def _cases_by_variant(
    result: RunResult, variants: Collection[str] | None
) -> dict[str, dict[str, CaseResult]]:
    table: dict[str, dict[str, CaseResult]] = {}
    for case in result.cases:
        if not variants or case.variant in variants:
            answered = table.setdefault(case.variant, {})
            if case.measured_rate is not None:
                answered[case.case] = case
    unknown = sorted(set(variants or ()) - set(table))
    if unknown:
        raise ValueError(f"not in this run: {', '.join(unknown)}")
    if len(table) < 2:  # noqa: PLR2004
        raise ValueError("need at least two variants to rank")
    return table


def _two_sided_p(first: Mapping[str, Fraction], second: Mapping[str, Fraction]) -> float:
    changes = [second[question] - rate for question, rate in first.items()]
    return min(1.0, 2 * min(sign_flip_p(changes), sign_flip_p([-d for d in changes])))
