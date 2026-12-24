"""Tables for docs/09-turkce-deney.md from the results of examples/turkish-benchmark.

Run with::

    uv run python scripts/analyse_turkish.py result.json followup.json confirm.json
"""

import re
import sys
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path
from statistics import mean

from promptguard.application.ranking import rank
from promptguard.application.significance import exact_rate
from promptguard.domain.results import CaseResult, RunResult
from promptguard.domain.statistics import holm, sign_flip_p
from promptguard.infrastructure.loader import load_result
from promptguard.infrastructure.reporters.formatting import format_p

TASKS = {
    "sınıf": "Sınıflandırma",
    "duygu": "Duygu",
    "çıkarma": "Bilgi çıkarma",
    "belge": "Belgeden cevap",
    "dil": "Dil bilgisi",
}
LABELS = {"sınıf": ("fatura", "teknik", "hesap", "genel"), "duygu": ("olumlu", "olumsuz")}
ARGUMENTS = 4
PLANNED = [  # written down in confirm.yaml before its first run
    ("Dil (kısa talimat)", "TR", "EN"),
    ("Dil (açık talimat)", "TR explicit", "EN explicit"),
    ("Yazılış (Türkçe)", "TR", "TR explicit"),
    ("Yazılış (İngilizce)", "EN", "EN explicit"),
]


def _task(case: CaseResult) -> str:
    return case.case.split(":")[0]


def _table(rows: list[list[str]]) -> None:
    print("|" + "|".join(rows[0]) + "|")
    print("|" + "---|" * len(rows[0]))
    for row in rows[1:]:
        print("|" + "|".join(row) + "|")
    print()


def _mean_rate(cases: list[CaseResult], score: Callable[[CaseResult], float]) -> str:
    return f"{mean(score(c) for c in cases):.0%}" if cases else "-"


def _named_first(expected: dict[str, str]) -> Callable[[CaseResult], float]:
    """Score that forgives extra words: the first label in the answer must be the right one."""

    def score(case: CaseResult) -> float:
        pattern = re.compile("|".join(LABELS[_task(case)]), re.IGNORECASE)
        found = [pattern.search(a.output) for a in case.attempts]
        return mean(m is not None and m[0].casefold() == expected[case.case] for m in found)

    return score


def _expected_labels(result: RunResult) -> dict[str, str]:
    """The right label of each case, read from the reason of an answer that passed."""
    expected = {}
    for case in result.cases:
        for attempt in case.attempts:
            if _task(case) in LABELS and attempt.passed:
                expected[case.case] = attempt.output.strip(" .\n*\"'").casefold()
    return expected


def _paired_p(result: RunResult, models: list[str], first: str, second: str) -> list[float]:
    """One paired test per model on the cases both variants ran, adjusted for all models."""
    pairs = [rank(result, variants=[f"{m} / {first}", f"{m} / {second}"]) for m in models]
    return holm([next(iter(r.p_values.values())) for r in pairs])


def main() -> None:
    """Print every table as Markdown."""
    if len(sys.argv) != ARGUMENTS:
        sys.exit(__doc__)
    result, followup, confirm = (load_result(Path(p)) for p in sys.argv[1:])
    variants = [s.variant for s in result.variant_stats()]
    models = [v.removesuffix(" / TR") for v in variants if v.endswith(" / TR")]
    cases = {v: [c for c in result.cases if c.variant == v] for v in variants}

    print("### Görevlere göre\n")
    rows = [["Varyant", *TASKS.values(), "Toplam", "Medyan süre"]]
    stats = {s.variant: s for s in result.variant_stats()}
    for v in sorted(variants, key=lambda v: stats[v].mean_rate, reverse=True):
        per_task = [
            _mean_rate([c for c in cases[v] if _task(c) == t], lambda c: c.pass_rate) for t in TASKS
        ]
        latency = stats[v].p50_latency_ms or 0
        rows.append([v, *per_task, f"{stats[v].mean_rate:.0%}", f"{latency / 1000:.1f} s"])
    _table(rows)

    print("### Türkçe ve İngilizce talimat\n")
    rows = [["Model", "Türkçe", "İngilizce", "p"]]
    for model, p in zip(models, _paired_p(result, models, "TR", "EN"), strict=True):
        tr, en = (stats[f"{model} / {language}"].mean_rate for language in ("TR", "EN"))
        rows.append([model, f"{tr:.0%}", f"{en:.0%}", format_p(p)])
    _table(rows)

    print("### Etiketli 16 test: biçim mi, anlama mı?\n")
    lenient = _named_first(_expected_labels(result))
    groups: dict[str, list[CaseResult]] = {
        v: [c for c in cs if _task(c) in LABELS] for v, cs in cases.items()
    }
    for case in followup.cases:
        groups.setdefault(case.variant, []).append(case)
    suffixes = ("TR", "TR explicit", "EN")
    rows = [["Model", *(f"{s}: {kind}" for kind in ("tam", "esnek") for s in suffixes), "p"]]
    both = result.model_copy(update={"cases": [*result.cases, *followup.cases]})
    p_values = _paired_p(both, models, "TR", "TR explicit")
    for model, p in zip(models, p_values, strict=True):
        chosen = [groups[f"{model} / {s}"] for s in suffixes]
        strict = [_mean_rate(g, lambda c: c.pass_rate) for g in chosen]
        rows.append([model, *strict, *(_mean_rate(g, lenient) for g in chosen), format_p(p)])
    _table(rows)

    _confirmation(confirm, models)


def _confirmation(run: RunResult, models: list[str]) -> None:
    """The planned tests: one per question pair, averaged over models, so questions are the unit."""
    rates = {(c.variant, c.case): exact_rate(c) for c in run.cases}
    questions = list(dict.fromkeys(c.case for c in run.cases))
    labels = ("TR", "TR explicit", "EN", "EN explicit")

    def average(label: str, question: str) -> Fraction:
        return sum((rates[f"{m} / {label}", question] for m in models), Fraction()) / len(models)

    print("### Doğrulama: 24 yeni soru\n")
    rows = [["Model", *labels]]
    for model in models:
        scores = [mean(rates[f"{model} / {s}", q] for q in questions) for s in labels]
        rows.append([model, *(f"{float(s):.0%}" for s in scores)])
    overall = {s: mean(average(s, q) for q in questions) for s in labels}
    rows.append(["**Ortalama**", *(f"**{float(overall[s]):.0%}**" for s in labels)])
    _table(rows)

    raw = []
    for _, first, second in PLANNED:
        changes = [average(second, q) - average(first, q) for q in questions]
        raw.append(min(1.0, 2 * min(sign_flip_p(changes), sign_flip_p([-c for c in changes]))))
    rows = [["Soru", "Karşılaştırma", "Fark (puan)", "p"]]
    for (name, first, second), p in zip(PLANNED, holm(raw), strict=True):
        gain = float(overall[second] - overall[first]) * 100
        rows.append([name, f"{first} → {second}", f"{gain:+.0f}", format_p(p)])
    _table(rows)


if __name__ == "__main__":
    main()
