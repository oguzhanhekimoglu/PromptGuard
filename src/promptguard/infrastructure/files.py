"""Reading text files named by the user or by a suite."""

from pathlib import Path
from typing import Any

from promptguard.errors import ConfigError


def read_text(path: Path) -> str:
    """Read a UTF-8 file; a byte order mark, as written by Excel, is dropped.

    Raises:
        ConfigError: The file is missing, unreadable or not UTF-8.
    """
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise ConfigError(f"File not found: {path}") from exc
    except UnicodeDecodeError as exc:
        raise ConfigError(
            f"Cannot read {path}: {exc}", hint="Save the file with UTF-8 encoding."
        ) from exc
    except OSError as exc:
        raise ConfigError(f"Cannot read {path}: {exc}") from exc


def read_beside_suite(reference: Any, base_dir: Path, where: str) -> str:
    """Read a file that a suite refers to, refusing paths that leave its folder (NFR-32).

    Raises:
        ConfigError: The reference is not a path, leaves the folder or cannot be read.
    """
    if not isinstance(reference, str) or not reference:
        raise ConfigError(f"{where}: must be a path relative to the suite file")
    root = base_dir.resolve()
    path = (root / reference).resolve()
    if not path.is_relative_to(root):
        raise ConfigError(
            f"{where}: {reference} is outside the suite folder",
            hint="Files used by a suite must live next to it or in a subfolder.",
        )
    try:
        return read_text(path)
    except ConfigError as exc:
        raise ConfigError(f"{where}: {exc.message}", hint=exc.hint) from exc
