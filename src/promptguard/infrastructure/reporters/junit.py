"""JUnit XML report for CI systems (FR-35, NFR-06).

One ``<testsuite>`` per variant and one ``<testcase>`` per test case. Failed cases get a
``<failure>``, errored cases an ``<error>``, and the last model output goes to ``<system-out>``.
"""

# Only used to *build* XML from our own data; nothing untrusted is parsed.
import xml.etree.ElementTree as ET  # nosec B405
from itertools import groupby
from pathlib import Path

from promptguard.domain.results import CaseResult, RunResult

# XML 1.0 forbids most control characters; model output can contain them.
_INVALID_XML = dict.fromkeys(c for c in range(32) if chr(c) not in "\t\n\r")


def _clean(text: str) -> str:
    return text.translate(_INVALID_XML)


def _seconds(case: CaseResult) -> str:
    total_ms = sum(a.latency_ms or 0.0 for a in case.attempts)
    return f"{total_ms / 1000:.3f}"


def _testcase(parent: ET.Element, case: CaseResult) -> None:
    element = ET.SubElement(
        parent,
        "testcase",
        name=_clean(case.case),
        classname=_clean(case.variant),
        time=_seconds(case),
    )
    details = _clean("\n".join(case.failure_reasons()))
    summary = f"pass rate {case.pass_rate:.0%} below threshold {case.pass_threshold:.0%}"
    if case.status == "failed":
        ET.SubElement(element, "failure", message=summary, type="AssertionFailure").text = details
    elif case.status == "error":
        ET.SubElement(
            element, "error", message="every attempt errored", type="Error"
        ).text = details
    if case.attempts:
        ET.SubElement(element, "system-out").text = _clean(case.attempts[-1].output)


def to_junit_xml(result: RunResult) -> str:
    """Serialise ``result`` as a JUnit XML document."""
    summary = result.summary
    root = ET.Element(
        "testsuites",
        name=_clean(result.suite),
        tests=str(summary.total),
        failures=str(summary.failed),
        errors=str(summary.errored),
        time=f"{result.duration_s:.3f}",
    )
    for variant, group in groupby(result.cases, key=lambda c: c.variant):
        cases = list(group)
        suite = ET.SubElement(
            root,
            "testsuite",
            name=_clean(variant),
            tests=str(len(cases)),
            failures=str(sum(c.status == "failed" for c in cases)),
            errors=str(sum(c.status == "error" for c in cases)),
            skipped="0",
            time=f"{sum(float(_seconds(c)) for c in cases):.3f}",
            timestamp=result.started_at.isoformat(timespec="seconds"),
        )
        for case in cases:
            _testcase(suite, case)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def write_junit(result: RunResult, path: Path) -> None:
    """Write the JUnit report to ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_junit_xml(result), encoding="utf-8")
