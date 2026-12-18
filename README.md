# PromptGuard

[![CI](https://github.com/oguzhanhekimoglu/PromptGuard/actions/workflows/ci.yml/badge.svg)](https://github.com/oguzhanhekimoglu/PromptGuard/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Typed](https://img.shields.io/badge/typing-mypy%20strict-informational)
![Lint](https://img.shields.io/badge/lint-ruff-261230)

> **Regression testing for LLM prompts.** Write pytest-style test suites in YAML, run them against local
> models via [Ollama](https://ollama.com), and fail your CI when a prompt tweak or a model swap silently
> makes your app worse.

> [!NOTE]
> PromptGuard is in early development (pre-alpha). The feature list below is the roadmap defined in the
> [requirements specification](docs/01-SRS.md); the [changelog](CHANGELOG.md) tracks what is implemented.

## Why

Classic unit tests assume `same input → same output`. LLM apps break that assumption:

- outputs are **non-deterministic**,
- a one-word prompt change or a model downgrade (`llama3.1:8b` → `llama3.2:1b`) can **quietly** degrade quality,
- "correct" often means *semantically similar*, *valid JSON*, or *meets a rubric* — not string equality.

PromptGuard brings the discipline of regression testing to prompts and models.

## Planned features

| Area | Capabilities |
|---|---|
| Suites | Declarative YAML, schema validation with precise error paths, tags & filters |
| Prompts | Jinja2 templates with strict variables, system/user messages |
| Assertions | `equals`, `contains`, `regex`, length, `is_json`, `json_schema`, `latency`, `similar` (embeddings), `judge` (LLM-as-judge) |
| Non-determinism | `repeat: n` with `pass_threshold` |
| Comparison | Model × prompt variant matrix; baseline diff with regression detection |
| Reports | Rich terminal summary, self-contained HTML, JUnit XML for CI |
| CI | Meaningful exit codes, GitHub Actions example |

## Quick look

```yaml
# promptguard.yaml
version: 1
defaults:
  model: llama3.1:8b
  options: { temperature: 0, seed: 42 }
  repeat: 3
  pass_threshold: 0.66   # 2 of 3 attempts must pass

prompts:
  classify:
    system: You classify support tickets. Reply with JSON only.
    user: "Ticket: {{ ticket }}"

tests:
  - name: refund request is billing
    prompt: classify
    vars: { ticket: "I was charged twice, please refund me." }
    assert:
      - type: json_schema
        schema: { type: object, required: [category] }
      - type: contains
        value: '"billing"'
      - type: judge
        rubric: "The category is billing and the JSON is valid."
        min_score: 4
```

```console
$ promptguard run promptguard.yaml --baseline baseline.json --html report.html
```

## Installation (development)

Requires Python ≥ 3.11 and [uv](https://docs.astral.sh/uv/).

```console
git clone https://github.com/oguzhanhekimoglu/PromptGuard.git
cd PromptGuard
uv sync
uv run promptguard --version
```

## Engineering quality

This project doubles as a **Software Quality** course project, so quality is treated as a feature:

| Practice | Tooling | Gate |
|---|---|---|
| Requirements | [SRS](docs/01-SRS.md) (ISO/IEC/IEEE 29148), traceable requirement IDs | Every test links to a requirement via `@pytest.mark.req` |
| Architecture | [Hexagonal / ports & adapters](docs/02-mimari.md) | Architecture tests enforce layer rules |
| Quality model | [ISO/IEC 25010 plan](docs/03-kalite-plani.md) with measurable targets | — |
| Tests | pytest, Hypothesis, respx; unit / integration / e2e / security | CI |
| Coverage | pytest-cov, line + branch | ≥ 85 % |
| Mutation testing | mutmut | ≥ 70 % on core |
| Static analysis | ruff (lint + format), mypy `--strict`, radon | 0 issues, CC ≤ 10 |
| Security | bandit, pip-audit | 0 medium/high |
| Portability | CI matrix: Linux / Windows / macOS × Python 3.11–3.13 | CI |

Course documents (SRS, architecture, QA plan) are written in Turkish and live in [`docs/`](docs/).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
