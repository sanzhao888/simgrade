"""Markdown tables for docs/pucker-design.md from the run artefacts.

python -m scibench.pucker.report repro|gpaw|instances|ladder
"""

import json
import os
import sys

from .catalog import REFS, ROOT

RUNS = os.path.join(ROOT, "runs")
CARDS = os.path.join(ROOT, "reports", "cards")


def repro():
    d = json.load(open(os.path.join(ROOT, "lit", "pucker", "repro_a.json")))
    print("| target | published | ours | tolerance | within | source |")
    print("|---|---|---|---|---|---|")
    for r in d["rows"]:
        if r["ours"] is None:
            continue
        tag = "" if r["primary"] else " (secondary)"
        print(
            f"| {r['q']}{tag} | {r['lit']} | {r['ours']:.4g} | ±{r['tol']:.3g} | {'yes' if r['pass'] else '**no**'} | {r['src']} |"
        )
    s = d["summary"]
    print(
        f"\n{s['n_primary_pass']} of {s['n_primary_total']} primary targets inside tolerance; worst primary miss "
        f"{s['worst_primary_n_tol']:.2f}× its tolerance. Rule (pre-registered): ≥ 80 % inside, none beyond 3×. "
        f"{'Passes.' if s['pass'] else 'Fails.'}"
    )


def gpaw():
    rows = json.load(open(os.path.join(RUNS, "gpaw_vs_qe.json")))
    print(
        "| strain (exx, eyy, exy) | gap QE | gap GPAW | Δgap (meV) | Δ(gap − gap₀) (meV) | indirect by QE / GPAW (meV) | U QE | U GPAW (meV/Å²) |"
    )
    print("|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(
            f"| {tuple(r['eps'])} | {r['gap_qe']:.4f} | {r['gap_gpaw']:.4f} | {1000 * r['d_gap']:+.1f} | {1000 * r.get('dgap_rel', 0):+.1f} | "
            f"{1000 * r['ind_qe']:.0f} / {1000 * r['ind_gpaw']:.0f} | {r.get('U_qe', 0):.3f} | {r.get('U_gpaw', 0):.3f} |"
        )


def instances():
    print("| instance | objective | box | baseline | oracle | gap | probe | gates |")
    print("|---|---|---|---|---|---|---|---|")
    for iid in sorted(os.listdir(REFS)):
        cp = os.path.join(CARDS, f"{iid}.json")
        if not os.path.exists(cp):
            continue
        c = json.load(open(cp))
        g = c["gates"]
        ref = c["reference"]
        box = "full" if c["box"]["exx"][1] > 0.05 else "exx ≤ 0.02"
        probe = g.get("discoverability", {}).get("probe_reward")
        status = (
            "kept"
            if c["survived"]
            else (
                "dropped: " + ", ".join(c["drop_reasons"])
                if c["drop_reasons"]
                else "pending: " + ", ".join(c["pending"])
            )
        )
        print(
            f"| `{iid}` | {c['objective']} {c['params']} | {box} | {ref['baseline']:.4g} | {ref['oracle']:.4g} | "
            f"{g['gap']['value']:.4g} | {'-' if probe is None else f'{probe:.2f}'} | {status} |"
        )


def ladder():
    rows = json.load(open(os.path.join(RUNS, "ladder_table.json")))
    rungs = ("zero", "gamma_unrelaxed", "textbook_1pct", "probe", "probe2")
    print("| instance | " + " | ".join(rungs) + " |")
    print("|---|" + "---|" * len(rungs))
    for r in rows:
        print(f"| `{r['id']}` | " + " | ".join("-" if r.get(k) is None else f"{r[k]:.2f}" for k in rungs) + " |")


if __name__ == "__main__":
    {"repro": repro, "gpaw": gpaw, "instances": instances, "ladder": ladder}[sys.argv[1]]()
