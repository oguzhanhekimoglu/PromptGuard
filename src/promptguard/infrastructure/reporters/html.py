"""Self-contained HTML report (FR-34).

Model output is untrusted, so the template is rendered with autoescaping on (NFR-15). The page
has no scripts and no external resources, so it can be opened offline or attached to a CI run.
"""

from importlib import resources
from pathlib import Path

from jinja2 import Environment

from promptguard.application.comparator import Comparison
from promptguard.domain.results import CaseResult, RunResult

_ENV = Environment(autoescape=True, trim_blocks=True, lstrip_blocks=True)
# The template ships inside the package, so it works from an installed wheel too.

_TEMPLATE = _ENV.from_string(
    resources.files(__package__).joinpath("report.html.j2").read_text(encoding="utf-8")
)


def to_html(result: RunResult, comparison: Comparison | None = None) -> str:
    """Render ``result`` (and optionally a baseline comparison) as an HTML page."""
    variants = list(dict.fromkeys(c.variant for c in result.cases))
    case_names = list(dict.fromkeys(c.case for c in result.cases))
    matrix = {(c.variant, c.case): c for c in result.cases}
    variant_rates: dict[str, float] = {}
    variant_latency: dict[str, str] = {}
    for variant in variants:
        variant_rates[variant], variant_latency[variant] = _variant_stats(
            [c for c in result.cases if c.variant == variant]
        )
    return _TEMPLATE.render(
        result=result,
        comparison=comparison,
        variants=variants,
        case_names=case_names,
        matrix=matrix,
        variant_rates=variant_rates,
        variant_latency=variant_latency,
    )


def _variant_stats(cases: list[CaseResult]) -> tuple[float, str]:
    """Share of passed cases and formatted mean latency for one variant."""
    rate = sum(c.status == "passed" for c in cases) / len(cases)
    latencies = [c.mean_latency_ms for c in cases if c.mean_latency_ms is not None]
    latency = f"{sum(latencies) / len(latencies):,.0f} ms" if latencies else "-"
    return rate, latency


def write_html(result: RunResult, path: Path, comparison: Comparison | None = None) -> None:
    """Write the HTML report to ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_html(result, comparison), encoding="utf-8")
