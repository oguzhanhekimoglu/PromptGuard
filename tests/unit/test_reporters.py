"""Report writers (FR-33..FR-35, NFR-06)."""

import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

import pytest
from rich.console import Console

from promptguard.application.comparator import compare
from promptguard.domain.results import AssertionResult, AttemptResult, CaseResult, RunResult
from promptguard.infrastructure.reporters.console import print_comparison, print_run
from promptguard.infrastructure.reporters.html import to_html, write_html
from promptguard.infrastructure.reporters.junit import to_junit_xml, write_junit


def _case(name: str, variant: str, passed: bool | None, output: str = "out") -> CaseResult:
    """passed=None produces an errored case."""
    if passed is None:
        attempts = (AttemptResult(index=0, error="ConnectionError: down"),)
    else:
        attempts = (
            AttemptResult(
                index=0,
                output=output,
                latency_ms=1500.0,
                assertions=(
                    AssertionResult(type="contains", passed=passed, reason=f"reason-{name}"),
                ),
            ),
        )
    return CaseResult(
        case=name, variant=variant, model=variant, prompt="p", pass_threshold=1, attempts=attempts
    )


@pytest.fixture
def result() -> RunResult:
    return RunResult(
        promptguard_version="0.1.0",
        suite="suite.yaml",
        started_at=datetime(2026, 12, 18, 12, 0, tzinfo=UTC),
        duration_s=4.2,
        cases=[
            _case("ok", "big", True),
            _case("bad", "big", False),
            _case("boom", "big", None),
            _case("ok", "small", True),
            _case("bad", "small", True),
            _case("boom", "small", True),
        ],
    )


def _render(fn: object, *args: object) -> str:
    console = Console(record=True, width=120, color_system=None)
    fn(console, *args)  # type: ignore[operator]
    return console.export_text()


@pytest.mark.req("FR-33")
class TestConsole:
    def test_table_and_summary(self, result: RunResult) -> None:
        text = _render(print_run, result)

        assert "PASS" in text
        assert "FAIL" in text
        assert "ERROR" in text
        assert "4 passed, 1 failed, 1 errors of 6 in 4.2s" in text

    def test_failure_reasons_are_listed(self, result: RunResult) -> None:
        text = _render(print_run, result)

        assert "big :: bad" in text
        assert "contains: reason-bad" in text
        assert "ConnectionError: down" in text

    def test_interrupted_notice(self, result: RunResult) -> None:
        text = _render(print_run, result.model_copy(update={"interrupted": True}))

        assert "interrupted" in text

    def test_markup_in_model_output_is_not_interpreted(self, result: RunResult) -> None:
        result.cases[1] = _case("[bold]bad[/bold]", "big", False)

        assert "[bold]bad[/bold]" in _render(print_run, result)

    def test_comparison(self, result: RunResult) -> None:
        baseline = result.model_copy(update={"cases": [_case("bad", "big", True)]})

        text = _render(print_comparison, compare(baseline, result))

        assert "REGRESSION" in text
        assert "big :: bad" in text
        assert "1 regression(s)" in text


@pytest.mark.req("FR-35")
@pytest.mark.req("NFR-06")
class TestJunit:
    def test_structure(self, result: RunResult) -> None:
        root = ET.fromstring(to_junit_xml(result))  # noqa: S314 - parsing our own output

        assert root.tag == "testsuites"
        assert root.attrib["tests"] == "6"
        assert root.attrib["failures"] == "1"
        assert root.attrib["errors"] == "1"
        suites = root.findall("testsuite")
        assert [s.attrib["name"] for s in suites] == ["big", "small"]
        big = suites[0]
        assert big.attrib["failures"] == "1"
        assert big.attrib["errors"] == "1"
        cases = {c.attrib["name"]: c for c in big.findall("testcase")}
        assert cases["ok"].find("failure") is None
        failure = cases["bad"].find("failure")
        assert failure is not None
        assert "reason-bad" in (failure.text or "")
        assert cases["boom"].find("error") is not None
        assert cases["ok"].attrib["time"] == "1.500"
        assert cases["ok"].attrib["classname"] == "big"

    def test_model_output_in_system_out(self, result: RunResult) -> None:
        root = ET.fromstring(to_junit_xml(result))  # noqa: S314

        assert root.find("testsuite/testcase/system-out").text == "out"  # type: ignore[union-attr]

    def test_control_characters_are_removed(self, result: RunResult) -> None:
        result.cases[0] = _case("ok", "big", True, output="bell\x07 and null\x00 & <tags>")

        xml = to_junit_xml(result)
        root = ET.fromstring(xml)  # noqa: S314 - would raise on invalid XML

        assert "bell and null & <tags>" in xml.replace("&amp;", "&").replace("&lt;", "<").replace(
            "&gt;", ">"
        )
        assert root is not None

    def test_write(self, result: RunResult, tmp_path: Path) -> None:
        path = tmp_path / "reports" / "junit.xml"

        write_junit(result, path)

        assert path.read_text(encoding="utf-8").startswith("<?xml")


@pytest.mark.req("FR-34")
class TestHtml:
    def test_contains_summary_and_cases(self, result: RunResult) -> None:
        html = to_html(result)

        assert html.startswith("<!DOCTYPE html>")
        assert "suite.yaml" in html
        assert "reason-bad" in html
        assert "Variant comparison" in html  # two variants -> matrix shown

    def test_variant_matrix_rates(self, result: RunResult) -> None:
        html = to_html(result)

        assert "33%" in html  # big: 1 of 3 cases passed
        assert "100%" in html  # small: all passed
        assert "1,500 ms" in html

    def test_single_variant_has_no_matrix(self, result: RunResult) -> None:
        single = result.model_copy(update={"cases": result.cases[:3]})

        assert "Variant comparison" not in to_html(single)

    def test_comparison_section(self, result: RunResult) -> None:
        baseline = result.model_copy(update={"cases": [_case("bad", "big", True)]})

        html = to_html(result, compare(baseline, result))

        assert "Baseline comparison" in html
        assert 'class="regression"' in html

    def test_no_external_resources_or_scripts(self, result: RunResult) -> None:
        html = to_html(result)

        assert "<script" not in html
        assert "http://" not in html
        assert "https://" not in html
        assert "Content-Security-Policy" in html

    def test_write(self, result: RunResult, tmp_path: Path) -> None:
        path = tmp_path / "out" / "report.html"

        write_html(result, path)

        assert "PromptGuard report" in path.read_text(encoding="utf-8")
