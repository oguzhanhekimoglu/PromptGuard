"""Result model of a run. Serialised to JSON with a versioned schema (FR-30, NFR-07)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

RESULT_SCHEMA_VERSION = 1
"""Bump when the JSON layout of :class:`RunResult` changes incompatibly."""

CaseStatus = Literal["passed", "failed", "error"]


class _Frozen(BaseModel):
    # Computed fields are written to JSON; ignore them (and future additions) when reading back.
    model_config = ConfigDict(frozen=True, extra="ignore")


class AssertionResult(_Frozen):
    """Outcome of one assertion on one model output (FR-22)."""

    type: str
    passed: bool
    reason: str
    score: float | None = None


class AttemptResult(_Frozen):
    """One execution of a test case (a test case runs ``repeat`` times)."""

    index: int = Field(ge=0)
    output: str = ""
    latency_ms: float | None = None
    assertions: tuple[AssertionResult, ...] = ()
    error: str | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def passed(self) -> bool:
        """True when the attempt ran without error and every assertion passed."""
        return self.error is None and all(a.passed for a in self.assertions)


class CaseResult(_Frozen):
    """Aggregated outcome of a test case on one variant (FR-25)."""

    case: str
    variant: str
    model: str
    prompt: str
    tags: tuple[str, ...] = ()
    pass_threshold: float = Field(ge=0, le=1)
    attempts: tuple[AttemptResult, ...]

    @property
    def key(self) -> str:
        """Identity used to match this case against a baseline run."""
        return f"{self.variant} :: {self.case}"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def pass_rate(self) -> float:
        """Share of attempts that passed, between 0 and 1."""
        if not self.attempts:
            return 0.0
        return sum(a.passed for a in self.attempts) / len(self.attempts)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def status(self) -> CaseStatus:
        """``error`` if every attempt errored, otherwise passed/failed by threshold."""
        if self.attempts and all(a.error is not None for a in self.attempts):
            return "error"
        # The epsilon absorbs float rounding, e.g. pass_rate 2/3 against threshold 2/3.
        return "passed" if self.pass_rate + 1e-9 >= self.pass_threshold else "failed"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def mean_latency_ms(self) -> float | None:
        """Average latency over attempts that produced output."""
        latencies = [a.latency_ms for a in self.attempts if a.latency_ms is not None]
        return sum(latencies) / len(latencies) if latencies else None

    def failure_reasons(self) -> list[str]:
        """Why the first failing attempt failed, one line per failed assertion or error."""
        for attempt in self.attempts:
            if attempt.passed:
                continue
            prefix = f"attempt {attempt.index + 1}"
            if attempt.error:
                return [f"{prefix}: {attempt.error}"]
            return [f"{prefix}: {a.type}: {a.reason}" for a in attempt.assertions if not a.passed]
        return []


class Summary(_Frozen):
    """Counts of case statuses."""

    total: int
    passed: int
    failed: int
    errored: int


class RunResult(BaseModel):
    """Everything produced by one ``promptguard run``."""

    model_config = ConfigDict(extra="ignore")

    schema_version: int = RESULT_SCHEMA_VERSION
    promptguard_version: str
    suite: str
    started_at: datetime
    duration_s: float = Field(ge=0)
    interrupted: bool = False
    cases: list[CaseResult] = Field(default_factory=list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def summary(self) -> Summary:
        """Status counts over all cases."""
        statuses = [c.status for c in self.cases]
        return Summary(
            total=len(statuses),
            passed=statuses.count("passed"),
            failed=statuses.count("failed"),
            errored=statuses.count("error"),
        )

    @property
    def ok(self) -> bool:
        """True when every case passed and the run was not interrupted."""
        return not self.interrupted and all(c.status == "passed" for c in self.cases)
