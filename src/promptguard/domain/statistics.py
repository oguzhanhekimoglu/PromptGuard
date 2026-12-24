"""Exact small-sample statistics for pass rates (FR-44..FR-46).

LLM suites are small (tens of cases, a few repeats), where normal approximations are unreliable.
The tests here count outcomes exactly instead, need no third-party package and are deterministic.
"""

import math
from collections import defaultdict
from collections.abc import Sequence
from fractions import Fraction
from statistics import NormalDist


def wilson_interval(passed: int, total: int, confidence: float = 0.95) -> tuple[float, float]:
    """Wilson score interval for a pass rate; stays inside ``[0, 1]`` even for 0/n and n/n."""
    if not 0 <= passed <= total or total == 0:
        raise ValueError("need 0 <= passed <= total and total > 0")
    z2 = NormalDist().inv_cdf((1 + confidence) / 2) ** 2
    rate = passed / total
    centre = rate + z2 / (2 * total)
    margin = math.sqrt(z2 * (rate * (1 - rate) + z2 / (4 * total)) / total)
    scale = 1 + z2 / total
    return max(0.0, (centre - margin) / scale), min(1.0, (centre + margin) / scale)


def fisher_drop_p(baseline: tuple[int, int], current: tuple[int, int]) -> float:
    """One-sided Fisher exact test: could a drop this large be re-run noise?

    Args:
        baseline: ``(passed, total)`` attempts before the change.
        current: ``(passed, total)`` attempts after the change.

    Returns:
        Probability of at most ``current`` passes if both runs share one true pass rate.
    """
    (base_passed, base_total), (passed, total) = baseline, current
    all_passed = base_passed + passed
    fewest = max(0, all_passed - base_total)
    ways = sum(
        math.comb(total, k) * math.comb(base_total, all_passed - k)
        for k in range(fewest, passed + 1)
    )
    return ways / math.comb(base_total + total, all_passed)


def sign_flip_p(differences: Sequence[Fraction]) -> float:
    """One-sided paired permutation test on per-case changes (current - baseline).

    If the change had no effect, every difference would be as likely positive as negative. The
    result is the share of all sign combinations whose sum is at most the observed one. The case is
    the unit of evidence, so correlated repeats within a case cannot inflate the result.
    """
    counts: dict[Fraction, int] = {Fraction(0): 1}
    moved = [abs(d) for d in differences if d]
    for size in moved:
        following: dict[Fraction, int] = defaultdict(int)
        for total, ways in counts.items():
            following[total + size] += ways
            following[total - size] += ways
        counts = following
    observed = sum(differences, Fraction(0))
    as_extreme = sum(ways for total, ways in counts.items() if total <= observed)
    return as_extreme / math.prod([2] * len(moved))


def holm(p_values: Sequence[float]) -> list[float]:
    """Holm-adjusted p-values: testing many cases must not raise the false-alarm rate."""
    adjusted = [1.0] * len(p_values)
    running = 0.0
    for rank, index in enumerate(sorted(range(len(p_values)), key=p_values.__getitem__)):
        running = max(running, min(1.0, (len(p_values) - rank) * p_values[index]))
        adjusted[index] = running
    return adjusted


def repeats_needed(p_limit: float) -> int:
    """Fewest repeats per run for which a fall from 100 % to 0 % reaches ``p_limit``."""
    if p_limit <= 0:
        raise ValueError("p_limit must be positive")
    repeats = 1
    while 1 / math.comb(2 * repeats, repeats) > p_limit:
        repeats += 1
    return repeats
