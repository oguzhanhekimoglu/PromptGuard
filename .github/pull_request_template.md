## What and why

<!-- Short description. Link the issue: Closes #… -->

**Requirement IDs:** <!-- e.g. FR-15, NFR-19 -->

## Checklist

- [ ] Tests added/updated and tagged with `@pytest.mark.req(...)`
- [ ] `uv run pytest` passes and coverage stays ≥ 85 %
- [ ] `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy` are clean
- [ ] No new function exceeds cyclomatic complexity 10
- [ ] Docs updated (README / `docs/`) if behaviour changed
- [ ] `CHANGELOG.md` updated under **Unreleased**
