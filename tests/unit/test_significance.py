"""Statistical regression gate (FR-44, FR-45) and confidence intervals (FR-46)."""

import math
import random
from collections.abc import Iterable
from datetime import UTC, datetime
from fractions import Fraction
from itertools import product

import pytest
from hypothesis import given
from hypothesis import strategies as st

from promptguard.application.comparator import compare
from promptguard.application.runner import SuiteRunner
from promptguard.domain.ports import Completion, GenerationRequest
from promptguard.domain.results import AssertionResult, AttemptResult, CaseResult, RunResult
from promptguard.domain.statistics import (
    fisher_drop_p,
    holm,
    repeats_needed,
    sign_flip_p,
    wilson_interval,
)
from promptguard.infrastructure.loader import parse_suite


def _case(
    name: str, passed: int, total: int, *, variant: str = "m", deterministic: bool = False
) -> CaseResult:
    return CaseResult(
        case=name,
        variant=variant,
        model=variant,
        prompt="p",
        pass_threshold=0.5,
        deterministic=deterministic,
        attempts=tuple(
            AttemptResult(
                index=i,
                assertions=(AssertionResult(type="contains", passed=i < passed, reason="r"),),
            )
            for i in range(total)
        ),
    )


def _run(*cases: CaseResult) -> RunResult:
    return RunResult(
        promptguard_version="x",
        suite="s",
        started_at=datetime(2026, 12, 24, tzinfo=UTC),
        duration_s=1,
        cases=list(cases),
    )


def _suite_run(passes: list[int], total: int, *, deterministic: bool = False) -> RunResult:
    return _run(
        *(_case(f"c{i}", p, total, deterministic=deterministic) for i, p in enumerate(passes))
    )


@pytest.mark.req("FR-46")
class TestWilson:
    @pytest.mark.parametrize(
        ("passed", "total", "low", "high"),
        # Reference values from the closed form, e.g. Newcombe (1998), table I: 81/263.
        [(81, 263, 0.2553, 0.3662), (0, 10, 0.0, 0.2775), (10, 10, 0.7225, 1.0)],
    )
    def test_reference_values(self, passed: int, total: int, low: float, high: float) -> None:
        assert wilson_interval(passed, total) == pytest.approx((low, high), abs=1e-4)

    def test_higher_confidence_is_wider(self) -> None:
        narrow, wide = wilson_interval(5, 10, 0.8), wilson_interval(5, 10, 0.99)
        assert wide[0] < narrow[0] < 0.5 < narrow[1] < wide[1]

    @pytest.mark.parametrize(("passed", "total"), [(0, 0), (-1, 3), (4, 3)])
    def test_impossible_counts(self, passed: int, total: int) -> None:
        with pytest.raises(ValueError, match="passed"):
            wilson_interval(passed, total)

    def test_variant_interval(self) -> None:
        run = _run(_case("a", 1, 1), _case("b", 0, 1))
        assert run.variant_stats()[0].interval == wilson_interval(1, 2)


# At module level: mutmut trips a Hypothesis health check on property tests inside classes.
@pytest.mark.req("FR-45")
@given(st.lists(st.integers(-4, 4), max_size=8))
def test_sign_flip_equals_brute_force(steps: list[int]) -> None:
    differences = [Fraction(s, 4) for s in steps]
    flips = [
        sum((s * abs(d) for s, d in zip(signs, differences, strict=True)), Fraction(0))
        for signs in product((1, -1), repeat=len(differences))
    ]
    expected = sum(f <= sum(differences) for f in flips) / len(flips)

    assert sign_flip_p(differences) == pytest.approx(expected)


@pytest.mark.req("FR-44")
class TestExactTests:
    @pytest.mark.parametrize(
        ("baseline", "current", "p"),
        [
            ((3, 3), (0, 3), 1 / 20),
            ((5, 5), (0, 5), 1 / 252),
            ((3, 4), (1, 4), 17 / 70),  # Fisher's lady tasting tea
            ((2, 3), (2, 3), 0.8),
            ((3, 3), (3, 3), 1.0),
            ((0, 3), (3, 3), 1.0),
        ],
    )
    def test_fisher_known_values(
        self, baseline: tuple[int, int], current: tuple[int, int], p: float
    ) -> None:
        assert fisher_drop_p(baseline, current) == pytest.approx(p)

    def test_holm(self) -> None:
        assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
        assert holm([0.9, 0.8]) == [1.0, 1.0]
        assert holm([]) == []

    def test_repeats_needed(self) -> None:
        assert repeats_needed(1.0) == 1
        assert repeats_needed(1 / 20) == 3
        assert repeats_needed(1 / 21) == 4
        with pytest.raises(ValueError, match="positive"):
            repeats_needed(0)


@pytest.mark.req("FR-44")
class TestCaseGate:
    def test_one_flaky_attempt_is_inconclusive(self) -> None:
        baseline, current = _suite_run([5], 5), _suite_run([4], 5)

        assert compare(baseline, current).has_regressions
        comparison = compare(baseline, current, alpha=0.05)
        assert comparison.diffs[0].change == "inconclusive"
        assert comparison.diffs[0].p_value == 1.0
        assert not comparison.has_regressions

    def test_broken_case_is_found_with_enough_repeats(self) -> None:
        comparison = compare(_suite_run([5], 5), _suite_run([0], 5), alpha=0.05)

        assert comparison.regressions[0].p_value == pytest.approx(2 / 252)
        assert comparison.variant_regressions == []
        assert comparison.has_regressions
        assert comparison.warnings == ()

    def test_improvement_uses_the_mirrored_test(self) -> None:
        diff = compare(_suite_run([0], 5), _suite_run([5], 5), alpha=0.05).diffs[0]

        assert diff.change == "improvement"
        assert diff.p_value == pytest.approx(2 / 252)

    def test_p_value_equal_to_alpha_is_significant(self) -> None:
        comparison = compare(_suite_run([3], 3), _suite_run([0], 3), alpha=0.1)
        assert comparison.diffs[0].change == "regression"

    def test_many_cases_are_corrected(self) -> None:
        single = compare(_suite_run([5], 5), _suite_run([0], 5), alpha=0.05)
        many = compare(_suite_run([5] * 10, 5), _suite_run([0] + [5] * 9, 5), alpha=0.05)

        assert single.has_regressions
        assert many.diffs[0].p_value == pytest.approx(10 * 2 / 252)
        assert not many.has_regressions

    def test_tolerance_still_applies(self) -> None:
        comparison = compare(_suite_run([20], 20), _suite_run([10], 20), alpha=0.05, tolerance=0.5)
        assert comparison.diffs[0].change == "unchanged"

    def test_too_few_repeats_is_reported(self) -> None:
        comparison = compare(_suite_run([3] * 6, 3), _suite_run([3] * 6, 3), alpha=0.05)
        assert comparison.warnings == (
            "repeat: 3 is too low to prove that a single case got worse; "
            "use repeat: 5 or more in both runs",
        )

    @pytest.mark.parametrize("alpha", [0, 1, -0.1])
    def test_invalid_alpha(self, alpha: float) -> None:
        with pytest.raises(ValueError, match="alpha"):
            compare(_run(), _run(), alpha=alpha)

    def test_without_alpha_nothing_is_tested(self) -> None:
        comparison = compare(_suite_run([3], 3), _suite_run([0], 3))
        assert (comparison.alpha, comparison.variants) == (None, ())
        assert comparison.diffs[0].p_value is None


@pytest.mark.req("FR-45")
class TestVariantGate:
    def test_many_small_drops_add_up(self) -> None:
        comparison = compare(_suite_run([5] * 8, 5), _suite_run([4] * 8, 5), alpha=0.05)

        assert comparison.regressions == []
        [variant] = comparison.variant_regressions
        assert (variant.variant, variant.cases) == ("m", 8)
        assert (variant.baseline_rate, variant.current_rate) == pytest.approx((1.0, 0.8))
        assert variant.p_value == pytest.approx(2 / 2**8)
        assert comparison.has_regressions

    def test_drops_and_rises_cancel_out(self) -> None:
        comparison = compare(_suite_run([5, 4] * 4, 5), _suite_run([4, 5] * 4, 5), alpha=0.05)
        assert comparison.variants[0].change == "unchanged"
        assert not comparison.has_regressions

    def test_improvement(self) -> None:
        comparison = compare(_suite_run([4] * 8, 5), _suite_run([5] * 8, 5), alpha=0.05)
        assert comparison.variants[0].change == "improvement"
        assert not comparison.has_regressions

    def test_variants_are_tested_separately_and_corrected(self) -> None:
        def run(small: int) -> RunResult:
            names = [f"c{i}" for i in range(8)]
            return _run(
                *(_case(n, 5, 5, variant="big") for n in names),
                *(_case(n, small, 5, variant="small") for n in names),
            )

        comparison = compare(run(5), run(4), alpha=0.05)

        assert [v.change for v in comparison.variants] == ["unchanged", "regression"]
        assert comparison.variants[1].p_value == pytest.approx(2 * 2 / 2**8)

    def test_repeats_at_temperature_zero_are_not_evidence(self) -> None:
        comparison = compare(
            _suite_run([10], 10, deterministic=True),
            _suite_run([0], 10, deterministic=True),
            alpha=0.05,
        )
        assert comparison.diffs[0].change == "inconclusive"
        assert comparison.diffs[0].p_value is None
        assert comparison.warnings == (
            "1 case(s) ran at temperature 0, where repeats are copies; "
            "they only count towards the per-variant result",
        )

    def test_one_deterministic_run_is_enough_to_exclude_a_case(self) -> None:
        comparison = compare(
            _run(_case("a", 5, 5, deterministic=True), _case("b", 5, 5)),
            _run(_case("a", 0, 5), _case("b", 5, 5)),
            alpha=0.05,
        )
        assert [d.p_value for d in comparison.diffs] == [None, 1.0]
        assert comparison.warnings[0].startswith("1 case(s) ran at temperature 0")

    def test_just_enough_repeats_give_no_warning(self) -> None:
        # One case: 2 / C(8, 4) = 0.029 is below 0.05, so four repeats can prove a break.
        comparison = compare(_suite_run([4], 4), _suite_run([0], 4), alpha=0.05)
        assert comparison.warnings == ()
        assert comparison.diffs[0].change == "regression"

    def test_removed_case_keeps_its_old_rate(self) -> None:
        [diff] = compare(_run(_case("a", 1, 2)), _run()).diffs
        assert (diff.baseline_rate, diff.current_rate) == (0.5, None)

    def test_different_repeat_counts_are_reported(self) -> None:
        comparison = compare(_suite_run([5], 5), _suite_run([6], 6), alpha=0.05)
        assert comparison.warnings == (
            "the runs use different repeat counts; per-variant p-values are approximate",
        )

    def test_nothing_in_common(self) -> None:
        comparison = compare(_run(_case("a", 1, 1)), _run(_case("b", 1, 1)), alpha=0.05)
        assert comparison.variants == ()
        assert comparison.warnings == ()


@pytest.mark.req("FR-44")
def test_false_alarms_stay_below_alpha() -> None:
    """Simulated re-runs of an unchanged prompt: the promise made by ``--alpha``."""
    rng = random.Random(7)  # noqa: S311 - simulation, not cryptography
    trials, alarms, naive = 300, 0, 0
    for _ in range(trials):
        rates = [rng.uniform(0.5, 1) for _ in range(12)]
        before, after = (
            _suite_run([sum(rng.random() < r for _ in range(5)) for r in rates], 5)
            for _ in range(2)
        )
        alarms += compare(before, after, alpha=0.1).has_regressions
        naive += compare(before, after).has_regressions

    # 0.1 plus three standard errors of the simulation itself.
    assert alarms / trials <= 0.1 + 3 * math.sqrt(0.1 * 0.9 / trials)
    assert naive / trials > 0.9


class _Recorder:
    def __init__(self) -> None:
        self.options: list[dict[str, object]] = []

    def check_models(self, models: Iterable[str]) -> None:
        """Every model exists."""

    def generate(self, request: GenerationRequest) -> Completion:
        self.options.append(dict(request.options))
        return Completion(text="ok", model="m", latency_ms=1.0)


@pytest.mark.req("FR-24")
class TestIndependentRepeats:
    def _run(self, options: str) -> tuple[list[dict[str, object]], RunResult]:
        suite = parse_suite(
            f"version: 1\ndefaults: {{model: m, repeat: 3, options: {options}}}\n"
            "prompts: {p: {user: hi}}\n"
            "tests: [{name: t, prompt: p, assert: [{type: contains, value: ok}]}]\n"
        )
        recorder = _Recorder()
        return recorder.options, SuiteRunner(recorder).run(suite)

    def test_seed_is_shifted_per_attempt(self) -> None:
        options, result = self._run("{temperature: 0.7, seed: 42}")
        assert [o["seed"] for o in options] == [42, 43, 44]
        assert {o["temperature"] for o in options} == {0.7}
        assert not result.cases[0].deterministic

    def test_no_seed_is_left_alone(self) -> None:
        options, _ = self._run("{temperature: 0.7}")
        assert options == [{"temperature": 0.7}] * 3

    def test_temperature_zero_is_marked(self) -> None:
        _, result = self._run("{temperature: 0}")
        assert result.cases[0].deterministic
