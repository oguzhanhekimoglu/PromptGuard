"""Terminal output with Rich (FR-33).

Statuses are written as words (PASS/FAIL/ERROR) rather than symbols so output stays readable on
legacy Windows consoles and in CI logs without colour.
"""

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from promptguard.application.comparator import Comparison
from promptguard.domain.results import CaseResult, CaseStatus, RunResult
from promptguard.infrastructure.reporters.formatting import format_count, format_ms, format_rate

STATUS_STYLE: dict[CaseStatus, tuple[str, str]] = {
    "passed": ("PASS", "bold green"),
    "failed": ("FAIL", "bold red"),
    "error": ("ERROR", "bold yellow"),
}

CHANGE_STYLE = {
    "regression": "bold red",
    "improvement": "green",
    "new": "cyan",
    "removed": "magenta",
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
    for heading in ("Passed", "p50", "p95", "Tokens in", "Tokens out"):
        table.add_column(heading, justify="right")
    for stats in result.variant_stats():
        table.add_row(
            escape(stats.variant),
            f"{stats.passed}/{stats.total}",
            format_ms(stats.p50_latency_ms),
            format_ms(stats.p95_latency_ms),
            format_count(stats.prompt_tokens),
            format_count(stats.completion_tokens),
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
    console.print(f"\n[bold]Baseline comparison[/] (tolerance {comparison.tolerance:.0%})")
    for warning in comparison.warnings:
        console.print(f"[yellow]warning:[/] {escape(warning)}")
    changed = [d for d in comparison.diffs if d.change != "unchanged"]
    if changed:
        table = Table(show_header=True)
        table.add_column("Change", no_wrap=True)
        table.add_column("Case", overflow="fold")
        table.add_column("Baseline", justify="right")
        table.add_column("Current", justify="right")
        for diff in changed:
            table.add_row(
                f"[{CHANGE_STYLE[diff.change]}]{diff.change.upper()}[/]",
                escape(diff.key),
                format_rate(diff.baseline_rate),
                format_rate(diff.current_rate),
            )
        console.print(table)
    unchanged = len(comparison.of("unchanged"))
    console.print(f"{unchanged} unchanged, {len(comparison.regressions)} regression(s)")
