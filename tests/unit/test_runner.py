"""Suite runner (FR-24..FR-28, NFR-11, NFR-13)."""

import itertools
from collections.abc import Iterable

import pytest
import yaml

from promptguard.application.runner import SuiteRunner
from promptguard.domain.models import Suite
from promptguard.domain.ports import Completion, GenerationRequest
from promptguard.domain.results import CaseResult
from promptguard.infrastructure.loader import parse_suite
from promptguard.infrastructure.providers.fake import FakeProvider

SUITE = """
version: 1
defaults:
  model: small
  options: { temperature: 0 }
  repeat: 1
prompts:
  classify:
    system: Classify the ticket.
    user: "Ticket: {{ ticket }}"
  classify_v2:
    user: "Category of: {{ ticket }}"
tests:
  - name: refund is billing
    prompt: classify
    tags: [smoke]
    vars: { ticket: refund please }
    assert:
      - { type: contains, value: billing }
  - name: crash is technical
    prompt: classify
    vars: { ticket: app crashes }
    assert:
      - { type: contains, value: technical }
"""


def _suite(**patch: object) -> Suite:
    data = yaml.safe_load(SUITE)
    data.update(patch)
    return parse_suite(yaml.safe_dump(data))


def _provider() -> FakeProvider:
    return FakeProvider({"refund": "billing", "crash": "technical"})


class TestBasicRun:
    @pytest.mark.req("FR-24")
    def test_runs_all_cases_and_reports_pass(self) -> None:
        result = SuiteRunner(_provider()).run(_suite(), suite_name="s.yaml")

        assert [c.case for c in result.cases] == ["refund is billing", "crash is technical"]
        assert all(c.status == "passed" for c in result.cases)
        assert result.ok
        assert result.suite == "s.yaml"
        assert result.summary.total == 2

    def test_failed_assertion_marks_case_failed(self) -> None:
        result = SuiteRunner(FakeProvider(default_response="other")).run(_suite())

        assert {c.status for c in result.cases} == {"failed"}
        assert not result.ok
        reason = result.cases[0].attempts[0].assertions[0].reason
        assert "does not contain 'billing'" in reason

    @pytest.mark.req("FR-06")
    @pytest.mark.req("FR-08")
    @pytest.mark.req("FR-11")
    def test_request_contains_rendered_prompt_model_and_options(self) -> None:
        provider = _provider()

        SuiteRunner(provider).run(_suite(), cases=_suite().tests[:1])

        (request,) = provider.requests
        assert request.model == "small"
        assert request.options == {"temperature": 0}
        assert [m.role for m in request.messages] == ["system", "user"]
        assert request.messages[1].content == "Ticket: refund please"

    def test_only_selected_cases_run(self) -> None:
        suite = _suite()

        result = SuiteRunner(_provider()).run(suite, cases=suite.select(tags={"smoke"}))

        assert [c.case for c in result.cases] == ["refund is billing"]

    def test_records_output_and_latency(self) -> None:
        attempt = SuiteRunner(_provider()).run(_suite()).cases[0].attempts[0]

        assert attempt.output == "billing"
        assert attempt.latency_ms is not None

    def test_duration_uses_injected_clock(self) -> None:
        ticks = itertools.count(start=100.0, step=2.5)

        result = SuiteRunner(_provider(), clock=lambda: next(ticks)).run(_suite())

        assert result.duration_s == pytest.approx(2.5)

    def test_rejects_invalid_concurrency(self) -> None:
        with pytest.raises(ValueError, match="at least 1"):
            SuiteRunner(_provider(), concurrency=0)


@pytest.mark.req("FR-25")
class TestRepeat:
    """Decision table: repeat x pass_threshold -> status."""

    @staticmethod
    def _flaky(pattern: str) -> FakeProvider:
        replies = itertools.cycle(pattern)
        return FakeProvider(responder=lambda _: "billing" if next(replies) == "1" else "nope")

    @pytest.mark.parametrize(
        ("pattern", "threshold", "rate", "status"),
        [
            ("111", 1.0, 1.0, "passed"),
            ("110", 1.0, 2 / 3, "failed"),
            ("110", 0.66, 2 / 3, "passed"),
            ("110", 0.67, 2 / 3, "failed"),  # 2/3 = 0.666... is below 0.67
            ("100", 0.67, 1 / 3, "failed"),
            ("000", 0.0, 0.0, "passed"),
        ],
    )
    def test_pass_rate_against_threshold(
        self, pattern: str, threshold: float, rate: float, status: str
    ) -> None:
        suite = _suite(defaults={"model": "small", "repeat": 3, "pass_threshold": threshold})

        case = SuiteRunner(self._flaky(pattern)).run(suite, cases=suite.tests[:1]).cases[0]

        assert len(case.attempts) == 3
        assert case.pass_rate == pytest.approx(rate)
        assert case.status == status

    @pytest.mark.req("FR-04")
    def test_case_level_overrides_defaults(self) -> None:
        data = yaml.safe_load(SUITE)
        data["tests"][0].update(repeat=2, pass_threshold=0.5)
        suite = parse_suite(yaml.safe_dump(data))

        case = SuiteRunner(self._flaky("10")).run(suite, cases=suite.tests[:1]).cases[0]

        assert len(case.attempts) == 2
        assert case.pass_threshold == 0.5
        assert case.status == "passed"


@pytest.mark.req("FR-26")
def test_matrix_runs_every_case_on_every_variant() -> None:
    suite = _suite(
        variants=[
            {"model": "small"},
            {"model": "big", "options": {"temperature": 0.7}},
            {"model": "small", "label": "small-v2", "prompts": {"classify": "classify_v2"}},
        ]
    )
    provider = _provider()

    result = SuiteRunner(provider).run(suite)

    assert [(c.variant, c.case) for c in result.cases] == [
        ("small", "refund is billing"),
        ("small", "crash is technical"),
        ("big", "refund is billing"),
        ("big", "crash is technical"),
        ("small-v2", "refund is billing"),
        ("small-v2", "crash is technical"),
    ]
    assert result.cases[4].prompt == "classify_v2"
    big_request = next(r for r in provider.requests if r.model == "big")
    assert big_request.options == {"temperature": 0.7}
    v2_request = provider.requests[-1]
    assert v2_request.messages[0].content.startswith("Category of:")


@pytest.mark.req("FR-27")
def test_concurrent_run_keeps_deterministic_order() -> None:
    suite = _suite(variants=[{"model": f"m{i}"} for i in range(5)])

    result = SuiteRunner(FakeProvider(default_response="x", delay_s=0.01), concurrency=4).run(suite)

    assert [c.variant for c in result.cases] == [f"m{i}" for i in range(5) for _ in range(2)]


class ExplodingProvider:
    """Fails for prompts containing 'crash'."""

    def __init__(self) -> None:
        self.calls = 0

    def generate(self, request: GenerationRequest) -> Completion:
        self.calls += 1
        if "crash" in request.messages[-1].content:
            raise ConnectionError("model went away")
        return Completion(text="billing", model=request.model, latency_ms=1)

    def check_models(self, models: Iterable[str]) -> None:
        del models


@pytest.mark.req("FR-28")
@pytest.mark.req("NFR-11")
class TestErrorIsolation:
    def test_provider_error_marks_only_that_case(self) -> None:
        provider = ExplodingProvider()

        result = SuiteRunner(provider).run(_suite())

        ok, broken = result.cases
        assert ok.status == "passed"
        assert broken.status == "error"
        assert broken.attempts[0].error == "ConnectionError: model went away"
        assert provider.calls == 2

    def test_partial_errors_count_as_failed_attempts(self) -> None:
        replies = iter(["billing", "boom", "billing"])

        def responder(_: GenerationRequest) -> str:
            reply = next(replies)
            if reply == "boom":
                raise TimeoutError("slow")
            return reply

        suite = _suite(defaults={"model": "small", "repeat": 3, "pass_threshold": 0.6})
        case = SuiteRunner(FakeProvider(responder=responder)).run(suite, cases=suite.tests[:1])

        assert case.cases[0].status == "passed"
        assert case.cases[0].pass_rate == pytest.approx(2 / 3)

    def test_assertion_crash_is_recorded(self) -> None:
        data = yaml.safe_load(SUITE)
        data["tests"][0]["assert"].insert(0, {"type": "similar", "value": "billing"})
        suite = parse_suite(yaml.safe_dump(data))

        # No embedder given -> `similar` raises; the case errors but the run continues.
        result = SuiteRunner(_provider()).run(suite)

        first = result.cases[0]
        assert first.status == "error"
        assert first.attempts[0].output == "billing"
        error = first.attempts[0].error
        assert error is not None
        assert "assertion `similar` failed to run" in error
        assert result.cases[1].status == "passed"

    def test_template_error_at_runtime_is_recorded(self) -> None:
        data = yaml.safe_load(SUITE)
        data["prompts"]["classify"]["user"] = "{{ ticket.missing_attribute }}"
        suite = parse_suite(yaml.safe_dump(data))

        result = SuiteRunner(_provider()).run(suite)

        assert {c.status for c in result.cases} == {"error"}
        error = result.cases[0].attempts[0].error
        assert error is not None
        assert "rendering failed" in error


@pytest.mark.req("FR-19")
@pytest.mark.req("FR-20")
def test_services_are_wired_for_judge_and_similarity() -> None:
    data = yaml.safe_load(SUITE)
    data["judge"] = {"model": "judge-model"}
    data["tests"][0]["assert"] += [
        {"type": "similar", "value": "billing", "threshold": 0.9},
        {"type": "judge", "rubric": "is billing", "min_score": 4},
    ]
    suite = parse_suite(yaml.safe_dump(data))
    provider = FakeProvider(
        responder=lambda r: (
            '{"score": 5, "reason": "correct"}' if r.model == "judge-model" else "billing"
        )
    )

    result = SuiteRunner(provider, embedder=provider).run(suite, cases=suite.tests[:1])

    case = result.cases[0]
    assert case.status == "passed", case.attempts[0].assertions
    assert [a.type for a in case.attempts[0].assertions] == ["contains", "similar", "judge"]


@pytest.mark.req("NFR-13")
def test_keyboard_interrupt_returns_partial_results() -> None:
    seen: list[CaseResult] = []

    def stop_after_first(result: CaseResult) -> None:
        seen.append(result)
        raise KeyboardInterrupt

    result = SuiteRunner(_provider(), on_case_done=stop_after_first).run(_suite())

    assert result.interrupted
    assert not result.ok
    assert len(result.cases) == 1
    assert seen == result.cases


def test_progress_callback_receives_every_case() -> None:
    seen: list[str] = []

    SuiteRunner(_provider(), on_case_done=lambda c: seen.append(c.case)).run(_suite())

    assert sorted(seen) == ["crash is technical", "refund is billing"]
