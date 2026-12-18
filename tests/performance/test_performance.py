"""Performance efficiency (NFR-03..NFR-05), measured with the offline fake provider."""

import time

import pytest
import yaml

from promptguard.application.runner import SuiteRunner
from promptguard.domain.models import Suite
from promptguard.infrastructure.loader import parse_suite
from promptguard.infrastructure.providers.fake import FakeProvider


def _suite(cases: int) -> Suite:
    data = {
        "version": 1,
        "defaults": {"model": "fake"},
        "prompts": {"p": {"user": "Question {{ n }}"}},
        "tests": [
            {
                "name": f"case {n}",
                "prompt": "p",
                "vars": {"n": n},
                "assert": [
                    {"type": "contains", "value": "answer"},
                    {"type": "regex", "pattern": r"answer \w+"},
                    {"type": "max_length", "value": 100},
                ],
            }
            for n in range(cases)
        ],
    }
    return parse_suite(yaml.safe_dump(data))


@pytest.mark.req("NFR-03")
@pytest.mark.req("NFR-04")
def test_overhead_for_500_cases() -> None:
    suite = _suite(500)
    runner = SuiteRunner(FakeProvider(default_response="answer fortytwo"))

    started = time.perf_counter()
    result = runner.run(suite)
    elapsed = time.perf_counter() - started

    assert result.summary.passed == 500
    assert elapsed < 10, f"500 cases took {elapsed:.2f}s (NFR-04: < 10 s)"
    assert elapsed / 500 < 0.020, f"{elapsed / 500 * 1000:.1f} ms per case (NFR-03: < 20 ms)"


@pytest.mark.req("NFR-05")
def test_concurrency_speeds_up_slow_models() -> None:
    suite = _suite(16)
    provider = FakeProvider(default_response="answer x", delay_s=0.05)

    def timed(concurrency: int) -> float:
        started = time.perf_counter()
        SuiteRunner(provider, concurrency=concurrency).run(suite)
        return time.perf_counter() - started

    serial, parallel = timed(1), timed(4)

    assert serial / parallel >= 2.5, f"speed-up only {serial / parallel:.1f}x (NFR-05: >= 2.5x)"
