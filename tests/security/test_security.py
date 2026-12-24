"""Security requirements (NFR-14, NFR-15, NFR-16). See SECURITY.md for the threat model."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from promptguard.domain.results import AssertionResult, AttemptResult, CaseResult, RunResult
from promptguard.errors import ConfigError
from promptguard.infrastructure.loader import parse_suite
from promptguard.infrastructure.reporters.html import to_html
from promptguard.infrastructure.reporters.markdown import to_markdown

XSS = '<script>alert("xss")</script><img src=x onerror=alert(1)>'


def _result_with(text: str) -> RunResult:
    case = CaseResult(
        case=text,
        variant=text,
        model="m",
        prompt="p",
        pass_threshold=1,
        attempts=(
            AttemptResult(
                index=0,
                output=text,
                latency_ms=1,
                error=text,
                assertions=(AssertionResult(type="contains", passed=False, reason=text),),
            ),
        ),
    )
    return RunResult(
        promptguard_version="0",
        suite=text,
        started_at=datetime(2026, 1, 1, tzinfo=UTC),
        duration_s=0,
        cases=[case],
    )


@pytest.mark.req("NFR-15")
def test_html_report_escapes_model_output() -> None:
    html = to_html(_result_with(XSS))

    assert "<script>alert" not in html
    assert "<img src=x" not in html
    assert "&lt;script&gt;" in html


@pytest.mark.req("NFR-14")
@pytest.mark.parametrize(
    "payload",
    [
        "!!python/object/apply:os.system ['echo pwned']",
        "!!python/object/new:subprocess.Popen [['echo', 'pwned']]",
        "!!python/name:os.system",
    ],
)
def test_yaml_tags_cannot_execute_code(payload: str, tmp_path: Path) -> None:
    marker = tmp_path / "pwned"
    text = f"version: 1\ndescription: {payload.replace('pwned', str(marker))}\n"

    with pytest.raises(ConfigError, match="invalid YAML"):
        parse_suite(text)
    assert not marker.exists()


@pytest.mark.req("NFR-14")
def test_suite_variables_cannot_inject_templates() -> None:
    suite = parse_suite(
        """
version: 1
defaults: { model: m }
prompts: { p: { user: "{{ x }}" } }
tests:
  - name: t
    prompt: p
    vars: { x: "{{ ''.__class__.__mro__ }}" }
    assert: [{ type: is_json }]
"""
    )

    (message,) = suite.prompts["p"].render(suite.tests[0].vars)

    assert message.content == "{{ ''.__class__.__mro__ }}"


@pytest.mark.req("NFR-15")
def test_markdown_report_neutralises_model_output() -> None:
    attack = "</pre><script>alert(1)</script>\n\n@admin [x](http://evil.test) | a |"
    result = RunResult(
        promptguard_version="0",
        suite="s",
        started_at=datetime(2026, 1, 1, tzinfo=UTC),
        duration_s=1,
        cases=[
            CaseResult(
                case=attack,
                variant="v",
                model="m",
                prompt="p",
                pass_threshold=1,
                attempts=(AttemptResult(index=0, error=attack),),
            )
        ],
    )

    text = to_markdown(result)

    assert "<script" not in text
    assert text.count("</pre>") == 1
    heading = next(line for line in text.splitlines() if "<summary>" in line)
    assert not set("@[]|") & set(heading)
