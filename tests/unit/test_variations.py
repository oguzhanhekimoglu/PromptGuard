"""Rewritten inputs and robustness (FR-53, FR-54)."""

from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from promptguard.application.comparator import compare
from promptguard.application.ranking import rank
from promptguard.application.robustness import robustness
from promptguard.application.runner import SuiteRunner
from promptguard.domain.results import AssertionResult, AttemptResult, CaseResult, RunResult
from promptguard.domain.variations import VARIATIONS, Variation, vary
from promptguard.errors import ConfigError
from promptguard.infrastructure.loader import parse_suite
from promptguard.infrastructure.providers.fake import FakeProvider
from promptguard.infrastructure.reporters.html import to_html
from promptguard.infrastructure.reporters.markdown import to_markdown

SUITE = """
version: 1
defaults: {{ model: m{defaults} }}
prompts: {{ p: {{ user: "{{{{ ticket }}}} {{{{ n }}}}" }} }}
tests:
  - name: şifre
    prompt: p
    tags: [smoke]
    vars: {{ ticket: "Şifremi unuttum!", n: 5 }}
    assert: [{{ type: contains, value: x }}]
    {first}
  - name: plain
    prompt: p
    vars: {{ ticket: "refund please", n: 5 }}
    assert: [{{ type: contains, value: x }}]
"""


def _suite_text(defaults: str = "", first: str = "") -> str:
    return SUITE.format(defaults=f", {defaults}" if defaults else "", first=first)


@pytest.mark.req("FR-53")
@pytest.mark.parametrize(
    ("variation", "text", "expected"),
    [
        ("ascii", "Şifremi unuttum, ığüşöç İĞÜÖÇ", "Sifremi unuttum, igusoc IGUOC"),
        ("ascii", "Łódź øre Đ é", "Lodz ore D e"),
        ("ascii", "жй 日本 ≠ ½ €", "жй 日本 ≠ ½ €"),
        ("typos", "password reset please now", "passowrd reset please now"),
        ("typos", "first1 second words again later", "fisrt1 second words agian later"),
        ("typos", "kısa bir söz", "kısa bir söz"),
        ("typos", "aaaaa aabbbb", "aaaaa aabbbb"),
        ("typos", "xxxyyz", "xxxyzy"),
        ("no_punctuation", 'Hi, "you" (there)! Really?', "Hi you there Really"),
        ("no_punctuation", "12,50 at 10:30: a.b@c.d. It's ok...", "12,50 at 10:30 a.b@c.d It's ok"),
    ],
)  # fmt: skip
def test_rewrites(variation: Variation, text: str, expected: str) -> None:
    assert vary(text, variation) == expected


@pytest.mark.req("FR-53")
@pytest.mark.req("NFR-02")
@given(st.text(), st.sampled_from(VARIATIONS))
def test_rewrites_are_deterministic(text: str, variation: Variation) -> None:
    assert vary(text, variation) == vary(text, variation)


@pytest.mark.req("FR-53")
@given(st.text())
def test_typos_only_reorder_letters(text: str) -> None:
    assert sorted(vary(text, "typos")) == sorted(text)


@pytest.mark.req("FR-53")
class TestSuiteExpansion:
    def test_defaults_apply_to_every_test_that_changes(self) -> None:
        suite = parse_suite(_suite_text("vary: { ticket: [ascii, typos] }"))

        cases = suite.cases()

        assert [c.name for c in cases] == [
            "şifre",
            "şifre [ascii]",
            "şifre [typos]",
            "plain",
            "plain [typos]",  # it has no accents, so `ascii` would repeat it
        ]
        assert cases[1].vars == {"ticket": "Sifremi unuttum!", "n": 5}
        assert cases[1].tags == ["smoke", "vary:ascii"]
        assert cases[1].varied_from == ("şifre", "ascii")
        assert cases[0].varied_from is None
        assert suite.tests[0].vars["ticket"] == "Şifremi unuttum!"

    def test_a_test_can_replace_or_turn_off_the_default(self) -> None:
        off = parse_suite(_suite_text("vary: { ticket: [typos] }", "vary: {}"))
        own = parse_suite(_suite_text("vary: { ticket: [typos] }", "vary: { ticket: [ascii] }"))

        assert [c.name for c in off.cases()] == ["şifre", "plain", "plain [typos]"]
        assert [c.name for c in own.cases()][:2] == ["şifre", "şifre [ascii]"]

    def test_variations_can_be_selected_by_tag(self) -> None:
        suite = parse_suite(_suite_text("vary: { ticket: [ascii] }"))

        assert [c.name for c in suite.select(tags={"vary:ascii"})] == ["şifre [ascii]"]

    @pytest.mark.parametrize(
        ("defaults", "first", "message"),
        [
            ("vary: { tiket: [ascii] }", "", "defaults.vary: no test has a text variable 'tiket'"),
            ("", "vary: { n: [ascii] }", "tests[0].vary: 'n' is not a text variable of this test"),
            ("", "vary: { ticket: [upper] }", "tests[0].vary.ticket[0]: Input should be"),
        ],
    )
    def test_mistakes_are_reported(self, defaults: str, first: str, message: str) -> None:
        with pytest.raises(ConfigError) as error:
            parse_suite(_suite_text(defaults, first))

        assert any(issue.startswith(message) for issue in error.value.issues)

    def test_the_runner_sends_the_rewritten_text(self) -> None:
        suite = parse_suite(_suite_text("vary: { ticket: [ascii] }"))

        result = SuiteRunner(FakeProvider()).run(suite)

        varied = result.cases[1]
        assert varied.rendered_prompt == "[user]\nSifremi unuttum! 5"
        assert (varied.base_case, varied.variation, varied.question) == ("şifre", "ascii", "şifre")
        assert (result.cases[0].base_case, result.cases[0].question) == (None, "şifre")


def _case(
    name: str, passed: int, variation: str | None = None, variant: str = "m", total: int = 4
) -> CaseResult:
    return CaseResult(
        case=f"{name} [{variation}]" if variation else name,
        base_case=name if variation else None,
        variation=variation,
        variant=variant,
        model="m",
        prompt="p",
        pass_threshold=1,
        attempts=tuple(
            AttemptResult(
                index=i, assertions=(AssertionResult(type="x", passed=i < passed, reason=""),)
            )
            for i in range(total)
        ),
    )


def _run(*cases: CaseResult) -> RunResult:
    return RunResult(
        promptguard_version="1",
        suite="s",
        started_at=datetime(2026, 12, 24, tzinfo=UTC),
        duration_s=1,
        cases=list(cases),
    )


@pytest.mark.req("FR-54")
class TestRobustness:
    def test_compares_each_rewrite_with_its_original(self) -> None:
        cases = [_case(f"c{i}", 4) for i in range(6)]
        cases += [_case(f"c{i}", 1, "typos") for i in range(6)]
        cases += [_case(f"c{i}", 4, "ascii") for i in range(2)]

        typos, ascii_ = robustness(_run(*cases))

        assert (typos.variant, typos.variation, typos.cases) == ("m", "typos", 6)
        assert (typos.original_rate, typos.varied_rate) == (1.0, 0.25)
        assert typos.p_value == pytest.approx(2 / 2**6)  # six of six dropped, two rows tested
        assert (ascii_.cases, ascii_.original_rate, ascii_.p_value) == (2, 1.0, 1.0)

    def test_a_rewrite_without_its_original_is_left_out(self) -> None:
        run = _run(_case("a", 4, "typos"), _case("a", 4, variant="other"))

        assert robustness(run) == []

    def test_reports_show_it_only_when_there_is_something_to_show(self) -> None:
        plain, varied = _run(_case("a", 4)), _run(_case("a", 4), _case("a", 2, "typos"))
        title = "Rewritten inputs against the originals"

        for render in (to_html, to_markdown):
            assert title not in render(plain)
            assert title in render(varied)
        assert "| m | typos | 1 | 100% | 50% | 0.500 |" in to_markdown(varied)

    def test_copies_of_one_question_do_not_add_evidence_to_a_comparison(self) -> None:
        def run(passed: int, kinds: tuple[str | None, ...]) -> RunResult:
            return _run(*(_case(f"c{i}", passed, k) for i in range(4) for k in kinds))

        single = compare(run(4, (None,)), run(3, (None,)), alpha=0.05).variants[0]
        triple_kinds = (None, "ascii", "typos")
        triple = compare(run(4, triple_kinds), run(3, triple_kinds), alpha=0.05).variants[0]

        assert triple.p_value == single.p_value == pytest.approx(2 / 2**4)
        assert (triple.cases, triple.baseline_rate, triple.current_rate) == (12, 1.0, 0.75)

    def test_copies_of_one_question_do_not_add_evidence_to_a_ranking(self) -> None:
        kinds = (None, "ascii", "typos")
        cases = [
            _case(f"c{i}", passed, k, variant)
            for variant, passed in (("good", 4), ("bad", 3))
            for i in range(4)
            for k in kinds
        ]

        ranking = rank(_run(*cases))

        assert ranking.variants[1].p_value == pytest.approx(2 / 2**4)
        assert not ranking.variants[1].behind

    def test_a_question_weighs_the_same_with_and_without_copies(self) -> None:
        old = _run(_case("a", 4), _case("a", 4, "typos"), _case("a", 4, "ascii"), _case("b", 4))
        new = _run(_case("a", 4), _case("a", 4, "typos"), _case("a", 4, "ascii"), _case("b", 0))

        assert compare(old, new, alpha=0.05).variants[0].current_rate == 0.5
        assert new.variant_stats()[0].mean_rate == 0.5
