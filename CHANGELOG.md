# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project
adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Project skeleton: `src/` layout, `promptguard --version` CLI.
- Requirements specification, architecture document and software quality assurance plan (`docs/`).
- Quality tooling: ruff, mypy (strict), pytest with coverage gate (85 %), Hypothesis, bandit,
  pip-audit, radon, pre-commit.
- GitHub Actions CI: lint, type check, security, complexity and a 3 OS × 3 Python test matrix.
- Issue and pull request templates, contributing guide.
