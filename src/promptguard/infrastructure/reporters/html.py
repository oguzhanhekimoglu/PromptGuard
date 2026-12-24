"""Self-contained HTML report (FR-34).

Model output is untrusted, so the template is rendered with autoescaping on (NFR-15). The page
has no scripts and no external resources, so it can be opened offline or attached to a CI run.
"""

from importlib import resources
from pathlib import Path

from jinja2 import Environment

from promptguard.application.comparator import Comparison
from promptguard.application.robustness import robustness
from promptguard.domain.results import RunResult
from promptguard.infrastructure.reporters.formatting import (
    format_count,
    format_interval,
    format_ms,
    format_p,
    format_rate,
)

_ENV = Environment(autoescape=True, trim_blocks=True, lstrip_blocks=True)
_ENV.filters.update(
    ms=format_ms, count=format_count, rate=format_rate, p=format_p, interval=format_interval
)
# The template ships inside the package, so it works from an installed wheel too.

_TEMPLATE = _ENV.from_string(
    resources.files(__package__).joinpath("report.html.j2").read_text(encoding="utf-8")
)


def to_html(result: RunResult, comparison: Comparison | None = None) -> str:
    """Render ``result`` (and optionally a baseline comparison) as an HTML page."""
    variants = list(dict.fromkeys(c.variant for c in result.cases))
    case_names = list(dict.fromkeys(c.case for c in result.cases))
    matrix = {(c.variant, c.case): c for c in result.cases}
    return _TEMPLATE.render(
        result=result,
        comparison=comparison,
        variants=variants,
        case_names=case_names,
        matrix=matrix,
        stats=result.variant_stats(),
        robustness=robustness(result),
        judge_tokens=result.judge_tokens,
    )


def write_html(result: RunResult, path: Path, comparison: Comparison | None = None) -> None:
    """Write the HTML report to ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_html(result, comparison), encoding="utf-8")
