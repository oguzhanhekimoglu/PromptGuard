"""Performance assertions (FR-18)."""

from typing import Literal

from pydantic import Field

from promptguard.domain.assertions.base import Assertion, EvalContext, Verdict, register


@register
class Latency(Assertion):
    """Response time (wall clock, as seen by PromptGuard) is at most ``max_ms`` milliseconds."""

    type: Literal["latency"] = "latency"
    max_ms: float = Field(gt=0)

    def check(self, ctx: EvalContext) -> Verdict:
        """Compare the measured latency with the limit."""
        latency = ctx.completion.latency_ms
        return Verdict(
            latency <= self.max_ms,
            f"latency {latency:.0f} ms (max {self.max_ms:.0f} ms)",
            score=latency,
        )
