# What each file is for

Every script and module in the repository, grouped by what you would use it for. **Frozen** files
are hashed into the gate cards (`tests/test_frozen.py`): change one byte and the cards go stale, so
they stay exactly as they are, docstrings included.

## Scoring a submission

| file | what it does |
|---|---|
| `scripts/score_references.sh` | scores every task's reference answer with that task's own grader; each must get 1.0 (`gb`, `twod` or `pucker`) |
| `scripts/verify_fresh.sh` | scores one grain-boundary `gb.xyz` in a fresh, offline container |
| `scibench/twod/verify_fresh.sh` | the same for one 2D `cell.json` (its path is named inside every 2D task, so it stays here) |
| `scripts/refresh_digest.sh` | records the digest of the image you just built in every grain-boundary and 2D task; run it after `docker build` |
| `scripts/fetch_lit.sh` | downloads the published grain-boundary energies (not redistributed) and checks their hashes |

## The graders (copied into every task)

| family | files |
|---|---|
| grain boundaries | `scibench/gb/{cli,verify,spec,geometry,lmp,structio}.py` (frozen) and `potentials.py` (frozen) |
| 2D supercells | `scibench/twod/twodv/{cli,metric,verify}.py` (frozen) |
| phosphorene | `scibench/pucker/{cli,qe,strain,defects}.py` (frozen; `defects.py` gives the grader its neighbour count) |

## Gates: how a task earns its card

| family | gates and mutants | container checks | scripted solvers |
|---|---|---|---|
| grain boundaries | `gb/gates.py`, `gb/mutants.py`, `gb/tiers.py` (frozen) | `gb/harbor_check.py` | `gb/search.py` (frozen), `gb/ladder.py` |
| 2D | `twod/gates.py`, `twod/mutants.py` (frozen) | `twod/harbor_check.py` | `twod/solvers.py` and `twod/search.py` (both frozen), `twod/ladder.py`, `twod/heuristic.py`, `twod/probe_equiv.py` |
| phosphorene | `pucker/gates.py`, `pucker/mutants.py` | `pucker/harbor_check.py` (frozen: in every tamper digest) | `pucker/solvers.py`, `pucker/ladder.py`, `pucker/ladder_score.py` |

## Building references and tasks

| family | candidates | reference search | reproduction gate | writes task folders |
|---|---|---|---|---|
| grain boundaries | `gb/catalog.py`, `gb/domain.py` | `gb/pipeline.py`, `gb/truth.py`, `gb/truthver.py` | `gb/repro.py` | `gb/build_tasks.py` |
| 2D | `twod/candidates.py`, `twod/screen.py`, `twod/select.py`, `twod/catalog.py`, `twod/materials.py` | `twod/pipeline.py`, `twod/baseline.py`, `twod/shape.py` | `twod/repro.py`, `twod/zsl.py` (cross-check with pymatgen) | `twod/build_tasks.py` |
| phosphorene | `pucker/catalog.py`, `pucker/screen.py` | `pucker/refs.py` | `pucker/repro_a.py`, `pucker/repro_score.py`, `pucker/gpaw_check.py` (second DFT code), `pucker/conv.py` | `pucker/build_tasks.py`, `pucker/tier.py` |

Heavy phosphorene runs go through `pucker/modal_app.py` (Modal) or `pucker/local_run.py` (local
Docker); both take the same job files.

## Running models

`scibench/agent/run_trial.py` runs one model on one grain-boundary task: the model gets a bash tool
inside the task container (`mcp_bash.py`), and its file is graded afterwards in a fresh container.
`or_proxy.py` routes the same harness through OpenRouter, `idle_case.py` decides whether a stalled
trial is the model's fault, `model_ladder.py` runs Haiku, then Sonnet and Opus only where needed, and
`report_trials.py` prints the per-trial table. `scibench/twod/agent.py` is the same harness for 2D.
`scibench/events.py` (and `twod/ev.py`) append to the run log, `runs/events.jsonl`.

## Tables in the write-ups

`gb/validation.py` (reports/gb-validation.md), `twod/report.py` (reports/twod/reproduction.md,
funnel.md), `pucker/report.py`, `pucker/conv_table.py` and `pucker/sweep_table.py`
(docs/pucker-design.md). Post hoc 2D analyses sit next to their write-up:
`reports/twod/hnf_audit.py`, `reports/twod-frontier/{hnf_classify,indep_score,transposed_space}.py`.

## Tests

`tests/` (grain boundaries, the frozen-code check, phosphorene cards) and `scibench/twod/tests/`
(2D). CI runs both; see `.github/workflows/ci.yml`.
