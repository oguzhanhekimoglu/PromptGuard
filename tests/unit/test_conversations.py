"""Earlier turns (FR-57) and tool calls (FR-58)."""

from collections.abc import Iterable
from pathlib import Path

import pytest

from promptguard.application.runner import SuiteRunner
from promptguard.domain.assertions import EvalContext
from promptguard.domain.assertions.tools import CallsTool
from promptguard.domain.ports import Completion, GenerationRequest, ToolCall
from promptguard.errors import ConfigError
from promptguard.infrastructure.loader import load_result, parse_suite, save_result

SUITE = """
version: 1
defaults: { model: m }
prompts:
  p:
    system: Be {{ mood }}.
    user: "{{ question }}"
    tools: [{ name: find, description: Finds. }]
tests:
  - name: t
    prompt: p
    vars: { mood: kind, question: "Where?", order: 17 }
    history:
      - { user: "Order {{ order }}", assistant: "Yes, {{ order }}." }
      - { user: "Really?" }
    assert: [{ type: calls_tool, name: find }]
"""


class ScriptedLLM:
    """Numbers its replies; the last one calls a tool."""

    def __init__(self) -> None:
        self.requests: list[GenerationRequest] = []

    def generate(self, request: GenerationRequest) -> Completion:
        self.requests.append(request)
        last = request.messages[-1].content == "Where?"
        return Completion(
            text="" if last else f"reply {len(self.requests)}",
            model=request.model,
            latency_ms=len(self.requests),
            prompt_tokens=10,
            completion_tokens=1,
            tool_calls=(ToolCall("find", {"id": 17}),) if last else (),
        )

    def check_models(self, models: Iterable[str]) -> None:
        del models


@pytest.mark.req("FR-57")
class TestHistory:
    def test_the_model_answers_the_turns_left_open(self) -> None:
        llm = ScriptedLLM()

        SuiteRunner(llm).run(parse_suite(SUITE))

        first, second = llm.requests
        opening = [
            ("system", "Be kind."),
            ("user", "Order 17"),
            ("assistant", "Yes, 17."),
            ("user", "Really?"),
        ]
        assert [(m.role, m.content) for m in first.messages] == opening
        assert [(m.role, m.content) for m in second.messages] == [
            *opening,
            ("assistant", "reply 1"),
            ("user", "Where?"),
        ]

    def test_the_result_keeps_the_conversation(self, tmp_path: Path) -> None:
        result = SuiteRunner(ScriptedLLM()).run(parse_suite(SUITE))
        save_result(result, tmp_path / "r.json")

        [case] = load_result(tmp_path / "r.json").cases
        [attempt] = case.attempts
        assert case.status == "passed"
        assert attempt.earlier_replies == ("reply 1",)
        assert attempt.latency_ms == 2  # of the checked reply
        assert (attempt.prompt_tokens, attempt.completion_tokens) == (20, 2)
        assert attempt.tool_calls == (ToolCall("find", {"id": 17}),)
        assert case.rendered_prompt == (
            "[system]\nBe kind.\n\n[user]\nOrder 17\n\n[assistant]\nYes, 17.\n\n[user]\nReally?\n\n"
            "[assistant]\n(answered by the tested model)\n\n[user]\nWhere?\n\n"
            '[tools]\n{"name": "find", "description": "Finds.", '
            '"parameters": {"type": "object", "properties": {}}}'
        )

    def test_missing_variables_are_found_before_the_run(self) -> None:
        with pytest.raises(ConfigError) as error:
            parse_suite(SUITE.replace("order: 17", "other: 17"))

        assert "is missing vars for prompt 'p': order" in error.value.issues[0]


@pytest.mark.req("FR-58")
class TestCallsTool:
    CALLS = (ToolCall("find", {"id": 17, "city": "Muğla"}), ToolCall("stop", None))

    @pytest.mark.parametrize(
        ("assertion", "calls", "passed"),
        [
            (CallsTool(name="find"), CALLS, True),
            (CallsTool(name="find", arguments={"id": 17}), CALLS, True),
            (CallsTool(name="find", arguments={"id": 18}), CALLS, False),
            (CallsTool(name="find", arguments={"id": 17, "x": None}), CALLS, False),
            (CallsTool(name="stop"), CALLS, False),  # its arguments are not valid
            (CallsTool(name="other"), CALLS, False),
            (CallsTool(), CALLS, True),
            (CallsTool(), (), False),
            (CallsTool.model_validate({"not": True}), (), True),
        ],
    )
    def test_matching(
        self, assertion: CallsTool, calls: tuple[ToolCall, ...], passed: bool
    ) -> None:
        reply = Completion("", "m", 1, tool_calls=calls)

        assert assertion.evaluate(EvalContext(reply)).passed is passed

    def test_reasons_show_what_was_called(self) -> None:
        def reason(assertion: CallsTool, *calls: ToolCall) -> str:
            return assertion.evaluate(EvalContext(Completion("", "m", 1, tool_calls=calls))).reason

        wanted = CallsTool(name="find", arguments={"id": 1})
        assert reason(wanted) == "expected find(id=1), the model called no tool"
        assert reason(wanted, *self.CALLS) == (
            'expected find(id=1), the model called find(id=17, city="Muğla"), '
            "stop(invalid arguments)"
        )
        assert reason(wanted, ToolCall("find", {"id": 1})) == "called find(id=1)"
        assert reason(CallsTool(), self.CALLS[1]) == "called stop(invalid arguments)"

    @pytest.mark.parametrize(
        ("old", "new", "message"),
        [
            (
                "name: find }]",
                "name: fnd }]",
                "expects tool 'fnd', which prompt 'p'",
            ),
            ("name: find }]", "arguments: { a: 1 } }]", "`arguments` needs the `name`"),
            ("name: find,", "name: find me,", "prompts.p.tools[0].name"),
        ],
    )
    def test_mistakes_in_the_suite(self, old: str, new: str, message: str) -> None:
        with pytest.raises(ConfigError) as error:
            parse_suite(SUITE.replace(old, new))

        assert any(message in issue for issue in error.value.issues)
