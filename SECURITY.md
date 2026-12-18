# Security Policy

## Supported versions

PromptGuard is pre-1.0. Security fixes are applied to the latest release on `main` only.

## Reporting a vulnerability

Please **do not open a public issue** for security problems.
Use GitHub's private reporting instead: **Security → Report a vulnerability** on this repository.

You can expect an acknowledgement within 7 days. Please include the PromptGuard version, a minimal
suite file or command that reproduces the issue, and its impact.

## Security design

PromptGuard runs model output through assertions and renders it in reports, so model output is treated
as **untrusted input**:

| Threat | Mitigation | Requirement |
|---|---|---|
| Code execution from suite files | YAML is parsed with `yaml.safe_load` only | NFR-14 |
| XSS through model output in HTML reports | Jinja2 autoescaping; covered by tests | NFR-15 |
| Prompt injection against the LLM judge | Output is fenced with delimiters and the judge is told to ignore instructions inside it; covered by tests | NFR-16 |
| Template injection | Suite variables are passed as data, never compiled as templates | — |
| Vulnerable dependencies | `pip-audit` in CI, Dependabot updates | NFR-17 |
| Insecure code patterns | `bandit` and ruff `S` rules in CI | NFR-18 |
| Leaked secrets | `gitleaks` in pre-commit and CI, GitHub secret scanning | — |

PromptGuard talks only to the Ollama URL configured in the suite (default `http://localhost:11434`)
and sends no telemetry.
