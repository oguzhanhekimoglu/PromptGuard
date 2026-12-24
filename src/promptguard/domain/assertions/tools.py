"""Did the model call the right tool? (FR-58)."""

from typing import Any, Literal, Self

from pydantic import Field, model_validator

from promptguard.domain.assertions.base import Assertion, EvalContext, Verdict, clip, register
from promptguard.domain.ports import ToolCall


@register
class CallsTool(Assertion):
    """The model asked for tool ``name`` with at least these ``arguments``.

    Without a name any tool counts, so ``{type: calls_tool, not: true}`` means "answered without
    using a tool".
    """

    type: Literal["calls_tool"] = "calls_tool"
    name: str | None = Field(default=None, min_length=1)
    arguments: dict[str, Any] = Field(
        default_factory=dict, description="Arguments that must have exactly these values."
    )

    @model_validator(mode="after")
    def _arguments_need_a_tool(self) -> Self:
        if self.arguments and self.name is None:
            raise ValueError("`arguments` needs the `name` of the tool")
        return self

    def check(self, ctx: EvalContext) -> Verdict:
        """Look for one call that fits."""
        calls = ctx.completion.tool_calls
        made = ", ".join(map(str, calls)) or "no tool"
        found = any(self._fits(call) for call in calls)
        if self.name is None:
            return Verdict(found, f"called {clip(made, 200)}")
        wanted = ToolCall(self.name, self.arguments)
        verb = "called" if found else "expected"
        suffix = "" if found else f", the model called {clip(made, 200)}"
        return Verdict(found, f"{verb} {wanted}{suffix}")

    def _fits(self, call: ToolCall) -> bool:
        if self.name is None:
            return True
        given = call.arguments
        if call.name != self.name or given is None:
            return False
        return all(name in given and given[name] == v for name, v in self.arguments.items())
