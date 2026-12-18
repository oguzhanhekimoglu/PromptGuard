"""Root conftest: always loaded, so command-line options defined here are recognised."""

from pathlib import Path

import pytest
from tests.traceability import build_matrix, collect, read_requirements


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register ``--traceability PATH``."""
    parser.addoption(
        "--traceability",
        metavar="PATH",
        default=None,
        help="Write the requirement -> test traceability matrix (Markdown) to PATH.",
    )


def pytest_collection_finish(session: pytest.Session) -> None:
    """Write the traceability matrix after collection when the option is given."""
    target = session.config.getoption("--traceability")
    if target:
        matrix = build_matrix(collect(session.items), read_requirements())
        Path(target).write_text(matrix, encoding="utf-8", newline="\n")
