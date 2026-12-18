"""Deterministic text assertions (FR-15, FR-16)."""

import re
from typing import Literal

from pydantic import Field, field_validator

from promptguard.domain.assertions.base import Assertion, EvalContext, Verdict, clip, register

# Turkish dotted/dotless i do not round-trip through str.casefold() (``"İ".casefold() == "i̇"``),
# so case-insensitive comparisons fold all four variants to a plain "i" first.
_TURKISH_I = str.maketrans({"İ": "i", "I": "i", "ı": "i"})


def fold(text: str) -> str:
    """Case-fold ``text`` so that comparisons are case-insensitive, including Turkish i/İ/ı/I."""
    return text.translate(_TURKISH_I).casefold()


@register
class Equals(Assertion):
    """Output equals ``value`` (surrounding whitespace ignored by default)."""

    type: Literal["equals"] = "equals"
    value: str
    ignore_case: bool = False
    strip: bool = True

    def check(self, ctx: EvalContext) -> Verdict:
        """Compare the whole output to ``value``."""
        actual, expected = ctx.output, self.value
        if self.strip:
            actual, expected = actual.strip(), expected.strip()
        if self.ignore_case:
            actual, expected = fold(actual), fold(expected)
        if actual == expected:
            return Verdict(True, f"output equals {clip(self.value)!r}")
        return Verdict(False, f"expected {clip(self.value)!r}, got {clip(ctx.output)!r}")


@register
class Contains(Assertion):
    """Output contains ``value`` (case-sensitive)."""

    type: Literal["contains"] = "contains"
    value: str = Field(min_length=1)

    def check(self, ctx: EvalContext) -> Verdict:
        """Search for ``value`` as a substring."""
        if self.value in ctx.output:
            return Verdict(True, f"output contains {clip(self.value)!r}")
        return Verdict(False, f"output does not contain {clip(self.value)!r}")


@register
class IContains(Assertion):
    """Output contains ``value``, ignoring case."""

    type: Literal["icontains"] = "icontains"
    value: str = Field(min_length=1)

    def check(self, ctx: EvalContext) -> Verdict:
        """Search for ``value`` as a case-insensitive substring."""
        if fold(self.value) in fold(ctx.output):
            return Verdict(True, f"output contains {clip(self.value)!r} (ignoring case)")
        return Verdict(False, f"output does not contain {clip(self.value)!r} (ignoring case)")


@register
class NotContains(Assertion):
    """Output does not contain ``value``."""

    type: Literal["not_contains"] = "not_contains"
    value: str = Field(min_length=1)

    def check(self, ctx: EvalContext) -> Verdict:
        """Make sure ``value`` does not appear."""
        if self.value in ctx.output:
            return Verdict(False, f"output contains forbidden text {clip(self.value)!r}")
        return Verdict(True, f"output does not contain {clip(self.value)!r}")


@register
class StartsWith(Assertion):
    """Output starts with ``value`` (leading whitespace ignored)."""

    type: Literal["starts_with"] = "starts_with"
    value: str = Field(min_length=1)

    def check(self, ctx: EvalContext) -> Verdict:
        """Compare the beginning of the output."""
        if ctx.output.lstrip().startswith(self.value):
            return Verdict(True, f"output starts with {clip(self.value)!r}")
        return Verdict(False, f"output starts with {clip(ctx.output, 30)!r}, not {self.value!r}")


@register
class Regex(Assertion):
    """Output matches the regular expression ``pattern`` anywhere (``re.search``)."""

    type: Literal["regex"] = "regex"
    pattern: str = Field(min_length=1)
    ignore_case: bool = False

    @field_validator("pattern")
    @classmethod
    def _must_compile(cls, pattern: str) -> str:
        try:
            re.compile(pattern)
        except re.error as exc:
            raise ValueError(f"invalid regular expression: {exc}") from exc
        return pattern

    def check(self, ctx: EvalContext) -> Verdict:
        """Search the output for ``pattern``."""
        flags = re.IGNORECASE if self.ignore_case else 0
        match = re.search(self.pattern, ctx.output, flags)
        if match:
            return Verdict(True, f"matched /{self.pattern}/ at {match.start()}: {match.group()!r}")
        return Verdict(False, f"no match for /{self.pattern}/")


@register
class MinLength(Assertion):
    """Output has at least ``value`` characters (after stripping whitespace)."""

    type: Literal["min_length"] = "min_length"
    value: int = Field(ge=0)

    def check(self, ctx: EvalContext) -> Verdict:
        """Count characters of the stripped output."""
        length = len(ctx.output.strip())
        return Verdict(length >= self.value, f"length {length} (min {self.value})")


@register
class MaxLength(Assertion):
    """Output has at most ``value`` characters (after stripping whitespace)."""

    type: Literal["max_length"] = "max_length"
    value: int = Field(ge=0)

    def check(self, ctx: EvalContext) -> Verdict:
        """Count characters of the stripped output."""
        length = len(ctx.output.strip())
        return Verdict(length <= self.value, f"length {length} (max {self.value})")
