"""B barrier catalog on the 3 x 3 strain grid (approved 2026-10-15): eps_ac, eps_zz in {-2, 0, +2} %,
mechanisms flip, hop_zz, hop_x. Each job starts from the converged zero-strain path mapped affinely
into the strained cell and relaxes its endpoints inside neb.x (first_last_opt).

  python -m scibench.pucker.catalog_jobs      -> runs/jobs_catalog.json
"""

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GRID = (-0.02, 0.0, 0.02)
MECHS = ("flip", "hop_zz", "hop_x")  # flip and hop_zz first: zigzag diffusion
TAG = {(0.0, 0.0): "e0", (0.0, 0.02): "zz2", (0.02, 0.0): "ac2"}


def tag(ea, ez):
    return TAG.get((ea, ez)) or f"a{round(ea * 100):+d}z{round(ez * 100):+d}"


def main():
    R = {}
    for l in open(os.path.join(ROOT, "runs", "neb.jsonl")):
        r = json.loads(l)
        if r.get("ok") and r["id"].startswith("neb/"):
            R[r["id"]] = r["result"]
    jobs = []
    base_cell = json.load(open(os.path.join(ROOT, "runs", "jobs_neb_ok32.json")))[0]["kwargs"]["cell"]
    for mech in MECHS:
        e0 = R[f"neb/e0/{mech}"]
        assert e0["converged"]
        for ea in GRID:
            for ez in GRID:
                jid = f"neb/{tag(ea, ez)}/{mech}"
                if R.get(jid, {}).get("converged"):
                    continue
                f = (1 + ea, 1 + ez, 1.0)
                cell = [[base_cell[i][j] * f[j] for j in range(3)] for i in range(3)]
                imgs = [[[p[0] * f[0], p[1] * f[1], p[2]] for p in im] for im in e0["images"]]
                jobs.append(
                    {
                        "id": jid,
                        "fn": "scibench.pucker.dft_defects:job_neb",
                        "cpu": 32,
                        "strain": [ea, ez],
                        "mech": mech,
                        "kwargs": {
                            "images": imgs,
                            "cell": cell,
                            "kpts": [0, 0],
                            "np_": 30,
                            "ni": 5,
                            "first_last_opt": True,
                        },
                    }
                )
    json.dump(jobs, open(os.path.join(ROOT, "runs", "jobs_catalog.json"), "w"))
    print(len(jobs), [j["id"] for j in jobs])


if __name__ == "__main__":
    main()
