"""Two-seed 10x main searches on Modal (lead, 2026-10-16 ~10:00Z): one app named exactly
"gb-seeds-ok" in env main, <= 14 containers for the whole app (12 seed + 1 two-CPU), <= $60 billed since 2026-10-15 (lead, ~12:00Z; ours stops at $55) (the
lead's guard and ours both stop the app there). Same code, potential, trial counts and seeds as the
box1 #121 runs (pipeline.oracle_long: grip/refine = 10 x the main search's, seed0 11/12/13, the
baseline as the only seed structure, 4 workers on 4 CPUs). Solver image: the same pinned definition
as gb-ok (modal_ok.image); `bench` re-checks numerics against box1 before any seed is trusted.

Nothing from Modal is trusted as is: pipeline.adopt_modal on box1 re-verifies every structure in the
gb-dev image and books it through record_long (verified promotion).

From a `git archive` checkout:
  modal deploy -e main scibench/gb/gb_seeds_ok.py
  python -m scibench.gb.gb_seeds_ok submit jobs.jsonl
  python -m scibench.gb.gb_seeds_ok fetch results/
  modal app stop -e main gb-seeds-ok
"""

from __future__ import annotations

import json
import os
import sys

import modal

from scibench.gb.modal_ok import image  # same pinned solver stack as gb-ok

APP, VOL = "gb-seeds-ok", "gb-seeds-ok-results"
app = modal.App(APP, image=image)
vol = modal.Volume.from_name(VOL, create_if_missing=True)


def _saved(job, cpus):
    path = f"/results/{job['name']}.json"
    vol.reload()
    if os.path.exists(path):
        return {"skipped": job["name"]}
    if job.get("kind") == "probe":  # lead 2026-10-17 ~02:00Z: box1 runs probes with one OpenMP thread; Modal sets
        for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):  # the container CPU count
            os.environ[k] = "1"
    from scibench.gb.jobs import _xyz, run_job

    def checkpoint(best, prog):  # partial result survives a timeout or a stop
        with open(f"/results/{job['name']}.partial", "w") as f:
            json.dump(
                dict(
                    prog,
                    gamma=best["gamma"],
                    task_id=os.environ.get("MODAL_TASK_ID"),
                    ts=__import__("time").time(),
                    xyz=_xyz(job["spec"], best["pos"], best["groups"]),
                ),
                f,
            )
        vol.commit()

    import resource
    import time as _t

    r0 = [resource.getrusage(w) for w in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    t0 = _t.time()
    res = run_job(dict({k: v for k, v in job.items() if k != "_ctype"}, checkpoint=checkpoint), cpus)
    r1 = [resource.getrusage(w) for w in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    cpu_s = sum((b.ru_utime + b.ru_stime) - (a.ru_utime + a.ru_stime) for a, b in zip(r0, r1))
    res["cpu_s"], res["cpu_share"] = cpu_s, cpu_s / ((_t.time() - t0) * cpus)  # CPU actually used / allotted
    res["where"] = "modal gb-seeds-ok"
    res["container_type"] = job.get("_ctype", "preemptible")  # results without the field ran preemptible
    res["image_id"] = os.environ.get("MODAL_IMAGE_ID")  # pinned: every result names the image it ran in
    if job.get("kind") == "probe":  # digest of the probe code this container actually ran (gates.PROBE_CODE)
        from scibench.gb.gates import PROBE_CODE, code_digest

        res["probe_code"] = code_digest(PROBE_CODE)
    with open(path, "w") as f:
        json.dump(res, f)
    vol.commit()
    return {"done": job["name"], "wall_s": res["wall_s"]}


@app.function(cpu=2.0, memory=2048, timeout=3600, retries=0, max_containers=1, volumes={"/results": vol})
def bench(job):
    return _saved(job, 2)


@app.function(
    cpu=(2.0, 2.0), memory=2048, timeout=3600, retries=0, max_containers=2, volumes={"/results": vol}
)  # 12 seed + 2 = 14 (lead cap)
def probe_hl(job):  # hard 2-CPU limit, no burst (lead ~13:00Z): compute-equivalent to box1's 2 cores
    return _saved(job, 2)


@app.function(cpu=4.0, memory=4096, timeout=6 * 3600, retries=0, max_containers=12, volumes={"/results": vol})
def seed(job):  # preemptible again (lead ~14:30Z, option b); nonpreemptible 13:30-14:08Z only, while every run hung
    return _saved(dict(job, _ctype="preemptible"), 4)


def submit(jobs_path):
    rows = [json.loads(line) for line in open(jobs_path) if line.strip()]
    done = {e.path.split("/")[-1][:-5] for e in vol.iterdir("/") if e.path.endswith(".json")}
    fns = {k: modal.Function.from_name(APP, k, environment_name="main") for k in ("bench", "seed", "probe_hl")}
    n = 0
    for r in rows:
        if r["name"] in done:
            continue
        fn = "probe_hl" if r.get("hard_limit") else ("bench" if r["kind"] in ("bench", "probe") else "seed")
        call = fns[fn].spawn(r)
        with open(os.environ.get("GB_SEEDS_CALLS", "calls.jsonl"), "a") as f:  # name a lost/re-queued input exactly
            f.write(
                json.dumps(
                    {
                        "name": r["name"],
                        "call_id": call.object_id,
                        "fn": fn,
                        "ts": __import__("time").strftime("%Y-%m-%dT%H:%M:%SZ", __import__("time").gmtime()),
                    }
                )
                + "\n"
            )
        n += 1
    print(f"spawned {n} of {len(rows)} ({len(done)} results already on the volume)")


def fetch(out):
    os.makedirs(out, exist_ok=True)
    have = set(os.listdir(out))
    n = 0
    for e in vol.iterdir("/"):
        name = e.path.split("/")[-1]
        if name in have or not name.endswith(".json"):
            continue
        with open(os.path.join(out, name), "wb") as f:
            for chunk in vol.read_file(e.path):
                f.write(chunk)
        n += 1
    print(f"fetched {n}; {len(have) + n} results")


if __name__ == "__main__":
    {"submit": submit, "fetch": fetch}[sys.argv[1]](sys.argv[2])
