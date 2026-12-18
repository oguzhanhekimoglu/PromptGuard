"""Semantic similarity assertion based on embeddings (FR-19)."""

import math
from collections.abc import Sequence
from typing import ClassVar, Literal

from pydantic import Field

from promptguard.domain.assertions.base import Assertion, EvalContext, Verdict, clip, register


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Cosine similarity of two vectors; 0.0 if either has zero length.

    Raises:
        ValueError: The vectors have different dimensions.
    """
    if len(a) != len(b):
        raise ValueError(f"embedding dimensions differ: {len(a)} vs {len(b)}")
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return 0.0 if norm == 0 else dot / norm


@register
class Similar(Assertion):
    """Output means roughly the same as ``value``: embedding cosine similarity ≥ ``threshold``."""

    type: Literal["similar"] = "similar"
    value: str = Field(min_length=1)
    threshold: float = Field(default=0.8, ge=0, le=1)

    requires_embedder: ClassVar[bool] = True

    def check(self, ctx: EvalContext) -> Verdict:
        """Embed both texts and compare them."""
        services = ctx.services
        if services.embedder is None or services.embedding_model is None:
            raise RuntimeError("the `similar` assertion needs an embedding provider")
        if not ctx.output.strip():
            return Verdict(False, "output is empty", score=0.0)
        expected, actual = services.embedder.embed(
            [self.value, ctx.output], model=services.embedding_model
        )
        similarity = cosine_similarity(expected, actual)
        return Verdict(
            similarity >= self.threshold,
            f"similarity {similarity:.3f} to {clip(self.value, 50)!r} "
            f"(threshold {self.threshold:.2f})",
            score=similarity,
        )
