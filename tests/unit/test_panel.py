"""The results panel page: data, escaping and Content-Security-Policy (FR-51, NFR-33)."""

import base64
import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from promptguard.application.history import build_history
from promptguard.domain.results import AssertionResult, AttemptResult, CaseResult, RunResult
from promptguard.infrastructure.reporters.panel import to_panel, write_panel

HOSTILE = "</script><script>alert(1)</script><!--&\u2028\u2029"


def _run(day: int, passed: bool, text: str = "answer", error: str | None = None) -> RunResult:
    attempt = AttemptResult(
        index=0,
        output=text,
        latency_ms=12.5,
        completion_tokens=3,
        error=error,
        assertions=(AssertionResult(type="equals", passed=passed, reason=text),),
    )
    case = CaseResult(
        case=text,
        variant="m",
        model="m",
        prompt="p",
        pass_threshold=1,
        attempts=(attempt,),
        rendered_prompt=text,
    )
    return RunResult(
        promptguard_version="1",
        suite=text,
        started_at=datetime(2026, 12, 24, tzinfo=UTC) + timedelta(days=day),
        duration_s=1,
        note=text,
        cases=[case],
    )


def _page(*runs: RunResult) -> str:
    return to_panel(build_history(runs), alpha=0.05)


def _data(page: str) -> Any:
    match = re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S)
    assert match
    return json.loads(match[1])


@pytest.mark.req("FR-51")
def test_page_contains_runs_answers_and_verdicts() -> None:
    data = _data(_page(_run(0, True), _run(1, False)))

    [suite] = data["suites"]
    assert data["alpha"] == 0.05
    assert suite["name"] == "answer"
    assert [r["note"] for r in suite["runs"]] == ["answer", "answer"]
    assert suite["runs"][1]["variants"] == [
        {"name": "m", "rate": 0, "passed": 0, "total": 1, "p50": 12.5, "p95": 12.5, "tokens": 3}
    ]
    [case] = suite["runs"][1]["cases"]
    assert case["prompt"] == "answer"
    assert case["attempts"] == [
        {
            "output": "answer",
            "calls": [],
            "earlier": [],
            "passed": False,
            "ms": 12.5,
            "problems": ["equals: answer"],
        }
    ]
    assert suite["runs"][0]["cases"][0]["attempts"][0]["problems"] == []
    assert suite["diffs"]["0-1"]["cases"] == {"m :: answer": ["inconclusive", 1.0]}
    assert suite["diffs"]["0-1"]["variants"] == {"m": ["inconclusive", 1.0]}
    assert "repeat: 1 is too low" in suite["diffs"]["0-1"]["warnings"][0]


@pytest.mark.req("FR-51")
def test_an_error_is_shown_instead_of_the_assertions() -> None:
    data = _data(_page(_run(0, False, error="model is down")))

    attempt = data["suites"][0]["runs"][0]["cases"][0]["attempts"][0]
    assert attempt["problems"] == ["model is down"]


@pytest.mark.req("NFR-33")
@pytest.mark.req("NFR-15")
def test_hostile_answers_cannot_leave_the_data_element() -> None:
    page = _page(_run(0, True, HOSTILE))

    assert page.count("<script") == 2
    assert page.count("</script>") == 2
    assert "\u2028" not in page
    assert _data(page)["suites"][0]["runs"][0]["cases"][0]["attempts"][0]["output"] == HOSTILE


@pytest.mark.req("NFR-33")
def test_policy_allows_only_the_shipped_script_and_style() -> None:
    page = _page(_run(0, True))
    script = page.rsplit("<script>", 1)[1].split("</script>")[0]
    style = page.split("<style>")[1].split("</style>")[0]

    def sha(text: str) -> str:
        return base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()

    policy = re.search(r'Content-Security-Policy" content="([^"]*)"', page)
    assert policy
    assert policy[1].split("; ") == [
        "default-src 'none'",
        f"script-src 'sha256-{sha(script)}'",
        f"style-src 'sha256-{sha(style)}'",
        "base-uri 'none'",
        "form-action 'none'",
    ]


@pytest.mark.req("NFR-33")
def test_script_never_turns_text_into_markup() -> None:
    page = _page(_run(0, True))

    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert sink not in page
    assert not re.search(r"""(src|href)=|url\(|fetch\(|https?://(?!www\.w3\.org/2000/svg)""", page)


@pytest.mark.req("FR-51")
def test_write_creates_the_folder_and_keeps_the_hashed_bytes(tmp_path: Path) -> None:
    target = tmp_path / "a" / "panel.html"

    write_panel(build_history([_run(0, True)]), target, alpha=0.05)

    assert b"\r\n" not in target.read_bytes()  # a changed line ending would break the CSP hash
