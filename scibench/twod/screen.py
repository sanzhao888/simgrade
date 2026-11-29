"""Screen candidates: baseline, rounding heuristic, exact search with a time limit.
python -m scibench.twod.screen [--procs 4] [--limit 600] [--only ID ...] [--out file]"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import time

from .baseline import baseline
from .candidates import CANDIDATES, CAPPED, EXTRA, HARD, SMALL
from .heuristic import rounding_all
from .search import solve


def one(args):
    spec, limit = args
    t = time.time()
    out = {"id": spec["id"]}
    try:
        b = baseline(spec)
        out["baseline_s"] = round(time.time() - t, 1)
        if b is None:
            out["status"] = "no baseline"
            return out
        out["baseline"] = {"objective": b["objective"], "n_atoms": b["n_atoms"], "construction": b["construction"]}
        t = time.time()
        h = rounding_all(spec, time_limit=limit / 4)
        out["heuristic"] = h["best"] and {"objective": h["best"]["objective"], "n_atoms": h["best"]["n_atoms"]}
        out["heuristic_s"] = h["wall_s"]
        ib = b["objective"]
        if h["best"]:
            ib = min(ib, h["best"]["objective"])
        r = solve(spec, init_bound=ib * (1 + 1e-9), time_limit=limit)
        st = r["stats"]
        out["exact"] = {
            "objective": r["best"]["objective"] if r["best"] else None,
            "n_atoms": r["best"]["eval"]["n_atoms"] if r["best"] else None,
            "complete": r["complete"],
            "wall_s": st["wall_s"],
            "pairs": st["pairs_screened"],
            "hnf": st["hnf_cells_bounded"],
            "D": st["index_bound_final"],
        }
        out["status"] = "ok"
    except Exception as e:
        out["status"] = "error: " + repr(e)[:300]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--limit", type=float, default=600)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out", default="reports/twod/screen.jsonl")
    ap.add_argument("--sets", nargs="*", default=["main"])
    ap.add_argument("--skip-done", action="store_true")
    a = ap.parse_args(argv)
    pool_ = {"main": CANDIDATES, "small": SMALL, "capped": CAPPED, "extra": EXTRA, "hard": HARD}
    specs = [s for k in a.sets for s in pool_[k] if not a.only or s["id"] in a.only]
    # informative first: stacks with a rectangular layer or three layers, then the rest
    specs.sort(
        key=lambda s: (
            0 if len(s["layers"]) > 2 or any(l["lattice"] != "hexagonal" for l in s["layers"]) else 1,
            s["max_atoms"],
        )
    )
    if a.skip_done and os.path.exists(a.out):
        done = {json.loads(l)["id"] for l in open(a.out)}
        specs = [s for s in specs if s["id"] not in done]
    with mp.Pool(a.procs) as pool, open(a.out, "a") as f:
        for res in pool.imap_unordered(one, [(s, a.limit) for s in specs]):
            f.write(json.dumps(res) + "\n")
            f.flush()
            print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
