"""How well does a judge model agree with a human? (FR-48)."""

import math
import random
from collections import Counter
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

ScorePair = tuple[int, int]
"""``(human, judge)`` scores of one answer."""

_RESAMPLES = 2000
_SEED = 0  # fixed, so the same scores always give the same interval (NFR-02)


class Agreement(BaseModel):
    """Agreement figures over all answers scored by both sides."""

    model_config = ConfigDict(frozen=True)

    count: int
    kappa: float | None
    """Quadratic weighted kappa: 1 = identical, 0 = no better than chance, ``None`` = undefined."""
    kappa_low: float | None
    kappa_high: float | None
    exact: float
    within_one: float
    bias: float
    """Mean of judge - human; positive means the judge is too generous."""
    false_passes: int
    """The human rejects the answer but the judge lets it through."""
    false_failures: int

    @classmethod
    def of(cls, pairs: Sequence[ScorePair], *, min_score: int) -> "Agreement":
        """Compare scores; ``min_score`` is the pass mark used by the ``judge`` assertion.

        Raises:
            ValueError: ``pairs`` is empty.
        """
        if not pairs:
            raise ValueError("no scores to compare")
        low, high = kappa_interval(pairs)
        count = len(pairs)
        return cls(
            count=count,
            kappa=weighted_kappa(pairs),
            kappa_low=low,
            kappa_high=high,
            exact=sum(h == j for h, j in pairs) / count,
            within_one=sum(abs(h - j) <= 1 for h, j in pairs) / count,
            bias=sum(j - h for h, j in pairs) / count,
            false_passes=sum(h < min_score <= j for h, j in pairs),
            false_failures=sum(j < min_score <= h for h, j in pairs),
        )


def weighted_kappa(pairs: Sequence[ScorePair]) -> float | None:
    """Cohen's kappa with quadratic weights: being off by 2 counts four times as much as by 1.

    Undefined (``None``) when both sides gave one and the same score to every answer.
    """
    # Counting each score once keeps this fast: it runs thousands of times per interval.
    humans, judges = Counter(h for h, _ in pairs), Counter(j for _, j in pairs)
    observed = sum((h - j) ** 2 for h, j in pairs) / len(pairs)
    by_chance = (
        sum((h - j) ** 2 * n * m for h, n in humans.items() for j, m in judges.items())
        / len(pairs) ** 2
    )
    return 1 - observed / by_chance if by_chance else None


def kappa_interval(pairs: Sequence[ScorePair]) -> tuple[float | None, float | None]:
    """95 % percentile bootstrap interval of :func:`weighted_kappa` over the answers."""
    rng = random.Random(_SEED)  # noqa: S311  # nosec B311 - resampling, not cryptography
    samples = [weighted_kappa(rng.choices(pairs, k=len(pairs))) for _ in range(_RESAMPLES)]
    known = sorted(k for k in samples if k is not None)
    if not known:
        return None, None
    tail = math.floor(0.025 * len(known))
    return known[tail], known[-1 - tail]
