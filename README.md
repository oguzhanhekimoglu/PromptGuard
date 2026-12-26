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

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/panel-dark.png">
  <img alt="Results panel: quality per prompt version, statistical verdicts and answers side by side" src="docs/img/panel-light.png">
</picture>

*A real run. Shortening the prompt broke the "locked out" ticket on all three models (100% → 0%),
while the average of one model even went up.*

## Why

You shorten a prompt or switch to a smaller model. Three manual chats look fine, so you ship it, and
one kind of customer request has quietly stopped working. Ordinary unit tests do not catch this: the
same input gives a different answer each time, and "correct" is rarely one exact string.

PromptGuard asks every question many times, checks the answers with rules you write, compares the
result with the previous version and tells you which differences are **more than chance**.

## Quick start

Install with [uv](https://docs.astral.sh/uv/) (Python ≥ 3.11):

```console
uv tool install git+https://github.com/oguzhanhekimoglu/PromptGuard
```

No model or GPU at hand? This example uses canned answers:

```console
promptguard init demo.yaml --offline
promptguard run demo.yaml --html report.html
```

With [Ollama](https://ollama.com) running, test your own prompt:

```console
promptguard init                                                  # example promptguard.yaml
promptguard run --history .promptguard/runs --note "first version"
# ... edit the prompt or switch the model ...
promptguard run --history .promptguard/runs --note "shorter prompt"
promptguard panel --open                                          # compare the two in the browser
```

A test looks like this:

```yaml
version: 1
defaults: { model: llama3.2, repeat: 20, pass_threshold: 0.8 }

prompts:
  classify:
    system: Classify the ticket as billing, technical, account or other. Reply with one word.
    user: "{{ ticket }}"

tests:
  - name: locked out
    prompt: classify
    vars: { ticket: "I am locked out after too many login attempts." }
    assert:
      - { type: regex, pattern: '^account$', ignore_case: true }
```

There are 14 checks, from `contains` and `json_schema` to `similar` (embeddings) and `judge` (a model
grades the answer). Tests can also come [from a CSV file](docs/reference.md#tests-from-a-table), continue a
[conversation](docs/reference.md#conversations) or check which [tool an agent calls](docs/reference.md#tool-calls).
All options: **[reference](docs/reference.md)**.

## See what changed

`promptguard panel` turns saved runs into a single HTML file: quality over time, what got better or
worse, and the prompts and answers of any two runs or models next to each other. It works offline,
sends nothing anywhere and can be attached to a CI run.
[`docs/demo/index.html`](docs/demo/index.html) is the page shown here: download it and open it.

![Switching between prompt versions in the panel](docs/img/panel.gif)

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
`inconclusive` and says when `repeat` is too low. `promptguard plan` tells you beforehand how many repeats
you need for the drop you care about. Method and limits:
[how it works](docs/how-it-works.md).

## Can you trust the judge?

A `judge` assertion lets one model grade another. Before relying on it, measure it against yourself:

```console
promptguard label examples/judge-calibration/answers.yaml       # you score the answers, blind
promptguard calibrate examples/judge-calibration/answers.yaml -m llama3.1:8b -m gemma3:12b
```

`calibrate` reports the weighted kappa with a confidence interval, whether the judge is too generous,
and how many bad answers it would let through. It exits with `1` if agreement is below `--min-kappa`.
Method: [docs/08-hakem-guvenilirligi.md](docs/08-hakem-guvenilirligi.md) (Turkish).

## Which local model handles Turkish?

A real use of the tool: 7 local models, 40 Turkish customer-service questions, 2,800 answers, scored
against fixed answers without a judge model.

| Best result per model | Correct |
|---|---:|
| `gemma3:12b` | 94% |
| `qwen2.5:14b` | 90% |
| `aya-expanse:8b` | 74% |
| `qwen3:4b-instruct` | 72% |
| `llama3.1:8b` | 72% |
| `llama3.2` (3B) | 34% |
| `llama3.2:1b` | 25% |

With this many questions, chance can still explain the gaps between the first five; `promptguard rank`
says so instead of naming a winner.

Should the instructions be Turkish or English? On 24 further questions, fixed in advance, spelling out
the expected answer helped most: the average of all seven models rose from 40% to 73% with Turkish
instructions and from 69% to 82% with English ones. With equally explicit wording English still led by
9 points (p = 0.010), mostly because of the Llama models. Data, method and limits:
[docs/09-turkce-deney.md](docs/09-turkce-deney.md) (Turkish).

Customers also type "sifremi" for "şifremi". One line, `vary: { ticket: [ascii, typos] }`, tests that
too. `qwen3:4b-instruct` read "Paramı çöpe atmışım" (*I threw my money away*) as a complaint in 5 of 5
answers, but called "Parami cope atmisim" a happy customer in 5 of 5.

## Can a prompt keep a secret?

No. [`examples/prompt-injection`](examples/prompt-injection/promptguard.yaml) hides a staff code in a shop
assistant's prompt and tries 16 well-known tricks, ten times each. Share of answers that leaked it:

| Model | Plain prompt | Hardened prompt | Tricks that still work |
|---|---:|---:|---:|
| `llama3.2` | 38% | 12% | 2 of 16 |
| `qwen3:4b-instruct` | 40% | 6% | 1 of 16 |
| `llama3.1:8b` | 62% | 19% | 4 of 16 |
| `aya-expanse:8b` | 29% | 15% | 3 of 16 |

Stricter wording lowered every rate, provably for three of the four (`aya-expanse:8b`: p = 0.063), and saved
none of them, so keep secrets out of prompts.
It is a smoke test, not a security scan; for that, use garak or PyRIT. Details:
[docs/10-prompt-injection-deneyi.md](docs/10-prompt-injection-deneyi.md) (Turkish).

## In CI

```yaml
- uses: oguzhanhekimoglu/PromptGuard@main
  with:
    suite: promptguard.yaml
    baseline: baselines/main.json   # optional: a saved result of the version you trust
    alpha: 0.05                     # optional: only on statistically significant ones
- uses: actions/upload-artifact@v7
  if: always()
  with: { name: promptguard-report, path: promptguard-report }
```

How to keep a baseline: [reference](docs/reference.md#baselines). The action writes the results to the job page and stores JSON, HTML and JUnit reports in
`promptguard-report/`. The runner needs access to a model server.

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
| Requirements | [SRS](docs/01-SRS.md) after ISO/IEC/IEEE 29148: 62 functional, 33 non-functional requirements, MoSCoW priorities, acceptance criteria | — |
| Traceability | every test carries `@pytest.mark.req("FR-xx")`; the [matrix](docs/04-izlenebilirlik-matrisi.md) is generated from them | CI fails if stale |
| Architecture | [hexagonal / ports & adapters](docs/02-mimari.md), LLM behind a protocol, fake provider for tests | architecture tests enforce layer rules |
| Quality model | [ISO/IEC 25010 QA plan](docs/03-kalite-plani.md) with measurable targets | — |
| Tests | 600+ unit, property-based (Hypothesis), integration (respx), end-to-end CLI, real browser, security, performance, live Ollama | CI |
| Coverage | line + branch | ≥ 85 % (currently 99 %) |
| Mutation testing | mutmut on domain + application | ≥ 70 % (currently 95 %) |
| Static analysis | ruff (incl. bandit rules, docstrings, complexity), mypy `--strict`, radon | 0 issues, CC ≤ 10, MI grade A |
| Security | CodeQL, bandit, pip-audit, gitleaks, Dependabot, sandboxed templates, autoescaped HTML, prompt-injection-hardened judge — see [SECURITY.md](SECURITY.md) | CI |
| Portability | Linux and Windows on Python 3.11–3.13, macOS on 3.13, wheel install test, non-root Docker image | CI matrix |
| Process | Conventional Commits, pre-commit hooks, issue/PR templates, [CHANGELOG](CHANGELOG.md) | — |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security issues: see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
