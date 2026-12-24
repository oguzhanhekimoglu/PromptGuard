"""An edited test must not be mistaken for a worse model (FR-61)."""

import pytest

from promptguard.application.comparator import Comparison, compare
from promptguard.application.runner import SuiteRunner
from promptguard.domain.results import RunResult
from promptguard.infrastructure.loader import parse_suite
from promptguard.infrastructure.providers import FakeProvider

pytestmark = pytest.mark.req("FR-61")

SUITE = """
version: 1
defaults: { model: m, repeat: 10 }
judge: { model: judge-a }
prompts:
  p: { system: Be brief., user: "{{ q }}" }
tests:
  - name: edited
    prompt: p
    vars: { q: one }
    history: [{ user: Hi, assistant: Hello }]
    assert:
      - { type: contains, value: yes }
      - { type: max_length, value: 50 }
  - name: untouched
    prompt: p
    vars: { q: two }
    assert: [{ type: contains, value: "yes" }]
""".replace("value: yes", 'value: "yes"')


def _run(text: str) -> RunResult:
    return SuiteRunner(FakeProvider(default_response="yes")).run(parse_suite(text))


def _compare(old: str, new: str, alpha: float | None = 0.05) -> Comparison:
    assert SUITE.count(old) == 1
    return compare(_run(SUITE), _run(SUITE.replace(old, new)), alpha=alpha)


@pytest.mark.parametrize("alpha", [None, 0.05])
def test_a_new_expectation_is_not_a_regression(alpha: float | None) -> None:
    old = '{ type: contains, value: "yes" }\n      - { type: max_length'
    comparison = _compare(old, old.replace("yes", "no"), alpha)

    assert [(d.key, d.change) for d in comparison.diffs] == [
        ("m :: edited", "edited"),
        ("m :: untouched", "unchanged"),
    ]
    assert (comparison.diffs[0].baseline_rate, comparison.diffs[0].current_rate) == (1.0, 0.0)
    assert not comparison.has_regressions
    assert comparison.warnings[0] == (
        "1 case(s) were edited since the baseline (assert) and are not compared; "
        "record a new baseline"
    )


def test_edited_cases_do_not_count_for_the_variant() -> None:
    comparison = _compare("q: one", "q: three")

    assert "(vars.q)" in comparison.warnings[0]
    assert comparison.variants[0].cases == 1


@pytest.mark.parametrize(
    ("old", "new"),
    [("assistant: Hello", "assistant: Bye"), ("value: 50", "value: 51")],
)
def test_other_edits(old: str, new: str) -> None:
    assert _compare(old, new).diffs[0].change == "edited"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("Be brief.", "Be very brief."),  # the prompt is what is being tested
        ("model: m,", "model: m, pass_threshold: 0.5,"),
        ("q: one }", "q: one, shop: Shoes }"),  # a new prompt may need more variables
        ("judge-a", "judge-b"),  # not used by these tests
        ("value: 50 }", "value: 50, not: false }"),
        (
            '- { type: contains, value: "yes" }\n      - { type: max_length, value: 50 }',
            '- { type: max_length, value: 50 }\n      - { type: contains, value: "yes" }',
        ),
    ],
)
def test_harmless_changes_are_still_compared(old: str, new: str) -> None:
    comparison = _compare(old, new)

    assert [d.change for d in comparison.diffs] == ["unchanged", "unchanged"]


def test_another_judge_or_embedding_model_is_another_yardstick() -> None:
    suite = SUITE.replace(
        '[{ type: contains, value: "yes" }]',
        "[{ type: judge, rubric: Polite }, { type: similar, value: yes please }]",
    )
    old = _run(suite)
    new = _run(suite.replace("judge-a", "judge-b") + "embedding: { model: other }\n")

    assert "(embedding, judge)" in compare(old, new).warnings[0]


def test_results_from_older_versions_can_still_be_compared() -> None:
    old = _run(SUITE)
    old = old.model_copy(
        update={"cases": [c.model_copy(update={"fingerprint": {}}) for c in old.cases]}
    )

    assert [d.change for d in compare(old, _run(SUITE)).diffs] == ["unchanged", "unchanged"]
