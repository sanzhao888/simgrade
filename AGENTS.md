# Notes for coding agents

Read this before you change anything here.

- **Frozen files.** The grader code that each gate card hashes must stay byte for byte: no
  reformatting, no docstring fixes. `docs/code-map.md` marks which files are frozen, and
  `tests/test_frozen.py` fails if one of them changes. The same goes for anything under `tasks/`,
  `refs/` and `reports/**/cards/`.
- **Checks before a pull request**, the same ones CI runs:

  ```
  uv sync --locked
  uv run ruff check . && uv run ruff format --check . && uv run codespell && uv run reuse lint
  PYTHONPATH=. uv run pytest -q tests/test_frozen.py scibench/twod/tests
  bash scripts/score_references.sh twod
  ```

  The grain-boundary scorer and tests need Docker and the `scibench/gb-base:0.1` image (README,
  "Checking the graders yourself").
- **New files** need a licence: add them to `REUSE.toml` if their folder isn't covered yet.
  `uv run reuse lint` says so.
- **Python 3.12**, run from the repo root with `PYTHONPATH=.`. Nothing is installed as a package.
