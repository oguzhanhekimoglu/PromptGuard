"""Read and validate suite files and result files (FR-01, FR-02, FR-30, NFR-07, NFR-14)."""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from promptguard.domain.models import Suite
from promptguard.domain.results import RESULT_SCHEMA_VERSION, RunResult
from promptguard.errors import ConfigError

_VALUE_ERROR_PREFIX = "Value error, "


def format_location(loc: Sequence[int | str]) -> str:
    """Turn a pydantic error location into a path such as ``tests[2].assert[0].type``."""
    path = ""
    for part in loc:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            path += f".{part}" if path else part
    return path or "<root>"


def _issues(error: ValidationError) -> list[str]:
    issues: list[str] = []
    for detail in error.errors(include_url=False):
        message = detail["msg"].removeprefix(_VALUE_ERROR_PREFIX)
        if detail["loc"]:
            issues.append(f"{format_location(detail['loc'])}: {message}")
        else:  # model-level checks join several problems with "; "
            issues.extend(message.split("; "))
    return issues


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ConfigError(f"File not found: {path}") from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError(f"Cannot read {path}: {exc}") from exc


def parse_suite(text: str, *, source: str = "<string>") -> Suite:
    """Parse and validate suite YAML.

    Only ``yaml.safe_load`` is used, so tags such as ``!!python/object`` are rejected (NFR-14).

    Raises:
        ConfigError: The YAML is malformed or does not describe a valid suite.
    """
    try:
        data: Any = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark else ""
        problem = getattr(exc, "problem", None) or str(exc)
        raise ConfigError(f"{source}: invalid YAML{where}: {problem}") from exc
    if not isinstance(data, dict):
        raise ConfigError(
            f"{source}: a suite must be a YAML mapping, got {type(data).__name__}",
            hint="Run `promptguard init` to create an example suite.",
        )
    try:
        return Suite.model_validate(data)
    except ValidationError as exc:
        issues = _issues(exc)
        raise ConfigError(
            f"{source}: invalid suite ({len(issues)} problem{'s' * (len(issues) != 1)})",
            issues=issues,
        ) from exc


def load_suite(path: Path) -> Suite:
    """Read and validate a suite file.

    Raises:
        ConfigError: The file cannot be read or is invalid.
    """
    return parse_suite(_read_text(path), source=str(path))


def save_result(result: RunResult, path: Path) -> None:
    """Write a run result as pretty-printed JSON, creating parent directories."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")


def load_result(path: Path) -> RunResult:
    """Read a run result written by :func:`save_result`.

    Raises:
        ConfigError: The file is unreadable, not a result file, or uses another schema version.
    """
    text = _read_text(path)
    try:
        result = RunResult.model_validate_json(text)
    except ValidationError as exc:
        raise ConfigError(
            f"{path}: not a PromptGuard result file", issues=_issues(exc)[:10]
        ) from exc
    if result.schema_version != RESULT_SCHEMA_VERSION:
        raise ConfigError(
            f"{path}: result schema version {result.schema_version} is not supported "
            f"(expected {RESULT_SCHEMA_VERSION})",
            hint="Re-run the baseline with this PromptGuard version.",
        )
    return result
