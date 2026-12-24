"""Open the panel in a real headless browser: its script must run under its own policy."""

import re
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from promptguard.application.history import build_history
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


@pytest.mark.browser
@pytest.mark.req("FR-51")
@pytest.mark.req("NFR-33")
def test_panel_renders_and_hostile_answers_stay_text(tmp_path: Path) -> None:
    browser = _find_browser()
    if browser is None:
        pytest.skip("no Chrome or Edge found")
    page = tmp_path / "panel.html"
    write_panel(build_history([_run(0, 20), _run(1, 0)]), page, alpha=0.05)

    dom = subprocess.run(  # noqa: S603 - a browser found on this machine, fixed arguments
        [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            f"--user-data-dir={tmp_path / 'profile'}",
            "--dump-dom",
            page.as_uri(),
        ],
        capture_output=True,
        check=True,
        timeout=60,
        encoding="utf-8",
    ).stdout

    assert "0 of 2 cases passed · 2 proven regressions" in dom
    assert len(re.findall(r'<circle class="dot"', dom)) == 2
    assert '<mark class="changed">version 1</mark>' in dom
    assert "<title>PromptGuard panel</title>" in dom
    assert "<img" not in dom
    assert dom.count("<script") == 2
