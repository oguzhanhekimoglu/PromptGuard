"""Command-line interface for PromptGuard (interface layer)."""

from typing import Annotated

import typer

from promptguard import __version__

app = typer.Typer(
    name="promptguard",
    help="Regression testing for LLM prompts on local models via Ollama.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
)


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
) -> None:
    """PromptGuard: catch quality regressions when prompts or models change."""
