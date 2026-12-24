"""End-to-end tests of the command-line interface (FR-03, FR-30..FR-38, NFR-09, NFR-10)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from typer.testing import CliRunner

from promptguard import __version__
from promptguard.cli import _version_callback, app
from promptguard.errors import ExitCode
from promptguard.infrastructure.loader import (
    load_calibration,
    load_result,
    load_suite,
    save_result,
)

runner = CliRunner()

ROOT = Path(__file__).resolve().parents[2]
OFFLINE_DEMO = ROOT / "examples" / "offline-demo" / "promptguard.yaml"
SUITES = sorted(
    p for p in (ROOT / "examples").rglob("*.yaml") if "judge-calibration" not in p.parts
)

FAKE_SUITE = """
version: 1
provider:
  type: fake
  responses: { "refund": "billing", "crash": "technical" }
  default_response: other
defaults: { model: fake }
prompts:
  classify: { user: "Ticket: {{ ticket }}" }
tests:
  - name: refund
    prompt: classify
    tags: [smoke]
    vars: { ticket: refund please }
    assert: [{ type: contains, value: billing }]
  - name: crash
    prompt: classify
    vars: { ticket: app crash }
    assert: [{ type: contains, value: technical }]
"""


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def suite(tmp_path: Path) -> Path:
    return _write(tmp_path / "suite.yaml", FAKE_SUITE)


def _break_refund(suite: Path) -> Path:
    data = yaml.safe_load(suite.read_text(encoding="utf-8"))
    data["provider"]["responses"]["refund"] = "other"
    return _write(suite.with_name("broken.yaml"), yaml.safe_dump(data))


class TestGlobalOptions:
    @pytest.mark.req("FR-36")
    @pytest.mark.parametrize("flag", ["--version", "-V"])
    def test_version_flag_prints_version(self, flag: str) -> None:
        result = runner.invoke(app, [flag])

        assert result.exit_code == 0
        assert result.stdout.strip() == f"promptguard {__version__}"

    @pytest.mark.req("FR-36")
    @pytest.mark.req("NFR-10")
    def test_help_lists_all_commands(self) -> None:
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        for command in ("run", "validate", "compare", "panel", "rank", "init", "schema"):
            assert command in result.stdout

    @pytest.mark.req("NFR-10")
    @pytest.mark.parametrize("command", ["run", "validate", "compare", "init", "schema"])
    def test_every_command_has_help(self, command: str) -> None:
        result = runner.invoke(app, [command, "--help"])

        assert result.exit_code == 0
        assert "Usage" in result.stdout

    @pytest.mark.req("FR-36")
    def test_module_entry_point_runs(self) -> None:
        """``python -m promptguard`` behaves like the installed script."""
        completed = subprocess.run(
            [sys.executable, "-m", "promptguard", "--version"],
            capture_output=True,
            text=True,
            check=False,
        )

        assert completed.returncode == 0
        assert completed.stdout.strip() == f"promptguard {__version__}"

    def test_version_callback_is_noop_without_flag(self) -> None:
        _version_callback(value=False)


@pytest.mark.req("FR-03")
class TestValidate:
    def test_valid_suite(self, suite: Path) -> None:
        result = runner.invoke(app, ["validate", str(suite)])

        assert result.exit_code == ExitCode.OK
        assert "2 test(s), 1 variant(s), 2 job(s)" in result.stdout

    @pytest.mark.req("FR-02")
    @pytest.mark.req("NFR-09")
    def test_invalid_suite_exit_code_and_message(self, suite: Path) -> None:
        _write(suite, FAKE_SUITE.replace("type: contains", "type: contans", 1))

        result = runner.invoke(app, ["validate", str(suite)])

        assert result.exit_code == ExitCode.USAGE
        assert "tests[0].assert[0]" in result.stderr
        assert "'contans'" in result.stderr
        assert "Traceback" not in result.output

    def test_missing_file(self, tmp_path: Path) -> None:
        result = runner.invoke(app, ["validate", str(tmp_path / "nope.yaml")])

        assert result.exit_code == ExitCode.USAGE
        assert "File not found" in result.stderr

    @pytest.mark.parametrize("example", SUITES, ids=lambda p: f"{p.parent.name}-{p.stem}")
    def test_shipped_examples_are_valid(self, example: Path) -> None:
        assert runner.invoke(app, ["validate", str(example)]).exit_code == ExitCode.OK


@pytest.mark.req("FR-24")
class TestRun:
    @pytest.mark.req("FR-37")
    def test_passing_suite_exits_zero(self, suite: Path) -> None:
        result = runner.invoke(app, ["run", str(suite)])

        assert result.exit_code == ExitCode.OK, result.output
        assert "2 passed of 2" in result.stdout

    @pytest.mark.req("FR-37")
    def test_failing_suite_exits_one(self, suite: Path) -> None:
        result = runner.invoke(app, ["run", str(_break_refund(suite))])

        assert result.exit_code == ExitCode.FAILED
        assert "1 passed, 1 failed of 2" in result.stdout
        assert "does not contain 'billing'" in result.stdout

    @pytest.mark.req("FR-05")
    def test_tag_and_filter(self, suite: Path) -> None:
        by_tag = runner.invoke(app, ["run", str(suite), "--tag", "smoke"])
        by_name = runner.invoke(app, ["run", str(suite), "-k", "CRASH"])

        assert "1 passed of 1" in by_tag.stdout
        assert "fake :: refund" in by_tag.stdout
        assert "fake :: crash" in by_name.stdout

    def test_nothing_selected_is_a_usage_error(self, suite: Path) -> None:
        result = runner.invoke(app, ["run", str(suite), "--tag", "nope"])

        assert result.exit_code == ExitCode.USAGE
        assert "No test cases match" in result.stderr

    @pytest.mark.req("FR-30")
    @pytest.mark.req("FR-34")
    @pytest.mark.req("FR-35")
    def test_writes_all_reports(self, suite: Path, tmp_path: Path) -> None:
        out = tmp_path / "out"

        result = runner.invoke(
            app,
            [
                "run",
                str(suite),
                "-o",
                str(out / "result.json"),
                "--html",
                str(out / "report.html"),
                "--junit",
                str(out / "junit.xml"),
                "-j",
                "2",
            ],
        )

        assert result.exit_code == ExitCode.OK, result.output
        data = json.loads((out / "result.json").read_text(encoding="utf-8"))
        assert data["schema_version"] == 1
        assert data["summary"]["passed"] == 2
        assert "PromptGuard report" in (out / "report.html").read_text(encoding="utf-8")
        assert "<testsuites" in (out / "junit.xml").read_text(encoding="utf-8")

    @pytest.mark.req("FR-32")
    def test_baseline_detects_regression(self, suite: Path, tmp_path: Path) -> None:
        baseline = tmp_path / "baseline.json"
        assert runner.invoke(app, ["run", str(suite), "-o", str(baseline)]).exit_code == 0

        result = runner.invoke(app, ["run", str(_break_refund(suite)), "-b", str(baseline)])

        assert result.exit_code == ExitCode.FAILED
        assert "REGRESSION" in result.stdout
        assert "1 regression(s)" in result.stdout

    def test_invalid_baseline_is_reported_before_running(self, suite: Path, tmp_path: Path) -> None:
        bogus = _write(tmp_path / "bogus.json", "{}")

        result = runner.invoke(app, ["run", str(suite), "-b", str(bogus)])

        assert result.exit_code == ExitCode.USAGE
        assert "not a PromptGuard result file" in result.stderr

    @pytest.mark.req("FR-13")
    @pytest.mark.req("FR-37")
    def test_unreachable_provider_exits_three(self, suite: Path) -> None:
        data = yaml.safe_load(FAKE_SUITE)
        data["provider"] = {"type": "ollama", "base_url": "http://127.0.0.1:9", "max_retries": 0}
        _write(suite, yaml.safe_dump(data))

        result = runner.invoke(app, ["run", str(suite)])

        assert result.exit_code == ExitCode.PROVIDER_UNAVAILABLE
        assert "Cannot reach Ollama" in result.stderr
        assert "ollama serve" in result.stderr

    def test_offline_demo_passes(self, tmp_path: Path) -> None:
        result = runner.invoke(
            app, ["run", str(OFFLINE_DEMO), "--html", str(tmp_path / "demo.html")]
        )

        assert result.exit_code == ExitCode.OK, result.output
        assert "3 passed of 3" in result.stdout

    @pytest.mark.req("NFR-09")
    def test_unexpected_error_is_summarised(
        self, suite: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def explode(*_: object, **__: object) -> None:
            raise RuntimeError("kaboom")

        monkeypatch.setattr("promptguard.cli.load_suite", explode)

        plain = runner.invoke(app, ["run", str(suite)])
        debug = runner.invoke(app, ["--debug", "run", str(suite)])

        assert plain.exit_code == ExitCode.INTERNAL_ERROR
        assert "Unexpected error: RuntimeError: kaboom" in plain.stderr
        assert "Traceback" not in plain.stderr
        assert "Traceback" in debug.stderr

    def test_keyboard_interrupt_exit_code(
        self, suite: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def interrupt(*_: object, **__: object) -> None:
            raise KeyboardInterrupt

        monkeypatch.setattr("promptguard.cli.load_suite", interrupt)

        result = runner.invoke(app, ["run", str(suite)])

        assert result.exit_code == ExitCode.INTERRUPTED


@pytest.mark.req("FR-31")
class TestCompare:
    def _runs(self, suite: Path, tmp_path: Path) -> tuple[Path, Path]:
        good, bad = tmp_path / "good.json", tmp_path / "bad.json"
        runner.invoke(app, ["run", str(suite), "-o", str(good)])
        runner.invoke(app, ["run", str(_break_refund(suite)), "-o", str(bad)])
        return good, bad

    def test_regression_exits_one(self, suite: Path, tmp_path: Path) -> None:
        good, bad = self._runs(suite, tmp_path)

        result = runner.invoke(app, ["compare", str(good), str(bad)])

        assert result.exit_code == ExitCode.FAILED
        assert "REGRESSION" in result.stdout

    def test_improvement_exits_zero(self, suite: Path, tmp_path: Path) -> None:
        good, bad = self._runs(suite, tmp_path)

        result = runner.invoke(app, ["compare", str(bad), str(good)])

        assert result.exit_code == ExitCode.OK
        assert "IMPROVEMENT" in result.stdout

    def test_tolerance_option(self, suite: Path, tmp_path: Path) -> None:
        good, bad = self._runs(suite, tmp_path)

        result = runner.invoke(app, ["compare", str(good), str(bad), "--tolerance", "1"])

        assert result.exit_code == ExitCode.OK

    @pytest.mark.req("FR-44")
    def test_alpha_ignores_changes_that_may_be_chance(self, suite: Path, tmp_path: Path) -> None:
        good, bad = self._runs(suite, tmp_path)

        result = runner.invoke(app, ["compare", str(good), str(bad), "--alpha", "0.05"])

        assert result.exit_code == ExitCode.OK
        assert "INCONCLUSIVE" in result.stdout
        assert "significance level 0.05" in result.stdout
        assert "too low to prove" in result.stdout

    @pytest.mark.req("FR-44")
    def test_alpha_fails_on_a_proven_regression(self, suite: Path, tmp_path: Path) -> None:
        text = FAKE_SUITE.replace("{ model: fake }", "{ model: fake, repeat: 12 }")
        steady = _write(tmp_path / "steady.yaml", text)
        good, bad = self._runs(steady, tmp_path)

        result = runner.invoke(app, ["compare", str(good), str(bad), "--alpha", "0.05"])

        assert result.exit_code == ExitCode.FAILED
        assert "REGRESSION" in result.stdout

    @pytest.mark.parametrize("alpha", ["0", "0.9"])
    def test_alpha_out_of_range(self, suite: Path, tmp_path: Path, alpha: str) -> None:
        good, bad = self._runs(suite, tmp_path)

        result = runner.invoke(app, ["compare", str(good), str(bad), "--alpha", alpha])

        assert result.exit_code == ExitCode.USAGE

    def test_tolerance_out_of_range(self, suite: Path, tmp_path: Path) -> None:
        good, bad = self._runs(suite, tmp_path)

        result = runner.invoke(app, ["compare", str(good), str(bad), "--tolerance", "2"])

        assert result.exit_code == ExitCode.USAGE


CALIBRATION = """
provider:
  type: fake
  responses: { "good answer": '{"score": 5}', "bad answer": '{"score": 1}' }
judge: { model: fake }
rubric: "Question: {{ question }}"
items:
  - { id: a, vars: { question: one }, output: good answer }
  - { id: b, vars: { question: two }, output: bad answer }
"""


class TestCalibration:
    @pytest.fixture
    def dataset(self, tmp_path: Path) -> Path:
        return _write(tmp_path / "set.yaml", CALIBRATION)

    def _label(self, dataset: Path, keys: dict[str, str]) -> None:
        """Score by question, because the display order is mixed."""
        first = runner.invoke(app, ["label", str(dataset)], input="q\n").stdout
        order = ["a", "b"] if "Question: one" in first else ["b", "a"]
        result = runner.invoke(
            app, ["label", str(dataset)], input="".join(f"{keys[i]}\n" for i in order)
        )
        assert result.exit_code == ExitCode.OK
        assert "Scored 2 of 2" in result.stdout

    @pytest.mark.req("FR-47")
    @pytest.mark.req("FR-48")
    def test_label_then_calibrate(self, dataset: Path, tmp_path: Path) -> None:
        self._label(dataset, {"a": "5", "b": "1"})
        report = tmp_path / "out" / "calibration.json"

        result = runner.invoke(app, ["calibrate", str(dataset), "-o", str(report)])

        assert result.exit_code == ExitCode.OK
        assert (tmp_path / "set.labels.yaml").exists()
        [data] = json.loads(report.read_text(encoding="utf-8"))
        assert data["agreement"]["kappa"] == 1

    @pytest.mark.req("FR-48")
    def test_untrustworthy_judge_exits_one(self, dataset: Path) -> None:
        self._label(dataset, {"a": "1", "b": "5"})

        result = runner.invoke(app, ["calibrate", str(dataset), "-m", "x", "-m", "y"])

        assert result.exit_code == ExitCode.FAILED
        assert result.stdout.count("LOW") == 2

    @pytest.mark.req("FR-48")
    def test_calibrate_without_scores_explains_what_to_do(self, dataset: Path) -> None:
        result = runner.invoke(app, ["calibrate", str(dataset)])

        assert result.exit_code == ExitCode.USAGE
        assert "promptguard label" in result.stderr

    @pytest.mark.req("FR-47")
    def test_published_calibration_set_is_valid(self) -> None:
        path = ROOT / "examples" / "judge-calibration" / "answers.yaml"
        dataset = load_calibration(path)
        assert len(dataset.items) == 40
        assert "Müşterinin sorusu: " in dataset.rubric_for(dataset.items[0])


@pytest.mark.req("FR-38")
class TestInit:
    def test_creates_valid_suite(self, tmp_path: Path) -> None:
        path = tmp_path / "new" / "promptguard.yaml"

        result = runner.invoke(app, ["init", str(path)])

        assert result.exit_code == ExitCode.OK
        assert runner.invoke(app, ["validate", str(path)]).exit_code == ExitCode.OK

    def test_does_not_overwrite_without_force(self, tmp_path: Path) -> None:
        path = _write(tmp_path / "promptguard.yaml", "mine")

        result = runner.invoke(app, ["init", str(path)])

        assert result.exit_code == ExitCode.USAGE
        assert "--force" in result.stderr
        assert path.read_text(encoding="utf-8") == "mine"

    @pytest.mark.req("NFR-08")
    def test_onboarding_takes_three_commands_without_writing_code(self, tmp_path: Path) -> None:
        """A new user gets a passing first run with init -> validate -> run and no edits."""
        path = tmp_path / "promptguard.yaml"

        created = runner.invoke(app, ["init", str(path), "--offline"])
        validated = runner.invoke(app, ["validate", str(path)])
        ran = runner.invoke(app, ["run", str(path)])

        assert created.exit_code == ExitCode.OK
        assert f"promptguard validate {path}" in created.stdout  # next steps are shown
        assert validated.exit_code == ExitCode.OK
        assert ran.exit_code == ExitCode.OK, ran.output
        assert "3 passed of 3" in ran.stdout

    def test_force_overwrites(self, tmp_path: Path) -> None:
        path = _write(tmp_path / "promptguard.yaml", "mine")

        assert runner.invoke(app, ["init", str(path), "--force"]).exit_code == ExitCode.OK
        assert path.read_text(encoding="utf-8") != "mine"


@pytest.mark.req("FR-42")
class TestSchema:
    def test_published_schema_is_up_to_date(self) -> None:
        """Regenerate with ``promptguard schema -o schema/promptguard.schema.json``."""
        result = runner.invoke(app, ["schema"])

        published = ROOT / "schema" / "promptguard.schema.json"
        assert result.exit_code == ExitCode.OK
        assert json.loads(result.stdout) == json.loads(published.read_text(encoding="utf-8"))

    def test_schema_can_be_written_to_a_file(self, tmp_path: Path) -> None:
        target = tmp_path / "new" / "schema.json"

        result = runner.invoke(app, ["schema", "--output", str(target)])

        assert result.exit_code == ExitCode.OK
        Draft202012Validator.check_schema(json.loads(target.read_text(encoding="utf-8")))

    @pytest.mark.parametrize("path", SUITES, ids=lambda p: f"{p.parent.name}-{p.stem}")
    def test_examples_match_the_schema(self, path: Path) -> None:
        schema = json.loads(runner.invoke(app, ["schema"]).stdout)

        Draft202012Validator(schema).validate(yaml.safe_load(path.read_text(encoding="utf-8")))

    def test_schema_knows_prompt_files_and_rejects_typos(self, suite: Path) -> None:
        validator = Draft202012Validator(json.loads(runner.invoke(app, ["schema"]).stdout))
        data = yaml.safe_load(suite.read_text(encoding="utf-8"))

        data["prompts"]["classify"]["user"] = {"file": "p.txt"}
        assert validator.is_valid(data)
        data["tests"][0]["assert"][0]["type"] = "contans"
        assert not validator.is_valid(data)


@pytest.mark.req("FR-29")
def test_cache_flag_reuses_replies(suite: Path, tmp_path: Path) -> None:
    command = ["run", str(suite), "--cache", "--cache-dir", str(tmp_path / "cache")]

    first = runner.invoke(app, command)
    second = runner.invoke(app, command)

    assert (first.exit_code, second.exit_code) == (ExitCode.OK, ExitCode.OK)
    assert "Cache: 0 hit(s), 2 miss(es)" in first.stdout
    assert "Cache: 2 hit(s), 0 miss(es)" in second.stdout


@pytest.mark.req("FR-41")
def test_markdown_report_is_written(suite: Path, tmp_path: Path) -> None:
    target = tmp_path / "out" / "summary.md"

    result = runner.invoke(app, ["run", str(_break_refund(suite)), "--markdown", str(target)])

    assert result.exit_code == ExitCode.FAILED
    text = target.read_text(encoding="utf-8")
    assert "## PromptGuard: failed" in text
    assert "| fake | 1 / 2 |" in text


class TestPanel:
    @pytest.mark.req("FR-50")
    @pytest.mark.req("FR-51")
    def test_run_history_becomes_a_panel(self, suite: Path, tmp_path: Path) -> None:
        folder, page = tmp_path / "runs", tmp_path / "panel.html"
        first = runner.invoke(app, ["run", str(suite), "--history", str(folder), "--note", "v1"])
        changed = _break_refund(suite)
        suite.write_bytes(changed.read_bytes())
        second = runner.invoke(app, ["run", str(suite), "--history", str(folder), "--note", "v2"])

        result = runner.invoke(app, ["panel", str(folder), "-o", str(page)])

        assert (first.exit_code, second.exit_code) == (0, 1)
        assert len(list(folder.glob("*-suite.json"))) == 2
        assert result.exit_code == 0
        assert "from 2 run(s)" in result.stdout
        text = page.read_text(encoding="utf-8")
        assert '"note":"v1"' in text
        assert '"note":"v2"' in text

    @pytest.mark.req("FR-51")
    def test_default_folder_and_skipped_files(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(tmp_path)
        folder = tmp_path / ".promptguard" / "runs"
        folder.mkdir(parents=True)
        _write(folder / "other.json", "{}")

        result = runner.invoke(app, ["panel"])

        assert result.exit_code == ExitCode.USAGE
        assert "Skipped" in result.stderr
        assert "No results found." in result.stderr
        assert "--history .promptguard/runs" in result.stderr

    @pytest.mark.req("FR-51")
    def test_open_launches_the_browser(
        self, suite: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        opened: list[str] = []
        monkeypatch.setattr("promptguard.cli.typer.launch", opened.append)
        saved, page = tmp_path / "r.json", tmp_path / "p.html"
        runner.invoke(app, ["run", str(suite), "-o", str(saved)])

        runner.invoke(app, ["panel", str(saved), "-o", str(page), "--open"])

        assert opened == [page.resolve().as_uri()]


@pytest.mark.req("FR-52")
class TestRank:
    def test_ranks_the_variants_of_a_run(self, suite: Path, tmp_path: Path) -> None:
        data = yaml.safe_load(suite.read_text(encoding="utf-8"))
        data["variants"] = [{"model": "a"}, {"model": "b"}, {"model": "c"}]
        saved = tmp_path / "r.json"
        runner.invoke(app, ["run", str(_write(suite, yaml.safe_dump(data))), "-o", str(saved)])

        result = runner.invoke(app, ["rank", str(saved), "-v", "a", "-v", "b"])

        assert result.exit_code == 0
        assert "Ranking over 2 shared case(s)" in result.stdout
        assert "may be chance" in result.stdout
        assert "all 1 pair(s)" in result.stdout

    def test_one_variant_cannot_be_ranked(self, suite: Path, tmp_path: Path) -> None:
        saved = tmp_path / "r.json"
        runner.invoke(app, ["run", str(suite), "-o", str(saved)])

        result = runner.invoke(app, ["rank", str(saved)])

        assert result.exit_code == ExitCode.USAGE
        assert "need at least two variants to rank" in result.stderr


@pytest.mark.req("FR-53")
@pytest.mark.req("FR-54")
def test_variations_are_counted_and_reported(suite: Path) -> None:
    text = suite.read_text(encoding="utf-8").replace(
        "defaults: { model: fake }", "defaults: { model: fake, vary: { ticket: [typos] } }"
    )
    suite.write_text(text, encoding="utf-8")

    checked = runner.invoke(app, ["validate", str(suite)])
    result = runner.invoke(app, ["run", str(suite)])

    assert "2 test(s), 2 variation(s), 1 variant(s), 4 job(s)" in checked.stdout
    assert "Rewritten inputs against the originals" in result.stdout


@pytest.mark.req("FR-59")
def test_plan_marks_the_current_setting(suite: Path) -> None:
    text = suite.read_text(encoding="utf-8")
    result = runner.invoke(app, ["plan", str(suite)])
    suite.write_text(
        text.replace("{ model: fake }", "{ model: fake, repeat: 7, options: { temperature: 0 } }"),
        encoding="utf-8",
    )
    cold = runner.invoke(app, ["plan", str(suite)])

    assert result.exit_code == cold.exit_code == ExitCode.OK
    assert "1 (now)" in result.stdout
    assert "at temperature 0" not in result.stdout
    assert "7 (now)" in cold.stdout
    assert "at temperature 0 repeats are copies" in cold.stdout


@pytest.mark.req("FR-60")
def test_failed_cases_can_be_run_again(suite: Path, tmp_path: Path) -> None:
    first, second = tmp_path / "1.json", tmp_path / "2.json"
    names = [t.name for t in load_suite(suite).tests]
    result = runner.invoke(app, ["run", str(suite), "-o", str(first)])
    assert result.exit_code == ExitCode.OK
    nothing = runner.invoke(app, ["run", str(suite), "--failed-in", str(first)])
    assert nothing.exit_code == ExitCode.OK
    assert "Nothing to do" in nothing.stdout

    saved = load_result(first)
    broken = saved.cases[0].model_copy(update={"attempts": ()})
    save_result(saved.model_copy(update={"cases": [broken, *saved.cases[1:]]}), first)
    again = runner.invoke(app, ["run", str(suite), "--failed-in", str(first), "-o", str(second)])

    assert again.exit_code == ExitCode.OK
    assert [c.case for c in load_result(second).cases] == names[:1]
