"""Compare a run with a baseline run and classify every case (FR-31, FR-32, FR-44, FR-61, FR-62)."""

from dataclasses import dataclass, field

from promptguard.application.significance import (
    Change,
    Pair,
    VariantDiff,
    case_p_values,
    classify,
    evidence_warnings,
    variant_diffs,
)
from promptguard.domain.fingerprint import edited_parts
from promptguard.domain.results import CaseResult, RunResult


@dataclass(frozen=True, slots=True)
class CaseDiff:
    """How one case changed between baseline and current run."""

    key: str
    change: Change
    baseline_rate: float | None
    current_rate: float | None
    p_value: float | None = None
    """Adjusted for multiple testing; ``None`` if not tested."""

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
    alpha: float | None = None
    variants: tuple[VariantDiff, ...] = field(default=())

    def of(self, change: Change) -> list[CaseDiff]:
        """All diffs of one kind."""
        return [d for d in self.diffs if d.change == change]

    @property
    def regressions(self) -> list[CaseDiff]:
        """Cases that dropped by more than the tolerance (and significantly, if tested)."""
        return self.of("regression")

    @property
    def variant_regressions(self) -> list[VariantDiff]:
        """Variants that got significantly worse as a whole."""
        return [v for v in self.variants if v.change == "regression"]

    @property
    def has_regressions(self) -> bool:
        """True when at least one case or variant regressed."""
        return bool(self.regressions or self.variant_regressions)


def compare(
    baseline: RunResult, current: RunResult, *, tolerance: float = 0.0, alpha: float | None = None
) -> Comparison:
    """Match cases by variant and name, and classify each one.

    A case whose inputs or checks were edited is reported as such and left out of the verdict: its
    pass rate changed its meaning. So is a case without a single answer. Other failed requests are
    left out one by one, because a busy server does not make a model worse.

    Args:
        baseline: The reference run (e.g. from the main branch).
        current: The run to check.
        tolerance: Pass-rate drop that is still acceptable, between 0 and 1. With ``repeat: 3``,
            a tolerance of 0.34 forgives one flaky attempt.
        alpha: If given, only statistically significant changes count: when nothing really
            changed, the chance of reporting any regression is at most ``alpha`` (FR-44).

    Raises:
        ValueError: ``tolerance`` is outside ``[0, 1]`` or ``alpha`` outside ``(0, 1)``.
    """
    _check_limits(tolerance, alpha)
    base = {c.key: c for c in baseline.cases}
    curr = {c.key: c for c in current.cases}
    matched: list[Pair] = [(base[key], case) for key, case in curr.items() if key in base]
    pairs = [pair for pair in matched if _comparable(*pair)]
    p_values = case_p_values(pairs) if alpha is not None else {}
    diffs = [
        _diff(base.get(c.key), c, tolerance, p_values.get(c.key), alpha) for c in curr.values()
    ]
    diffs += _removed(base, curr)
    warnings = [*_warnings(baseline, current), *_edit_warnings(matched), *_error_warnings(matched)]
    if alpha is None:
        return Comparison(tolerance, tuple(diffs), tuple(warnings))
    return Comparison(
        tolerance=tolerance,
        diffs=tuple(diffs),
        warnings=(*warnings, *evidence_warnings(pairs, alpha)),
        alpha=alpha,
        variants=variant_diffs(pairs, alpha),
    )


def _check_limits(tolerance: float, alpha: float | None) -> None:
    if not 0 <= tolerance <= 1:
        raise ValueError("tolerance must be between 0 and 1")
    if alpha is not None and not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")


def _diff(
    old: CaseResult | None,
    case: CaseResult,
    tolerance: float,
    p_value: float | None,
    alpha: float | None,
) -> CaseDiff:
    if old is None:
        return CaseDiff(case.key, "new", None, case.pass_rate)
    if edited_parts(old.fingerprint, case.fingerprint):
        return CaseDiff(case.key, "edited", old.pass_rate, case.pass_rate)
    before, after = old.measured_rate, case.measured_rate
    if before is None or after is None:
        return CaseDiff(case.key, "error", before, after)
    change = classify(after - before, tolerance, p_value, alpha)
    return CaseDiff(case.key, change, before, after, p_value)


def _removed(base: dict[str, CaseResult], curr: dict[str, CaseResult]) -> list[CaseDiff]:
    return [CaseDiff(k, "removed", c.pass_rate, None) for k, c in base.items() if k not in curr]


def _comparable(old: CaseResult, new: CaseResult) -> bool:
    answered = old.measured_rate is not None and new.measured_rate is not None
    return answered and not edited_parts(old.fingerprint, new.fingerprint)


def _error_warnings(matched: list[Pair]) -> list[str]:
    before = sum(old.unanswered for old, _ in matched)
    after = sum(new.unanswered for _, new in matched)
    if not before + after:
        return []
    return [
        f"{before} attempt(s) in the baseline and {after} in the current run ended in an error; "
        "only answered attempts are compared"
    ]


def _edit_warnings(matched: list[Pair]) -> list[str]:
    changes = [edited_parts(old.fingerprint, new.fingerprint) for old, new in matched]
    edited = [parts for parts in changes if parts]
    if not edited:
        return []
    parts = sorted({part for found in edited for part in found})
    return [
        f"{len(edited)} case(s) were edited since the baseline ({', '.join(parts)}) and are not "
        "compared; record a new baseline"
    ]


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
