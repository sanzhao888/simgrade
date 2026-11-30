"""Score the reproduction runs against lit/pucker/repro_targets.json (sub-family A).

python -m scibench.pucker.repro_score runs/vc.jsonl runs/repro_a.jsonl > lit/pucker/repro_a.json
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EVA2_NM = 16.021766  # eV/A^2 -> N/m
TARGETS = os.path.join(ROOT, "lit", "pucker", "repro_targets.json")


def load(paths):
    R = {}
    for p in paths:
        for line in open(p):
            r = json.loads(line)
            if r.get("ok"):
                R[r["id"]] = r["result"]
    return R


def ours(R):
    vc = R["vc/pinned"]
    q = {
        "a_zz": vc["b"],
        "b_ac": vc["a"],
        "r_intra": vc["geometry"]["r_intra"],
        "r_inter": vc["geometry"]["r_inter"],
        "alpha": vc["geometry"]["alpha_deg"],
        "beta": vc["geometry"]["beta_deg"],
    }
    e0 = R.get("repro/full/e0")
    if e0:
        q.update(
            {
                "gap0": e0["gap_eV"],
                "me_ac": e0["me_ac"],
                "me_zz": e0["me_zz"],
                "mh_ac": e0["mh_ac"],
                "mh_zz": e0["mh_zz"],
                "vbm_vac": e0["vbm_vac_eV"],
                "cbm_vac": e0["cbm_vac_eV"],
            }
        )
        E0, A0 = e0["etot_eV"], e0["area0_A2"]

        def fit(name, sym=True):
            xs, ys = [0.0], [0.0]
            for h in (0.005, 0.01):
                for tag, sgn in ((name, 1), (name + "m", -1)):
                    k = f"repro/stiff/{tag}/{h}"
                    if k in R:
                        xs.append(sgn * h)
                        ys.append((R[k]["etot_eV"] - E0) / A0)
            if len(xs) < 3:
                return None
            if name == "sh":  # U = 2 C66 exy^2, even in exy by mirror symmetry
                xs, ys = np.array(xs), np.array(ys)
                return float(np.sum(ys * xs**2) / np.sum(xs**4) / 2 * EVA2_NM)
            c = np.polyfit(xs, ys, 2)
            return float(2 * c[0] * EVA2_NM)

        C11, C22, Cbi, C66 = fit("ac"), fit("zz"), fit("bi"), fit("sh")
        if None not in (C11, C22, Cbi):
            C12 = (Cbi - C11 - C22) / 2
            q.update(
                {
                    "C11_ac": C11,
                    "C22_zz": C22,
                    "C12": C12,
                    "C66": C66,
                    "Y_zz": C22 - C12**2 / C11,
                    "Y_ac": C11 - C12**2 / C22,
                    "nu_zz": C12 / C11,
                    "nu_ac": C12 / C22,
                }
            )
    for e, tid in ((0.04, "gap_bi+4"), (-0.04, "gap_bi-4"), (0.055, "gap_bi+5.5")):
        k = f"repro/biax/{e}"
        if k in R:
            q[tid] = R[k]["gap_eV"]
    for axis in ("zz", "ac"):
        scan = sorted(
            ((v["strain"], v) for k, v in R.items() if k.startswith(f"repro/uni/{axis}/")), key=lambda t: t[0]
        )
        if not scan:
            continue
        d = {round(s, 4): v for s, v in scan}
        if axis == "zz":
            for st, tid in ((0.04, "gap_zz+4"), (0.12, "gap_zz+12"), (-0.10, "gap_zz-10")):
                if round(st, 4) in d:
                    q[tid] = d[round(st, 4)]["gap_eV"]
        q[f"scan_{axis}"] = [(s, v["gap_eV"], v["indirect_by_eV"] * 1000, v.get("eps_other")) for s, v in scan]
        thr = 10.0 / 1000
        pos = [s for s, v in scan if s > 0]
        neg = [s for s, v in scan if s < 0]
        for side, lst, tid in (
            ("tens", sorted(pos), f"trans_{axis}_tens"),
            ("comp", sorted(neg, reverse=True), f"trans_{axis}_comp"),
        ):
            prev = 0.0
            for s in lst:
                if d[round(s, 4)]["indirect_by_eV"] > thr:
                    q[tid] = 100 * (s + prev) / 2
                    break
                prev = s
    return q


def score(q, part="A"):
    T = json.load(open(TARGETS))[part]
    rows = []
    for t in T:
        v = q.get(t["id"])
        tol = t.get("tol_abs", (t.get("tol_rel") or 0) * abs(t["value"]))
        row = {
            "id": t["id"],
            "q": t["q"],
            "lit": t["value"],
            "ours": v,
            "tol": tol,
            "primary": t["primary"],
            "src": t["src"],
        }
        if v is not None:
            row["err"] = v - t["value"]
            row["pass"] = abs(v - t["value"]) <= tol
            row["n_tol"] = abs(v - t["value"]) / tol if tol else None
        rows.append(row)
    prim = [r for r in rows if r["primary"] and "pass" in r]
    summary = {
        "n_primary_run": len(prim),
        "n_primary_total": sum(r["primary"] for r in rows),
        "n_primary_pass": sum(r["pass"] for r in prim),
        "worst_primary_n_tol": max((r["n_tol"] for r in prim), default=None),
    }
    summary["pass"] = (
        summary["n_primary_run"] == summary["n_primary_total"]
        and summary["n_primary_pass"] >= 0.8 * summary["n_primary_total"]
        and (summary["worst_primary_n_tol"] or 0) <= 3
    )
    return rows, summary


if __name__ == "__main__":
    R = load(sys.argv[1:])
    q = ours(R)
    rows, summ = score(q)
    print(
        json.dumps(
            {
                "ours": {k: v for k, v in q.items() if not k.startswith("scan_")},
                "scans": {k: v for k, v in q.items() if k.startswith("scan_")},
                "rows": rows,
                "summary": summ,
            },
            indent=1,
        )
    )
