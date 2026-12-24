"""Result model of a run. Serialised to JSON with a versioned schema (FR-30, NFR-07)."""

import math
from collections.abc import Sequence
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

from promptguard.domain.ports import ToolCall
from promptguard.domain.statistics import wilson_interval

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
    tokens: int | None = None
    """Tokens the judge model read and wrote for this check (FR-55)."""


class AttemptResult(_Frozen):
    """One execution of a test case (a test case runs ``repeat`` times)."""

    index: int = Field(ge=0)
    output: str = ""
    latency_ms: float | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    assertions: tuple[AssertionResult, ...] = ()
    error: str | None = None
    tool_calls: tuple[ToolCall, ...] = ()
    """Tools the model asked for (FR-58)."""
    earlier_replies: tuple[str, ...] = ()
    """What the model said earlier in the conversation, where the test left it open (FR-57)."""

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
    rendered_prompt: str | None = None
    """What the model was sent, so that two runs can be compared prompt by prompt (FR-51)."""
    base_case: str | None = None
    """For a variation: the case it was made from (FR-53)."""
    variation: str | None = None
    """For a variation: how the input was rewritten."""
    deterministic: bool = False
    """Sampled at temperature 0, so repeats are copies and count as one observation (FR-45)."""
    fingerprint: dict[str, str] = Field(default_factory=dict)
    """Hashes of the test's inputs and checks; tells an edited test from a worse model (FR-61)."""

    @property
    def question(self) -> str:
        """The case this belongs to; variations of one case are not independent evidence."""
        return self.base_case or self.case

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

    def sample(self) -> tuple[int, int]:
        """``(passed, answered)`` attempts: what is known about the model (FR-62).

        An attempt that ended in an error, such as a timeout, fails the run but says nothing about
        the quality of the answers.
        """
        return sum(a.passed for a in self.attempts), len(self.attempts) - self.unanswered

    @property
    def unanswered(self) -> int:
        """Attempts that ended in an error."""
        return sum(a.error is not None for a in self.attempts)

    @property
    def measured_rate(self) -> float | None:
        """Pass rate of the attempts that were answered and checked; None if there are none."""
        passed, answered = self.sample()
        return passed / answered if answered else None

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
    note: str | None = None
    """What was different about this run, in the user's words (FR-50)."""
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

    @property
    def judge_tokens(self) -> int | None:
        """What grading cost, apart from the models under test; None without a judge (FR-55)."""
        checks = [x for c in self.cases for a in c.attempts for x in a.assertions]
        return sum_known([x.tokens for x in checks])

    def failed_cases(self) -> set[str]:
        """Names of the cases that did not pass on every variant (FR-60)."""
        return {c.case for c in self.cases if c.status != "passed"}

    def variant_stats(self) -> list["VariantStats"]:
        """Quality, speed and token usage per variant, in run order (FR-40)."""
        by_variant: dict[str, list[CaseResult]] = {}
        for case in self.cases:
            by_variant.setdefault(case.variant, []).append(case)
        return [VariantStats.of(name, cases) for name, cases in by_variant.items()]


class VariantStats(_Frozen):
    """What one variant achieved over all of its cases."""

    variant: str
    total: int
    passed: int
    mean_rate: float
    """Mean pass rate of the questions over all checked answers, whatever the pass threshold.

    A case and its variations count as one question, as in comparisons and rankings.
    """
    p50_latency_ms: float | None
    p95_latency_ms: float | None
    prompt_tokens: int | None
    completion_tokens: int | None

    @property
    def pass_rate(self) -> float:
        """Share of cases that passed, between 0 and 1."""
        return self.passed / self.total

    @property
    def interval(self) -> tuple[float, float]:
        """95 % confidence interval of :attr:`pass_rate`, treating cases as a sample (FR-46)."""
        return wilson_interval(self.passed, self.total)

    @classmethod
    def of(cls, variant: str, cases: Sequence[CaseResult]) -> "VariantStats":
        """Aggregate the attempts of ``cases``."""
        attempts = [a for c in cases for a in c.attempts]
        latencies = [a.latency_ms for a in attempts if a.latency_ms is not None]
        return cls(
            variant=variant,
            total=len(cases),
            passed=sum(c.status == "passed" for c in cases),
            mean_rate=_mean_rate(cases),
            p50_latency_ms=percentile(latencies, 50),
            p95_latency_ms=percentile(latencies, 95),
            prompt_tokens=sum_known([a.prompt_tokens for a in attempts]),
            completion_tokens=sum_known([a.completion_tokens for a in attempts]),
        )


def _mean_rate(cases: Sequence[CaseResult]) -> float:
    questions: dict[str, list[float]] = {}
    for case in cases:
        if case.measured_rate is not None:
            questions.setdefault(case.question, []).append(case.measured_rate)
    if not questions:
        return 0.0
    return sum(sum(rates) / len(rates) for rates in questions.values()) / len(questions)


def percentile(values: Sequence[float], percent: int) -> float | None:
    """Nearest-rank percentile: the smallest value with ``percent`` % of values at or below it."""
    if not values:
        return None
    rank = max(1, math.ceil(percent * len(values) / 100))
    return sorted(values)[rank - 1]


def sum_known(counts: Sequence[int | None]) -> int | None:
    """Add up what was reported; None if nothing was."""
    known = [n for n in counts if n is not None]
    return sum(known) if known else None
