"""Interactive scoring of answers in the terminal (interface layer, FR-47).

The rater sees exactly what the judge model sees, one answer at a time and in a mixed order, and
never learns what a judge said about it: knowing another opinion would bias the score.
"""

import random
from collections.abc import Callable

from rich.console import Console
from rich.markup import escape
from rich.rule import Rule

from promptguard.domain.assertions.judge import MAX_SCORE, MIN_SCORE
from promptguard.domain.calibration import CalibrationItem, CalibrationSet, Labels

SCORES = {str(n) for n in range(MIN_SCORE, MAX_SCORE + 1)}
SKIP, BACK, QUIT = "s", "b", "q"
KEYS = f"{MIN_SCORE}-{MAX_SCORE} = score, {SKIP} = skip, {BACK} = back, {QUIT} = save and quit"


def label_items(
    console: Console,
    dataset: CalibrationSet,
    labels: Labels,
    *,
    ask: Callable[[], str],
    save: Callable[[Labels], None],
) -> Labels:
    """Ask for a score for every item without one, saving after each answer."""
    todo = [item for item in dataset.items if item.id not in labels.scores]
    random.Random(len(dataset.items)).shuffle(todo)  # noqa: S311  # nosec B311 - display order only
    done = len(dataset.items) - len(todo)
    position = 0
    while position < len(todo):
        item = todo[position]
        _show(console, dataset, item, f"{done + position + 1} / {len(dataset.items)}")
        key = _ask_key(console, ask)
        if key == QUIT:
            break
        if key == BACK:
            position = max(0, position - 1)
            continue
        if key in SCORES:
            labels = Labels(scores={**labels.scores, item.id: int(key)})
            save(labels)
        position += 1
    return labels


def _show(console: Console, dataset: CalibrationSet, item: CalibrationItem, progress: str) -> None:
    console.clear()
    console.print(Rule(progress))
    console.print(escape(dataset.rubric_for(item)))
    console.print(Rule("answer to score"))
    console.print(f"[bold]{escape(item.output)}[/]")
    console.print(Rule())


def _ask_key(console: Console, ask: Callable[[], str]) -> str:
    while True:
        console.print(f"[dim]{KEYS}[/]")
        key = ask().strip().lower()
        if key in SCORES | {SKIP, BACK, QUIT}:
            return key
        console.print("[yellow]Please type one of the keys above.[/]")
