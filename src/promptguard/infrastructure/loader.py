"""Read and validate suite files and result files (FR-01, FR-02, FR-30, NFR-07, NFR-14)."""

import json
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


def _read_prompt_file(reference: Any, base_dir: Path, where: str) -> str:
    """Read a prompt file, refusing paths that leave the suite's folder (NFR-32)."""
    if not isinstance(reference, str) or not reference:
        raise ConfigError(f"{where}.file: must be a path relative to the suite file")
    root = base_dir.resolve()
    path = (root / reference).resolve()
    if not path.is_relative_to(root):
        raise ConfigError(
            f"{where}.file: {reference} is outside the suite folder",
            hint="Prompt files must live next to the suite file or in a subfolder.",
        )
    try:
        return _read_text(path)
    except ConfigError as exc:
        raise ConfigError(f"{where}.file: {exc.message}") from exc


def _resolve_prompt_files(data: dict[str, Any], base_dir: Path) -> None:
    """Replace every ``{file: path}`` in ``prompts`` with the file's text (FR-09)."""
    prompts = data.get("prompts")
    if not isinstance(prompts, dict):
        return  # reported by schema validation
    for name, prompt in prompts.items():
        if not isinstance(prompt, dict):
            continue
        for role in ("system", "user"):
            value = prompt.get(role)
            if isinstance(value, dict) and set(value) == {"file"}:
                prompt[role] = _read_prompt_file(value["file"], base_dir, f"prompts.{name}.{role}")


def parse_suite(text: str, *, source: str = "<string>", base_dir: Path | None = None) -> Suite:
    """Parse and validate suite YAML.

    Only ``yaml.safe_load`` is used, so tags such as ``!!python/object`` are rejected (NFR-14).
    ``{file: path}`` prompts are read relative to ``base_dir``; without it they are invalid.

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
    if base_dir is not None:
        _resolve_prompt_files(data, base_dir)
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
    return parse_suite(_read_text(path), source=str(path), base_dir=path.parent)


def suite_schema() -> str:
    """JSON Schema of suite files, for completion and validation in editors (FR-42)."""
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        **Suite.model_json_schema(by_alias=True),
        "title": "PromptGuard suite",
    }
    return json.dumps(schema, indent=2) + "\n"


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
