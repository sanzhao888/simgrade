"""Build DFT CI-NEB jobs from relaxed endpoints.

  python -m scibench.pucker.neb_jobs <tag> <def results.jsonl> <hop results.jsonl> [n_images]

Endpoints: the flip pairs the two 5|9 variants at one site; each hop pairs one of those with the
lowest-lying end-state variant that is geometrically closest (the elementary step). Intermediate
images by IDPP interpolation (ASE), then QE neb.x climbing image.
"""

import json
import os
import sys

import numpy as np
from ase import Atoms

from . import paths

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load(path):
    R = {}
    if os.path.exists(path):
        for l in open(path):
            r = json.loads(l)
            if r.get("ok"):
                R[r["id"]] = r["result"]
    return R


def atoms(r):
    return Atoms("P%d" % len(r["positions"]), positions=r["positions"], cell=r["cell"], pbc=[True, True, True])


def idpp(a, b, n):
    from ase.mep import NEB

    imgs = [a.copy() for _ in range(n + 1)] + [b.copy()]
    # unwrap b onto a by minimum image so the interpolation does not cross the cell
    d = b.positions - a.positions
    frac = np.linalg.solve(a.cell.array.T, d.T).T
    frac[:, :2] -= np.round(frac[:, :2])
    imgs[-1].set_positions(a.positions + frac @ a.cell.array)
    band = NEB(imgs)
    band.interpolate(method="idpp", mic=False)
    return [im.positions.tolist() for im in imgs]


def main(tag, defs, hops, n=5, cpu=32):
    D, H = load(defs), load(hops)
    sv = {k.split("/")[-1]: v for k, v in D.items() if "/sv/" in k}
    J = []
    if "x0" in sv and "x1" in sv:
        A, B = atoms(sv["x0"]), atoms(sv["x1"])
        J.append(("flip", A, B, {"A": "x0", "B": "x1", "dE": sv["x1"]["etot_eV"] - sv["x0"]["etot_eV"]}))
    for mech in ("hop_zz", "hop_x", "hop_ac"):
        Bs = {k.split("/")[-1]: v for k, v in H.items() if f"/{mech}/" in k}
        if not Bs or "x0" not in sv:
            continue
        As = {"x0": (sv["x0"]["etot_eV"], atoms(sv["x0"]))}
        if "x1" in sv:
            As["x1"] = (sv["x1"]["etot_eV"], atoms(sv["x1"]))
        Bv = {k: (v["etot_eV"], atoms(v)) for k, v in Bs.items()}
        d, ta, tb = paths.closest_pair(As, Bv)
        J.append((mech, As[ta][1], Bv[tb][1], {"A": ta, "B": tb, "disp": d, "dE": Bv[tb][0] - As[ta][0]}))
    jobs = []
    for mech, A, B, info in J:
        imgs = idpp(A, B, n)
        jobs.append(
            {
                "id": f"neb/{tag}/{mech}",
                "fn": "scibench.pucker.dft_defects:job_neb",
                "cpu": cpu,
                "kwargs": {"images": imgs, "cell": A.cell.array.tolist(), "kpts": [0, 0], "np_": 30, "ni": n},
            }
        )
        print(mech, info)
    json.dump(jobs, open(os.path.join(ROOT, "runs", f"jobs_neb_{tag}.json"), "w"))
    print(len(jobs))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], *(int(x) for x in sys.argv[4:5]))
