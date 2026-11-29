"""Job kinds shared by the Modal runner (modal_ok.py) and the local runner below. A job is a JSON
row {name, kind, spec, params, ...}; its result is one JSON file named after the job, adopted with
`python -m scibench.gb.pipeline adopt --dir <results>` (which re-verifies every structure here).

  python -m scibench.gb.jobs run <jobs.jsonl> --out <dir> --cpus 8 [--kinds screen]   # local, in gb-dev
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

SPEED = 15.0 / 17.6  # Modal / box1 wall for the same 16 GRIP trials on 2 CPUs (box1 measured 16.8-18.4 s)


def _xyz(spec, pos, groups):
    import tempfile

    from scibench.gb.structio import write_structure

    with tempfile.NamedTemporaryFile("r", suffix=".xyz") as f:
        write_structure(f.name, spec, pos, groups)
        return open(f.name).read()


def _read(text):
    import tempfile

    from scibench.gb.structio import read_structure

    with tempfile.NamedTemporaryFile("w", suffix=".xyz", delete=False) as f:
        f.write(text)
    _, pos, groups, _ = read_structure(f.name)
    os.unlink(f.name)
    return pos, groups


def run_job(job, cpus):
    from scibench.gb import potentials
    from scibench.gb.search import _grip_trial, _score, alternative, combined_probe, oracle

    spec, kind, p = job["spec"], job["kind"], job.get("params", {})
    pot = potentials.path(spec)
    t0 = time.time()
    out = {"name": job["name"], "id": spec["id"], "kind": kind, "params": p, "cpus": cpus}
    if kind == "screen":
        out["spec"] = spec
    if kind == "bench":
        import multiprocessing as mp

        with mp.get_context("fork").Pool(2) as pool:
            rs = pool.map(_grip_trial, [(spec, pot, 424242 + i) for i in range(16)], chunksize=1)
        out["gammas"] = [r.get("gamma") for r in rs]
    elif kind == "long":
        pos, g = _read(job["seed_xyz"])
        # gamma_seed (the stored gamma_baseline, as pipeline.oracle_long uses) avoids starting LAMMPS in this
        # process before the worker pool forks; on Modal that fork hung every long run (2026-10-16)
        gb = p["gamma_seed"] if "gamma_seed" in p else _score(spec, pos, g, pot)["gamma_mJ_m2"]
        ck = job.get("checkpoint")  # callable path for partial results (set by the Modal wrapper)
        best, info = oracle(
            spec,
            pot,
            p["grip"],
            p["refine"],
            workers=cpus,
            seed0=p["seed0"],
            extra=[{"gamma": gb, "pos": pos, "groups": g, "src": "baseline"}],
            wall_limit=p.get("wall_limit"),
            checkpoint=ck,
        )
        out.update(xyz=_xyz(spec, best["pos"], best["groups"]), gamma=best["gamma"], info=info)
    elif kind == "probe":
        speed = SPEED if os.environ.get("MODAL_TASK_ID") else 1.0  # box1 runs get the box1 wall
        wall = p["wall_box1"] * speed
        if p["probe"] == "alt":
            best, info = alternative(spec, pot, workers=2, wall_limit=wall)
        else:
            best, info = combined_probe(spec, pot, workers=2, wall_limit=wall, seed0=p["seed0"])
        info["wall_s_box1"] = info["wall_s"] / speed
        out.update(xyz=_xyz(spec, best["pos"], best["groups"]), gamma=best["gamma"], info=info)
    elif kind == "screen":
        from scibench.gb.search import baseline

        b, _ = baseline(spec, pot, workers=cpus)
        a, _ = alternative(spec, pot, workers=cpus, wall_limit=90)
        best, info = oracle(
            spec, pot, 200, 100, workers=cpus, extra=[{"gamma": b[0], "pos": b[1], "groups": b[2], "src": "baseline"}]
        )
        if a["gamma"] < best["gamma"]:
            best = dict(a, src="alt")
        out.update(
            baseline_xyz=_xyz(spec, b[1], b[2]),
            xyz=_xyz(spec, best["pos"], best["groups"]),
            gamma=best["gamma"],
            gamma_baseline=b[0],
            gamma_alt=a["gamma"],
            info=info,
        )
    elif kind == "search":
        import glob
        import subprocess
        import tempfile

        refs = tempfile.mkdtemp()  # never the real refs/: results are adopted, not written
        # A fresh process, single-threaded like box1: run_instance starts LAMMPS before its pools fork, and on Modal
        # that fork hung every search (2026-10-17 01:16Z): the parent held OpenMP threads (OMP_NUM_THREADS=4 there).
        sp, rp = os.path.join(refs, "_spec.json"), os.path.join(refs, "_res.json")
        json.dump(spec, open(sp, "w"))
        code = (
            "import json,sys; from scibench.gb import pipeline; pipeline.ORACLE_WORKERS=int(sys.argv[2]); "
            "pipeline.REFS=sys.argv[3]; r=pipeline.run_instance(json.load(open(sys.argv[1])), int(sys.argv[4]), "
            "int(sys.argv[5])); json.dump({'gamma_oracle': r['gamma_oracle']}, open(sys.argv[6], 'w'))"
        )
        subprocess.run(
            [sys.executable, "-c", code, sp, str(cpus), refs, str(p.get("grip", 800)), str(p.get("refine", 600)), rp],
            check=True,
            env=dict(
                os.environ,
                PYTHONPATH=os.pathsep.join(x for x in sys.path if x),
                # box1's image sets 1; Modal sets the container CPU count (4), and the
                # OpenMP threads LAMMPS leaves in the parent deadlock the forked workers
                OMP_NUM_THREADS="1",
                MKL_NUM_THREADS="1",
                OPENBLAS_NUM_THREADS="1",
            ),
        )
        res = json.load(open(rp))
        d = os.path.join(refs, spec["id"])
        out["files"] = {os.path.basename(f): open(f).read() for f in glob.glob(os.path.join(d, "*"))}
        out["gamma"] = res["gamma_oracle"]
    else:
        raise ValueError(kind)
    info = out.get("info") or {}
    curve = info.pop("best_curve", None)
    if curve:
        info["curve_every_100"] = curve[::100] + curve[-1:]
    out["wall_s"] = time.time() - t0
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("jobs")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cpus", type=int, default=8)
    ap.add_argument("--kinds", nargs="*")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    for line in open(a.jobs):
        if not line.strip():
            continue
        job = json.loads(line)
        path = os.path.join(a.out, job["name"] + ".json")
        if (a.kinds and job["kind"] not in a.kinds) or os.path.exists(path):
            continue
        t0 = time.time()
        try:
            res = run_job(job, a.cpus)
        except Exception as e:
            print(time.strftime("%H:%M:%S"), "FAIL", job["name"], repr(e)[:300], flush=True)
            continue
        res["where"] = "box1"
        with open(path + ".tmp", "w") as f:
            json.dump(res, f)
        os.replace(path + ".tmp", path)
        print(time.strftime("%H:%M:%S"), "DONE", job["name"], f"{time.time() - t0:.0f}s", res.get("gamma"), flush=True)


if __name__ == "__main__":
    sys.exit(main())
