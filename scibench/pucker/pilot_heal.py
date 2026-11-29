"""Heal pilot (docs/pucker-next-pilot-prereg.md): does SV + interstitial recombination always beat
the interstitial walking away? Zero strain, 4 x 6 B cell, Gamma, the B recipe (dft_defects).

Stage 1: relax three Frenkel-pair starts (relaxed SV(5|9) plus one P below the lower sublayer near
the vacancy, along zigzag). Stage 2: CI-NEB recombination (bound pair -> pristine) and CI-NEB escape
(the interstitial one zigzag period further away; endpoint relaxed inside neb.x).

  python -m scibench.pucker.pilot_heal build1     -> runs/jobs_pilot_heal1.json
  python -m scibench.pucker.pilot_heal build2     -> runs/jobs_pilot_heal2.json
  python -m scibench.pucker.pilot_heal report     -> runs/pilot_heal.json
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
B_ZZ = 3.3035186187421894  # zigzag period of the pinned cell (A)
DZ = 2.0  # A below the lower sublayer
STARTS = {"F0": (0.0, B_ZZ), "F1": (0.75, B_ZZ / 2), "F2": (-0.75, B_ZZ / 2)}
KILL_EV = 0.20  # registered: kill if E_escape - E_recomb >= 0.20 eV
# Addendum B (registered before these run): Babar Fig. 5(b) has P_I in-plane inside the 9-ring, which
# our F starts (adatoms 2 A below the layer) never sampled. I1/I2: in-plane P_I near the vacant site;
# A1: P_A at the armchair-valley bridge on the vacancy face nearest the site (Babar: P_A binds at the
# bridge connecting two armchair edges, 2.19 A from the surface); A2: the same bridge on the far face.
PA_H = 1.63  # bridge height giving ~2.25 A bonds across a 3.1 A valley
SUPERSEDE_EV = 0.10  # a new pair replaces F1 for the kill test if lower by >= this
BABAR_FP = 1.56


def _load(path):
    R = {}
    if os.path.exists(path):
        for l in open(path):
            r = json.loads(l)
            if r.get("ok"):
                R[r["id"]] = r["result"]
    return R


def _geo():
    from ase import Atoms

    from . import defects

    G = _load(os.path.join(ROOT, "runs", "def_g.jsonl"))
    pr = Atoms("P96", positions=G["g/pristine/4x6"]["positions"], cell=G["g/pristine/4x6"]["cell"], pbc=True)
    sv = G["g/sv/4x6/x0"]
    site = defects.central_site(pr)
    keep = [i for i in range(len(pr)) if i != site]
    return pr, site, keep, sv


def build1():
    pr, site, keep, sv = _geo()
    vac = pr.positions[site]
    zlow = pr.positions[:, 2].min()
    J = []
    for tag, (dx, dy) in STARTS.items():
        pi = [vac[0] + dx, vac[1] + dy, zlow - DZ]
        J.append(
            {
                "id": f"heal/frenkel/{tag}",
                "fn": "scibench.pucker.dft_defects:job_relax",
                "cpu": 16,
                "kwargs": {
                    "positions": sv["positions"] + [pi],
                    "cell": sv["cell"],
                    "kpts": [0, 0],
                    "spin": False,
                    "np_": 16,
                    "tag": tag,
                },
            }
        )
    json.dump(J, open(os.path.join(ROOT, "runs", "jobs_pilot_heal1.json"), "w"))
    print(len(J), "jobs; vacancy site", site, "at", np.round(vac, 3).tolist())


def build1b():
    from . import defects

    pr, site, keep, sv = _geo()
    vac = pr.positions[site]
    sl = defects.sublayer(pr)
    a = np.array(sv["positions"])
    dang = [keep.index(n) for n in defects.neighbours(pr)[site]]
    D = np.linalg.norm(a[:, None] - a[None], axis=-1)
    cn = ((D < 2.6) & (D > 0)).sum(1)
    j = [k for k in dang if cn[k] == 2][0]
    u = a[j] - vac
    u[2] = 0
    u /= np.linalg.norm(u)
    starts = {"I1": vac + 0.6 * u, "I2": vac + np.array([0, 0.8 * np.sign(u[1]), 0])}
    z = pr.positions[:, 2]
    for tag, face in (("A1", sl[site]), ("A2", 1 - sl[site])):
        idx = [i for i in range(96) if sl[i] == face and i != site]
        best = None
        for p in idx:
            for q in idx:
                d = pr.get_distance(p, q, mic=True, vector=True)
                if q > p and 2.8 < abs(d[0]) < 3.6 and abs(abs(d[1]) - B_ZZ / 2) < 0.2:  # across the valley
                    m = pr.positions[p] + d / 2
                    r = np.linalg.norm((m - vac)[:2])
                    if best is None or r < best[0]:
                        best = (r, m)
        m = best[1].copy()
        m[2] = (z.min() - PA_H) if face == sl[site] else (z.max() + PA_H)
        starts[tag] = m
    J = []
    for tag, pi in starts.items():
        J.append(
            {
                "id": f"heal/frenkel/{tag}",
                "fn": "scibench.pucker.dft_defects:job_relax",
                "cpu": 16,
                "kwargs": {
                    "positions": sv["positions"] + [pi.tolist()],
                    "cell": sv["cell"],
                    "kpts": [0, 0],
                    "spin": False,
                    "np_": 16,
                    "tag": tag,
                },
            }
        )
        print(tag, "offset from site", np.round(pi - vac, 2).tolist())
    json.dump(J, open(os.path.join(ROOT, "runs", "jobs_pilot_heal1b.json"), "w"))


def _bound(r, EP):
    """Addendum B rule: a Frenkel pair is any relaxed start that is not pristine (Ef > 0.30 eV and some
    atom not three-fold). Replaces the 1.0 A distance rule, which would reject Babar's in-plane P_I."""
    c = (r.get("class") or {}).get("coordination", {})
    return r["etot_eV"] - 96 * EP > 0.30 and any(k != "3" for k in c)


def _frenkel_state(r, pr, site):
    """Distance of the extra atom (last) from the vacancy site, in-plane minimum image."""
    from ase import Atoms

    a = Atoms("P96", positions=r["positions"], cell=r["cell"], pbc=[True, True, False])
    d = a.positions[-1] - pr.positions[site]
    frac = np.linalg.solve(a.cell.array.T, d)
    frac[:2] -= np.round(frac[:2])
    d = frac @ a.cell.array
    return float(np.linalg.norm(d)), d.tolist()


def build2():
    from ase import Atoms

    from .neb_jobs import idpp

    pr, site, keep, sv = _geo()
    R = _load(os.path.join(ROOT, "runs", "pilot_heal1.jsonl"))
    EP = _load(os.path.join(ROOT, "runs", "def_g.jsonl"))["g/pristine/4x6"]["etot_eV"] / 96
    bound = {}
    for k, r in R.items():
        dist, d = _frenkel_state(r, pr, site)
        print(k, round(r["etot_eV"], 4), "dist from site", round(dist, 2), r.get("class"))
        if _bound(r, EP):  # addendum B rule
            bound[k] = (r["etot_eV"], r, d)
    if not bound:
        print("every start recombined during relaxation: recombination barrierless at contact")
        json.dump([], open(os.path.join(ROOT, "runs", "jobs_pilot_heal2.json"), "w"))
        return
    k = min(bound, key=lambda x: bound[x][0])
    _, r, d = bound[k]
    A = Atoms("P96", positions=r["positions"], cell=r["cell"], pbc=True)
    P = pr[keep + [site]]  # pristine in the Frenkel ordering: the mover last
    P.set_cell(A.cell)
    sgn = 1.0 if d[1] >= 0 else -1.0
    E = A.copy()
    pos = E.positions
    pos[-1, 1] += sgn * B_ZZ
    E.set_positions(pos)
    jobs = []
    tag = k.split("/")[-1]
    for jid, end, flo in ((f"neb/heal/{tag}/recomb", P, False), (f"neb/heal/{tag}/escape", E, True)):
        imgs = idpp(A, end, 5)
        jobs.append(
            {
                "id": jid,
                "fn": "scibench.pucker.dft_defects:job_neb",
                "cpu": 32,
                "kwargs": {
                    "images": imgs,
                    "cell": A.cell.array.tolist(),
                    "kpts": [0, 0],
                    "np_": 30,
                    "ni": 5,
                    "first_last_opt": flo,
                    "wall_limit_s": 10200,
                },
            }
        )
    json.dump(jobs, open(os.path.join(ROOT, "runs", "jobs_pilot_heal2.json"), "w"))
    print("bound pair", k, "->", [j["id"] for j in jobs])


def report():
    pr, site, keep, sv = _geo()
    G = _load(os.path.join(ROOT, "runs", "def_g.jsonl"))
    EP = G["g/pristine/4x6"]["etot_eV"] / 96
    R1 = _load(os.path.join(ROOT, "runs", "pilot_heal1.jsonl"))
    R2 = _load(os.path.join(ROOT, "runs", "pilot_heal2.jsonl"))
    out = {"frenkel": {}, "neb": {}}
    for k, r in R1.items():
        dist, _ = _frenkel_state(r, pr, site)
        ef = r["etot_eV"] - 96 * EP
        out["frenkel"][k] = {
            "Ef_eV": round(ef, 4),
            "dist_A": round(dist, 3),
            "bound": _bound(r, EP),
            "minus_babar_1.56": round(ef - BABAR_FP, 4),
            "class": r.get("class"),
        }
    b = {k: v["Ef_eV"] for k, v in out["frenkel"].items() if v["bound"]}
    if b:
        low = min(b, key=b.get)
        f1 = b.get("heal/frenkel/F1")
        out["pair_for_kill_test"] = low if (f1 is None or b[low] <= f1 - SUPERSEDE_EV) else "heal/frenkel/F1"
    for k, r in R2.items():
        out["neb"][k] = {
            "barrier_fwd": r["barrier_fwd"],
            "barrier_bwd": r["barrier_bwd"],
            "converged": r["converged"],
            "n_iter": r["n_iter"],
            "wall_s": round(r["wall_s"]),
            "stopped": r.get("stopped"),
            "path_source": r.get("path_source"),
            "E_rel": r.get("E_rel"),
        }
    rec = [v for k, v in out["neb"].items() if k.endswith("/recomb")]
    esc = [v for k, v in out["neb"].items() if k.endswith("/escape")]
    if rec and esc and rec[0]["converged"] and esc[0]["converged"]:
        gap = esc[0]["barrier_fwd"] - rec[0]["barrier_fwd"]
        out["escape_minus_recomb_eV"] = round(gap, 4)
        out["kill_provisional"] = gap >= KILL_EV
        out["verdict"] = (
            "recombination wins by >= 0.20 eV: provisional kill, pending the vacancy-escape NEB"
            if gap >= KILL_EV
            else "race is open: escape within 0.20 eV of recombination (or lower)"
        )
    json.dump(out, open(os.path.join(ROOT, "runs", "pilot_heal.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"build1": build1, "build1b": build1b, "build2": build2, "report": report}[sys.argv[1]]()
