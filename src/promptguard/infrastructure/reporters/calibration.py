"""Terminal report of how far judge models can be trusted (FR-48)."""

from collections.abc import Sequence

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from promptguard.domain.calibration import CalibrationResult

FEW_SCORES = 30
_WORST = 5


def print_calibration(
    console: Console, results: Sequence[CalibrationResult], *, min_kappa: float
) -> None:
    """One row per judge, then its worst disagreements with the human."""
    console.print(_agreement_table(results, min_kappa))
    console.print(
        "[dim]kappa: 1 = same scores as the human, 0 = chance. "
        "bias: judge minus human, positive = too generous.[/]"
    )
    scored = len(results[0].items)
    if scored < FEW_SCORES:
        console.print(
            f"[yellow]warning:[/] only {scored} answer(s) scored; "
            f"score at least {FEW_SCORES} for a reliable figure"
        )
    for result in results:
        _print_disagreements(console, result)


def _agreement_table(results: Sequence[CalibrationResult], min_kappa: float) -> Table:
    table = Table(title="Judge vs human", title_justify="left")
    table.add_column("Trust", no_wrap=True)
    table.add_column("Judge", overflow="fold")
    for heading in ("kappa", "95% CI", "same", "+/-1", "bias", "wrong pass", "wrong fail", "lost"):
        table.add_column(heading, justify="right")
    for result in results:
        ok = result.reaches(min_kappa)
        verdict = "[bold green]OK[/]" if ok else "[bold red]LOW[/]"
        table.add_row(verdict, escape(result.model), *_figures(result), str(result.unusable))
    return table


def _figures(result: CalibrationResult) -> list[str]:
    figures = result.agreement
    if figures is None:
        return ["-"] * 7
    return [
        _number(figures.kappa),
        f"{_number(figures.kappa_low)} to {_number(figures.kappa_high)}",
        f"{figures.exact:.0%}",
        f"{figures.within_one:.0%}",
        f"{figures.bias:+.2f}",
        str(figures.false_passes),
        str(figures.false_failures),
    ]


def _number(value: float | None) -> str:
    return "-" if value is None else f"{value:.2f}"


def _print_disagreements(console: Console, result: CalibrationResult) -> None:
    worst = result.disagreements()[:_WORST]
    if not worst:
        return
    console.print(f"\n[bold]Largest disagreements: {escape(result.model)}[/]")
    for item in worst:
        console.print(
            f"  {escape(item.id)}: human {item.human}, judge {item.judge} - {escape(item.reason)}"
        )
