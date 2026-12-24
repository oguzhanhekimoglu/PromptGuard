"""Judge calibration: agreement (FR-48), files and labelling (FR-47), rubric variables (FR-49)."""

import io
import random
from collections.abc import Callable
from pathlib import Path
from statistics import quantiles

import pytest
from hypothesis import given
from hypothesis import strategies as st
from rich.console import Console

from promptguard.application.calibrator import calibrate
from promptguard.domain.agreement import Agreement, kappa_interval, weighted_kappa
from promptguard.domain.calibration import CalibrationResult, CalibrationSet, Labels, ScoredItem
from promptguard.domain.ports import GenerationRequest
from promptguard.errors import ConfigError, ProviderUnavailableError
from promptguard.infrastructure.loader import (
    load_calibration,
    load_labels,
    parse_suite,
    save_labels,
)
from promptguard.infrastructure.providers.fake import FakeProvider
from promptguard.infrastructure.reporters.calibration import print_calibration
from promptguard.labelling import label_items

SCORE = st.integers(1, 5)


@pytest.mark.req("FR-48")
class TestAgreement:
    def test_known_kappa(self) -> None:
        # By hand: observed = 1/4; by chance = (0+1+4+4 + 0+1+4+4 + 4+1+0+0 + 9+4+1+1)/16 = 38/16.
        pairs = [(1, 1), (1, 2), (3, 3), (4, 3)]
        assert weighted_kappa(pairs) == pytest.approx(1 - (2 / 4) / (38 / 16))

    def test_opposite_scores_are_negative(self) -> None:
        assert weighted_kappa([(1, 5), (5, 1)]) == pytest.approx(-1)

    def test_a_judge_that_always_says_the_same_is_worthless(self) -> None:
        assert weighted_kappa([(1, 3), (3, 3), (5, 3)]) == pytest.approx(0)

    def test_undefined_without_any_variation(self) -> None:
        figures = Agreement.of([(5, 5)] * 3, min_score=4)
        assert (figures.kappa, figures.kappa_low, figures.kappa_high) == (None, None, None)
        assert figures.exact == 1

    def test_all_figures(self) -> None:
        figures = Agreement.of([(5, 5), (3, 4), (2, 5), (4, 3), (1, 1)], min_score=4)

        assert figures.count == 5
        assert figures.exact == pytest.approx(2 / 5)
        assert figures.within_one == pytest.approx(4 / 5)
        assert figures.bias == pytest.approx(3 / 5)
        assert figures.false_passes == 2
        assert figures.false_failures == 1

    def test_pass_mark_and_distance_boundaries(self) -> None:
        # 4 is a pass on both sides, and two points apart is not "within one".
        figures = Agreement.of([(4, 5), (5, 4), (4, 4), (1, 3)], min_score=4)

        assert (figures.false_passes, figures.false_failures) == (0, 0)
        assert figures.within_one == pytest.approx(3 / 4)

    def test_interval_covers_the_middle_95_percent(self) -> None:
        pairs = [(1, 2), (2, 2), (3, 5), (4, 4), (5, 4), (5, 5), (1, 1), (2, 4)]
        rng = random.Random(99)  # noqa: S311 - independent resampling
        kappas = [weighted_kappa(rng.choices(pairs, k=len(pairs))) for _ in range(4000)]
        cuts = quantiles([k for k in kappas if k is not None], n=40)

        figures = Agreement.of(pairs, min_score=4)

        assert figures.kappa_low == pytest.approx(cuts[0], abs=0.05)
        assert figures.kappa_high == pytest.approx(cuts[-1], abs=0.03)

    def test_no_scores(self) -> None:
        with pytest.raises(ValueError, match="no scores"):
            Agreement.of([], min_score=4)

    def test_interval_is_repeatable_and_narrows_with_more_answers(self) -> None:
        rng = random.Random(1)  # noqa: S311
        pairs = [(h, min(5, max(1, h + rng.choice([-1, 0, 0, 1])))) for h in [1, 2, 3, 4, 5] * 20]
        kappa = weighted_kappa(pairs)
        few, many = kappa_interval(pairs[:15]), kappa_interval(pairs)

        assert many == kappa_interval(pairs)
        assert kappa is not None
        assert few[0] is not None
        assert few[1] is not None
        assert many[0] is not None
        assert many[1] is not None
        assert many[0] < kappa < many[1]
        assert many[1] - many[0] < few[1] - few[0]


@pytest.mark.req("FR-48")
@given(st.lists(st.tuples(SCORE, SCORE), min_size=1, max_size=20))
def test_kappa_bounds_and_symmetry(pairs: list[tuple[int, int]]) -> None:
    kappa = weighted_kappa(pairs)
    mirrored = weighted_kappa([(j, h) for h, j in pairs])

    assert kappa == (None if mirrored is None else pytest.approx(mirrored))
    if kappa is not None:
        assert -1 - 1e-9 <= kappa <= 1
        assert (kappa == 1) == all(h == j for h, j in pairs)


def _dataset(count: int = 3) -> CalibrationSet:
    return CalibrationSet.model_validate(
        {
            "judge": {"model": "judge-a"},
            "rubric": "Question: {{ q }}",
            "items": [
                {"id": f"i{n}", "vars": {"q": f"q{n}"}, "output": f"out{n}"} for n in range(count)
            ],
        }
    )


@pytest.mark.req("FR-48")
class TestCalibrate:
    def test_scores_labelled_items_only(self) -> None:
        provider = FakeProvider({"out0": '{"score": 5, "reason": "good"}', "out2": "no idea"})

        result = calibrate(_dataset(), Labels(scores={"i0": 4, "i2": 1}), provider)

        assert result.model == "judge-a"
        assert [(i.id, i.human, i.judge) for i in result.items] == [("i0", 4, 5), ("i2", 1, None)]
        assert result.items[0].reason == "good"
        assert "unusable judge reply" in result.items[1].reason
        assert result.unusable == 1
        assert result.agreement is not None
        assert result.agreement.count == 1

    def test_judge_gets_the_rendered_rubric(self) -> None:
        provider = FakeProvider(default_response='{"score": 3}')

        calibrate(_dataset(1), Labels(scores={"i0": 3}), provider, model="other")

        [request] = provider.requests
        assert request.model == "other"
        assert request.options == {"temperature": 0}
        assert "Question: q0" in request.messages[1].content

    def test_no_usable_reply(self) -> None:
        result = calibrate(_dataset(1), Labels(scores={"i0": 3}), FakeProvider())
        assert result.agreement is None
        assert not result.reaches(-1)

    def test_provider_failure_is_not_hidden(self) -> None:
        def fail(request: GenerationRequest) -> str:
            raise ProviderUnavailableError("down")

        with pytest.raises(ProviderUnavailableError):
            calibrate(
                _dataset(),
                Labels(scores={"i0": 1}),
                FakeProvider(responder=fail),
                concurrency=2,
            )

    def test_reaches_includes_the_limit(self) -> None:
        provider = FakeProvider({"out0": '{"score": 1}', "out1": '{"score": 5}'})
        result = calibrate(_dataset(2), Labels(scores={"i0": 1, "i1": 5}), provider)
        assert result.reaches(1.0)

    def test_disagreements_worst_first(self) -> None:
        scores = [("a", 5, 4), ("b", 5, 3), ("c", 1, 5), ("d", 1, None)]
        result = CalibrationResult(
            model="m",
            min_score=4,
            items=tuple(ScoredItem(id=i, human=h, judge=j, reason="") for i, h, j in scores),
            agreement=None,
        )
        assert [i.id for i in result.disagreements()] == ["c", "b"]


@pytest.mark.req("FR-48")
class TestReport:
    def _text(self, results: list[CalibrationResult], min_kappa: float = 0.6) -> str:
        buffer = io.StringIO()
        print_calibration(Console(file=buffer, width=200), results, min_kappa=min_kappa)
        return buffer.getvalue()

    def test_good_and_useless_judge(self) -> None:
        labels = Labels(scores={"i0": 1, "i1": 5})
        good = FakeProvider({"out0": '{"score": 1}', "out1": '{"score": 5}'})
        bad = FakeProvider({"out0": '{"score": 5, "reason": "[b]"}', "out1": '{"score": 5}'})
        text = self._text(
            [
                calibrate(_dataset(2), labels, good),
                calibrate(_dataset(2), labels, bad, model="bad"),
                calibrate(_dataset(2), labels, FakeProvider(), model="mute"),
            ]
        )

        assert text.count("OK") == 1
        assert text.count("LOW") == 2
        assert "only 2 answer(s) scored" in text
        assert "i0: human 1, judge 5 - [b]" in text
        assert "+2.00" in text

    def test_no_warning_with_enough_scores(self) -> None:
        labels = Labels(scores={f"i{n}": 1 + n % 5 for n in range(30)})
        result = calibrate(_dataset(30), labels, FakeProvider(default_response='{"score": 3}'))
        assert "warning" not in self._text([result])


@pytest.mark.req("FR-47")
class TestFiles:
    @pytest.mark.parametrize(
        ("change", "problem"),
        [
            ("items: [{id: a, output: x}, {id: a, output: y}]", "duplicate item id 'a'"),
            ("items: [{id: a, output: x}]\nrubric: '{{ q }}'", "missing vars for the rubric: q"),
            ("items: []", "items"),
            ("items: [{id: a, output: x}]\nmin_score: 6", "min_score"),
        ],
    )
    def test_invalid_sets(self, tmp_path: Path, change: str, problem: str) -> None:
        path = tmp_path / "set.yaml"
        rubric = "" if "rubric" in change else "\nrubric: r"
        path.write_text(f"judge: {{model: m}}{rubric}\n{change}\n", encoding="utf-8")

        with pytest.raises(ConfigError, match="invalid calibration file") as info:
            load_calibration(path)
        assert any(problem in issue for issue in info.value.issues)

    def test_labels_round_trip(self, tmp_path: Path) -> None:
        path = tmp_path / "sub" / "x.labels.yaml"
        assert load_labels(path) == Labels()

        save_labels(Labels(scores={"b": 2, "a": 5}), path)

        assert load_labels(path).scores == {"a": 5, "b": 2}
        assert [p.name for p in path.parent.iterdir()] == ["x.labels.yaml"]

    @pytest.mark.parametrize("score", ["0", "6", "3.5", "true", "good"])
    def test_invalid_label(self, tmp_path: Path, score: str) -> None:
        path = tmp_path / "x.yaml"
        path.write_text(f"scores: {{a: {score}}}", encoding="utf-8")
        with pytest.raises(ConfigError, match="invalid labels file"):
            load_labels(path)


@pytest.mark.req("FR-47")
class TestLabelling:
    def _run(
        self, keys: list[str], labels: Labels | None = None, count: int = 3
    ) -> tuple[Labels, list[Labels], str]:
        buffer, saved = io.StringIO(), list[Labels]()
        answers = iter(keys)
        ask: Callable[[], str] = lambda: next(answers)  # noqa: E731
        result = label_items(
            Console(file=buffer, width=100),
            _dataset(count),
            labels or Labels(),
            ask=ask,
            save=saved.append,
        )
        return result, saved, buffer.getvalue()

    def test_scores_everything_and_saves_each_time(self) -> None:
        result, saved, text = self._run(["1", " 5 ", "3"])

        assert sorted(result.scores.values()) == [1, 3, 5]
        assert [len(s.scores) for s in saved] == [1, 2, 3]
        assert "3 / 3" in text
        assert all(f"Question: q{n}" in text and f"out{n}" in text for n in range(3))

    def test_continues_where_the_rater_stopped(self) -> None:
        result, _, text = self._run(["2", "2"], Labels(scores={"i1": 4}))

        assert result.scores == {"i0": 2, "i1": 4, "i2": 2}
        assert "out1" not in text
        assert "2 / 3" in text

    def test_quit_skip_and_invalid_keys(self) -> None:
        result, saved, text = self._run(["9", "", "s", "Q"])

        assert (result, saved) == (Labels(), [])
        assert text.count("Please type one of the keys") == 2

    def test_back_corrects_the_previous_score(self) -> None:
        result, _, _ = self._run(["b", "1", "b", "5", "q"])
        assert list(result.scores.values()) == [5]

    def test_back_goes_one_step_and_stops_at_the_first(self) -> None:
        _, _, text = self._run(["b", "s", "s", "b", "q"])
        shown = [line.strip("\u2500 ") for line in text.splitlines() if " / 3" in line]
        assert shown == ["1 / 3", "1 / 3", "2 / 3", "3 / 3", "2 / 3"]

    def test_nothing_left_to_score(self) -> None:
        labels = Labels(scores={"i0": 1})
        assert self._run([], labels, count=1) == (labels, [], "")


@pytest.mark.req("FR-49")
class TestRubricVariables:
    SUITE = (
        "defaults: {{model: m}}\njudge: {{model: j}}\nprompts: {{p: {{user: hi}}}}\n"
        "tests: [{{name: t, prompt: p, vars: {vars}, "
        "assert: [{{type: judge, rubric: 'Answers {{{{ question }}}}'}}]}}]\n"
    )

    def test_missing_variable_is_found_before_the_run(self) -> None:
        with pytest.raises(ConfigError) as info:
            parse_suite(self.SUITE.format(vars="{}"))
        assert info.value.issues == ["tests[0] ('t') is missing vars for assert[0]: question"]

    def test_valid_suite(self) -> None:
        suite = parse_suite(self.SUITE.format(vars="{question: why}"))
        assert suite.tests[0].assertions[0].template_variables() == {"question"}
