## What this changes

## Checks

- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run codespell` and `uv run reuse lint` pass
- [ ] `PYTHONPATH=. uv run pytest -q tests/test_frozen.py scibench/twod/tests` passes
- [ ] No frozen grader file, task, reference or card changed. If one had to change, say why below: every task it touches needs new gate cards and a CHANGELOG entry
- [ ] New task or family: it clears `docs/RELEASE_CHECKLIST.md`
