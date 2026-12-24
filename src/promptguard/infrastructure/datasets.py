"""Turn a table of examples into test cases (FR-56).

A test with ``data: tickets.csv`` stands for one test per row. The columns become variables, and the
test's name, tags and expected values may refer to them, e.g. ``value: "{{ expected }}"``.
"""

import csv
import io
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from promptguard.domain.templating import render
from promptguard.errors import ConfigError, TemplateRenderError
from promptguard.infrastructure.files import read_beside_suite

Row = tuple[int, dict[str, Any]]
"""Line in the file, as a spreadsheet or editor numbers it, and the values by column."""

_RENDERED_LATER = {"rubric"}
"""Rendered when the test runs. Doing it here too would treat table content as a template."""


def expand_data_tests(tests: list[Any], base_dir: Path) -> tuple[list[Any], list[str]]:
    """Replace every test that has ``data`` by one test per row.

    Returns:
        The tests, and for each of them where it comes from, for error messages.

    Raises:
        ConfigError: A table cannot be read or does not fit its test.
    """
    expanded: list[Any] = []
    origins: list[str] = []
    for index, test in enumerate(tests):
        where = f"tests[{index}]"
        if not isinstance(test, dict) or test.get("data") is None:
            expanded.append(test)
            origins.append(where)
            continue
        file = test["data"]
        rows = _read_rows(file, read_beside_suite(file, base_dir, f"{where}.data"), where)
        for number, (line, row) in enumerate(rows, start=1):
            origin = f"{where} ({file} line {line})"
            expanded.append(_test_for(test, row, number, origin))
            origins.append(origin)
    return expanded, origins


def _test_for(
    test: Mapping[str, Any], row: Mapping[str, Any], number: int, origin: str
) -> dict[str, Any]:
    given = test.get("vars")
    variables = {**(given if isinstance(given, dict) else {}), **row}
    copy = {k: v for k, v in test.items() if k != "data"} | {"vars": variables}
    name = test.get("name")
    if isinstance(name, str) and "{{" not in name:
        copy["name"] = f"{name} #{number}"
    try:
        for key in ("name", "tags", "assert"):
            if key in copy:
                copy[key] = _fill_in(copy[key], variables)
    except TemplateRenderError as exc:
        raise ConfigError(f"{origin}: {exc.message}", hint="Is it a column of the table?") from exc
    return copy


def _fill_in(value: Any, variables: Mapping[str, Any]) -> Any:
    if isinstance(value, str):
        return render(value, variables) if "{{" in value else value
    if isinstance(value, list):
        return [_fill_in(v, variables) for v in value]
    if isinstance(value, dict):
        return {k: v if k in _RENDERED_LATER else _fill_in(v, variables) for k, v in value.items()}
    return value


def _read_rows(file: str, text: str, where: str) -> list[Row]:
    readers = {".csv": _csv_rows, ".jsonl": _jsonl_rows}
    reader = readers.get(Path(file).suffix.lower())
    if reader is None:
        raise ConfigError(f"{where}.data: {file} must be a .csv or .jsonl file")
    try:
        rows = reader(text)
    except (ValueError, csv.Error) as exc:
        raise ConfigError(f"{where}.data: {file}: {exc}") from exc
    if not rows:
        raise ConfigError(f"{where}.data: {file} has no rows")
    return rows


def _csv_rows(text: str) -> list[Row]:
    header_line = text.lstrip().split("\n", 1)[0]
    # Excel writes semicolons where the comma is the decimal separator, e.g. in Turkey.
    delimiter = ";" if header_line.count(";") > header_line.count(",") else ","
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    rows: list[Row] = []
    columns: list[str] = []
    for cells in reader:
        if not any(cell.strip() for cell in cells):
            continue
        if not columns:
            columns = _column_names(cells)
            continue
        if len(cells) != len(columns):
            raise ValueError(
                f"line {reader.line_num} has {len(cells)} cells, the header has {len(columns)}"
            )
        rows.append((reader.line_num, dict(zip(columns, cells, strict=True))))
    return rows


def _column_names(cells: list[str]) -> list[str]:
    names = [cell.strip() for cell in cells]
    invalid = [name for name in names if not name.isidentifier()]
    if invalid:
        raise ValueError(
            f"column name {invalid[0]!r} cannot be used as a variable (letters, digits and _ only)"
        )
    if len(set(names)) < len(names):
        raise ValueError("two columns have the same name")
    return names


def _jsonl_rows(text: str) -> list[Row]:
    rows: list[Row] = []
    for line, content in enumerate(text.split("\n"), start=1):
        if not content.strip():
            continue
        try:
            row = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line} is not valid JSON: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"line {line} is not a JSON object")
        rows.append((line, row))
    return rows
