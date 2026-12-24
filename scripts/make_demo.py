"""Build docs/demo/index.html: four prompt versions on three local models, shown in the panel.

Run with::

    uv run python scripts/make_demo.py

Needs Ollama with the models below and takes about five minutes.
"""

from pathlib import Path

from promptguard.application.history import build_history
from promptguard.application.runner import SuiteRunner
from promptguard.domain.models import Variant
from promptguard.domain.prompts import PromptTemplate
from promptguard.infrastructure.loader import load_suite
from promptguard.infrastructure.providers import create_provider
from promptguard.infrastructure.reporters.panel import write_panel

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("llama3.2", "qwen3-vl:4b-instruct", "llama3.1:8b")
REPEAT = 20
ALPHA = 0.05

ORIGINAL = """Classify the support ticket. Reply with exactly one word:
billing   - payments, invoices, refunds
technical - errors, crashes, slowness
account   - login, profile, personal data
other     - everything else"""
SHORT = """Classify the support ticket as billing, technical, account or other.
Reply with exactly one word."""
VERSIONS = [
    ("first version", ORIGINAL),
    ("shortened to save tokens", SHORT),
    (
        "explains account again",
        f"{SHORT}\nLogin problems, profile changes and data deletion are account.",
    ),
    (
        "adds two examples",
        f"{ORIGINAL}\n\nExamples:\n"
        "I cannot sign in any more. -> account\nWhere is your office? -> other",
    ),
]


def main() -> None:
    """Run every prompt version and write the page."""
    base = load_suite(ROOT / "examples" / "prompt-regression" / "before.yaml")
    provider = create_provider(base.provider)
    provider.check_models(MODELS)
    runs = []
    for note, system in VERSIONS:
        suite = base.model_copy(
            update={
                "prompts": {"classify": PromptTemplate(system=system, user="{{ ticket }}")},
                "variants": [Variant(model=m) for m in MODELS],
                "defaults": base.defaults.model_copy(
                    update={"repeat": REPEAT, "pass_threshold": 0.8}
                ),
            }
        )
        runs.append(SuiteRunner(provider).run(suite, suite_name="support-tickets.yaml", note=note))
        print(f"{note}: {runs[-1].summary.passed} of {runs[-1].summary.total} cases passed")
    write_panel(
        build_history(runs, alpha=ALPHA), ROOT / "docs" / "demo" / "index.html", alpha=ALPHA
    )


if __name__ == "__main__":
    main()
