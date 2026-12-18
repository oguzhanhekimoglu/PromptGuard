# Contributing to PromptGuard

## Setup

```console
uv sync                       # create .venv and install all dependencies from uv.lock
uv run pre-commit install     # run lint/format/type checks before every commit
```

## Everyday commands

| Task | Command |
|---|---|
| Run tests (+ coverage gate) | `uv run pytest` |
| Run live tests against Ollama | `uv run pytest -m live` |
| Lint / auto-fix | `uv run ruff check --fix .` |
| Format | `uv run ruff format .` |
| Type check | `uv run mypy` |
| Security scan | `uv run bandit -c pyproject.toml -r src` (dependency audit: see the `security` job in `.github/workflows/ci.yml`) |
| Complexity | `uv run radon cc src -s -a` and `uv run radon mi src -s` |

## Workflow

1. Open or pick an issue. Reference the requirement ID from [`docs/01-SRS.md`](docs/01-SRS.md) (e.g. `FR-15`).
2. Branch from `main`: `feat/…`, `fix/…`, `docs/…`, `test/…`, `refactor/…`, `ci/…`.
3. Write tests first where practical. Tag each test with the requirement it verifies:

   ```python
   @pytest.mark.req("FR-15")
   def test_contains_passes_when_substring_present() -> None: ...
   ```

4. Commit using [Conventional Commits](https://www.conventionalcommits.org/): `feat(assertions): add regex assertion`.
5. Update `CHANGELOG.md` under **Unreleased**.
6. Open a pull request and complete the checklist. All CI jobs must be green.

## Code rules

- `mypy --strict` and `ruff` must report zero issues.
- Cyclomatic complexity ≤ 10 per function.
- Public functions and classes need Google-style docstrings.
- The `domain` package must not import from `application`, `infrastructure` or `interfaces`.
- Unit tests must not need a real LLM: use the fake provider.
