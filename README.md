# PromptGuard

[![CI](https://github.com/oguzhanhekimoglu/PromptGuard/actions/workflows/ci.yml/badge.svg)](https://github.com/oguzhanhekimoglu/PromptGuard/actions/workflows/ci.yml)
[![Mutation testing](https://github.com/oguzhanhekimoglu/PromptGuard/actions/workflows/mutation.yml/badge.svg)](https://github.com/oguzhanhekimoglu/PromptGuard/actions/workflows/mutation.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![Coverage](https://img.shields.io/badge/coverage-99%25-brightgreen)
![Typed](https://img.shields.io/badge/typing-mypy%20strict-informational)
![License](https://img.shields.io/badge/license-MIT-green)

> **Regression testing for LLM prompts.** Write pytest-style test suites in YAML, run them against
> local models via [Ollama](https://ollama.com) or any OpenAI-compatible server, and fail your CI when a prompt tweak or a model swap
> silently makes your app worse.

## Why

Classic unit tests assume *same input → same output*. LLM apps break that assumption:

- outputs are **non-deterministic**,
- a one-word prompt change or a smaller model can **quietly** degrade quality,
- "correct" usually means *valid JSON*, *semantically close* or *meets a rubric*, not string equality.

PromptGuard brings regression testing to prompts and models: repeated runs with pass-rate thresholds,
structured / semantic / LLM-as-judge assertions, a model × prompt matrix and baseline diffs that turn a
quality drop into a red CI build.

## A real run

[`examples/support-tickets`](examples/support-tickets/promptguard.yaml) asks whether a 1B model can
replace an 8B model for ticket triage. Six cases, three attempts each, on a local GPU:

| Variant | Cases passed | Median latency |
|---|---|---|
| `llama3.1:8b` | **6 / 6** | 2,030 ms |
| `llama3.2:1b` | **4 / 6** | 317 ms |

The small model is ~6× faster but misclassifies a crash report and an account question as `billing`:

```text
FAIL  llama3.2:1b :: app crash is urgent technical         0/3 (0%)
  - attempt 1: regex: no match for /"category":\s*"technical"/
FAIL  llama3.2:1b :: password reset is non-urgent account   0/3 (0%)
  - attempt 1: regex: no match for /"category":\s*"account"/
```

That is the decision PromptGuard is built for — backed by numbers instead of a few manual chats.

## Regression or bad luck?

Re-run an unchanged prompt and some pass rates will drop anyway. With `--alpha 0.05`, PromptGuard only
fails the build for drops that chance cannot explain:

```console
promptguard run after.yaml --baseline before.json --alpha 0.05
```

A real example ([`examples/prompt-regression`](examples/prompt-regression/before.yaml)): shortening a
classifier prompt on `llama3.2`, 12 cases, 40 samples each.

| | Before | After | Verdict |
|---|---:|---:|---|
| All cases | 59% | 63% | inconclusive (p = 0.750) |
| "refund wait" | 60% | 98% | improvement (p < 0.001) |
| **"locked out"** | **95%** | **5%** | **regression (p < 0.001)** |

The average went *up* while one kind of customer request broke almost completely.

How often is each rule wrong? 2,000 simulated comparisons per row, 20 cases, 10 repeats
([`scripts/simulate_gate.py`](scripts/simulate_gate.py)), share of builds that fail:

| Truth | any drop | `--tolerance 0.2` | `--alpha 0.05` |
|---|---:|---:|---:|
| nothing changed (false alarm) | 100% | 68% | **1.4%** |
| every case 20 points worse | 100% | 100% | **99.6%** |
| every case 10 points worse | 100% | 98% | 65% |
| one case completely broken | 100% | 100% | 78% |

The price is that small drops need more cases or repeats to be proven; PromptGuard reports them as
`inconclusive` and says when `repeat` is too low. Method and limits:
[docs/06-istatistik.md](docs/06-istatistik.md) (Turkish).

## Can you trust the judge?

A `judge` assertion lets one model grade another. Before relying on it, measure it against yourself:

```console
promptguard label examples/judge-calibration/answers.yaml       # you score the answers, blind
promptguard calibrate examples/judge-calibration/answers.yaml -m llama3.1:8b -m gemma3:12b
```

`calibrate` reports the weighted kappa with a confidence interval, whether the judge is too generous,
and how many bad answers it would let through. It exits with `1` if agreement is below `--min-kappa`.
Method: [docs/08-hakem-guvenilirligi.md](docs/08-hakem-guvenilirligi.md) (Turkish).

## Quick start

Requires Python ≥ 3.11, [uv](https://docs.astral.sh/uv/) and a running Ollama.

```console
git clone https://github.com/oguzhanhekimoglu/PromptGuard.git
cd PromptGuard
uv sync

uv run promptguard init                     # writes an example promptguard.yaml (add --offline: no Ollama needed)
uv run promptguard validate                 # checks it, no model calls
uv run promptguard run -o baseline.json     # runs it and saves a baseline

# ...edit a prompt or switch the model, then:
uv run promptguard run --baseline baseline.json --html report.html
```

No GPU at hand? The offline demo uses a built-in fake provider:

```console
uv run promptguard run examples/offline-demo/promptguard.yaml --html report.html
```

## Writing a suite

```yaml
version: 1
defaults:
  model: llama3.1:8b
  options: { temperature: 0, seed: 42 }
  repeat: 3              # run every case 3 times ...
  pass_threshold: 0.66   # ... and require at least 2 of 3 to pass

variants:                # optional: compare models / prompt versions side by side
  - model: llama3.1:8b
  - model: llama3.2:1b
  - { model: llama3.1:8b, label: "8b + v2 prompt", prompts: { classify: classify_v2 } }

judge: { model: qwen2.5:14b }   # used by `judge` assertions
embedding: { model: bge-m3 }    # used by `similar` assertions

prompts:
  classify:
    system: You classify support tickets. Reply with JSON only.
    user: "Ticket: {{ ticket }}"
  classify_v2:
    user: "Return {\"category\": ...} for: {{ ticket }}"

tests:
  - name: refund request is billing
    prompt: classify
    tags: [smoke]
    vars: { ticket: "I was charged twice, please refund me." }
    assert:
      - type: json_schema
        schema: { type: object, required: [category] }
      - { type: contains, value: '"billing"' }
      - { type: judge, rubric: "The category is billing and the JSON is valid.", min_score: 4 }
```

Validation errors point at the exact field:

```text
Error: promptguard.yaml: invalid suite (1 problem)
  - tests[0].assert[0]: Input tag 'contans' found using 'type' does not match any of the expected
    tags: 'equals', 'contains', 'icontains', ...
```

Long prompts can live in their own files next to the suite: `user: { file: prompts/classify.txt }`.

For completion and inline errors in VS Code (YAML extension) or JetBrains IDEs, start the file with
this line, as `promptguard init` does:

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/oguzhanhekimoglu/PromptGuard/main/schema/promptguard.schema.json
```

### Providers

| `provider.type` | Server | Settings |
|---|---|---|
| `ollama` (default) | Ollama | `base_url`, `timeout_s`, `max_retries` |
| `openai` | LM Studio, vLLM, llama.cpp, hosted APIs | the same (`base_url` required) plus `api_key_env` |
| `fake` | none, canned replies for demos and CI | `responses`, `default_response` |

```yaml
provider:
  type: openai
  base_url: http://localhost:1234/v1
  api_key_env: LLM_API_KEY   # the NAME of an environment variable, never the key itself
```

### Assertions

| Type | Passes when | Parameters |
|---|---|---|
| `equals` | output equals the value | `value`, `ignore_case`, `strip` |
| `contains` / `icontains` | output contains the value (case-insensitive variant handles Turkish İ/ı) | `value` |
| `not_contains` | output does not contain the value | `value` |
| `starts_with` | output starts with the value | `value` |
| `regex` | `re.search` finds the pattern | `pattern`, `ignore_case` |
| `min_length` / `max_length` | character count within limit | `value` |
| `is_json` | output is JSON (code fences and surrounding prose are tolerated) | — |
| `json_schema` | JSON conforms to a JSON Schema (draft 2020-12) | `schema` |
| `latency` | response time ≤ limit | `max_ms` |
| `similar` | embedding cosine similarity ≥ threshold | `value`, `threshold` (0.8) |
| `judge` | judge model scores the output ≥ `min_score` on a 1–5 rubric, which may use `{{ vars }}` | `rubric`, `min_score` (4) |

Every assertion accepts `not: true` to invert it. New types are one class plus `@register`.

### Commands and exit codes

| Command | Purpose |
|---|---|
| `promptguard run [SUITE] [-o result.json] [--html F] [--junit F] [-b baseline.json] [--tolerance 0.34] [--alpha 0.05] [--markdown F] [-t TAG] [-k NAME] [-j N] [--cache]` | run and report |
| `promptguard validate [SUITE]` | check a suite without calling a model |
| `promptguard compare BASELINE CURRENT [--tolerance X] [--alpha X]` | diff two saved runs |
| `promptguard label FILE` | score answers yourself for `calibrate` |
| `promptguard calibrate FILE [-m MODEL]... [--min-kappa 0.6] [-o F]` | measure judge models against your scores |
| `promptguard schema [-o FILE]` | JSON Schema of suite files for editors |
| `promptguard init [PATH] [--force] [--offline]` | create an example suite (`--offline` runs without Ollama) |

`0` all passed, no regression · `1` failures or regressions · `2` invalid usage or suite ·
`3` Ollama unreachable or model missing · `4` internal error (`--debug` shows the traceback) ·
`130` interrupted.

Reports show pass rate, p50/p95 latency and token totals per variant. `--cache` reuses replies to
unchanged requests while you edit assertions; leave it off when measuring latency.

A fixed `seed` is increased by one per repeat, so repeats are reproducible but not copies of each other.
At `temperature: 0` they are copies; use a higher temperature to estimate pass rates.

### In CI

```yaml
- uses: oguzhanhekimoglu/PromptGuard@main
  with:
    suite: promptguard.yaml
    baseline: baselines/main.json   # optional: fail on regressions
    alpha: 0.05                     # optional: only on statistically significant ones
- uses: actions/upload-artifact@v7
  if: always()
  with: { name: promptguard-report, path: promptguard-report }
```

The action writes the results to the job page and stores JSON, HTML and JUnit reports in
`promptguard-report/`. The runner needs access to a model server.

### Docker

```console
docker build -t promptguard .
docker run --rm -v "$PWD:/work" promptguard run promptguard.yaml
```

Inside the container, point `provider.base_url` at `http://host.docker.internal:11434`.

## Related tools

| If you want to... | Look at |
|---|---|
| gate prompt changes on local models with statistical evidence | **PromptGuard** |
| evaluate against dozens of providers, with a web UI and red teaming | [promptfoo](https://github.com/promptfoo/promptfoo) |
| write LLM metrics as pytest tests | [DeepEval](https://github.com/confident-ai/deepeval) |
| compare models on standard benchmarks | [NeMo Evaluator](https://docs.nvidia.com/nemo/evaluator/tutorials/compare.md), [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai) |
| scan a model for known vulnerabilities | [garak](https://github.com/NVIDIA/garak) |
| run adaptive multi-turn attacks | [PyRIT](https://github.com/microsoft/PyRIT) |

Details: [docs/07-benzer-araclar.md](docs/07-benzer-araclar.md) (Turkish).

## Engineering quality

This repository is also a **Software Quality** course project, so quality is a feature, not an
afterthought. Course documents are in Turkish under [`docs/`](docs/); the
[quality report](docs/05-kalite-raporu.md) summarises every metric against its target.

| Practice | How | Gate |
|---|---|---|
| Requirements | [SRS](docs/01-SRS.md) after ISO/IEC/IEEE 29148: 49 functional, 32 non-functional requirements, MoSCoW priorities, acceptance criteria | — |
| Traceability | every test carries `@pytest.mark.req("FR-xx")`; the [matrix](docs/04-izlenebilirlik-matrisi.md) is generated from them | CI fails if stale |
| Architecture | [hexagonal / ports & adapters](docs/02-mimari.md), LLM behind a protocol, fake provider for tests | architecture tests enforce layer rules |
| Quality model | [ISO/IEC 25010 QA plan](docs/03-kalite-plani.md) with measurable targets | — |
| Tests | 470+ unit, property-based (Hypothesis), integration (respx), end-to-end CLI, security, performance, live Ollama | CI |
| Coverage | line + branch | ≥ 85 % (currently 99 %) |
| Mutation testing | mutmut on domain + application | ≥ 70 % (currently 93 %) |
| Static analysis | ruff (incl. bandit rules, docstrings, complexity), mypy `--strict`, radon | 0 issues, CC ≤ 10, MI grade A |
| Security | CodeQL, bandit, pip-audit, gitleaks, Dependabot, sandboxed templates, autoescaped HTML, prompt-injection-hardened judge — see [SECURITY.md](SECURITY.md) | CI |
| Portability | Linux and Windows on Python 3.11–3.13, macOS on 3.13, wheel install test, non-root Docker image | CI matrix |
| Process | Conventional Commits, pre-commit hooks, issue/PR templates, [CHANGELOG](CHANGELOG.md) | — |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security issues: see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
