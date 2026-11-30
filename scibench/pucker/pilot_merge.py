"""Merge (capture) barriers for the fab capture rule (lit/pucker/fab_capture_prereg.json, 372391d).
Zero strain, B cell (4 x 6, pristine relaxed g/pristine/4x6), B recipe (dft_defects).

fab/sim.py lattice: a vacancy's zigzag hop is hop_zz (an in-sublayer chain neighbour jumps in), its
armchair hop is hop_x then hop_ac alternately; capture fires when a walker lands next to another
vacancy. With the central vacancy V = 60:
  zz  pair {60, 56}: one atom (35) apart on the lower zigzag chain. Merge: 35 jumps into 56, giving
      {60, 35} = the in-plane DV(5|8|5), relaxed as g/dv3/4x6/0.
  ac  pair {60, 85}: one lattice site apart along armchair (60 -hop_x- 61 -hop_ac- 85). Merge: 61
      jumps into 85 (an across-valley hop), giving {60, 61} = the cross-sublayer DV, relaxed as
      g/dv2/4x6/x0 (0.92 eV above the in-plane DV).
  dv  supplementary, not part of the rule: cross-sublayer DV -> in-plane DV, run only if the billed
      total is below $35 after the other two.
Pair starts: each vacancy pre-reconstructed toward 5|9 (cross-sublayer neighbour pulled toward an
in-sublayer neighbour, opposite sides for the two vacancies). End states keep the pair's atom
ordering, the mover placed on its new site. Barrier = max image energy - relaxed pair energy.

Babar & Kabir's 0.68 eV starts from their SV(5|9)+SV(9|5) state (0.96 eV above the DV, Fig. 4b: two
9-rings sharing a bond, merging by a bond rotation; exact geometry in their Supplemental Material,
not read). Neither pair here is shown to be that state: the comparison is not like-for-like.

  python -m scibench.pucker.pilot_merge build1|build2|report
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
V = 60
CASES = {
    "zz": {"X": 56, "mover": 35, "dv": ("neb.jsonl", "g/dv3/4x6/0", (60, 35))},
    "ac": {"X": 85, "mover": 61, "dv": ("def_g.jsonl", "g/dv2/4x6/x0", (60, 61))},
}
FAB_RULE_EV = 0.30
BAND_UB_EV = 0.25  # convergence_reading in fab_capture_prereg.json: unconverged band max < 0.25 -> barrierless
RELAX_FMAX = 0.0257  # forc_conv_thr 1e-3 Ry/Bohr in eV/A (QE checks every Cartesian component)


def _load(names):
    R = {}
    for p in names:
        p = os.path.join(ROOT, "runs", p)
        if os.path.exists(p):
            for l in open(p):
                r = json.loads(l)
                if r.get("ok"):
                    R[r["id"]] = r["result"]
    return R


def _pr():
    from ase import Atoms

    G = _load(["def_g.jsonl"])
    return Atoms("P96", positions=G["g/pristine/4x6"]["positions"], cell=G["g/pristine/4x6"]["cell"], pbc=True), G


def _pull(a, p, q, frac=0.30):
    d = a.get_distance(p, q, mic=True, vector=True)
    pos = a.positions.copy()
    pos[p] += frac / 2 * d
    pos[q] -= frac / 2 * d
    a.set_positions(pos)


def build1():
    from . import defects

    pr, _ = _pr()
    nb, sl = defects.neighbours(pr), defects.sublayer(pr)
    J = []
    for case, c in CASES.items():
        X = c["X"]
        rem = (V, X)
        a = pr.copy()
        pulls = []
        for k, s in enumerate(rem):
            left = [n for n in nb[s] if n not in rem]
            cross = [n for n in left if sl[n] != sl[s]]
            intra = sorted(n for n in left if sl[n] == sl[s] and n != c["mover"]) or sorted(
                n for n in left if sl[n] == sl[s]
            )
            if cross and intra:
                tgt = intra[-1] if k else intra[0]
                if all(cross[0] not in pq and tgt not in pq for pq in pulls):
                    pulls.append((cross[0], tgt))
        for p, q in pulls:
            _pull(a, p, q)
        keep = [i for i in range(96) if i not in rem]
        J.append(
            {
                "id": f"merge/pair/{case}",
                "fn": "scibench.pucker.dft_defects:job_relax",
                "cpu": 16,
                "kwargs": {
                    "positions": a.positions[keep].tolist(),
                    "cell": pr.cell.array.tolist(),
                    "kpts": [0, 0],
                    "spin": False,
                    "np_": 16,
                    "tag": json.dumps({"removed": list(rem), "pulls": pulls}),
                },
            }
        )
        print(case, "removed", rem, "pulls", pulls)
    json.dump(J, open(os.path.join(ROOT, "runs", "jobs_pilot_merge1.json"), "w"))


def _end(case, pair_res):
    """DV end state in the pair's atom ordering: every atom on its own DV position, the mover on X."""
    from ase import Atoms

    c = CASES[case]
    X, mover = c["X"], c["mover"]
    src, did, rem_dv = c["dv"]
    dv = _load([src])[did]
    keep_dv = [i for i in range(96) if i not in rem_dv]
    pos_dv = {orig: np.array(p) for orig, p in zip(keep_dv, dv["positions"])}
    keep_pair = [i for i in range(96) if i not in (V, X)]
    pr, _ = _pr()
    out = []
    for i in keep_pair:
        if i == mover:
            # the DV run has no atom on site X; take X's pristine site, relaxed with the DV's local shift
            out.append(pr.positions[X])
        else:
            out.append(pos_dv[i])
    a = Atoms("P94", positions=pair_res["positions"], cell=pair_res["cell"], pbc=True)
    b = Atoms("P94", positions=np.array(out), cell=pair_res["cell"], pbc=True)
    return a, b, dv


def build2():
    from .neb_jobs import idpp

    R = _load(["pilot_merge1.jsonl"])
    J = []
    for case in CASES:
        r = R.get(f"merge/pair/{case}")
        if r is None:
            print(case, "pair not relaxed; skipped")
            continue
        a, b, dv = _end(case, r)
        imgs = idpp(a, b, 5)
        # end state relaxed inside neb.x (first_last_opt): the mover's site X starts unrelaxed
        J.append(
            {
                "id": f"neb/merge/{case}",
                "fn": "scibench.pucker.dft_defects:job_neb",
                "cpu": 32,
                "kwargs": {
                    "images": imgs,
                    "cell": a.cell.array.tolist(),
                    "kpts": [0, 0],
                    "np_": 30,
                    "ni": 5,
                    "first_last_opt": True,
                },
            }
        )
        print(case, "pair E - DV E (DV from catalog run):", round(r["etot_eV"] - dv["etot_eV"], 3), r.get("class"))
    json.dump(J, open(os.path.join(ROOT, "runs", "jobs_pilot_merge2.json"), "w"))


def forces():
    """Single-point SCF forces (and energies) on the first, last and highest image of each landed merge NEB:
    the endpoint check and residual top-of-band force the convergence reading needs (neb.x's own error table
    is not returned). Writes runs/jobs_pilot_merge_f.json; ids merge/f/<case>/<img>."""
    R = _load(["pilot_merge2.jsonl"])
    only = [c for c in os.environ.get("MERGE_CASES", "").split(",") if c] or list(CASES)
    relax_last = os.environ.get("RELAX_LAST") == "1"  # lead: relax the DV end on its own to 0.0257 eV/A
    J = []
    for case in only:
        n = R.get(f"neb/merge/{case}")
        if not n or not n.get("images"):
            continue
        E = n["E_rel"] or []
        top = int(np.argmax(E)) if E else None
        last = len(n["images"]) - 1
        for tag, i in (("first", 0), ("last", last), ("top", top)):
            if i is None:
                continue
            calc = "relax" if (relax_last and tag == "last") else "scf"
            J.append(
                {
                    "id": f"merge/f/{case}/{tag}" + ("_relaxed" if calc == "relax" else ""),
                    "fn": "scibench.pucker.dft_defects:relax",
                    "cpu": 16,
                    "kwargs": {
                        "positions": n["images"][i],
                        "cell": _load(["pilot_merge1.jsonl"])[f"merge/pair/{case}"]["cell"],
                        "kpts": [0, 0],
                        "np_": 16,
                        "calc": calc,
                    },
                }
            )
        print(case, "images", last + 1, "top image", top)
    json.dump(J, open(os.path.join(ROOT, "runs", "jobs_pilot_merge_f.json"), "w"))


def _reading(conv, barrier, f_ends):
    """fab_capture_prereg.json convergence_reading (registered ~11:25Z before either result)."""
    if conv:
        return "activated (converged CI >= 0.30)" if barrier >= FAB_RULE_EV else "barrierless (converged CI < 0.30)"
    if barrier < BAND_UB_EV:
        if f_ends is None:
            return "pending endpoint force check"
        if max(f_ends) < RELAX_FMAX:
            return "barrierless (unconverged band max < 0.25, endpoints verified minima)"
        return "unsettled (band max < 0.25 but an endpoint is not a verified minimum)"
    return "unsettled (unconverged, band max >= 0.25): hold stays"


def report():
    pr, G = _pr()
    EP = G["g/pristine/4x6"]["etot_eV"] / 96
    sv = G["g/sv/4x6/x0"]["etot_eV"] - 95 * EP
    R = _load(["pilot_merge1.jsonl", "pilot_merge2.jsonl", "pilot_merge_f.jsonl"])
    out = {"Ef_SV_gamma": round(sv, 4), "two_isolated_SV": round(2 * sv, 4)}
    for case, c in CASES.items():
        o = {}
        src, did, _ = c["dv"]
        dv = _load([src])[did]
        o["DV_Ef"] = round(dv["etot_eV"] - 94 * EP, 4)
        o["DV_vs_2SV"] = round(o["DV_Ef"] - 2 * sv, 4)
        p = R.get(f"merge/pair/{case}")
        if p:
            o["pair_Ef"] = round(p["etot_eV"] - 94 * EP, 4)
            o["pair_vs_2SV"] = round(o["pair_Ef"] - 2 * sv, 4)
            o["pair_class"] = p.get("class")
        n = R.get(f"neb/merge/{case}")
        if n:
            o["neb"] = {
                k: n.get(k)
                for k in ("barrier_fwd", "barrier_bwd", "converged", "n_iter", "E_rel", "stopped", "path_source")
            }
            o["neb"]["wall_s"] = round(n["wall_s"])
            F = {t: R.get(f"merge/f/{case}/{t}") for t in ("first", "last", "top")}
            rl = R.get(f"merge/f/{case}/last_relaxed")
            if rl:
                from ase import Atoms

                from . import defects

                cls = defects.classify(
                    Atoms("P94", positions=rl["positions"], cell=rl["cell"], pbc=[True, True, False])
                )
                o["last_relaxed"] = {
                    "fmax_eV_A": round(rl["fmax_eV_A"], 4),
                    "E_minus_pair_eV": round(rl["etot_eV"] - p["etot_eV"], 4) if p else None,
                    "E_minus_catalog_DV_eV": round(rl["etot_eV"] - dv["etot_eV"], 4),
                    "class": cls,
                }
                F["last"] = rl
            o["forces_eV_A"] = {t: (round(f["fmax_eV_A"], 4) if f else None) for t, f in F.items()}
            if n["E_rel"] and p:
                # barrier per the registered rule: max image energy minus the relaxed pair energy. E_rel is
                # relative to the first image (re-relaxed by first_last_opt); its absolute energy comes from the
                # single point on it when present, else the first image is taken as the relaxed pair.
                e0 = F["first"]["etot_eV"] if F["first"] else p["etot_eV"]
                o["first_image_minus_pair_eV"] = round(e0 - p["etot_eV"], 4)
                o["barrier_rule"] = round(e0 + max(n["E_rel"]) - p["etot_eV"], 4)
                if F["top"]:
                    o["top_image_scf_minus_pair_eV"] = round(F["top"]["etot_eV"] - p["etot_eV"], 4)
                if rl:
                    o["last_relaxed"]["E_minus_band_last_eV"] = round(rl["etot_eV"] - (e0 + n["E_rel"][-1]), 4)
                ends = [F["first"]["fmax_eV_A"], F["last"]["fmax_eV_A"]] if F["first"] and F["last"] else None
                o["fab_reading"] = _reading(bool(n["converged"]), o["barrier_rule"], ends)
        out[case] = o
    out["babar_kabir"] = {
        "pair_above_DV": 0.96,
        "barrier": 0.68,
        "reverse": 1.64,
        "note": "different starting pair; not like-for-like",
    }
    json.dump(out, open(os.path.join(ROOT, "runs", "pilot_merge.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"build1": build1, "build2": build2, "forces": forces, "report": report}[sys.argv[1]]()
