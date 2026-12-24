"""What the judge model costs is reported apart from the tested models (FR-55)."""

from collections.abc import Iterable
from io import StringIO
from pathlib import Path

import pytest
from rich.console import Console

from promptguard.application.runner import SuiteRunner
from promptguard.domain.ports import Completion, GenerationRequest
from promptguard.domain.results import RunResult
from promptguard.infrastructure.loader import load_result, parse_suite, save_result
from promptguard.infrastructure.reporters.console import print_run
from promptguard.infrastructure.reporters.html import to_html
from promptguard.infrastructure.reporters.markdown import to_markdown

SUITE = """
version: 1
defaults: { model: tested, repeat: 2 }
judge: { model: judge }
prompts: { p: { user: hi } }
tests:
  - name: t
    prompt: p
    assert: [{ type: judge, rubric: polite }, { type: contains, value: answer }]
"""
LINE = "Judge model: 2,200 tokens, not counted above"


class CountingLLM:
    """Reports 10 + 5 tokens for the tested model and 1,000 + 100 for the judge."""

    def __init__(self, judge_reply: str) -> None:
        self.judge_reply = judge_reply

    def generate(self, request: GenerationRequest) -> Completion:
        judge = request.model == "judge"
        return Completion(
            text=self.judge_reply if judge else "answer",
            model=request.model,
            latency_ms=1,
            prompt_tokens=1000 if judge else 10,
            completion_tokens=100 if judge else 5,
        )

    def check_models(self, models: Iterable[str]) -> None:
        del models


def _run(judge_reply: str = '{"score": 5}') -> RunResult:
    return SuiteRunner(CountingLLM(judge_reply)).run(parse_suite(SUITE))


@pytest.mark.req("FR-55")
@pytest.mark.parametrize("reply", ['{"score": 5}', "not a score"])
def test_judge_tokens_are_counted_even_for_unusable_replies(reply: str) -> None:
    result = _run(reply)

    [stats] = result.variant_stats()
    assert result.judge_tokens == 2200
    assert (stats.prompt_tokens, stats.completion_tokens) == (20, 10)


def _console(result: RunResult) -> str:
    console = Console(record=True, width=120, file=StringIO())
    print_run(console, result)
    return console.export_text()


@pytest.mark.req("FR-55")
def test_reports_show_them_only_with_a_judge() -> None:
    result = _run()
    free = result.model_copy(update={"cases": []})
    assert free.judge_tokens is None

    for render in (_console, to_html, to_markdown):
        assert LINE in render(result)
        assert "Judge model" not in render(free)


@pytest.mark.req("FR-55")
def test_they_survive_saving(tmp_path: Path) -> None:
    save_result(_run(), tmp_path / "r.json")

    assert load_result(tmp_path / "r.json").judge_tokens == 2200


@pytest.mark.req("FR-55")
@pytest.mark.parametrize(
    ("prompt", "completion", "total"), [(None, None, None), (3, None, 3), (None, 4, 4), (3, 4, 7)]
)
def test_total_tokens(prompt: int | None, completion: int | None, total: int | None) -> None:
    reply = Completion("x", "m", 1, prompt_tokens=prompt, completion_tokens=completion)

    assert reply.total_tokens == total
