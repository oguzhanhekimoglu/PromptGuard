"""Layer dependency rules of the hexagonal architecture (NFR-27, docs/02-mimari.md).

The test reads every module's imports with ``ast`` (no code is executed) and checks that each layer
only depends on layers further in.
"""

import ast
from pathlib import Path

import pytest

import promptguard

PACKAGE_ROOT = Path(promptguard.__file__).parent

# layer -> packages it must never import
FORBIDDEN: dict[str, tuple[str, ...]] = {
    "promptguard.domain": (
        "promptguard.application",
        "promptguard.infrastructure",
        "promptguard.cli",
    ),
    "promptguard.application": ("promptguard.infrastructure", "promptguard.cli"),
    "promptguard.infrastructure": ("promptguard.cli",),
}


def _module_name(path: Path) -> str:
    parts = path.relative_to(PACKAGE_ROOT.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


MODULES = sorted(PACKAGE_ROOT.rglob("*.py"))


@pytest.mark.req("NFR-27")
@pytest.mark.parametrize("path", MODULES, ids=_module_name)
def test_module_respects_layer_rules(path: Path) -> None:
    module = _module_name(path)
    violations = [
        imported
        for layer, forbidden in FORBIDDEN.items()
        if module == layer or module.startswith(layer + ".")
        for imported in _imports(path)
        if any(imported == f or imported.startswith(f + ".") for f in forbidden)
    ]

    assert not violations, f"{module} must not import {violations}"


def test_rules_cover_every_layer() -> None:
    layers = {_module_name(p).split(".")[1] for p in MODULES if p.parent != PACKAGE_ROOT}

    assert layers == {"domain", "application", "infrastructure"}
