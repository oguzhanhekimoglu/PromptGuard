"""Markdown summary for pull requests and the GitHub Actions job page (FR-41).

Names and model output are untrusted: they are HTML-escaped, and output only appears inside
``<pre>`` blocks, where Markdown, links and @mentions have no effect (NFR-15).
"""

import html
import re
from collections.abc import Iterable, Sequence
from pathlib import Path

from promptguard.application.comparator import Comparison
from promptguard.application.robustness import robustness
from promptguard.domain.results import RunResult
from promptguard.infrastructure.reporters.formatting import (
    format_count,
    format_interval,
    format_ms,
    format_p,
    format_rate,
)

_MARKDOWN_SPECIAL = re.compile(r"[\\`*_\[\]|~@#!]")


def _inline(text: str) -> str:
    """Make ``text`` safe inside a table cell or heading."""
    escaped = html.escape(" ".join(text.split()), quote=False)
    return _MARKDOWN_SPECIAL.sub(lambda m: f"&#{ord(m.group())};", escaped)


def _table(header: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    return [
        f"| {' | '.join(header)} |",
        f"|{'---|' * len(header)}",
        *(f"| {' | '.join(row)} |" for row in rows),
        "",
    ]


def to_markdown(result: RunResult, comparison: Comparison | None = None) -> str:
    """Render ``result`` (and optionally a baseline comparison) as GitHub-flavoured Markdown."""
    summary = result.summary
    lines = [
        f"## PromptGuard: {'passed' if result.ok else 'failed'}",
        "",
        f"**{summary.passed} passed, {summary.failed} failed, {summary.errored} errors** "
        f"of {summary.total} in {result.duration_s:.1f} s ({_inline(result.suite)})",
        "",
    ]
    if result.interrupted:
        lines += ["**Run interrupted: results are partial.**", ""]
    lines += _variant_section(result)
    if result.judge_tokens is not None:
        lines += [
            f"Judge model: {format_count(result.judge_tokens)} tokens, not counted above.",
            "",
        ]
    lines += _robustness_section(result)
    if comparison:
        lines += _comparison_section(comparison)
    lines += _failure_section(result)
    return "\n".join(lines)


def _variant_section(result: RunResult) -> list[str]:
    return _table(
        ["Variant", "Passed", "95% CI", "p50 latency", "p95 latency", "Tokens in", "Tokens out"],
        [
            [
                _inline(s.variant),
                f"{s.passed} / {s.total}",
                format_interval(s.interval),
                format_ms(s.p50_latency_ms),
                format_ms(s.p95_latency_ms),
                format_count(s.prompt_tokens),
                format_count(s.completion_tokens),
            ]
            for s in result.variant_stats()
        ],
    )


def _robustness_section(result: RunResult) -> list[str]:
    rows = robustness(result)
    if not rows:
        return []
    return [
        "### Rewritten inputs against the originals",
        "",
        *_table(
            ["Variant", "Rewrite", "Cases", "Original", "Rewritten", "p (drop)"],
            [
                [
                    _inline(r.variant),
                    _inline(r.variation),
                    str(r.cases),
                    format_rate(r.original_rate),
                    format_rate(r.varied_rate),
                    format_p(r.p_value),
                ]
                for r in rows
            ],
        ),
    ]


def _comparison_section(comparison: Comparison) -> list[str]:
    lines = [
        f"### Baseline comparison: {len(comparison.regressions)} regression(s)"
        + ("" if comparison.alpha is None else f" at significance level {comparison.alpha:g}"),
        "",
        *(f"> Warning: {_inline(w)}\n" for w in comparison.warnings),
    ]
    if comparison.variants:
        lines += _table(
            ["Overall", "Variant", "Baseline", "Current", "p"],
            [
                [
                    v.change,
                    _inline(v.variant),
                    format_rate(v.baseline_rate),
                    format_rate(v.current_rate),
                    format_p(v.p_value),
                ]
                for v in comparison.variants
            ],
        )
    changed = [d for d in comparison.diffs if d.change != "unchanged"]
    if not changed:
        return [*lines, "No changes against the baseline.", ""]
    return lines + _table(
        ["Change", "Case", "Baseline", "Current", "p"],
        [
            [
                d.change,
                _inline(d.key),
                format_rate(d.baseline_rate),
                format_rate(d.current_rate),
                format_p(d.p_value),
            ]
            for d in changed
        ],
    )


def _failure_section(result: RunResult) -> list[str]:
    failing = [c for c in result.cases if c.status != "passed"]
    if not failing:
        return []
    lines = ["### Why it failed", ""]
    for case in failing:
        reasons = html.escape("\n".join(case.failure_reasons()), quote=False)
        lines += [
            f"<details><summary>{_inline(case.key)} ({case.pass_rate:.0%})</summary>",
            "",
            f"<pre>{reasons}</pre>",
            "</details>",
            "",
        ]
    return lines


def write_markdown(result: RunResult, path: Path, comparison: Comparison | None = None) -> None:
    """Write the Markdown report to ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_markdown(result, comparison), encoding="utf-8")
