"""Measure how often each regression gate is wrong, using simulated runs with known truth.

    uv run python scripts/simulate_gate.py [--trials 1000]

Every trial draws a true pass rate per case, simulates a baseline and a second run, and asks the
production ``compare()`` for a verdict. The output backs the numbers in docs/06-istatistik.md.
"""

import argparse
import random
from collections.abc import Callable
from datetime import UTC, datetime

from promptguard.application.comparator import compare
from promptguard.domain.results import AttemptResult, CaseResult, RunResult

CASES, REPEAT, ALPHA = 20, 10, 0.05
Change = Callable[[list[float]], list[float]]

SCENARIOS: dict[str, Change] = {
    "nothing changed": lambda rates: rates,
    "every case 10 points worse": lambda rates: [max(0, r - 0.10) for r in rates],
    "every case 20 points worse": lambda rates: [max(0, r - 0.20) for r in rates],
    "one case broken completely": lambda rates: [0.0, *rates[1:]],
}


def _simulate(rates: list[float], rng: random.Random) -> RunResult:
    def attempt(index: int, rate: float) -> AttemptResult:
        return AttemptResult(index=index, error=None if rng.random() < rate else "wrong")

    return RunResult(
        promptguard_version="sim",
        suite="sim",
        started_at=datetime(2026, 1, 1, tzinfo=UTC),
        duration_s=0,
        cases=[
            CaseResult(
                case=str(n),
                variant="m",
                model="m",
                prompt="p",
                pass_threshold=0,
                attempts=tuple(attempt(i, rate) for i in range(REPEAT)),
            )
            for n, rate in enumerate(rates)
        ],
    )


def main() -> None:
    """Print a Markdown table: share of trials in which each gate fails the build."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=1000)
    trials = parser.parse_args().trials
    rng = random.Random(2026)  # noqa: S311  # nosec B311 - simulation, not cryptography

    print(f"{trials} trials, {CASES} cases, repeat {REPEAT}, true pass rates 70-100 %\n")
    print(f"| Truth | any drop | --tolerance 0.2 | --alpha {ALPHA} |\n|---|---:|---:|---:|")
    for name, change in SCENARIOS.items():
        failures = [0, 0, 0]
        for _ in range(trials):
            rates = [rng.uniform(0.7, 1.0) for _ in range(CASES)]
            before, after = _simulate(rates, rng), _simulate(change(rates), rng)
            verdicts = (
                compare(before, after),
                compare(before, after, tolerance=0.2),
                compare(before, after, alpha=ALPHA),
            )
            failures = [f + v.has_regressions for f, v in zip(failures, verdicts, strict=True)]
        print(f"| {name} | " + " | ".join(f"{f / trials:.1%}" for f in failures) + " |")


if __name__ == "__main__":
    main()
