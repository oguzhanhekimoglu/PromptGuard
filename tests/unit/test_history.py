"""Run history (FR-50, FR-51)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from promptguard.application.history import build_history
from promptguard.application.runner import SuiteRunner
from promptguard.domain.results import AssertionResult, AttemptResult, CaseResult, RunResult
from promptguard.errors import ConfigError
from promptguard.infrastructure.loader import (
    history_path,
    load_history,
    load_result,
    parse_suite,
    save_result,
)
from promptguard.infrastructure.providers.fake import FakeProvider

START = datetime(2026, 12, 24, 9, 30, 15, 42, tzinfo=UTC)


def _run(suite: str, day: int, passed: int = 20) -> RunResult:
    attempts = tuple(
        AttemptResult(
            index=i, assertions=(AssertionResult(type="equals", passed=i < passed, reason="r"),)
        )
        for i in range(20)
    )
    case = CaseResult(
        case="c", variant="m", model="m", prompt="p", pass_threshold=1, attempts=attempts
    )
    return RunResult(
        promptguard_version="1",
        suite=suite,
        started_at=START + timedelta(days=day),
        duration_s=1,
        cases=[case],
    )


@pytest.mark.req("FR-51")
class TestBuildHistory:
    def test_groups_by_suite_with_the_latest_suite_first(self) -> None:
        history = build_history([_run("b", 3), _run("a", 1), _run("a", 9), _run("a", 5)])

        assert [h.suite for h in history] == ["a", "b"]
        assert [r.started_at.day for r in history[0].runs] == [25, 29, 2]

    def test_compares_every_earlier_run_with_every_later_one(self) -> None:
        [history] = build_history([_run("a", 0), _run("a", 1, passed=0), _run("a", 2)])

        changes = {pair: c.diffs[0].change for pair, c in history.comparisons.items()}
        assert changes == {(0, 1): "regression", (0, 2): "unchanged", (1, 2): "improvement"}

    def test_alpha_reaches_the_comparison(self) -> None:
        [history] = build_history([_run("a", 0), _run("a", 1, passed=16)], alpha=0.01)

        comparison = history.comparisons[0, 1]
        assert comparison.alpha == 0.01
        assert comparison.diffs[0].change == "inconclusive"

    def test_limit_keeps_the_newest_runs(self) -> None:
        [history] = build_history([_run("a", d) for d in range(5)], limit=2)

        assert [r.started_at - START for r in history.runs] == [timedelta(3), timedelta(4)]

    def test_twenty_runs_are_kept_by_default(self) -> None:
        [history] = build_history([_run("a", d) for d in range(22)])

        assert len(history.runs) == 20

    def test_one_run_is_enough(self) -> None:
        [history] = build_history([_run("a", 0)], limit=1)

        assert (len(history.runs), dict(history.comparisons)) == (1, {})

    def test_limit_must_be_positive(self) -> None:
        with pytest.raises(ValueError, match=r"^limit must be at least 1$"):
            build_history([], limit=0)


class TestHistoryFiles:
    @pytest.mark.req("FR-50")
    def test_names_sort_by_time_and_stay_portable(self, tmp_path: Path) -> None:
        path = history_path(_run("../x/my suite: 1.yaml", 0), tmp_path)

        assert path == tmp_path / "20261224T093015-000042-my-suite-1.json"

    @pytest.mark.req("FR-51")
    def test_reads_files_and_folders_once_and_reports_other_json(self, tmp_path: Path) -> None:
        file = tmp_path / "a.json"
        save_result(_run("a", 0), file)
        (tmp_path / "other.json").write_text("{}", encoding="utf-8")

        results, skipped = load_history([tmp_path, file])

        assert [r.suite for r in results] == ["a"]
        assert skipped == [f"{tmp_path / 'other.json'}: not a PromptGuard result file"]

    @pytest.mark.req("FR-51")
    def test_a_named_file_must_be_a_result(self, tmp_path: Path) -> None:
        file = tmp_path / "other.json"
        file.write_text("{}", encoding="utf-8")

        with pytest.raises(ConfigError, match="not a PromptGuard result"):
            load_history([file])

    @pytest.mark.req("FR-51")
    def test_a_missing_folder_is_an_error(self, tmp_path: Path) -> None:
        with pytest.raises(ConfigError, match="File not found"):
            load_history([tmp_path / "none"])


@pytest.mark.req("FR-50")
class TestRecordedContext:
    SUITE = """
version: 1
defaults: { model: m }
prompts:
  p: { system: "Be brief.\\n", user: "Say {{ x }}" }
  broken: { user: "{{ x.y.z }}" }
tests:
  - { name: ok, prompt: p, vars: { x: hi }, assert: [{ type: contains, value: a }] }
  - { name: bad, prompt: broken, vars: { x: hi }, assert: [{ type: contains, value: a }] }
"""

    def test_note_and_prompt_survive_saving(self, tmp_path: Path) -> None:
        result = SuiteRunner(FakeProvider()).run(parse_suite(self.SUITE), note="shorter prompt")
        save_result(result, tmp_path / "r.json")

        loaded = load_result(tmp_path / "r.json")

        assert loaded.note == "shorter prompt"
        assert loaded.cases[0].rendered_prompt == "[system]\nBe brief.\n\n[user]\nSay hi"
        assert loaded.cases[1].rendered_prompt is None

    def test_results_of_older_versions_have_neither(self) -> None:
        old = _run("a", 0)

        assert old.note is None
        assert old.cases[0].rendered_prompt is None
