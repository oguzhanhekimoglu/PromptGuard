"""Results panel: browse the run history in one offline HTML file (FR-51).

Model output is untrusted. It travels as JSON that cannot close its ``<script>`` element, the page's
script only ever writes it with ``textContent``, and the Content-Security-Policy admits exactly the
one script and one style sheet shipped with PromptGuard, identified by hash (NFR-33).
"""

import base64
import hashlib
import json
from collections.abc import Sequence
from importlib import resources
from pathlib import Path
from typing import Any

from jinja2 import Environment

from promptguard import __version__
from promptguard.application.comparator import Comparison
from promptguard.application.history import SuiteHistory
from promptguard.application.robustness import Robustness, robustness
from promptguard.domain.results import AttemptResult, CaseResult, RunResult, VariantStats


def _asset(name: str) -> str:
    return resources.files(__package__).joinpath(name).read_text(encoding="utf-8")


_SCRIPT = _asset("panel.js")
_STYLE = _asset("panel.css")
_TEMPLATE = Environment(
    autoescape=True, trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True
).from_string(_asset("panel.html.j2"))
# Characters that could end the <script> element or a JavaScript line, as JSON escapes.
_ESCAPES = {ord(c): f"\\u{ord(c):04x}" for c in "<>&\u2028\u2029"}


def to_panel(history: Sequence[SuiteHistory], *, alpha: float) -> str:
    """Render ``history`` as a self-contained page without external resources."""
    data = {"alpha": alpha, "suites": [_suite(s) for s in history]}
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).translate(_ESCAPES)
    # The template inserts these unescaped: `data` is escaped above, the rest are our own files.
    return _TEMPLATE.render(
        version=__version__,
        data=text,
        script=_SCRIPT,
        style=_STYLE,
        script_hash=_csp_hash(_SCRIPT),
        style_hash=_csp_hash(_STYLE),
    )


def write_panel(history: Sequence[SuiteHistory], path: Path, *, alpha: float) -> None:
    """Write the panel to ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_panel(history, alpha=alpha), encoding="utf-8", newline="\n")


def _csp_hash(text: str) -> str:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return f"'sha256-{base64.b64encode(digest).decode('ascii')}'"


def _suite(history: SuiteHistory) -> dict[str, Any]:
    return {
        "name": history.suite,
        "runs": [_run(r) for r in history.runs],
        "diffs": {f"{i}-{j}": _diff(c) for (i, j), c in history.comparisons.items()},
    }


def _run(run: RunResult) -> dict[str, Any]:
    return {
        "started": run.started_at.isoformat(),
        "note": run.note,
        "version": run.promptguard_version,
        "duration": run.duration_s,
        "interrupted": run.interrupted,
        "variants": [_variant(v) for v in run.variant_stats()],
        "cases": [_case(c) for c in run.cases],
        "judgeTokens": run.judge_tokens,
        "rewrites": [_rewrite(r) for r in robustness(run)],
    }


def _variant(stats: VariantStats) -> dict[str, Any]:
    return {
        "name": stats.variant,
        "rate": stats.mean_rate,
        "passed": stats.passed,
        "total": stats.total,
        "p50": stats.p50_latency_ms,
        "p95": stats.p95_latency_ms,
        "tokens": stats.completion_tokens,
    }


def _rewrite(row: Robustness) -> dict[str, Any]:
    return {
        "variant": row.variant,
        "kind": row.variation,
        "cases": row.cases,
        "original": row.original_rate,
        "rewritten": row.varied_rate,
        "p": row.p_value,
    }


def _case(case: CaseResult) -> dict[str, Any]:
    return {
        "name": case.case,
        "question": case.question,
        "variant": case.variant,
        "rate": case.pass_rate,
        "status": case.status,
        "prompt": case.rendered_prompt,
        "attempts": [_attempt(a) for a in case.attempts],
    }


def _attempt(attempt: AttemptResult) -> dict[str, Any]:
    return {
        "output": attempt.output,
        "calls": [str(call) for call in attempt.tool_calls],
        "earlier": list(attempt.earlier_replies),
        "passed": attempt.passed,
        "ms": attempt.latency_ms,
        "problems": [attempt.error]
        if attempt.error
        else [f"{a.type}: {a.reason}" for a in attempt.assertions if not a.passed],
    }


def _diff(comparison: Comparison) -> dict[str, Any]:
    return {
        "warnings": comparison.warnings,
        "variants": {v.variant: [v.change, v.p_value] for v in comparison.variants},
        "cases": {d.key: [d.change, d.p_value] for d in comparison.diffs},
    }
