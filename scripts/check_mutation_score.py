"""Fail when the mutation score is below the NFR-21 target.

Reads ``mutants/mutmut-cicd-stats.json`` written by ``mutmut export-cicd-stats``.

    python scripts/check_mutation_score.py --min 0.70
"""

import argparse
import json
import sys
from pathlib import Path


def mutation_score(stats: dict[str, int]) -> float:
    """Killed mutants / mutants that tests could have killed.

    Timeouts count as killed (the mutant made the code hang, which the tests noticed); mutants
    without covering tests count against the score.
    """
    killed = stats.get("killed", 0) + stats.get("timeout", 0) + stats.get("segfault", 0)
    relevant = killed + stats.get("survived", 0) + stats.get("no_tests", 0)
    return killed / relevant if relevant else 0.0


def main() -> int:
    """Print the score and return a non-zero exit code below the threshold."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stats", type=Path, default=Path("mutants/mutmut-cicd-stats.json"))
    parser.add_argument("--min", type=float, default=0.70, help="Minimum score (0-1).")
    args = parser.parse_args()

    stats = json.loads(args.stats.read_text(encoding="utf-8"))
    score = mutation_score(stats)
    print(f"Mutation score: {score:.1%} (minimum {args.min:.0%})")
    print(json.dumps(stats, indent=2))
    return 0 if score >= args.min else 1


if __name__ == "__main__":
    sys.exit(main())
