"""Calibration set: answers that a human and a judge model both score (FR-47, FR-48)."""

from collections import Counter
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from promptguard.domain.agreement import Agreement
from promptguard.domain.assertions.judge import MAX_SCORE, MIN_SCORE
from promptguard.domain.models import JudgeConfig, ProviderConfig
from promptguard.domain.templating import render, required_variables

Score = Annotated[int, Field(ge=MIN_SCORE, le=MAX_SCORE, strict=True)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CalibrationItem(_Strict):
    """One answer to score."""

    id: str = Field(min_length=1)
    vars: dict[str, Any] = Field(default_factory=dict)
    output: str = Field(min_length=1)


class CalibrationSet(_Strict):
    """The validated form of a calibration file."""

    version: Literal[1] = 1
    description: str | None = None
    provider: ProviderConfig = Field(default_factory=ProviderConfig)
    judge: JudgeConfig
    rubric: str = Field(min_length=1)
    min_score: Score = 4
    items: list[CalibrationItem] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        problems = [
            f"duplicate item id {name!r}"
            for name, n in Counter(i.id for i in self.items).items()
            if n > 1
        ]
        needed = required_variables(self.rubric)
        problems += [
            f"items[{i}] ({item.id!r}) is missing vars for the rubric: {', '.join(sorted(gone))}"
            for i, item in enumerate(self.items)
            if (gone := needed - set(item.vars))
        ]
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def rubric_for(self, item: CalibrationItem) -> str:
        """The rubric as shown to both the human and the judge."""
        return render(self.rubric, item.vars)


class Labels(_Strict):
    """Human scores by item id, kept apart from the answers so several people can score them."""

    version: Literal[1] = 1
    scores: dict[str, Score] = Field(default_factory=dict)


class ScoredItem(_Strict):
    """Both opinions on one answer; ``judge`` is ``None`` if its reply was unusable."""

    id: str
    human: int
    judge: int | None
    reason: str


class CalibrationResult(_Strict):
    """What one judge model achieved."""

    model: str
    min_score: int
    items: tuple[ScoredItem, ...]
    agreement: Agreement | None
    """``None`` when not a single reply was usable."""

    @property
    def unusable(self) -> int:
        """Replies without a valid score."""
        return sum(i.judge is None for i in self.items)

    def reaches(self, min_kappa: float) -> bool:
        """True when the agreement is defined and high enough to trust this judge."""
        kappa = self.agreement.kappa if self.agreement else None
        return kappa is not None and kappa >= min_kappa

    def disagreements(self) -> list[ScoredItem]:
        """Items scored at least two points apart, worst first."""
        apart = [(abs(i.human - i.judge), i) for i in self.items if i.judge is not None]
        return [i for gap, i in sorted(apart, key=lambda x: -x[0]) if gap > 1]
