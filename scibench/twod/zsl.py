"""Cross-check with an established tool: pymatgen's Zur-McGill lattice-matching generator
(pymatgen.analysis.interfaces.zsl, after A. Zur and T. C. McGill, J. Appl. Phys. 55, 378 (1984)).

ZSL matches supercell vector pairs of two lattices by vector lengths and the angle between them,
for any relative rotation. Every match it returns is converted to integer matrices and re-scored by
our grader (twodv.metric). The check: nothing ZSL finds beats the proven optimum, and whether ZSL's
best admissible cell equals it. Bilayers only (ZSL matches two lattices).

  python -m scibench.twod.zsl [--ids ...] [--limit 900]
"""

from __future__ import annotations

import argparse
import json
import os
import time

import numpy as np

from .catalog import CATALOG
from .pipeline import REFS
from .twodv import metric


def _int_matrix(A, vecs):
    """Integer M with A M = columns(vecs), or None."""
    X = np.linalg.solve(A, np.array(vecs, float)[:, :2].T)
    M = np.rint(X)
    if np.abs(X - M).max() > 1e-6:
        return None
    return M.astype(int)


def check(spec, opt, limit=900.0):
    from pymatgen.analysis.interfaces.zsl import ZSLGenerator

    if len(spec["layers"]) != 2:
        return {"skipped": "ZSL matches two lattices only"}
    r = spec["reference_layer"]
    o = 1 - r
    A = [np.array(metric.lattice(l), float) for l in spec["layers"]]
    eps = spec.get("max_strain") or opt["objective"]
    eps = max(eps, 1e-6)
    omega = [abs(np.linalg.det(a)) for a in A]
    n = [l["atoms_per_cell"] for l in spec["layers"]]
    # largest common-cell area allowed by the atom cap (other layer at its smallest index)
    area_max = spec["max_atoms"] / (n[r] / omega[r] + n[o] / (omega[o] * (1 + eps) ** 2))
    if spec["objective"] == "min_atoms":
        # a cell with fewer atoms than the optimum has a smaller area than the optimum's area bound
        area_max = min(area_max, opt["n_atoms"] / (n[r] / omega[r] + n[o] / (omega[o] * (1 + eps) ** 2)))
    gen = ZSLGenerator(
        max_area_ratio_tol=4 * eps + 1e-6,
        max_area=area_max * 1.01,
        max_length_tol=2 * eps + 1e-6,
        max_angle_tol=4 * eps + 1e-6,
        bidirectional=False,
    )
    sub = [list(A[r][:, 0]) + [0.0], list(A[r][:, 1]) + [0.0]]
    film = [list(A[o][:, 0]) + [0.0], list(A[o][:, 1]) + [0.0]]
    t0, nm, best = time.time(), 0, None
    timed_out = False
    for mt in gen(film, sub, lowest=False):
        nm += 1
        Mr = _int_matrix(A[r], mt.substrate_sl_vectors)
        Mo = _int_matrix(A[o], mt.film_sl_vectors)
        if Mr is not None and Mo is not None:
            for sgn in (1, -1):  # ZSL does not fix handedness; try both column orders
                Ms = [None, None]
                Ms[r], Ms[o] = Mr.copy(), Mo.copy()
                if sgn < 0:
                    Ms = [m[:, ::-1] for m in Ms]
                Mt = [((int(m[0, 0]), int(m[0, 1])), (int(m[1, 0]), int(m[1, 1]))) for m in Ms]
                if any(metric.det(m) <= 0 for m in Mt):
                    continue
                ev = metric.evaluate(spec, Mt)
                if metric.constraints(spec, ev):
                    continue
                f = metric.objective(spec, ev)
                if best is None or (f, ev["n_atoms"]) < (best[0], best[1]):
                    best = (f, ev["n_atoms"], [[list(m[0]), list(m[1])] for m in Mt])
        if time.time() - t0 > limit:
            timed_out = True
            break
    bo = best[0] if best else None
    return {
        "tool": "pymatgen ZSLGenerator",
        "matches": nm,
        "wall_s": round(time.time() - t0, 1),
        "timed_out": timed_out,
        "best_objective": bo,
        "best_n_atoms": best[1] if best else None,
        "best_matrices": best[2] if best else None,
        "optimum": opt["objective"],
        "never_better": bo is None or bo >= opt["objective"] * (1 - metric.SNAP),
        "agrees_with_optimum": bo is not None and abs(bo - opt["objective"]) <= metric.SNAP * opt["objective"] + 1e-15,
    }


def _one(args):
    iid, limit = args
    d = os.path.join(REFS, iid)
    spec = json.load(open(os.path.join(d, "spec.json")))
    opt = json.load(open(os.path.join(d, "optimum.json")))
    return iid, check(spec, opt, limit)


def main(argv=None):
    import multiprocessing as mp

    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--limit", type=float, default=900)
    ap.add_argument("--procs", type=int, default=4)
    a = ap.parse_args(argv)
    from . import ev as events

    ids = [
        s["id"]
        for s in CATALOG
        if (not a.ids or s["id"] in a.ids) and os.path.exists(os.path.join(REFS, s["id"], "optimum.json"))
    ]
    with mp.Pool(a.procs) as pool:
        for iid, res in pool.imap_unordered(_one, [(i, a.limit) for i in ids]):
            d = os.path.join(REFS, iid)
            with open(os.path.join(d, "zsl.json"), "w") as f:
                json.dump(res, f, indent=1)
            if "skipped" not in res:
                events.log(
                    iid,
                    "numerics",
                    "pass" if res["never_better"] else "fail",
                    f"pymatgen ZSL: {res['matches']} matches in {res['wall_s']} s; best admissible "
                    f"{res['best_objective']}, proven optimum {res['optimum']}; "
                    + ("same value." if res["agrees_with_optimum"] else "ZSL did not reach it (never better)."),
                    {
                        k: res[k]
                        for k in ("matches", "wall_s", "best_objective", "optimum", "agrees_with_optimum", "timed_out")
                    },
                    flaw=None
                    if res["never_better"]
                    else "An established tool found a better cell than the 'proven' optimum.",
                )
            print(iid, json.dumps({k: v for k, v in res.items() if k != "best_matrices"}), flush=True)


if __name__ == "__main__":
    main()
