"""Result model (FR-25, FR-30, NFR-07) and baseline comparison (FR-31)."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from promptguard.application.comparator import CaseDiff, compare
from promptguard.domain.results import AssertionResult, AttemptResult, CaseResult, RunResult
from promptguard.errors import ConfigError
from promptguard.infrastructure.loader import load_result, save_result


def _case(
    name: str, passes: list[bool], *, variant: str = "m", threshold: float = 1.0
) -> CaseResult:
    return CaseResult(
        case=name,
        variant=variant,
        model=variant,
        prompt="p",
        pass_threshold=threshold,
        attempts=tuple(
            AttemptResult(
                index=i,
                output="out",
                latency_ms=10.0 * (i + 1),
                assertions=(AssertionResult(type="contains", passed=p, reason="r"),),
            )
            for i, p in enumerate(passes)
        ),
    )


def _run(*cases: CaseResult, version: str = "0.1.0", interrupted: bool = False) -> RunResult:
    return RunResult(
        promptguard_version=version,
        suite="suite.yaml",
        started_at=datetime(2026, 12, 18, tzinfo=UTC),
        duration_s=1.5,
        interrupted=interrupted,
        cases=list(cases),
    )


class TestCaseResult:
    def test_pass_rate_and_mean_latency(self) -> None:
        case = _case("a", [True, False, True])

        assert case.pass_rate == pytest.approx(2 / 3)
        assert case.mean_latency_ms == pytest.approx(20.0)

    def test_no_attempts(self) -> None:
        case = CaseResult(
            case="a", variant="m", model="m", prompt="p", pass_threshold=1, attempts=()
        )

        assert case.pass_rate == 0.0
        assert case.status == "failed"
        assert case.mean_latency_ms is None

    def test_all_errors_is_error_status(self) -> None:
        case = CaseResult(
            case="a",
            variant="m",
            model="m",
            prompt="p",
            pass_threshold=0,
            attempts=(AttemptResult(index=0, error="boom"),),
        )

        assert case.status == "error"

    def test_float_rounding_does_not_fail_two_thirds(self) -> None:
        assert _case("a", [True, True, False], threshold=2 / 3).status == "passed"

    def test_key_combines_variant_and_case(self) -> None:
        assert _case("a", [True], variant="llama").key == "llama :: a"

    def test_summary(self) -> None:
        errored = CaseResult(
            case="e",
            variant="m",
            model="m",
            prompt="p",
            pass_threshold=1,
            attempts=(AttemptResult(index=0, error="x"),),
        )
        run = _run(_case("a", [True]), _case("b", [False]), errored)

        assert run.summary.model_dump() == {"total": 3, "passed": 1, "failed": 1, "errored": 1}
        assert not run.ok


@pytest.mark.req("FR-30")
class TestPersistence:
    def test_round_trip(self, tmp_path: Path) -> None:
        run = _run(_case("a", [True, False]))
        path = tmp_path / "nested" / "result.json"

        save_result(run, path)
        loaded = load_result(path)

        assert loaded == run
        assert '"pass_rate"' in path.read_text(encoding="utf-8")  # computed fields are exported

    @pytest.mark.req("NFR-07")
    def test_other_schema_version_is_rejected_with_hint(self, tmp_path: Path) -> None:
        path = tmp_path / "old.json"
        save_result(_run().model_copy(update={"schema_version": 99}), path)

        with pytest.raises(ConfigError, match="schema version 99") as info:
            load_result(path)
        assert info.value.hint is not None

    def test_not_a_result_file(self, tmp_path: Path) -> None:
        path = tmp_path / "x.json"
        path.write_text('{"hello": 1}', encoding="utf-8")

        with pytest.raises(ConfigError, match="not a PromptGuard result file"):
            load_result(path)


@pytest.mark.req("FR-31")
class TestCompare:
    def test_unchanged(self) -> None:
        comparison = compare(_run(_case("a", [True])), _run(_case("a", [True])))

        assert [d.change for d in comparison.diffs] == ["unchanged"]
        assert not comparison.has_regressions

    def test_regression_and_improvement(self) -> None:
        baseline = _run(_case("a", [True, True]), _case("b", [False, False]))
        current = _run(_case("a", [True, False]), _case("b", [True, True]))

        comparison = compare(baseline, current)

        assert [d.change for d in comparison.diffs] == ["regression", "improvement"]
        assert comparison.regressions[0].delta == pytest.approx(-0.5)
        assert comparison.has_regressions

    @pytest.mark.parametrize(
        ("tolerance", "change"), [(0.0, "regression"), (0.33, "regression"), (0.34, "unchanged")]
    )
    def test_tolerance_boundaries(self, tolerance: float, change: str) -> None:
        baseline = _run(_case("a", [True, True, True]))
        current = _run(_case("a", [True, True, False]))  # drop of 1/3

        assert compare(baseline, current, tolerance=tolerance).diffs[0].change == change

    def test_new_and_removed_cases(self) -> None:
        comparison = compare(_run(_case("old", [True])), _run(_case("new", [True])))

        assert {(d.key, d.change) for d in comparison.diffs} == {
            ("m :: new", "new"),
            ("m :: old", "removed"),
        }
        assert all(d.delta is None for d in comparison.diffs)
        assert not comparison.has_regressions

    def test_same_case_on_other_variant_is_not_matched(self) -> None:
        comparison = compare(
            _run(_case("a", [True], variant="big")), _run(_case("a", [False], variant="small"))
        )

        assert sorted(d.change for d in comparison.diffs) == ["new", "removed"]

    def test_warnings(self) -> None:
        comparison = compare(
            _run(version="0.1.0", interrupted=True), _run(version="0.2.0", interrupted=True)
        )

        assert len(comparison.warnings) == 3

    @pytest.mark.parametrize("tolerance", [-0.1, 1.1])
    def test_invalid_tolerance(self, tolerance: float) -> None:
        with pytest.raises(ValueError, match="tolerance"):
            compare(_run(), _run(), tolerance=tolerance)

    def test_of_filters_by_change(self) -> None:
        diffs = (CaseDiff("a", "new", None, 1.0), CaseDiff("b", "removed", 1.0, None))
        comparison = compare(_run(), _run())
        comparison = type(comparison)(tolerance=0, diffs=diffs)

        assert [d.key for d in comparison.of("new")] == ["a"]
