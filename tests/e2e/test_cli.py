"""End-to-end tests for the command-line interface."""

import subprocess
import sys

import pytest
from typer.testing import CliRunner

from promptguard import __version__
from promptguard.cli import _version_callback, app

runner = CliRunner()


@pytest.mark.req("FR-36")
@pytest.mark.parametrize("flag", ["--version", "-V"])
def test_version_flag_prints_version(flag: str) -> None:
    result = runner.invoke(app, [flag])

    assert result.exit_code == 0
    assert result.stdout.strip() == f"promptguard {__version__}"


@pytest.mark.req("FR-36")
@pytest.mark.req("NFR-10")
def test_help_lists_usage() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "Usage" in result.stdout
    assert "--version" in result.stdout


@pytest.mark.req("FR-36")
def test_module_entry_point_runs() -> None:
    """``python -m promptguard`` behaves like the installed script."""
    completed = subprocess.run(
        [sys.executable, "-m", "promptguard", "--version"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0
    assert completed.stdout.strip() == f"promptguard {__version__}"


def test_version_callback_is_noop_without_flag() -> None:
    _version_callback(value=False)


def test_version_is_semver_like() -> None:
    parts = __version__.split(".")

    assert len(parts) >= 3
    assert parts[0].isdigit()
