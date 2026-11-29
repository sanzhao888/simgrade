"""Domain gate: an instance counts only inside the regime the reproduction gate validated.

The regime per potential comes from lit/repro/<potential>.json (the boundaries we reproduced
against Olmsted, Foiles & Holm 2009): same potential, same boundary construction (grain B = grain
A rotated 180 deg about the normal, i.e. symmetric), Sigma no larger than the largest reproduced,
cell edges and atom count inside the reproduced range with 25% slack. If the boundary itself is in
the published set, the instance's truth must also sit at or below the published energy (within
the reproduction tolerance), which is a direct check of its oracle.
"""

from __future__ import annotations

import json
import os

import numpy as np

from .geometry import prim

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REPRO = os.path.join(ROOT, "lit", "repro")
# Anchor rule (lead, 2026-10-16): what we read in the source vs what we infer. See lit/PROVENANCE.md.
LIT_ATTRIBUTION = "Values read directly from Olmsted, Foiles & Holm 2009 Supplementary data 1 (lit/raw/olmsted2009_mmc1.txt): verified. Potential attribution (Ni column = Foiles-Hoyt 2006 EAM, Al column = Ercolessi-Adams 1994 EAM) and relaxation protocol: inferred, corroborated by our reproduction (23/24 Al, 22/24 Ni, median +0.25%/+0.04%; reports/gb-validation.md). Paper body not read: closed access, no open copy found 2026-10-16."
SLACK = 1.25


def regime(pid, general=False):
    """General boundaries are validated by their own reproduction record (<pid>_general.json)."""
    p = os.path.join(REPRO, f"{pid}{'_general' if general else ''}.json")
    if not os.path.exists(p):
        return None
    d = json.load(open(p))
    rows = d["rows"]
    full = os.path.join(REPRO, f"{pid}_general_full.json")
    full30 = os.path.join(REPRO, f"{pid}_general_30.json")
    basis = None
    if general and os.path.exists(full30):
        # registered 30-boundary re-measure (reports/gb-repro-general-30.md, a6d4383): the full search on all 30
        s30 = json.load(open(full30))["summary"]
        d = dict(d, summary=s30)
        basis = (
            f"{s30['agree']} of {s30['n']} Olmsted 2009 general boundaries agree with the full search "
            f"({'pass' if s30['pass'] else 'fail'}; reports/gb-repro-general-30.md)"
        )
    elif general and os.path.exists(full):
        # the general gate is judged on the full-search re-measure (7 screen misses + a seeded 7 of the
        # passes); the screen record still gives the reproduced Sigma, cell and size ranges
        sf = json.load(open(full))["summary"]
        d = dict(d, summary=sf)
        basis = (
            f"{sf['agree']} of {sf['n']} re-measured with the full search (510807f); "
            f"30-boundary re-measure registered a6d4383"
        )
    cells = np.array([r["cell"] for r in rows])
    return {
        "potential": pid,
        "validated": bool(d.get("summary", {}).get("pass")),
        "sigma_max": max(r["sigma"] for r in rows),
        "sigma_min": min(r["sigma"] for r in rows),
        "cell_min": float(cells.min()),
        "cell_max": float(cells.max()),
        "atoms_max": max(r["n_atoms"] for r in rows),
        "n_reproduced": len(rows),
        "boundaries": {(tuple(prim(r["normal"])), tuple(prim(r["xdir"]))): r for r in rows},
        "basis": basis,
    }


def published(spec):
    """Olmsted energy for this boundary if it is in the 2009 set (any equivalent in-plane axis)."""
    from .repro import COLUMN, olmsted, symmetric_180

    pid = spec["potential"].get("id")
    if pid not in COLUMN:
        return None
    energies, geo = olmsted()
    if spec.get("kind") == "general":
        idx = spec["olmsted_index"]
        return {"olmsted_index": idx, "lit_mJ_m2": energies[idx][COLUMN[pid] - 1]}
    n = tuple(prim(spec["plane"]))
    for idx, (g1, g2) in geo.items():
        if symmetric_180(g1, g2) and tuple(prim(g1[0])) == n:
            return {"olmsted_index": idx, "lit_mJ_m2": energies[idx][COLUMN[pid] - 1]}
    return None


def check(spec, gamma_oracle):
    pid = spec["potential"].get("id")
    reasons, ok = [], True
    general = spec.get("kind") == "general"
    R = regime(pid, general) if pid else None
    if R is None:
        return {
            "pass": False,
            "reasons": [
                f"potential {pid or spec['element'] + ' (Mishin)'} has no reproduction record"
                + (" for general boundaries" if general else "")
            ],
        }
    if not R["validated"]:
        ok = False
        reasons.append(f"{pid} did not pass the reproduction gate")
    else:
        reasons.append(
            f"{pid}: {R['basis']}"
            if R.get("basis")
            else f"{pid} reproduced {R['n_reproduced']} Olmsted 2009 {'general' if general else 'symmetric'} boundaries"
        )
    reasons.append(
        "general boundary (two independent grain orientations), the construction reproduced"
        if general
        else "symmetric boundary (grain B = A rotated 180 deg about the normal), the construction reproduced"
    )
    if spec["sigma"] > R["sigma_max"]:
        ok = False
        reasons.append(f"Sigma {spec['sigma']} above the largest reproduced ({R['sigma_max']})")
    else:
        reasons.append(f"Sigma {spec['sigma']} within reproduced range {R['sigma_min']}-{R['sigma_max']}")
    edges = (spec["Lx"], spec["Ly"])
    if max(edges) > SLACK * R["cell_max"] or min(edges) < R["cell_min"] / SLACK:
        ok = False
        reasons.append(
            f"cell {edges[0]:.1f} x {edges[1]:.1f} A outside reproduced {R['cell_min']:.1f}-{R['cell_max']:.1f} A (+-25%)"
        )
    else:
        reasons.append(
            f"cell {edges[0]:.1f} x {edges[1]:.1f} A inside reproduced {R['cell_min']:.1f}-{R['cell_max']:.1f} A"
        )
    if spec["n_reference"] > SLACK * R["atoms_max"]:
        ok = False
        reasons.append(f"{spec['n_reference']} atoms above reproduced max {R['atoms_max']} (+25%)")
    pub = published(spec)
    res = {"pass": ok, "reasons": reasons, "published": pub}
    if pub is not None:
        from .repro import TOL_ABS, TOL_REL

        tol = max(TOL_REL * pub["lit_mJ_m2"], TOL_ABS)
        res["lit_check"] = {
            "lit": pub["lit_mJ_m2"],
            "ours": gamma_oracle,
            "tol": tol,
            "pass": gamma_oracle <= pub["lit_mJ_m2"] + tol,
            "attribution": LIT_ATTRIBUTION,
        }
        if not res["lit_check"]["pass"]:
            res["pass"] = False
            reasons.append(
                f"oracle {gamma_oracle:.1f} above the published {pub['lit_mJ_m2']:.0f} mJ/m2 beyond tolerance"
            )
        else:
            reasons.append(
                f"boundary is Olmsted #{pub['olmsted_index']}: oracle {gamma_oracle:.1f} vs published {pub['lit_mJ_m2']:.0f}"
            )
    return res
