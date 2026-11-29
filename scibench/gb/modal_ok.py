"""GB compute on Modal, inside the lead's bounds (2026-10-13): one app named exactly "gb-ok" in the
main environment, <= 16 containers for the whole app (8 big + 8 small), every function timeout <= 2 h, no retries, results on a
volume, finished jobs skipped. Hard cap $60; check `modal billing report --for today`.

The image pins the same solver stack as docker/gb-base (a 16-trial GRIP benchmark on 2 CPUs gives
bit-identical energies on both). Nothing from Modal is trusted as is: `adopt` on box1 re-verifies
every structure in the gb-dev image before it touches refs/.

Run from a checkout made with `git archive` (never sync anything back into the box1 repo):
  modal deploy scibench/gb/modal_ok.py
  python -m scibench.gb.modal_ok submit jobs.jsonl     # spawns what has no result yet
  python -m scibench.gb.modal_ok fetch results/
  modal app stop gb-ok

Job kinds:
  long    main search (GRIP + basin hopping) at `mult` x the original trial counts, fresh seed0,
          seeded with the baseline only; on `cpu` workers
  probe   in-budget probe (alt or combined) on 2 CPUs; wall scaled to box1 speed (SPEED)
  bench   16 fixed GRIP trials on 2 workers (speed and numerics check against box1)
  screen  the reproduction-gate search (grid, 90 s alternative, 200 GRIP + 100 basin hops), as
          for the symmetric gate; returns baseline and best structures. General-boundary screens
  search  a full reference search, exactly pipeline.run_instance (grid baseline, main search,
          alt_large); returns every file it wrote. Used for easy-tier references
"""

from __future__ import annotations

import json
import os

import modal

APP, VOL = "gb-ok", "gb-ok-results"
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

image = (
    modal.Image.micromamba(python_version="3.12")
    .micromamba_install(
        "lammps=2024.08.29=*nompi*",
        "numpy=1.26.4",
        "scipy=1.14.1",
        "ase=3.23.0",
        "pymatgen=2024.8.9",
        "pyyaml=6.0.2",
        channels=["conda-forge"],
    )
    .env({"OMP_NUM_THREADS": "1", "PYTHONPATH": "/root/sci"})
    .add_local_dir(PKG, "/root/sci/scibench", ignore=["**/__pycache__/**"])
)
app = modal.App(APP, image=image)
vol = modal.Volume.from_name(VOL, create_if_missing=True)


def _saved(job, cpus):
    path = f"/results/{job['name']}.json"
    vol.reload()
    if os.path.exists(path):
        return {"skipped": job["name"]}
    from scibench.gb.jobs import _xyz, run_job

    def checkpoint(best, prog):  # partial result survives a timeout or a stop
        with open(f"/results/{job['name']}.partial", "w") as f:
            json.dump(dict(prog, gamma=best["gamma"], xyz=_xyz(job["spec"], best["pos"], best["groups"])), f)
        vol.commit()

    job = dict(job, checkpoint=checkpoint)
    res = run_job(job, cpus)
    with open(path, "w") as f:
        json.dump(res, f)
    vol.commit()
    return {"done": job["name"], "wall_s": res["wall_s"]}


@app.function(cpu=2.0, memory=4096, timeout=7200, retries=0, max_containers=8, volumes={"/results": vol})
def small(job):
    return _saved(job, 2)


@app.function(cpu=32.0, memory=16384, timeout=7200, retries=0, max_containers=8, volumes={"/results": vol})
def big(job):
    return _saved(job, 32)


FN = {"bench": "small", "probe": "small", "long": "big", "search": "big", "screen": "big"}


def submit(jobs_path):
    rows = [json.loads(line) for line in open(jobs_path) if line.strip()]
    done = {e.path.split("/")[-1][:-5] for e in vol.iterdir("/") if e.path.endswith(".json")}
    fns = {k: modal.Function.from_name(APP, k) for k in ("small", "big")}
    n = 0
    for r in rows:
        if r["name"] in done:
            continue
        fns[FN[r["kind"]]].spawn(r)
        n += 1
    print(f"spawned {n} of {len(rows)} ({len(done)} results already on the volume)")


def fetch(out):
    os.makedirs(out, exist_ok=True)
    have = set(os.listdir(out))
    n = 0
    for e in vol.iterdir("/"):
        name = e.path.split("/")[-1]
        if name in have:
            continue
        with open(os.path.join(out, name), "wb") as f:
            for chunk in vol.read_file(e.path):
                f.write(chunk)
        n += 1
    print(f"fetched {n}; {len(have) + n} results")


if __name__ == "__main__":
    import sys

    {"submit": submit, "fetch": fetch}[sys.argv[1]](sys.argv[2])
