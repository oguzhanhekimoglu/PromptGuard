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
| Script injection through model output in the results panel | Output is embedded as escaped JSON and shown with `textContent`; the Content-Security-Policy admits only PromptGuard's own script by hash and blocks all network access; tested in a real browser | NFR-33 |
| Leaked API keys | Suites hold only the *name* of an environment variable; keys never appear in errors, reports or the cache | NFR-31 |
| Reading files outside the project | `file:` prompts and `data:` tables are confined to the suite's folder, symlinks included | NFR-32 |
| Markup or @mention injection in Markdown reports | HTML escaping, output only inside `<pre>`; covered by tests | NFR-15 |
| Side effects of tool calls | Tools are only offered to the model; the requested call is checked, never run | FR-58 |
| Template injection | Suite variables and table cells are passed as data, never compiled as templates | — |
| Compromised GitHub Actions | Third-party actions are pinned to commit SHAs, workflow tokens are read-only by default | — |
| Vulnerable dependencies | `pip-audit` in CI, Dependabot updates | NFR-17 |
| Insecure code patterns | `bandit`, ruff `S` rules and CodeQL in CI | NFR-18 |
| Leaked secrets | `gitleaks` in pre-commit and CI, GitHub secret scanning | — |

PromptGuard talks only to the provider URL configured in the suite (default `http://localhost:11434`)
and sends no telemetry. Use an `https://` URL whenever an API key is sent beyond your own machine.

`--cache` stores model replies in plain text under `.promptguard/cache` (git-ignored). Delete the
folder if prompts contained sensitive data. Result files, `--history` folders and the panel page contain
prompts and answers too: check them before publishing.
