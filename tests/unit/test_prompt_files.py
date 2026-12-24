"""Prompts stored in separate files (FR-09, NFR-32)."""

from pathlib import Path

import pytest

from promptguard.errors import ConfigError
from promptguard.infrastructure.loader import load_suite, parse_suite

SUITE = """
version: 1
defaults: { model: m }
prompts:
  p:
    system: { file: SYSTEM }
    user: { file: prompts/user.txt }
tests: [{ name: t, prompt: p, vars: { name: Ada }, assert: [{ type: is_json }] }]
"""


def _write(folder: Path, system: str = "prompts/system.txt") -> Path:
    (folder / "prompts").mkdir(parents=True)
    (folder / "prompts" / "system.txt").write_text("Kısa yaz.", encoding="utf-8")
    (folder / "prompts" / "user.txt").write_text("Hello {{ name }}", encoding="utf-8")
    path = folder / "suite.yaml"
    path.write_text(SUITE.replace("SYSTEM", system), encoding="utf-8")
    return path


@pytest.mark.req("FR-09")
def test_files_are_read_relative_to_the_suite(tmp_path: Path) -> None:
    suite = load_suite(_write(tmp_path / "s"))

    messages = suite.prompts["p"].render({"name": "Ada"})

    assert [m.content for m in messages] == ["Kısa yaz.", "Hello Ada"]


@pytest.mark.req("FR-07")
def test_variables_in_files_are_checked(tmp_path: Path) -> None:
    path = _write(tmp_path / "s")
    path.write_text(path.read_text(encoding="utf-8").replace("name: Ada", "x: 1"), encoding="utf-8")

    with pytest.raises(ConfigError) as info:
        load_suite(path)

    assert "missing vars for prompt 'p': name" in info.value.issues[0]


@pytest.mark.req("FR-09")
@pytest.mark.parametrize(
    ("reference", "message"),
    [
        ("nope.txt", r"prompts\.p\.system\.file: File not found"),
        ("3", r"prompts\.p\.system\.file: must be a path"),
        ("''", r"prompts\.p\.system\.file: must be a path"),
    ],
)
def test_bad_references_name_the_field(tmp_path: Path, reference: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        load_suite(_write(tmp_path / "s", reference))


@pytest.mark.req("NFR-32")
@pytest.mark.parametrize("absolute", [True, False])
def test_files_outside_the_suite_folder_are_refused(tmp_path: Path, absolute: bool) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("private", encoding="utf-8")

    with pytest.raises(ConfigError, match="outside the suite folder"):
        load_suite(_write(tmp_path / "s", secret.as_posix() if absolute else "../secret.txt"))


@pytest.mark.parametrize("prompts", ["[]", "{ p: text }"])
def test_malformed_prompts_get_a_schema_error(tmp_path: Path, prompts: str) -> None:
    with pytest.raises(ConfigError, match="invalid suite"):
        parse_suite(f"version: 1\nprompts: {prompts}\ntests: []\n", base_dir=tmp_path)
