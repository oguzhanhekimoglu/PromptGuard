"""JSON and JSON Schema assertions (FR-17) and the latency assertion (FR-18)."""

from typing import Any

import pytest
from pydantic import ValidationError

from promptguard.domain.assertions.performance import Latency
from promptguard.domain.assertions.structured import IsJson, JsonSchema, extract_json
from tests.conftest import MakeCtx

SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["category", "urgent"],
    "properties": {
        "category": {"enum": ["billing", "technical", "other"]},
        "urgent": {"type": "boolean"},
    },
}


@pytest.mark.req("FR-17")
class TestExtractJson:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ('{"a": 1}', {"a": 1}),
            ("[1, 2]", [1, 2]),
            ('```json\n{"a": 1}\n```', {"a": 1}),
            ('```\n{"a": 1}\n```', {"a": 1}),
            ('Sure! Here it is: {"a": {"b": 2}} Hope this helps.', {"a": {"b": 2}}),
            ('  {"ç": "İş"}  ', {"ç": "İş"}),
        ],
    )
    def test_finds_json(self, text: str, expected: Any) -> None:
        assert extract_json(text) == expected

    @pytest.mark.parametrize("text", ["", "   ", "no json here", '{"a": 1', "{'a': 1}"])
    def test_rejects_non_json(self, text: str) -> None:
        with pytest.raises(ValueError, match="no valid JSON"):
            extract_json(text)


@pytest.mark.req("FR-17")
class TestIsJson:
    def test_valid(self, make_ctx: MakeCtx) -> None:
        assert IsJson().evaluate(make_ctx('{"ok": true}')).passed

    def test_invalid_reports_parser_position(self, make_ctx: MakeCtx) -> None:
        result = IsJson().evaluate(make_ctx('{"ok": tru}'))

        assert not result.passed
        assert "line 1" in result.reason


@pytest.mark.req("FR-17")
class TestJsonSchema:
    def test_conforming_output_passes(self, make_ctx: MakeCtx) -> None:
        assertion = JsonSchema.model_validate({"type": "json_schema", "schema": SCHEMA})

        assert assertion.evaluate(make_ctx('{"category": "billing", "urgent": false}')).passed

    def test_violation_names_the_field(self, make_ctx: MakeCtx) -> None:
        assertion = JsonSchema.model_validate({"schema": SCHEMA})

        result = assertion.evaluate(make_ctx('{"category": "sales", "urgent": false}'))

        assert not result.passed
        assert "category" in result.reason

    def test_counts_additional_violations(self, make_ctx: MakeCtx) -> None:
        assertion = JsonSchema.model_validate({"schema": SCHEMA})

        result = assertion.evaluate(make_ctx('{"category": "sales", "urgent": "yes"}'))

        assert "(+1 more)" in result.reason

    def test_missing_required_field_reports_root(self, make_ctx: MakeCtx) -> None:
        result = JsonSchema.model_validate({"schema": SCHEMA}).evaluate(make_ctx("{}"))

        assert not result.passed
        assert "<root>" in result.reason

    def test_non_json_output_fails(self, make_ctx: MakeCtx) -> None:
        result = JsonSchema.model_validate({"schema": SCHEMA}).evaluate(make_ctx("billing"))

        assert not result.passed
        assert "no valid JSON" in result.reason

    @pytest.mark.req("FR-02")
    def test_invalid_schema_is_rejected_at_load_time(self) -> None:
        with pytest.raises(ValidationError, match="invalid JSON Schema"):
            JsonSchema.model_validate({"schema": {"type": "not-a-type"}})


@pytest.mark.req("FR-18")
class TestLatency:
    @pytest.mark.parametrize(
        ("latency", "expected"), [(999.0, True), (1000.0, True), (1001.0, False)]
    )
    def test_boundaries(self, make_ctx: MakeCtx, latency: float, expected: bool) -> None:
        result = Latency(max_ms=1000).evaluate(make_ctx("x", latency_ms=latency))

        assert result.passed is expected
        assert result.score == latency

    def test_limit_must_be_positive(self) -> None:
        with pytest.raises(ValidationError):
            Latency(max_ms=0)
