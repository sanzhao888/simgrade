"""Reproduction gate: our potential + energy definition + search against published GB energies.

Source: D. L. Olmsted, S. M. Foiles, E. A. Holm, Acta Mater. 57, 3694 (2009), supplementary
files mmc1.txt (energies, Ni with Foiles-Hoyt 2006 EAM, Al with Ercolessi-Adams 1994) and
mmc2.txt (grain orientations), copied unmodified into lit/raw/.

Only boundaries our generator builds exactly are used: grain 2 is grain 1 rotated 180 deg
about the boundary normal (all symmetric tilt boundaries are of this kind).

  python -m scibench.gb.repro list
  python -m scibench.gb.repro run --pot Ni_FoilesHoyt06 [--n 20]

Pre-registered tolerance (fixed before the first run):
  a boundary AGREES if |ours - lit| <= max(2% of lit, 10 mJ/m^2);
  BELOW if ours is lower than that (we found a lower state);
  ABOVE if higher (we missed their state: our search or definition falls short).
  A potential PASSES if >= 80% of boundaries agree, none is ABOVE by more than 5%,
  and the median signed relative error is within +-1% (no systematic offset).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

import numpy as np

from . import catalog, potentials
from .geometry import prim
from .search import alternative, baseline, oracle
from .verify import verify_arrays

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "lit", "raw")
OUT = os.path.join(ROOT, "lit", "repro")
COLUMN = {"Ni_FoilesHoyt06": 1, "Al_ErcolessiAdams94": 2}
TOL_REL, TOL_ABS = 0.02, 10.0
PASS_AGREE, ABOVE_MAX, MEDIAN_MAX = 0.80, 0.05, 0.01


def olmsted():
    energies = {}
    for line in open(os.path.join(RAW, "olmsted2009_mmc1.txt")):
        f = line.split()
        if len(f) == 3 and f[0].isdigit():
            energies[int(f[0])] = (float(f[1]) * 1000, float(f[2]) * 1000)
    txt = open(os.path.join(RAW, "olmsted2009_mmc2.txt")).read()
    parts = re.split(r"\n\s*GB_index: (\d+)\n", "\n" + txt)
    geo = {}
    for i in range(1, len(parts) - 1, 2):
        idx = int(parts[i])
        rows = [r.split() for r in parts[i + 1].strip().splitlines()[:3]]
        if idx in geo or any(len(r) != 6 for r in rows):
            continue
        geo[idx] = ([list(map(int, r[:3])) for r in rows], [list(map(int, r[3:])) for r in rows])
    return energies, geo


def symmetric_180(g1, g2):
    """True if grain 2 = grain 1 rotated 180 deg about the normal (row 0)."""
    a = [np.array(prim(r)) for r in g1]
    b = [np.array(prim(r)) for r in g2]
    return np.array_equal(a[0], b[0]) and np.array_equal(a[1], -b[1]) and np.array_equal(a[2], -b[2])


def candidates(pid, max_atoms=1600):
    energies, geo = olmsted()
    el = potentials.POTENTIALS[pid]["element"]
    out = []
    for idx, (g1, g2) in sorted(geo.items()):
        if not symmetric_180(g1, g2):
            continue
        normal, xdir = prim(g1[0]), prim(g1[1])
        try:
            spec = catalog.spec_for(el, xdir, normal, "S", 0, pid)
        except Exception:
            continue
        if spec["n_reference"] > max_atoms:
            continue
        out.append(
            {
                "olmsted_index": idx,
                "normal": list(normal),
                "xdir": list(xdir),
                "sigma": spec["sigma"],
                "misorientation_deg": spec["misorientation_deg"],
                "n_atoms": spec["n_reference"],
                "cell": [spec["Lx"], spec["Ly"]],
                "lit_mJ_m2": energies[idx][COLUMN[pid] - 1],
                "id": spec["id"],
            }
        )
    return out


def pick(cands, n, seed=0):
    """Stratified subset: spread over sigma, keep order deterministic."""
    if len(cands) <= n:
        return cands
    cands = sorted(cands, key=lambda c: (c["sigma"], c["olmsted_index"]))
    idx = np.linspace(0, len(cands) - 1, n).round().astype(int)
    return [cands[i] for i in sorted(set(idx.tolist()))]


def judge(ours, lit):
    tol = max(TOL_REL * lit, TOL_ABS)
    if abs(ours - lit) <= tol:
        return "agree"
    return "below" if ours < lit else "above"


def run(pid, n, log):
    from ..events import log_event

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"{pid}.json")
    done = json.load(open(path)) if os.path.exists(path) else {"potential": pid, "rows": []}
    have = {r["olmsted_index"] for r in done["rows"]}
    el = potentials.POTENTIALS[pid]["element"]
    pot = potentials.path(pid)
    for c in pick(candidates(pid), n):
        if c["olmsted_index"] in have:
            continue
        spec = catalog.spec_for(el, c["xdir"], c["normal"], "S", 0, pid)
        t0 = time.time()
        b, _ = baseline(spec, pot, workers=8)
        gb = verify_arrays(spec, [el] * len(b[1]), b[1], b[2], None, pot)["gamma_mJ_m2"]
        a, _ = alternative(spec, pot, workers=8, wall_limit=90)
        best, oi = oracle(
            spec,
            pot,
            200,
            100,
            workers=8,
            extra=[
                {"gamma": a["gamma"], "pos": a["pos"], "groups": a["groups"]},
                {"gamma": gb, "pos": b[1], "groups": b[2]},
            ],
        )
        ours = min(best["gamma"], a["gamma"], gb)
        verdict = judge(ours, c["lit_mJ_m2"])
        row = dict(
            c,
            ours_mJ_m2=ours,
            baseline_mJ_m2=gb,
            rel_err=(ours - c["lit_mJ_m2"]) / c["lit_mJ_m2"],
            delta_n=int(len(best["pos"]) - spec["n_reference"]) if best["gamma"] <= ours else 0,
            verdict=verdict,
            wall_s=time.time() - t0,
            core_h=(time.time() - t0) * 8 / 3600,
        )
        done["rows"].append(row)
        json.dump(done, open(path, "w"), indent=1)
        log(
            f"REPRO {pid} #{c['olmsted_index']} {c['id']} lit {c['lit_mJ_m2']:.0f} ours {ours:.1f} "
            f"({row['rel_err']:+.3f}) {verdict}"
        )
        log_event(
            c["id"],
            "reproduce",
            "pass" if verdict != "above" else "fail",
            f"Olmsted #{c['olmsted_index']} ({el}, {pid}): ours {ours:.1f} vs published {c['lit_mJ_m2']:.0f} mJ/m2, {verdict}.",
            {
                "lit_value": c["lit_mJ_m2"],
                "our_value": ours,
                "rel_err": row["rel_err"],
                "sigma": c["sigma"],
                "wall_s": row["wall_s"],
                "core_h": row["core_h"],
            },
            flaw=None if verdict != "above" else "Our search did not reach the published state.",
        )
    return summarize(pid, done, log)


def summarize(pid, done, log=print):
    from ..events import log_event

    rows = done["rows"]
    v = [r["verdict"] for r in rows]
    rel = np.array([r["rel_err"] for r in rows])
    agree = v.count("agree") / len(v)
    worst_above = max([r["rel_err"] for r in rows if r["verdict"] == "above"] or [0.0])
    med = float(np.median(rel))
    ok = agree >= PASS_AGREE and worst_above <= ABOVE_MAX and abs(med) <= MEDIAN_MAX
    s = {
        "potential": pid,
        "n": len(rows),
        "agree": v.count("agree"),
        "below": v.count("below"),
        "above": v.count("above"),
        "agree_frac": agree,
        "median_rel_err": med,
        "mean_abs_rel_err": float(np.abs(rel).mean()),
        "worst_above": worst_above,
        "pass": ok,
    }
    done["summary"] = s
    json.dump(done, open(os.path.join(OUT, f"{pid}.json"), "w"), indent=1)
    log(f"REPRO SUMMARY {json.dumps(s)}")
    log_event(
        "*",
        "reproduce",
        "pass" if ok else "fail",
        f"{pid}: {s['agree']}/{s['n']} boundaries agree with Olmsted et al. 2009, median error {med:+.2%}.",
        {k: s[k] for k in ("n", "agree", "below", "above", "median_rel_err", "mean_abs_rel_err", "worst_above")},
        flaw=None if ok else "Pipeline does not reproduce the published energies within the stated tolerance.",
    )
    return s


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "run", "summary", "general"])
    ap.add_argument("--pot", default="Ni_FoilesHoyt06")
    ap.add_argument("--n", type=int, default=20)
    a = ap.parse_args(argv)
    log = lambda m: print(time.strftime("%H:%M:%S"), m, flush=True)
    if a.cmd == "list":
        cs = candidates(a.pot)
        print(len(cs), "buildable symmetric boundaries")
        for c in pick(cs, a.n):
            print(c["olmsted_index"], c["id"], c["n_atoms"], c["lit_mJ_m2"])
    elif a.cmd == "run":
        run(a.pot, a.n, log)
    elif a.cmd == "general":
        print(summarize_general(a.pot))
    else:
        summarize(a.pot, json.load(open(os.path.join(OUT, f"{a.pot}.json"))))


def summarize_general(pid):
    """Reproduction record for general boundaries, from the screen searches adopted into
    refs_screen/ (the same search the symmetric gate used). Writes lit/repro/<pid>_general.json."""
    from ..events import log_event

    energies, _ = olmsted()
    refs = os.path.join(ROOT, "refs_screen")
    rows = []
    for iid in sorted(os.listdir(refs)):
        sp = os.path.join(refs, iid, "spec.json")
        if not os.path.exists(sp):
            continue
        spec = json.load(open(sp))
        if spec.get("kind") != "general" or spec["potential"].get("id") != pid:
            continue
        s = json.load(open(os.path.join(refs, iid, "screen.json")))
        lit = energies[spec["olmsted_index"]][COLUMN[pid] - 1]
        ours = s["oracle"]
        v = judge(ours, lit)
        rows.append(
            {
                "olmsted_index": spec["olmsted_index"],
                "id": iid,
                "gb_type": spec["gb_type"],
                "sigma": spec["sigma"],
                "normal": spec["plane"],
                "xdir": spec["tilt_axis"],
                "n_atoms": spec["n_reference"],
                "cell": [spec["Lx"], spec["Ly"]],
                "lit_mJ_m2": lit,
                "ours_mJ_m2": ours,
                "baseline_mJ_m2": s["baseline"],
                "rel_err": (ours - lit) / lit,
                "verdict": v,
            }
        )
    if not rows:
        return None
    rel = np.array([r["rel_err"] for r in rows])
    agree = sum(r["verdict"] == "agree" for r in rows)
    above = [r for r in rows if r["verdict"] == "above"]
    summ = {
        "potential": pid,
        "kind": "general",
        "n": len(rows),
        "agree": agree,
        "below": sum(r["verdict"] == "below" for r in rows),
        "above": len(above),
        "agree_frac": agree / len(rows),
        "median_rel_err": float(np.median(rel)),
        "mean_abs_rel_err": float(np.mean(np.abs(rel))),
        "worst_above": float(max([r["rel_err"] for r in above] or [0.0])),
    }
    summ["pass"] = (
        summ["agree_frac"] >= PASS_AGREE
        and summ["worst_above"] <= ABOVE_MAX
        and abs(summ["median_rel_err"]) <= MEDIAN_MAX
    )
    os.makedirs(OUT, exist_ok=True)
    json.dump(
        {"potential": pid, "kind": "general", "rows": rows, "summary": summ},
        open(os.path.join(OUT, f"{pid}_general.json"), "w"),
        indent=1,
    )
    for r in rows:
        log_event(
            r["id"],
            "reproduce",
            "pass" if r["verdict"] != "above" else "fail",
            f"Olmsted #{r['olmsted_index']} ({r['gb_type']}): ours {r['ours_mJ_m2']:.1f} vs published "
            f"{r['lit_mJ_m2']:.0f} mJ/m2 ({r['rel_err']:+.1%}), {r['verdict']}.",
            {"lit_value": r["lit_mJ_m2"], "our_value": r["ours_mJ_m2"], "rel_err": r["rel_err"]},
        )
    log_event(
        "*",
        "reproduce",
        "pass" if summ["pass"] else "drop",
        f"{pid} general boundaries: {agree}/{len(rows)} agree, median error {summ['median_rel_err']:+.2%}, "
        f"worst above {summ['worst_above']:+.1%}: {'pass' if summ['pass'] else 'fail'}.",
        summ,
    )
    return summ


if __name__ == "__main__":
    sys.exit(main())
