"""Structured-output assertions: JSON validity and JSON Schema conformance (FR-17)."""

import json
import re
from typing import Any, Literal

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, best_match
from pydantic import Field, field_validator

from promptguard.domain.assertions.base import Assertion, EvalContext, Verdict, register

_FENCE = re.compile(r"```(?:json|JSON)?\s*\n(.*?)```", re.DOTALL)


def extract_json(text: str) -> Any:
    """Parse JSON from a model output.

    Models often wrap JSON in a Markdown code fence or add a sentence around it, so this tries, in
    order: a fenced block, the whole text, and the outermost ``{…}`` / ``[…]`` span.

    Raises:
        ValueError: No valid JSON could be found.
    """
    candidates: list[str] = [m.group(1) for m in _FENCE.finditer(text)]
    candidates.append(text)
    for open_char, close_char in (("{", "}"), ("[", "]")):
        start, end = text.find(open_char), text.rfind(close_char)
        if 0 <= start < end:
            candidates.append(text[start : end + 1])

    last_error = "output is empty"
    for candidate in candidates:
        if not candidate.strip():
            continue
        try:
            return json.loads(candidate)
        except json.JSONDecodeError as exc:
            last_error = f"{exc.msg} (line {exc.lineno}, column {exc.colno})"
    raise ValueError(f"no valid JSON found: {last_error}")


@register
class IsJson(Assertion):
    """Output is (or contains) valid JSON."""

    type: Literal["is_json"] = "is_json"

    def check(self, ctx: EvalContext) -> Verdict:
        """Try to parse JSON from the output."""
        try:
            extract_json(ctx.output)
        except ValueError as exc:
            return Verdict(False, str(exc))
        return Verdict(True, "output is valid JSON")


@register
class JsonSchema(Assertion):
    """Output is valid JSON that conforms to ``schema`` (JSON Schema draft 2020-12)."""

    type: Literal["json_schema"] = "json_schema"
    schema_: dict[str, Any] = Field(alias="schema")

    @field_validator("schema_")
    @classmethod
    def _schema_must_be_valid(cls, schema: dict[str, Any]) -> dict[str, Any]:
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as exc:
            raise ValueError(f"invalid JSON Schema: {exc.message}") from exc
        return schema

    def check(self, ctx: EvalContext) -> Verdict:
        """Parse the output and validate it against the schema."""
        try:
            document = extract_json(ctx.output)
        except ValueError as exc:
            return Verdict(False, str(exc))
        errors = list(Draft202012Validator(self.schema_).iter_errors(document))
        first = best_match(errors)
        if first is None:
            return Verdict(True, "output matches the JSON Schema")
        where = "/".join(str(p) for p in first.absolute_path) or "<root>"
        more = f" (+{len(errors) - 1} more)" if len(errors) > 1 else ""
        return Verdict(False, f"schema violation at {where}: {first.message}{more}")
