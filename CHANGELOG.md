# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project
adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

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

### Deferred

- `file:` prompt templates (FR-09) and response caching (FR-29), both *Could* priority.
