"""Compare a run with a baseline run and classify every case (FR-31, FR-32)."""

from dataclasses import dataclass, field
from typing import Literal

from promptguard.domain.results import CaseResult, RunResult

Change = Literal["regression", "improvement", "unchanged", "new", "removed"]

_EPSILON = 1e-9


@dataclass(frozen=True, slots=True)
class CaseDiff:
    """How one case changed between baseline and current run."""

    key: str
    change: Change
    baseline_rate: float | None
    current_rate: float | None

    @property
    def delta(self) -> float | None:
        """Change of the pass rate (current - baseline), if both exist."""
        if self.baseline_rate is None or self.current_rate is None:
            return None
        return self.current_rate - self.baseline_rate


@dataclass(frozen=True, slots=True)
class Comparison:
    """Result of :func:`compare`."""

    tolerance: float
    diffs: tuple[CaseDiff, ...]
    warnings: tuple[str, ...] = field(default=())

    def of(self, change: Change) -> list[CaseDiff]:
        """All diffs of one kind."""
        return [d for d in self.diffs if d.change == change]

    @property
    def regressions(self) -> list[CaseDiff]:
        """Cases whose pass rate dropped by more than the tolerance."""
        return self.of("regression")

    @property
    def has_regressions(self) -> bool:
        """True when at least one case regressed."""
        return bool(self.regressions)


def _classify(baseline: CaseResult, current: CaseResult, tolerance: float) -> Change:
    drop = baseline.pass_rate - current.pass_rate
    if drop > tolerance + _EPSILON:
        return "regression"
    if -drop > tolerance + _EPSILON:
        return "improvement"
    return "unchanged"


def compare(baseline: RunResult, current: RunResult, *, tolerance: float = 0.0) -> Comparison:
    """Match cases by variant and name, and classify each one.

    Args:
        baseline: The reference run (e.g. from the main branch).
        current: The run to check.
        tolerance: Pass-rate drop that is still acceptable, between 0 and 1. With ``repeat: 3``,
            a tolerance of 0.34 forgives one flaky attempt.

    Raises:
        ValueError: ``tolerance`` is outside ``[0, 1]``.
    """
    if not 0 <= tolerance <= 1:
        raise ValueError("tolerance must be between 0 and 1")

    base = {c.key: c for c in baseline.cases}
    curr = {c.key: c for c in current.cases}
    diffs: list[CaseDiff] = []
    for key, case in curr.items():
        old = base.get(key)
        if old is None:
            diffs.append(CaseDiff(key, "new", None, case.pass_rate))
        else:
            diffs.append(
                CaseDiff(key, _classify(old, case, tolerance), old.pass_rate, case.pass_rate)
            )
    diffs += [CaseDiff(k, "removed", c.pass_rate, None) for k, c in base.items() if k not in curr]
    return Comparison(
        tolerance=tolerance, diffs=tuple(diffs), warnings=tuple(_warnings(baseline, current))
    )


def _warnings(baseline: RunResult, current: RunResult) -> list[str]:
    warnings: list[str] = []
    if baseline.interrupted:
        warnings.append("the baseline run was interrupted; some cases may be missing")
    if current.interrupted:
        warnings.append("the current run was interrupted; missing cases are reported as removed")
    if baseline.promptguard_version != current.promptguard_version:
        warnings.append(
            f"runs were made with different PromptGuard versions "
            f"({baseline.promptguard_version} vs {current.promptguard_version})"
        )
    return warnings
