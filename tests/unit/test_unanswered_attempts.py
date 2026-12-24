"""A failed request is not a wrong answer (FR-62)."""

import io

import pytest
from rich.console import Console

from promptguard.application.comparator import compare
from promptguard.application.ranking import rank
from promptguard.application.robustness import robustness
from promptguard.application.runner import SuiteRunner
from promptguard.domain.ports import Completion, GenerationRequest
from promptguard.domain.results import RunResult
from promptguard.infrastructure.loader import parse_suite
from promptguard.infrastructure.providers import FakeProvider
from promptguard.infrastructure.reporters.console import print_ranking

pytestmark = pytest.mark.req("FR-62")

CHECK = "type: contains, value: ok"
SUITE = """
version: 1
defaults: { repeat: 10, vary: { q: [no_punctuation] } }
variants: [{ model: a }, { model: b }]
prompts: { p: { user: "{{ q }}" } }
tests:
""" + "".join(
    f"  - {{ name: t{i}, prompt: p, vars: {{ q: q{i}. }}, assert: [{{ {CHECK} }}] }}\n"
    for i in range(8)
)


class Busy(FakeProvider):
    """Gives up on some requests; whatever it answers is right."""

    def __init__(self, answered: int, *, only: str = "") -> None:
        super().__init__(default_response="ok")
        self.answered, self.only = answered, only

    def generate(self, request: GenerationRequest) -> Completion:
        affected = self.only in f"{request.model} {request.messages[-1].content}"
        if affected and request.attempt >= self.answered:
            raise TimeoutError("server busy")
        return super().generate(request)


def _run(provider: FakeProvider) -> RunResult:
    return SuiteRunner(provider).run(parse_suite(SUITE))


GOOD = _run(FakeProvider(default_response="ok"))


@pytest.mark.parametrize("alpha", [None, 0.05])
def test_a_busy_server_is_not_a_regression(alpha: float | None) -> None:
    busy = _run(Busy(4))
    comparison = compare(GOOD, busy, alpha=alpha)

    assert not busy.ok
    assert not comparison.has_regressions
    assert {d.change for d in comparison.diffs} == {"unchanged"}
    assert comparison.diffs[0].current_rate == 1.0
    assert comparison.warnings[0] == (
        "0 attempt(s) in the baseline and 192 in the current run ended in an error; "
        "only answered attempts are compared"
    )


def test_a_case_without_any_answer_is_not_compared() -> None:
    comparison = compare(GOOD, _run(Busy(0, only="a q0.")), alpha=0.05)

    first = comparison.diffs[0]
    assert (first.key, first.change) == ("a :: t0", "error")
    assert (first.baseline_rate, first.current_rate) == (1.0, None)
    assert len(comparison.of("error")) == 1
    assert comparison.variants[0].cases == comparison.variants[1].cases - 1


def test_wrong_answers_still_count_next_to_errors() -> None:
    class Wrong(Busy):
        def generate(self, request: GenerationRequest) -> Completion:
            return Completion(super().generate(request).text.replace("ok", "no"), "m", 1)

    assert compare(GOOD, _run(Wrong(6)), alpha=0.05).has_regressions


def test_errors_do_not_cost_a_variant_its_rank() -> None:
    ranking = rank(_run(Busy(4, only="b ")))

    assert [v.rate for v in ranking.variants] == [1.0, 1.0]
    assert ranking.unanswered == 96
    out = io.StringIO()
    print_ranking(Console(file=out, width=200), ranking)
    assert "96 attempt(s) ended in an error and were left out" in out.getvalue()


def test_a_case_one_variant_never_answered_is_not_ranked() -> None:
    assert rank(_run(Busy(0, only="b q0."))).cases == rank(GOOD).cases - 1


def test_errors_do_not_make_a_variant_look_fragile() -> None:
    rows = robustness(_run(Busy(0, only=" q0.")))

    assert [(r.cases, r.varied_rate) for r in rows] == [(7, 1.0), (7, 1.0)]


def test_mean_rate_of_the_panel() -> None:
    assert {v.mean_rate for v in _run(Busy(4)).variant_stats()} == {1.0}
    assert {v.mean_rate for v in _run(Busy(0)).variant_stats()} == {0.0}
