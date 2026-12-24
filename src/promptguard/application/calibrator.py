"""Score every labelled answer with a judge model and compare the two opinions (FR-48)."""

from concurrent.futures import ThreadPoolExecutor
from functools import partial

from promptguard.domain.agreement import Agreement
from promptguard.domain.assertions.judge import ask_judge, parse_judgement
from promptguard.domain.calibration import (
    CalibrationItem,
    CalibrationResult,
    CalibrationSet,
    Labels,
    ScoredItem,
)
from promptguard.domain.ports import LLMProvider


def calibrate(
    dataset: CalibrationSet,
    labels: Labels,
    provider: LLMProvider,
    *,
    model: str | None = None,
    concurrency: int = 1,
) -> CalibrationResult:
    """Ask ``model`` (default: the set's judge) about every item that has a human score.

    Raises:
        ProviderError: The provider failed; a partial comparison would be misleading.
    """
    judge = model or dataset.judge.model
    labelled = [item for item in dataset.items if item.id in labels.scores]
    score = partial(_score, dataset, labels, provider, judge)
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        items = tuple(pool.map(score, labelled))
    pairs = [(i.human, i.judge) for i in items if i.judge is not None]
    return CalibrationResult(
        model=judge,
        min_score=dataset.min_score,
        items=items,
        agreement=Agreement.of(pairs, min_score=dataset.min_score) if pairs else None,
    )


def _score(
    dataset: CalibrationSet,
    labels: Labels,
    provider: LLMProvider,
    model: str,
    item: CalibrationItem,
) -> ScoredItem:
    judge: int | None
    reply = ask_judge(provider, model, dataset.rubric_for(item), item.output)
    try:
        judge, reason = parse_judgement(reply.text)
    except ValueError as exc:
        judge, reason = None, f"unusable judge reply: {exc}"
    return ScoredItem(id=item.id, human=labels.scores[item.id], judge=judge, reason=reason)
