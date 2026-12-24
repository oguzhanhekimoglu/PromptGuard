"""Terminal output with Rich (FR-33).

Statuses are written as words (PASS/FAIL/ERROR) rather than symbols so output stays readable on
legacy Windows consoles and in CI logs without colour.
"""

from collections.abc import Sequence

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from promptguard.application.comparator import CaseDiff, Comparison
from promptguard.application.planning import POWER, PlanRow
from promptguard.application.ranking import Ranking
from promptguard.application.robustness import Robustness, robustness
from promptguard.application.significance import VariantDiff
from promptguard.domain.results import CaseResult, CaseStatus, RunResult
from promptguard.infrastructure.reporters.formatting import (
    format_count,
    format_interval,
    format_ms,
    format_p,
    format_rate,
)

STATUS_STYLE: dict[CaseStatus, tuple[str, str]] = {
    "passed": ("PASS", "bold green"),
    "failed": ("FAIL", "bold red"),
    "error": ("ERROR", "bold yellow"),
}

CHANGE_STYLE = {
    "regression": "bold red",
    "improvement": "green",
    "edited": "yellow",
    "error": "bold yellow",
    "new": "cyan",
    "removed": "magenta",
    "inconclusive": "yellow",
    "unchanged": "dim",
}


def status_label(status: CaseStatus) -> str:
    """Rich markup for a case status."""
    text, style = STATUS_STYLE[status]
    return f"[{style}]{text}[/]"


def _rate(case: CaseResult) -> str:
    passed = sum(a.passed for a in case.attempts)
    return f"{passed}/{len(case.attempts)} ({case.pass_rate:.0%})"


def print_case_progress(console: Console, case: CaseResult) -> None:
    """One line per finished case while a run is in progress."""
    console.print(
        f"  {status_label(case.status)} {escape(case.variant)} :: {escape(case.case)} "
        f"[dim]{_rate(case)}[/]"
    )


def print_run(console: Console, result: RunResult) -> None:
    """Results table, failure reasons and a summary line."""
    console.print(_results_table(result))
    console.print(_variant_table(result))
    if result.judge_tokens is not None:
        console.print(f"Judge model: {format_count(result.judge_tokens)} tokens, not counted above")
    if rows := robustness(result):
        console.print(_robustness_table(rows))
    _print_failures(console, result)
    console.print(f"\n{_summary_line(result)}")
    if result.interrupted:
        console.print("[bold yellow]Run interrupted - results are partial.[/]")


def _results_table(result: RunResult) -> Table:
    table = Table(title=f"PromptGuard - {escape(result.suite)}", title_justify="left")
    table.add_column("Status", no_wrap=True)
    table.add_column("Variant", overflow="fold")
    table.add_column("Test", overflow="fold")
    table.add_column("Pass rate", justify="right", no_wrap=True)
    table.add_column("Latency", justify="right")
    for case in result.cases:
        table.add_row(
            status_label(case.status),
            escape(case.variant),
            escape(case.case),
            _rate(case),
            format_ms(case.mean_latency_ms),
        )
    return table


def _variant_table(result: RunResult) -> Table:
    table = Table(title="Per variant", title_justify="left")
    table.add_column("Variant", overflow="fold")
    for heading in ("Passed", "95% CI", "p50", "p95", "Tokens in", "Tokens out"):
        table.add_column(heading, justify="right")
    for stats in result.variant_stats():
        table.add_row(
            escape(stats.variant),
            f"{stats.passed}/{stats.total}",
            format_interval(stats.interval),
            format_ms(stats.p50_latency_ms),
            format_ms(stats.p95_latency_ms),
            format_count(stats.prompt_tokens),
            format_count(stats.completion_tokens),
        )
    return table


def _robustness_table(rows: Sequence[Robustness]) -> Table:
    table = Table(title="Rewritten inputs against the originals", title_justify="left")
    table.add_column("Variant", overflow="fold")
    table.add_column("Rewrite")
    for heading in ("Cases", "Original", "Rewritten", "p (drop)"):
        table.add_column(heading, justify="right")
    for row in rows:
        table.add_row(
            escape(row.variant),
            escape(row.variation),
            str(row.cases),
            format_rate(row.original_rate),
            format_rate(row.varied_rate),
            format_p(row.p_value),
        )
    return table


def _print_failures(console: Console, result: RunResult) -> None:
    failing = [c for c in result.cases if c.status != "passed"]
    if failing:
        console.print("\n[bold]Why it failed[/]")
        for case in failing:
            console.print(f"[bold]{escape(case.key)}[/]")
            for line in case.failure_reasons():
                console.print(f"  - {escape(line)}")


def _summary_line(result: RunResult) -> str:
    summary = result.summary
    parts = [
        f"[green]{summary.passed} passed[/]",
        f"[red]{summary.failed} failed[/]" if summary.failed else "",
        f"[yellow]{summary.errored} errors[/]" if summary.errored else "",
    ]
    counts = ", ".join(p for p in parts if p)
    return f"{counts} of {summary.total} in {result.duration_s:.1f}s"


def print_comparison(console: Console, comparison: Comparison) -> None:
    """Changes against the baseline; unchanged cases are summarised in one line."""
    console.print(f"\n[bold]Baseline comparison[/] ({_criteria(comparison)})")
    for warning in comparison.warnings:
        console.print(f"[yellow]warning:[/] {escape(warning)}")
    changed = [d for d in comparison.diffs if d.change != "unchanged"]
    if changed:
        console.print(_changes_table("Case", [(d.key, d) for d in changed]))
    if comparison.variants:
        console.print(_changes_table("Variant", [(v.variant, v) for v in comparison.variants]))
    unchanged = len(comparison.of("unchanged"))
    console.print(f"{unchanged} unchanged, {len(comparison.regressions)} regression(s)")


def _criteria(comparison: Comparison) -> str:
    text = f"tolerance {comparison.tolerance:.0%}"
    return text if comparison.alpha is None else f"{text}, significance level {comparison.alpha:g}"


def _changes_table(subject: str, rows: Sequence[tuple[str, CaseDiff | VariantDiff]]) -> Table:
    table = Table(show_header=True)
    table.add_column("Change", no_wrap=True)
    table.add_column(subject, overflow="fold")
    for heading in ("Baseline", "Current", "p"):
        table.add_column(heading, justify="right")
    for name, diff in rows:
        table.add_row(
            f"[{CHANGE_STYLE[diff.change]}]{diff.change.upper()}[/]",
            escape(name),
            format_rate(diff.baseline_rate),
            format_rate(diff.current_rate),
            format_p(diff.p_value),
        )
    return table


def print_ranking(console: Console, ranking: Ranking) -> None:
    """Variants from best to worst, and whether each one is really behind the best (FR-52)."""
    table = Table(title=f"Ranking over {ranking.cases} shared case(s)", title_justify="left")
    table.add_column("#", justify="right")
    table.add_column("Variant", overflow="fold")
    table.add_column("Mean pass rate", justify="right")
    table.add_column("Compared with #1")
    table.add_column("p", justify="right")
    for place, variant in enumerate(ranking.variants, start=1):
        verdict = "[red]worse[/]" if variant.behind else "[yellow]may be chance[/]"
        table.add_row(
            str(place),
            escape(variant.variant),
            format_rate(variant.rate),
            "-" if variant.p_value is None else verdict,
            format_p(variant.p_value),
        )
    console.print(table)
    console.print(
        f"[dim]p: paired permutation test, adjusted for all {len(ranking.p_values)} pair(s); "
        f"{ranking.alpha:g} or less counts as a real difference.[/]"
    )
    if ranking.unanswered:
        console.print(
            f"[yellow]warning:[/] {ranking.unanswered} attempt(s) ended in an error "
            "and were left out"
        )


def print_plan(console: Console, rows: Sequence[PlanRow], *, current: int) -> None:
    """Print what each number of repeats can prove; ``current`` is the suite's own setting."""
    table = Table(title=f"Smallest drop proven {POWER:.0%} of the time", title_justify="left")
    for heading in ("Repeat", "Requests", "In one case", "In all cases alike"):
        table.add_column(heading, justify="right")
    for row in rows:
        table.add_row(
            f"{row.repeat} (now)" if row.repeat == current else str(row.repeat),
            format_count(row.calls),
            _points(row.case_drop),
            _points(row.variant_drop),
        )
    console.print(table)


def _points(drop: float | None) -> str:
    return "not even a total loss" if drop is None else f"{drop * 100:.0f} points"
