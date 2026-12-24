"""Exact messages and edge cases, added where mutation testing found weak assertions (NFR-21)."""

from datetime import UTC, datetime
from typing import Any

import pytest

from promptguard import __version__
from promptguard.application.comparator import compare
from promptguard.application.runner import SuiteRunner
from promptguard.domain.assertions import Services
from promptguard.domain.assertions.base import clip
from promptguard.domain.assertions.judge import JUDGE_SYSTEM_PROMPT, Judge, build_judge_messages
from promptguard.domain.assertions.semantic import Similar, cosine_similarity
from promptguard.domain.assertions.structured import IsJson, JsonSchema, extract_json
from promptguard.domain.ports import Completion, GenerationRequest
from promptguard.domain.prompts import PromptTemplate
from promptguard.domain.results import AssertionResult, AttemptResult, CaseResult, RunResult
from promptguard.domain.templating import render
from promptguard.errors import TemplateRenderError
from promptguard.infrastructure.loader import parse_suite
from promptguard.infrastructure.providers import FakeProvider
from tests.conftest import MakeCtx


@pytest.mark.req("FR-22")
class TestReasons:
    def test_clip_keeps_the_limit(self) -> None:
        assert clip("x" * 80) == "x" * 80
        assert clip("x" * 81) == "x" * 79 + "…"
        assert clip("abcdef", 4) == "abc…"
        assert clip(" a\n\t b ") == "a b"

    def test_json_reasons(self, make_ctx: MakeCtx) -> None:
        good, empty, bad = (IsJson().check(make_ctx(t)) for t in ("{}", " ", "{x"))

        assert good.reason == "output is valid JSON"
        assert empty.reason == "no valid JSON found: output is empty"
        assert bad.reason.startswith("no valid JSON found: Expecting property name")
        assert bad.reason.endswith("(line 1, column 2)")

    def test_schema_reasons(self, make_ctx: MakeCtx) -> None:
        check = JsonSchema(
            schema={
                "type": "object",
                "properties": {"a": {"items": {"type": "integer"}}, "b": {"type": "string"}},
            }
        ).check

        assert check(make_ctx("{}")).reason == "output matches the JSON Schema"
        assert check(make_ctx("[]")).reason == (
            "schema violation at <root>: [] is not of type 'object'"
        )
        assert check(make_ctx('{"a": [1, "x"]}')).reason == (
            "schema violation at a/1: 'x' is not of type 'integer'"
        )
        assert check(make_ctx('{"a": ["x"], "b": 1}')).reason.endswith(" (+1 more)")

    def test_similarity_reason(self, make_ctx: MakeCtx) -> None:
        services = Services(embedder=FakeProvider(), embedding_model="e")

        same = Similar(value="a b").check(make_ctx("a b", services=services))
        empty = Similar(value="a b").check(make_ctx(" ", services=services))

        assert same.reason == "similarity 1.000 to 'a b' (threshold 0.80)"
        assert (empty.passed, empty.reason, empty.score) == (False, "output is empty", 0.0)

    def test_failure_reasons_describe_the_first_failing_attempt(self) -> None:
        def attempt(index: int, *passed: bool) -> AttemptResult:
            checks = (AssertionResult(type="t", passed=p, reason=f"r{index}") for p in passed)
            return AttemptResult(index=index, assertions=tuple(checks))

        case = CaseResult(
            case="c",
            variant="v",
            model="m",
            prompt="p",
            pass_threshold=1,
            attempts=(attempt(0, True), attempt(1, True, False), attempt(2, False)),
        )

        assert case.failure_reasons() == ["attempt 2: t: r1"]


@pytest.mark.req("FR-17")
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('Sure: {"a": [1]} Bye', {"a": [1]}),
        ("List: [1, 2] done", [1, 2]),
        ('```json\n{"a": 1}\n```\n{"b": 2}', {"a": 1}),
        ("```json\n\n```\n[3]", [3]),
        ("} [4] {", [4]),
    ],
)
def test_json_is_found_inside_prose(text: str, expected: Any) -> None:
    assert extract_json(text) == expected


@pytest.mark.req("FR-19")
def test_cosine_similarity_of_unnormalised_vectors() -> None:
    assert cosine_similarity([3, 4], [4, 3]) == pytest.approx(0.96)
    assert cosine_similarity([0, 0], [1, 0]) == 0.0
    with pytest.raises(ValueError, match="embedding dimensions differ: 1 vs 2"):
        cosine_similarity([1], [1, 2])


@pytest.mark.req("NFR-16")
class TestJudgeRequest:
    def test_message_layout(self) -> None:
        system, user = build_judge_messages(" polite ", "hi", nonce="n")

        assert (system.role, system.content) == ("system", JUDGE_SYSTEM_PROMPT)
        assert user.role == "user"
        assert user.content == (
            "Rubric:\npolite\n\nOutput to grade:\n<<<OUTPUT-n>>>\nhi\n<<<END-OUTPUT-n>>>"
        )

    def test_judge_is_deterministic_and_never_cached(self, make_ctx: MakeCtx) -> None:
        llm = FakeProvider(default_response='{"score": 4, "reason": "ok"}')

        verdict = Judge(rubric="r").check(
            make_ctx("hi", services=Services(llm=llm, judge_model="j"))
        )

        (request,) = llm.requests
        assert (request.model, request.options, request.cacheable) == (
            "j",
            {"temperature": 0},
            False,
        )
        assert (verdict.reason, verdict.score) == ("judge score 4/5 (min 4): ok", 4.0)


@pytest.mark.req("FR-07")
def test_template_errors_are_exact() -> None:
    with pytest.raises(TemplateRenderError) as missing:
        render("{{ b }}{{ a }}", {})
    with pytest.raises(TemplateRenderError) as broken:
        render("{{ a.b }}", {"a": 1})

    assert missing.value.message == "Undefined template variable(s): a, b"
    assert missing.value.hint == "Add them under `vars:` in the test case."
    assert broken.value.message == ("Template rendering failed: 'int object' has no attribute 'b'")


@pytest.mark.req("FR-42")
def test_schema_documents_prompt_file_references() -> None:
    reference = {
        "type": "object",
        "properties": {"file": {"type": "string", "minLength": 1}},
        "required": ["file"],
        "additionalProperties": False,
    }

    fields = PromptTemplate.model_json_schema()["properties"]

    assert fields["user"] == {
        "title": "User",
        "anyOf": [{"type": "string", "minLength": 1}, reference],
    }
    assert fields["system"]["anyOf"] == [{"type": "string"}, {"type": "null"}, reference]


def _run(version: str = "1", *, interrupted: bool = False) -> RunResult:
    return RunResult(
        promptguard_version=version,
        suite="s",
        started_at=datetime(2026, 1, 1, tzinfo=UTC),
        duration_s=1,
        interrupted=interrupted,
    )


@pytest.mark.req("FR-31")
def test_comparison_warnings_are_exact() -> None:
    assert compare(_run(), _run()).warnings == ()
    assert compare(_run("1", interrupted=True), _run("2", interrupted=True)).warnings == (
        "the baseline run was interrupted; some cases may be missing",
        "the current run was interrupted; missing cases are reported as removed",
        "runs were made with different PromptGuard versions (1 vs 2)",
    )


class _Metered:
    """Provider that reports token counts; the reply names the attempt it was asked for."""

    def generate(self, request: GenerationRequest) -> Completion:
        return Completion(f"#{request.attempt}", request.model, 7.0, 11, 13)

    def check_models(self, models: object) -> None:
        """Accept everything."""


def _suite(assertion: str) -> str:
    return f"""
version: 1
defaults: {{ model: m, repeat: 2 }}
prompts: {{ p: {{ user: hi }} }}
tests: [{{ name: t, prompt: p, assert: [{assertion}] }}]
"""


@pytest.mark.req("FR-10")
@pytest.mark.req("FR-40")
def test_run_records_every_attempt() -> None:
    ticks = iter([10.0, 12.5])
    result = SuiteRunner(_Metered(), clock=lambda: next(ticks)).run(
        parse_suite(_suite("{ type: contains, value: '#' }"))
    )

    assert (result.suite, result.promptguard_version, result.duration_s) == (
        "suite",
        __version__,
        2.5,
    )
    assert result.started_at.tzinfo is UTC
    assert [
        (a.index, a.output, a.latency_ms, a.prompt_tokens, a.completion_tokens, a.error)
        for a in result.cases[0].attempts
    ] == [(0, "#0", 7.0, 11, 13, None), (1, "#1", 7.0, 11, 13, None)]


@pytest.mark.req("NFR-11")
def test_a_crashing_assertion_keeps_what_was_measured() -> None:
    result = SuiteRunner(_Metered()).run(
        parse_suite(_suite("{ type: contains, value: '#' }, { type: similar, value: x }"))
    )

    attempt = result.cases[0].attempts[1]
    assert (attempt.index, attempt.output, attempt.latency_ms) == (1, "#1", 7.0)
    assert (attempt.prompt_tokens, attempt.completion_tokens) == (11, 13)
    assert [a.type for a in attempt.assertions] == ["contains"]
    assert attempt.error == (
        "assertion `similar` failed to run: RuntimeError: "
        "the `similar` assertion needs an embedding provider"
    )


def test_concurrency_must_be_positive() -> None:
    with pytest.raises(ValueError, match=r"^concurrency must be at least 1$"):
        SuiteRunner(_Metered(), concurrency=0)
    assert SuiteRunner(_Metered()).concurrency == 1
