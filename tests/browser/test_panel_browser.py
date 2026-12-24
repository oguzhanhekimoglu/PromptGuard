"""Open the panel in a real headless browser: its script must run under its own policy."""

import re
import shutil
import subprocess
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from promptguard.application.history import build_history
from promptguard.domain.ports import ToolCall
from promptguard.domain.results import AssertionResult, AttemptResult, CaseResult, RunResult
from promptguard.infrastructure.reporters.panel import write_panel

HOSTILE = "<img src=x onerror=\"document.title='pwned'\"></script><script>document.title='pwned'"


def _find_browser() -> str | None:
    names = ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge")
    installed = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    found = [path for name in names if (path := shutil.which(name))]
    return next(iter(found + [p for p in installed if Path(p).exists()]), None)


def _run(day: int, passed: int) -> RunResult:
    attempts = tuple(
        AttemptResult(
            index=i,
            output=HOSTILE,
            assertions=(AssertionResult(type="equals", passed=i < passed, reason=HOSTILE),),
        )
        for i in range(20)
    )
    cases = [
        CaseResult(
            case=name,
            variant="m",
            model="m",
            prompt="p",
            pass_threshold=1,
            attempts=attempts,
            rendered_prompt=f"version {day}\n{HOSTILE}",
        )
        for name in ("first", HOSTILE)
    ]
    return RunResult(
        promptguard_version="1",
        suite="s",
        started_at=datetime(2026, 12, 24, tzinfo=UTC) + timedelta(days=day),
        duration_s=1,
        cases=cases,
    )


def _varied_run() -> RunResult:
    run = _run(0, 20)
    original, copy = run.cases[0], _run(1, 0).cases[0]
    varied = copy.model_copy(
        update={"case": "first [typos]", "base_case": "first", "variation": "typos"}
    )
    return run.model_copy(update={"cases": [original, varied]})


def _open(tmp_path: Path, view: str = "", runs: Sequence[RunResult] = ()) -> str:
    """The page as the browser sees it after its script ran."""
    browser = _find_browser()
    if browser is None:
        pytest.skip("no Chrome or Edge found")
    page = tmp_path / "panel.html"
    write_panel(build_history(runs or [_run(0, 20), _run(1, 0)]), page, alpha=0.05)
    command = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        f"--user-data-dir={tmp_path / 'profile'}",
        "--dump-dom",
        page.as_uri() + view,
    ]
    done = subprocess.run(  # noqa: S603 - a browser found on this machine, fixed arguments
        command, capture_output=True, check=True, timeout=60, encoding="utf-8"
    )
    return done.stdout


@pytest.mark.browser
@pytest.mark.req("FR-51")
@pytest.mark.req("NFR-33")
def test_panel_renders_and_hostile_answers_stay_text(tmp_path: Path) -> None:
    dom = _open(tmp_path)

    assert "0 of 2 cases passed · 2 proven regressions" in dom
    assert len(re.findall(r'<circle class="dot"', dom)) == 2
    assert '<mark class="changed">version 1</mark>' in dom
    assert "<title>PromptGuard panel</title>" in dom
    assert "<img" not in dom
    assert dom.count("<script") == 2
    assert re.search(r'<section id="rewrites-section"[^>]* hidden', dom)
    assert re.search(r'<p id="judge"[^>]* hidden', dom)


@pytest.mark.browser
@pytest.mark.req("FR-55")
def test_judge_tokens_are_shown(tmp_path: Path) -> None:
    check = AssertionResult(type="judge", passed=True, reason="", tokens=1100)
    run = _run(0, 20)
    attempts = (AttemptResult(index=0, assertions=(check,)),)
    run = run.model_copy(update={"cases": [run.cases[0].model_copy(update={"attempts": attempts})]})

    assert "Judge model: 1,100 tokens, not counted above." in _open(tmp_path, runs=[run])


@pytest.mark.browser
@pytest.mark.req("FR-54")
def test_rewritten_inputs_are_shown_next_to_their_originals(tmp_path: Path) -> None:
    dom = _open(tmp_path, "#case=first [typos]", [_varied_run()])

    assert not re.search(r'<section id="rewrites-section"[^>]* hidden', dom)
    row = ["m", "typos", "1", "100%", "0%", "0.500"]
    assert row == re.findall(r"<td[^>]*>([^<]*)</td>", dom.split('id="rewrites"')[1])[:6]
    assert '<option value="case:first">Case first</option>' in dom
    assert '<mark class="changed">version 0</mark>' in dom


@pytest.mark.browser
@pytest.mark.req("FR-51")
def test_a_link_opens_the_chosen_run_and_case(tmp_path: Path) -> None:
    dom = _open(tmp_path, "#suite=0&run=0&case=first")

    assert "2 of 2 cases passed" in dom
    assert re.search(r'aria-current="true"><span>first</span>', dom)


@pytest.mark.browser
@pytest.mark.req("NFR-33")
@pytest.mark.parametrize(
    "view", ["#run=99&suite=-1", "#run=length", "#case=<img src=x>&variant=no"]
)
def test_a_broken_link_falls_back_to_the_latest_run(tmp_path: Path, view: str) -> None:
    dom = _open(tmp_path, view)

    assert "0 of 2 cases passed" in dom
    assert "<img" not in dom


@pytest.mark.browser
@pytest.mark.req("FR-57")
@pytest.mark.req("FR-58")
def test_tool_calls_and_earlier_replies_are_shown(tmp_path: Path) -> None:
    attempt = AttemptResult(
        index=0, tool_calls=(ToolCall("find", {"q": "<img>"}),), earlier_replies=("Sure <img>",)
    )
    run = _run(0, 20)
    case = run.cases[0].model_copy(update={"attempts": (attempt,)})

    dom = _open(tmp_path, runs=[run.model_copy(update={"cases": [case]})])

    assert 'Tool call: find(q="&lt;img&gt;")' in dom
    assert "Earlier reply: Sure &lt;img&gt;" in dom
    assert "(no answer)</pre>" not in dom
