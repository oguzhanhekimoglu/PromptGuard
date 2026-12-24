"""Recognise whether a test was edited between two runs (FR-61).

A pass rate only measures the model while the test stays the same. Results therefore carry a short
hash of every part of the test, but not of the prompt or the model: those are what is being tested.
"""

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from promptguard.domain.models import Case, Suite


def fingerprint(case: Case, suite: Suite) -> dict[str, str]:
    """Hash the inputs and the checks of ``case``, part by part."""
    checks = sorted(
        # New optional settings must not change the hash of tests that do not use them.
        f"{a.kind} {_text(a.model_dump(mode='json', by_alias=True, exclude_defaults=True))}"
        for a in case.assertions
    )
    parts: dict[str, Any] = {f"vars.{name}": value for name, value in case.vars.items()}
    parts["history"] = [turn.model_dump(mode="json") for turn in case.history]
    parts["assert"] = checks
    if suite.judge and any(a.requires_judge for a in case.assertions):
        parts["judge"] = suite.judge.model
    if any(a.requires_embedder for a in case.assertions):
        parts["embedding"] = suite.embedding.model
    return {name: hashlib.sha256(_text(p).encode()).hexdigest()[:12] for name, p in parts.items()}


def edited_parts(old: Mapping[str, str], new: Mapping[str, str]) -> list[str]:
    """Parts that both runs know and that differ.

    A variable that only one run has does not count: a new prompt may need an extra variable, and
    comparing it with the old prompt is the whole point.
    """
    return sorted(name for name in old.keys() & new.keys() if old[name] != new[name])


def _text(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
