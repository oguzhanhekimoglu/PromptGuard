"""Group saved runs by suite and compare every pair of them, for the results panel (FR-51)."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import combinations

from promptguard.application.comparator import Comparison, compare
from promptguard.domain.results import RunResult


@dataclass(frozen=True, slots=True)
class SuiteHistory:
    """All runs of one suite, oldest first."""

    suite: str
    runs: tuple[RunResult, ...]
    comparisons: Mapping[tuple[int, int], Comparison]
    """``(earlier, later)`` positions in :attr:`runs` -> how the later run differs."""


def build_history(
    results: Iterable[RunResult], *, alpha: float = 0.05, limit: int = 20
) -> list[SuiteHistory]:
    """Sort runs by time, keep the newest ``limit`` per suite and compare each pair.

    The most recently used suite comes first.

    Raises:
        ValueError: ``limit`` is below 1.
    """
    if limit < 1:
        raise ValueError("limit must be at least 1")
    by_suite: dict[str, list[RunResult]] = {}
    for result in sorted(results, key=lambda r: r.started_at, reverse=True):
        by_suite.setdefault(result.suite, []).append(result)
    return [_suite_history(name, runs[:limit][::-1], alpha) for name, runs in by_suite.items()]


def _suite_history(name: str, runs: list[RunResult], alpha: float) -> SuiteHistory:
    comparisons = {
        (i, j): compare(runs[i], runs[j], alpha=alpha) for i, j in combinations(range(len(runs)), 2)
    }
    return SuiteHistory(name, tuple(runs), comparisons)
