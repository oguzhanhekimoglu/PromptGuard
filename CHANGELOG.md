# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project
adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- **Statistical regression gate:** `run --baseline` and `compare` accept `--alpha 0.05`. Only changes
  that chance cannot explain fail the build, per case (Fisher's exact test) and per variant (paired
  permutation test), corrected for multiple testing. Everything else is shown as `inconclusive`.
- Warnings when a run has too few repeats to prove anything.
- **Judge calibration:** `promptguard label` lets a person score answers, `promptguard calibrate`
  measures how well judge models agree (weighted kappa with confidence interval, bias, wrong passes).
- Judge rubrics can use test variables such as `{{ question }}`, so the judge knows what was asked.
- `examples/judge-calibration`: 40 Turkish support answers of mixed quality.
- **Results panel:** `promptguard panel` turns saved runs into one offline HTML page with the quality
  trend, the statistical verdicts and any two runs' or variants' prompts and answers side by side.
- `run --history DIR` keeps every result and `--note` records what was changed. Results now contain
  the rendered prompt of each case.
- `promptguard rank` orders the variants of a run and shows which gaps are more than chance.
- **Robustness testing:** `vary: { ticket: [ascii, typos, no_punctuation] }` also runs every test the way
  hurried users type. Reports and the panel compare the rewritten inputs with the originals, and the copies of a
  question count as one piece of evidence in `--alpha` and `rank`.
- **Tests from a table:** `data: tickets.csv` (or `.jsonl`) turns every row into a test. Columns become
  variables and can be used in the test's name, tags and expected values.
- **Conversations:** `history` puts earlier turns before the question. Turns without a reply are answered
  by the tested model itself.
- **Tool calls:** prompts can offer `tools`, and `calls_tool` checks which one the model asked for and with
  which arguments, or that it asked for none. Tools are never run.
- `promptguard plan` shows how large a drop a suite can prove with 5, 10, 20 or 40 repeats, and what that
  costs, before any model is called.
- `run --failed-in RESULT` runs only the cases that did not pass last time.
- `examples/prompt-injection` (a starter set of 16 attacks) and `examples/tool-calls`. Measured on four local
  models: a hardened prompt reduced leaks, provably on three, but stopped them on none.
- `docs/how-it-works.md`: the statistics and design in English.
- Comparisons recognise tests that were edited since the baseline and show them as `edited`, instead of
  blaming the model for a changed expectation.
- Reports show the tokens spent by the judge model, apart from those of the tested models.
- 95 % Wilson confidence intervals of pass rates in the console, HTML and Markdown reports.
- `alpha` input of the GitHub Action.
- `examples/turkish-benchmark`: 40 Turkish cases for local models, with published answers and an
  analysis in `docs/09-turkce-deney.md`.
- A demo panel in `docs/demo`, and `docs/reference.md` with everything that used to fill the README.
- `examples/prompt-regression`, `scripts/simulate_gate.py`, and documents on the method and on
  related tools.

### Changed

- The package is now called `promptguard-cli`, because `promptguard` on PyPI is an unrelated project. The
  command and the import name stay `promptguard`.
- The published experiments and the demo no longer use vision-language models: `qwen3:4b-instruct` and
  `aya-expanse:8b` replace the two `qwen3-vl` models.
- Rubrics are now templates. A rubric that contains literal `{{` or `{%` must escape it.
- The suite name in results always uses forward slashes, so runs from Windows and Linux match.

### Fixed

- Failed requests, such as timeouts, counted as wrong answers in `compare`, `rank`, the panel and the
  robustness table, so a busy server could "prove" a regression. They still fail the run, but are no longer
  evidence against the model.
- A fixed `seed` made every repeat of a case the same sample. Repeats now use `seed`, `seed + 1`, ...
  Results stay reproducible, but may differ from runs made with 0.2.0.

## [0.2.0] - 2026-12-24

### Added

- **OpenAI-compatible provider** (`provider.type: openai`) for LM Studio, vLLM, llama.cpp and hosted
  APIs; the API key is read from the environment variable named in `api_key_env`.
- **Prompt files:** `user: { file: prompts/x.txt }`, confined to the suite's folder.
- **Reply cache:** `run --cache` skips unchanged requests; repeats stay independent samples.
- **Statistics:** p50/p95 latency and token totals per variant in every human-readable report.
- **Markdown report:** `run --markdown FILE` for pull requests and `$GITHUB_STEP_SUMMARY`.
- **Editor support:** `promptguard schema` and a published JSON Schema for suite files.
- **GitHub Action:** `uses: oguzhanhekimoglu/PromptGuard@main`.
- CodeQL analysis and a tag-driven release workflow with build provenance and a container image.

### Changed

- HTTP 429 responses are now retried like 5xx errors.
- The HTML report shows median and p95 latency instead of the mean.
- CI runs macOS in its own workflow on one Python version, because hosted runners queued for hours.
- Third-party GitHub Actions are pinned to commit SHAs.

## [0.1.0] - 2026-12-18

### Added

- **Suites:** YAML suite model with schema validation, precise error paths and consistency checks
  (unknown prompts, duplicate names, missing template variables, judge configuration).
- **Prompts:** sandboxed Jinja2 templates with strict variables and system/user messages.
- **Assertions:** `equals`, `contains`, `icontains` (Turkish-aware), `not_contains`, `starts_with`,
  `regex`, `min_length`, `max_length`, `is_json`, `json_schema`, `latency`, `similar` (embeddings)
  and `judge` (LLM-as-judge hardened against prompt injection); `not:` inverts any of them.
- **Runner:** repeats with pass-rate thresholds, model × prompt variant matrix, parallel jobs,
  per-case error isolation and partial results on Ctrl+C.
- **Providers:** Ollama adapter with retries and model checks; offline fake provider.
- **Reports:** Rich terminal table, self-contained HTML report with a variant comparison, JUnit XML,
  versioned JSON results and baseline comparison with tolerance.
- **CLI:** `run`, `validate`, `compare`, `init` (with `--offline` onboarding) and documented exit codes.
- **Examples:** offline demo and a real 8B-vs-1B model comparison suite.
- **Quality:** SRS, architecture document, QA plan and a generated traceability matrix (`docs/`);
  unit, property-based, integration, end-to-end, security, architecture, performance and live tests;
  coverage gate 85 %, mutation testing gate 70 %, mypy strict, ruff, bandit, pip-audit, gitleaks,
  radon complexity and maintainability gates; CI on Linux/Windows/macOS × Python 3.11–3.13;
  non-root Docker image.
