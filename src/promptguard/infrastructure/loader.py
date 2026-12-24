"""Read and validate suite files and result files (FR-01, FR-02, FR-30, NFR-07, NFR-14)."""

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any, TypeVar

import yaml
from pydantic import BaseModel, ValidationError

from promptguard.domain.calibration import CalibrationResult, CalibrationSet, Labels
from promptguard.domain.models import Suite
from promptguard.domain.results import RESULT_SCHEMA_VERSION, RunResult
from promptguard.errors import ConfigError

M = TypeVar("M", bound=BaseModel)

_SUITE_HINT = "Run `promptguard init` to create an example suite."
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
    data = _parse_yaml(text, source, kind="suite", hint=_SUITE_HINT)
    if base_dir is not None:
        _resolve_prompt_files(data, base_dir)
    return _validate(Suite, data, source, kind="suite")


def _parse_yaml(text: str, source: str, *, kind: str, hint: str | None = None) -> dict[str, Any]:
    try:
        data: Any = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark else ""
        problem = getattr(exc, "problem", None) or str(exc)
        raise ConfigError(f"{source}: invalid YAML{where}: {problem}") from exc
    if not isinstance(data, dict):
        raise ConfigError(
            f"{source}: a {kind} must be a YAML mapping, got {type(data).__name__}", hint=hint
        )
    return data


def _validate(model: type[M], data: dict[str, Any], source: str, *, kind: str) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        issues = _issues(exc)
        raise ConfigError(
            f"{source}: invalid {kind} ({len(issues)} problem{'s' * (len(issues) != 1)})",
            issues=issues,
        ) from exc


def load_suite(path: Path) -> Suite:
    """Read and validate a suite file.

    Raises:
        ConfigError: The file cannot be read or is invalid.
    """
    return parse_suite(_read_text(path), source=str(path), base_dir=path.parent)


def load_calibration(path: Path) -> CalibrationSet:
    """Read and validate a calibration file (FR-47).

    Raises:
        ConfigError: The file cannot be read or is invalid.
    """
    data = _parse_yaml(_read_text(path), str(path), kind="calibration file")
    return _validate(CalibrationSet, data, str(path), kind="calibration file")


def load_labels(path: Path) -> Labels:
    """Read human scores; a file that does not exist yet means no scores.

    Raises:
        ConfigError: The file cannot be read or is invalid.
    """
    if not path.exists():
        return Labels()
    data = _parse_yaml(_read_text(path), str(path), kind="labels file")
    return _validate(Labels, data, str(path), kind="labels file")


def save_labels(labels: Labels, path: Path) -> None:
    """Write human scores atomically, so an interruption cannot destroy earlier ones."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(
        {"version": labels.version, "scores": dict(sorted(labels.scores.items()))},
        sort_keys=False,
        allow_unicode=True,
    )
    partial = path.with_name(path.name + ".tmp")
    partial.write_text(text, encoding="utf-8", newline="\n")
    partial.replace(path)


def save_calibration(results: Sequence[CalibrationResult], path: Path) -> None:
    """Write the scores and agreement figures of every judge as JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [result.model_dump(mode="json") for result in results]
    text = json.dumps(data, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def suite_schema() -> str:
    """JSON Schema of suite files, for completion and validation in editors (FR-42)."""
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        **Suite.model_json_schema(by_alias=True),
        "title": "PromptGuard suite",
    }
    return json.dumps(schema, indent=2) + "\n"


def history_path(result: RunResult, folder: Path) -> Path:
    """File for ``result`` in a history folder; names sort by time and do not collide."""
    stem = re.sub(r"[^\w-]+", "-", Path(result.suite).stem) or "run"
    return folder / f"{result.started_at:%Y%m%dT%H%M%S}-{result.started_at:%f}-{stem}.json"


def load_history(paths: Sequence[Path]) -> tuple[list[RunResult], list[str]]:
    """Read result files and every result directly inside the given folders (FR-51).

    A folder may contain other JSON files; they are skipped and named in the second value.

    Raises:
        ConfigError: A path does not exist, or a file given by name is not a usable result.
    """
    results: dict[Path, RunResult] = {}
    skipped: list[str] = []
    for path in paths:
        if not path.is_dir():
            results[path.resolve()] = load_result(path)
            continue
        for file in sorted(path.glob("*.json")):
            try:
                results[file.resolve()] = load_result(file)
            except ConfigError as exc:
                skipped.append(exc.message)
    return list(results.values()), skipped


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
