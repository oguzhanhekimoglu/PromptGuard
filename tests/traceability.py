"""Requirement -> test traceability matrix built from ``@pytest.mark.req`` markers.

Usage::

    uv run pytest --collect-only -q -m "live or not live" \\
        --traceability docs/04-izlenebilirlik-matrisi.md

Requirement IDs and priorities are read from the SRS tables so that requirements without any test
show up as gaps instead of silently disappearing.
"""

import re
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

import pytest

SRS = Path(__file__).resolve().parents[1] / "docs" / "01-SRS.md"
_ROW = re.compile(r"^\| ((?:FR|NFR)-\d+) \| (.+?) \|(.*)$")

# Verified by a process that has not been carried out yet.
PLANNED = {"NFR-08": "usability trial with 3 users (see the quality report)"}

# "Could" requirements deliberately left out of this release (MoSCoW).
DEFERRED = {
    "FR-09": "not in v0.1 (Could)",
    "FR-29": "not in v0.1 (Could)",
}

# Requirements verified by a CI tool or process rather than by a test function.
VERIFIED_ELSEWHERE = {
    "NFR-01": "this matrix (every Must requirement has a test)",
    "NFR-17": "pip-audit (CI `security` job)",
    "NFR-18": "bandit (CI `security` job)",
    "NFR-19": "pytest-cov `fail_under = 85` (CI `test` job)",
    "NFR-20": "pytest-cov branch coverage (CI `test` job)",
    "NFR-21": "mutmut (CI `mutation` job)",
    "NFR-22": "radon / ruff C901 (CI `complexity` job)",
    "NFR-23": "radon mi (CI `complexity` job)",
    "NFR-24": "mypy --strict (CI `typecheck` job)",
    "NFR-25": "ruff check + ruff format (CI `lint` job)",
    "NFR-26": "ruff pydocstyle rules (CI `lint` job)",
    "NFR-28": "CI matrix: ubuntu / windows / macos",
    "NFR-29": "CI matrix: Python 3.11 / 3.12 / 3.13",
    "NFR-30": "CI `package` job (wheel install + Docker image)",
}


def read_requirements(srs: Path = SRS) -> dict[str, tuple[str, str]]:
    """Map requirement ID -> (short description, priority or target) from the SRS tables."""
    requirements: dict[str, tuple[str, str]] = {}
    for line in srs.read_text(encoding="utf-8").splitlines():
        match = _ROW.match(line)
        if match:
            rid, text, rest = match.groups()
            cells = [c.strip() for c in rest.split("|") if c.strip()]
            requirements[rid] = (text.strip(), cells[0] if cells else "")
    return requirements


def _short(text: str, limit: int = 70) -> str:
    text = re.sub(r"\*\*|`", "", text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def build_matrix(
    tests_by_req: dict[str, list[str]], requirements: dict[str, tuple[str, str]]
) -> str:
    """Render the traceability matrix as Markdown."""
    lines = [
        "# PromptGuard — Gereksinim İzlenebilirlik Matrisi",
        "",
        "> Bu dosya otomatik üretilir, elle düzenlemeyin:",
        '> `uv run pytest --collect-only -q -m "live or not live" --traceability <dosya>`',
        "",
        "| Gereksinim | Açıklama | Öncelik / Hedef | Test sayısı | Doğrulama | Durum |",
        "|---|---|---|---|---|---|",
    ]
    covered = 0
    for rid in sorted(requirements, key=lambda r: (r.split("-")[0], int(r.split("-")[1]))):
        text, priority = requirements[rid]
        tests = sorted(set(tests_by_req.get(rid, [])))
        if tests:
            sample = ", ".join(f"`{t.split('::', 1)[-1]}`" for t in tests[:2])
            more = f" (+{len(tests) - 2})" if len(tests) > 2 else ""
            how, status = f"{sample}{more}", "✅"
        elif rid in VERIFIED_ELSEWHERE:
            how, status = VERIFIED_ELSEWHERE[rid], "✅ (araç)"
        elif rid in PLANNED:
            how, status = PLANNED[rid], "⏳ planlandı"
        elif rid in DEFERRED:
            how, status = DEFERRED[rid], "⏭ ertelendi"
        else:
            how, status = "—", "❌ test yok"
        covered += status.startswith("✅")
        lines.append(f"| {rid} | {_short(text)} | {priority} | {len(tests)} | {how} | {status} |")
    lines += ["", f"**Kapsanan gereksinim:** {covered} / {len(requirements)}", ""]
    return "\n".join(lines)


def collect(items: Iterable[pytest.Item]) -> dict[str, list[str]]:
    """Group test node IDs by the requirement IDs in their ``req`` markers."""
    tests: dict[str, list[str]] = defaultdict(list)
    for item in items:
        for marker in item.iter_markers("req"):
            tests[str(marker.args[0])].append(item.nodeid)
    return tests
