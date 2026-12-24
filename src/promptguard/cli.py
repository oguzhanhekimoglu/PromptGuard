"""Command-line interface for PromptGuard (interface layer, FR-36..FR-38)."""

import traceback
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from importlib import resources
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape

from promptguard import __version__
from promptguard.application.calibrator import calibrate
from promptguard.application.comparator import Comparison, compare
from promptguard.application.history import build_history
from promptguard.application.planning import plan
from promptguard.application.ranking import rank
from promptguard.application.runner import SuiteRunner
from promptguard.domain.models import Case, Suite
from promptguard.domain.results import CaseResult, RunResult
from promptguard.errors import ConfigError, ExitCode, PromptGuardError
from promptguard.infrastructure.loader import (
    history_path,
    load_calibration,
    load_history,
    load_labels,
    load_result,
    load_suite,
    save_calibration,
    save_labels,
    save_result,
    suite_schema,
)
from promptguard.infrastructure.providers import (
    CachingProvider,
    FullProvider,
    create_provider,
    with_cache,
)
from promptguard.infrastructure.reporters.calibration import print_calibration
from promptguard.infrastructure.reporters.console import (
    print_case_progress,
    print_comparison,
    print_plan,
    print_ranking,
    print_run,
)
from promptguard.infrastructure.reporters.html import write_html
from promptguard.infrastructure.reporters.junit import write_junit
from promptguard.infrastructure.reporters.markdown import write_markdown
from promptguard.infrastructure.reporters.panel import write_panel
from promptguard.labelling import label_items

app = typer.Typer(
    name="promptguard",
    help="Regression testing for LLM prompts.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
)

# soft_wrap: never break messages at the terminal width, so paths and errors stay on one line in
# CI logs and redirected output (tables still adapt to the width).
out = Console(highlight=False, soft_wrap=True)
err = Console(stderr=True, highlight=False, soft_wrap=True)


class _State:
    debug = False


state = _State()


def _version_callback(value: bool) -> None:
    """Print the version and exit when ``--version`` is given."""
    if value:
        typer.echo(f"promptguard {__version__}")
        raise typer.Exit


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            callback=_version_callback,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
    debug: Annotated[
        bool, typer.Option("--debug", help="Show full tracebacks for unexpected errors.")
    ] = False,
) -> None:
    """PromptGuard: catch quality regressions when prompts or models change."""
    state.debug = debug


@contextmanager
def _user_errors() -> Iterator[None]:
    """Turn errors into a short message and an exit code instead of a traceback."""
    try:
        yield
    except (typer.Exit, typer.Abort):
        raise
    except PromptGuardError as exc:
        err.print(f"[bold red]Error:[/] {escape(exc.message)}")
        for issue in getattr(exc, "issues", []):
            err.print(f"  - {escape(issue)}")
        if exc.hint:
            err.print(f"[dim]Hint: {escape(exc.hint)}[/]")
        raise typer.Exit(exc.exit_code) from exc
    except KeyboardInterrupt as exc:
        err.print("[yellow]Interrupted.[/]")
        raise typer.Exit(ExitCode.INTERRUPTED) from exc
    except Exception as exc:
        if state.debug:
            err.print(traceback.format_exc(), markup=False)
        err.print(f"[bold red]Unexpected error:[/] {escape(f'{type(exc).__name__}: {exc}')}")
        err.print("[dim]Re-run with --debug for the full traceback and please report it.[/]")
        raise typer.Exit(ExitCode.INTERNAL_ERROR) from exc


SuiteArg = Annotated[
    Path, typer.Argument(help="Suite file to use.", dir_okay=False, show_default=True)
]

AlphaOption = Annotated[
    float | None,
    typer.Option(
        min=0.0001,
        max=0.5,
        help="Only fail on statistically significant regressions; 0.05 allows 5% false alarms.",
    ),
]


HISTORY_FOLDER = Path(".promptguard/runs")


def _progress(case: CaseResult) -> None:
    print_case_progress(out, case)


@app.command()
def run(
    suite_path: SuiteArg = Path("promptguard.yaml"),
    output: Annotated[
        Path | None, typer.Option("--output", "-o", help="Save results as JSON.")
    ] = None,
    html: Annotated[Path | None, typer.Option(help="Write an HTML report.")] = None,
    junit: Annotated[Path | None, typer.Option(help="Write a JUnit XML report for CI.")] = None,
    baseline: Annotated[
        Path | None, typer.Option("--baseline", "-b", help="Compare with this result JSON.")
    ] = None,
    tolerance: Annotated[
        float,
        typer.Option(min=0, max=1, help="Pass-rate drop allowed before it counts as regression."),
    ] = 0.0,
    alpha: AlphaOption = None,
    tag: Annotated[
        list[str] | None, typer.Option("--tag", "-t", help="Only run cases with this tag.")
    ] = None,
    name_filter: Annotated[
        str | None, typer.Option("--filter", "-k", help="Only run cases whose name contains this.")
    ] = None,
    failed_in: Annotated[
        Path | None,
        typer.Option(help="Only run cases that did not pass in this result JSON.", dir_okay=False),
    ] = None,
    concurrency: Annotated[
        int, typer.Option("--concurrency", "-j", min=1, max=32, help="Parallel jobs.")
    ] = 1,
    markdown: Annotated[
        Path | None,
        typer.Option(help="Write a Markdown summary, e.g. to $GITHUB_STEP_SUMMARY."),
    ] = None,
    cache: Annotated[
        bool, typer.Option("--cache", help="Reuse replies to unchanged requests from disk.")
    ] = False,
    cache_dir: Annotated[
        Path, typer.Option(help="Where --cache stores replies.", file_okay=False)
    ] = Path(".promptguard/cache"),
    history: Annotated[
        Path | None,
        typer.Option(help="Also keep the result in this folder, for `panel`.", file_okay=False),
    ] = None,
    note: Annotated[
        str | None, typer.Option(help='What you changed, e.g. "shorter prompt"; shown in `panel`.')
    ] = None,
) -> None:
    """Run a suite and report the results."""
    with _user_errors():
        suite = load_suite(suite_path)
        baseline_result = load_result(baseline) if baseline else None
        failed = load_result(failed_in).failed_cases() if failed_in else None
        cases = _select(suite, set(tag or ()), name_filter, failed)

        provider = _connect(suite, cache_dir if cache else None)
        variants = suite.effective_variants()
        out.print(
            f"Running {len(cases)} case(s) x {len(variants)} variant(s) "
            f"from {escape(str(suite_path))}"
        )
        runner = SuiteRunner(
            provider, embedder=provider, concurrency=concurrency, on_case_done=_progress
        )
        result = runner.run(suite, suite_name=suite_path.as_posix(), cases=cases, note=note)
        kept = history_path(result, history) if history else None

        comparison = (
            compare(baseline_result, result, tolerance=tolerance, alpha=alpha)
            if baseline_result
            else None
        )
        _write_reports(
            result,
            comparison,
            output=output,
            history=kept,
            html=html,
            junit=junit,
            markdown=markdown,
        )
        if isinstance(provider, CachingProvider):
            out.print(f"[dim]Cache: {provider.hits} hit(s), {provider.misses} miss(es)[/]")
        out.print()
        print_run(out, result)
        if comparison:
            print_comparison(out, comparison)

    code = _run_exit_code(result, comparison)
    if code is not ExitCode.OK:
        raise typer.Exit(code)


def _select(
    suite: Suite, tags: set[str], name_contains: str | None, failed: set[str] | None
) -> list[Case]:
    if failed is not None and not failed:
        out.print("[green]Nothing to do:[/] every case passed in the result given by --failed-in")
        raise typer.Exit
    cases = suite.select(tags=tags, name_contains=name_contains, names=failed)
    if not cases:
        raise ConfigError("No test cases match the given --tag/--filter/--failed-in.")
    return cases


def _connect(suite: Suite, cache_dir: Path | None) -> FullProvider:
    """Create the suite's provider and verify its models before any test runs."""
    provider = create_provider(suite.provider)
    if cache_dir is not None:
        provider = with_cache(provider, suite.provider, cache_dir)
    provider.check_models(suite.models_in_use())
    return provider


def _run_exit_code(result: RunResult, comparison: Comparison | None) -> ExitCode:
    if result.interrupted:
        return ExitCode.INTERRUPTED
    if not result.ok or (comparison and comparison.has_regressions):
        return ExitCode.FAILED
    return ExitCode.OK


def _write_reports(
    result: RunResult,
    comparison: Comparison | None,
    *,
    output: Path | None,
    history: Path | None,
    html: Path | None,
    junit: Path | None,
    markdown: Path | None,
) -> None:
    writers: list[tuple[Path | None, Callable[[Path], None]]] = [
        (output, lambda p: save_result(result, p)),
        (history, lambda p: save_result(result, p)),
        (html, lambda p: write_html(result, p, comparison)),
        (junit, lambda p: write_junit(result, p)),
        (markdown, lambda p: write_markdown(result, p, comparison)),
    ]
    for path, write in writers:
        if path is not None:
            write(path)
            out.print(f"[dim]Wrote {escape(str(path))}[/]")


@app.command()
def validate(suite_path: SuiteArg = Path("promptguard.yaml")) -> None:
    """Check a suite file without calling any model."""
    with _user_errors():
        suite = load_suite(suite_path)
    variants, cases = suite.effective_variants(), suite.cases()
    varied = len(cases) - len(suite.tests)
    out.print(
        f"[green]OK[/] {escape(str(suite_path))}: {len(suite.tests)} test(s), "
        + (f"{varied} variation(s), " if varied else "")
        + f"{len(variants)} variant(s), {len(cases) * len(variants)} job(s)"
    )
    out.print(f"Models: {escape(', '.join(suite.models_in_use()))}")


@app.command(name="plan")
def plan_command(
    suite_path: SuiteArg = Path("promptguard.yaml"),
    baseline_rate: Annotated[
        float, typer.Option(min=0.01, max=1, help="Pass rate you expect before a change.")
    ] = 0.9,
    alpha: Annotated[
        float, typer.Option(min=0.0001, max=0.5, help="The --alpha you compare with.")
    ] = 0.05,
) -> None:
    """Show which drops a suite can prove with how many repeats, without calling a model."""
    with _user_errors():
        suite = load_suite(suite_path)
        rows = plan(
            len(suite.tests),
            len(suite.effective_variants()),
            sorted({5, 10, 20, 40, suite.defaults.repeat}),
            baseline_rate=baseline_rate,
            alpha=alpha,
            copies=max(1, round(len(suite.cases()) / len(suite.tests))),
        )
    print_plan(out, rows, current=suite.defaults.repeat)
    if suite.defaults.options.get("temperature") == 0:
        out.print(
            "[yellow]Note:[/] at temperature 0 repeats are copies of one answer and prove nothing. "
            "Use a higher temperature with --alpha."
        )


@app.command()
def schema(
    output: Annotated[
        Path | None, typer.Option("--output", "-o", help="Write to this file instead of stdout.")
    ] = None,
) -> None:
    """Print the JSON Schema of suite files for editor completion."""
    with _user_errors():
        text = suite_schema()
        if output is None:
            typer.echo(text, nl=False)
            return
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8", newline="\n")
    out.print(f"[green]Created[/] {escape(str(output))}")


@app.command(name="compare")
def compare_command(
    baseline: Annotated[Path, typer.Argument(help="Reference result JSON.", dir_okay=False)],
    current: Annotated[Path, typer.Argument(help="Result JSON to check.", dir_okay=False)],
    tolerance: Annotated[
        float,
        typer.Option(min=0, max=1, help="Pass-rate drop allowed before it counts as regression."),
    ] = 0.0,
    alpha: AlphaOption = None,
) -> None:
    """Compare two saved runs and fail on regressions."""
    with _user_errors():
        comparison = compare(
            load_result(baseline), load_result(current), tolerance=tolerance, alpha=alpha
        )
    print_comparison(out, comparison)
    if comparison.has_regressions:
        raise typer.Exit(ExitCode.FAILED)


@app.command()
def panel(
    results: Annotated[
        list[Path] | None,
        typer.Argument(help="Result files, or folders of them.", show_default=".promptguard/runs"),
    ] = None,
    output: Annotated[Path, typer.Option("--output", "-o", help="Page to write.")] = Path(
        "panel.html"
    ),
    alpha: Annotated[
        float, typer.Option(min=0.0001, max=0.5, help="False-alarm limit per comparison.")
    ] = 0.05,
    limit: Annotated[int, typer.Option(min=1, max=100, help="Newest runs to show per suite.")] = 20,
    open_page: Annotated[
        bool, typer.Option("--open", help="Open the page in the default browser.")
    ] = False,
) -> None:
    """Browse saved runs, their trend and their answers in one offline HTML page."""
    with _user_errors():
        runs, skipped = load_history(results or [HISTORY_FOLDER])
        for message in skipped:
            err.print(f"[yellow]Skipped[/] {escape(message)}")
        if not runs:
            raise ConfigError(
                "No results found.",
                hint=f"Save some with `promptguard run --history {HISTORY_FOLDER.as_posix()}`.",
            )
        write_panel(build_history(runs, alpha=alpha, limit=limit), output, alpha=alpha)
    out.print(f"[green]Created[/] {escape(str(output))} from {len(runs)} run(s)")
    if open_page:
        typer.launch(output.resolve().as_uri())


@app.command(name="rank")
def rank_command(
    result: Annotated[Path, typer.Argument(help="Result JSON to analyse.", dir_okay=False)],
    variant: Annotated[
        list[str] | None,
        typer.Option("--variant", "-v", help="Only rank these variants; repeat the option."),
    ] = None,
    alpha: Annotated[
        float, typer.Option(min=0.0001, max=0.5, help="Accepted chance of a false difference.")
    ] = 0.05,
) -> None:
    """Rank the variants of a run and show which differences are more than chance."""
    with _user_errors():
        run_result = load_result(result)
        try:
            ranking = rank(run_result, alpha=alpha, variants=variant)
        except ValueError as exc:
            raise ConfigError(f"{result}: {exc}") from exc
    print_ranking(out, ranking)


CalibrationArg = Annotated[
    Path, typer.Argument(help="Calibration file with answers to score.", dir_okay=False)
]
LabelsOption = Annotated[
    Path | None,
    typer.Option("--labels", help="Human scores; default: next to FILE, ending in .labels.yaml."),
]


def _labels_path(dataset: Path, labels: Path | None) -> Path:
    return labels or dataset.with_suffix(".labels.yaml")


@app.command()
def label(dataset_path: CalibrationArg, labels_path: LabelsOption = None) -> None:
    """Score answers yourself, to measure a judge model against."""
    with _user_errors():
        dataset = load_calibration(dataset_path)
        target = _labels_path(dataset_path, labels_path)
        labels = label_items(
            out,
            dataset,
            load_labels(target),
            ask=lambda: str(typer.prompt("Score")),
            save=lambda scores: save_labels(scores, target),
        )
        scored = sum(item.id in labels.scores for item in dataset.items)
    out.print(f"[green]Scored[/] {scored} of {len(dataset.items)} ({escape(str(target))})")


@app.command(name="calibrate")
def calibrate_command(
    dataset_path: CalibrationArg,
    labels_path: LabelsOption = None,
    model: Annotated[
        list[str] | None,
        typer.Option("--model", "-m", help="Judge model to measure; repeat to compare several."),
    ] = None,
    min_kappa: Annotated[
        float, typer.Option(min=-1, max=1, help="Fail if a judge agrees less than this.")
    ] = 0.6,
    output: Annotated[
        Path | None, typer.Option("--output", "-o", help="Save all scores as JSON.")
    ] = None,
    concurrency: Annotated[
        int, typer.Option("--concurrency", "-j", min=1, max=32, help="Parallel requests.")
    ] = 1,
) -> None:
    """Measure how well judge models agree with your own scores."""
    with _user_errors():
        dataset = load_calibration(dataset_path)
        labels = load_labels(_labels_path(dataset_path, labels_path))
        if not any(item.id in labels.scores for item in dataset.items):
            raise ConfigError(
                "No human scores yet.", hint=f"Run `promptguard label {dataset_path}` first."
            )
        models = list(dict.fromkeys(model or [dataset.judge.model]))
        provider = create_provider(dataset.provider)
        provider.check_models(models)
        results = []
        for name in models:
            out.print(f"[dim]Asking {escape(name)} ...[/]")
            results.append(
                calibrate(dataset, labels, provider, model=name, concurrency=concurrency)
            )
        if output is not None:
            save_calibration(results, output)
            out.print(f"[dim]Wrote {escape(str(output))}[/]")
    print_calibration(out, results, min_kappa=min_kappa)
    if not all(r.reaches(min_kappa) for r in results):
        raise typer.Exit(ExitCode.FAILED)


@app.command()
def init(
    path: Annotated[Path, typer.Argument(help="Where to create the suite.", dir_okay=False)] = Path(
        "promptguard.yaml"
    ),
    force: Annotated[
        bool, typer.Option("--force", "-f", help="Overwrite an existing file.")
    ] = False,
    offline: Annotated[
        bool,
        typer.Option("--offline", help="Example that runs without Ollama (fake provider)."),
    ] = False,
) -> None:
    """Create an example suite to start from."""
    with _user_errors():
        if path.exists() and not force:
            raise ConfigError(f"{path} already exists.", hint="Use --force to overwrite it.")
        name = "example_offline.yaml" if offline else "example_suite.yaml"
        template = resources.files("promptguard").joinpath(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
    out.print(f"[green]Created[/] {escape(str(path))}")
    out.print(f"Next: promptguard validate {path}  then  promptguard run {path}")
