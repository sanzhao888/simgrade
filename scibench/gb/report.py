"""Tables for reports/gb-pilot.md from the cards. Prints markdown.

  python -m scibench.gb.report
"""
from __future__ import annotations

import glob
import json
import os

from .gates import CARDS


def _cards():
    out = []
    for p in sorted(glob.glob(os.path.join(CARDS, "*.json"))):
        if not p.endswith(".tamper.json"):
            with open(p) as f:
                out.append(json.load(f))
    return out


def _miller(v):
    return "".join(f"-{abs(x)}" if x < 0 else str(x) for x in v)


def screen_table():
    root = os.path.join(os.path.dirname(CARDS), "..")
    rows = []
    for p in sorted(glob.glob(os.path.join(root, "refs_screen", "*", "screen.json"))):
        with open(p) as f:
            r = json.load(f)
        promoted = os.path.exists(os.path.join(root, "refs", r["id"], "search.json"))
        rows.append(r | {"promoted": promoted})
    print("| instance | N | baseline | short oracle | gap | oracle dN | promoted |")
    print("|---|---|---|---|---|---|---|")
    for r in sorted(rows, key=lambda r: -r.get("gap", -99)):
        print(f"| {r['id']} | {r['n']} | {r['baseline']:.1f} | {r['oracle']:.1f} | {r['gap']:.1f} | "
              f"{r['oracle_dn']:+d} | {'yes' if r['promoted'] else 'no'} |")
    print()
    print(f"screened {len(rows)}, promoted {sum(r['promoted'] for r in rows)}")
    print()


def main():
    screen_table()
    cards = _cards()
    refs = os.path.join(os.path.dirname(CARDS), "..", "refs")
    print("| instance | N | baseline | oracle | gap | oracle dN | oracle from | last gain / trials | alt / grip-budget reward | verify s (oracle / worst) | oracle core-h | result |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in cards:
        with open(os.path.join(refs, c["id"], "search.json")) as f:
            s = json.load(f)
        G = c["gates"]
        pr = G.get("discoverability", {}).get("probes", {})
        alt = pr.get("alt", {}).get("reward")
        gbr = pr.get("grip_budget", {}).get("reward")
        res = (("kept" if not c.get("stale") else "stale (re-run before shipping): " + ", ".join(c["stale"]))
               if c["survived"] else "dropped: " + ", ".join(c["drop_reasons"]))
        print(f"| {c['id']} | {c['n_atoms']} | {c['gamma_baseline']:.1f} | {c['gamma_oracle']:.1f} | "
              f"{c['gamma_baseline'] - c['gamma_oracle']:.1f} | {c['oracle_delta_n']:+d} | {c['oracle_source']} | "
              f"{c['oracle_last_improvement_at']} / {c['oracle_trials']} | "
              f"{'-' if alt is None else f'{alt:.2f}'} / {'-' if gbr is None else f'{gbr:.2f}'} | "
              f"{c.get('verify_wall_s', float('nan')):.2f} / {c.get('verify_wall_max_s', float('nan')):.2f} | "
              f"{c['oracle_core_s'] / 3600:.2f} | {res} |")
    kept = [c for c in cards if c["survived"] and not c.get("stale")]
    print()
    print(f"kept {len(kept)} of {len(cards)}")
    if kept:
        print()
        print("Mutant outcomes on kept instances (reward; R = rejected):")
        print()
        names = list(kept[0]["gates"]["mutants"]["rows"])
        print("| instance | " + " | ".join(names) + " |")
        print("|---|" + "---|" * len(names))
        for c in kept:
            rows = c["gates"]["mutants"]["rows"]
            cells = []
            for n in names:
                r = rows.get(n)
                if r is None:
                    cells.append("")
                else:
                    cells.append(("R" if not r["valid"] else f"{r['reward']:.2f}") + ("" if r["ok"] else " !"))
            print(f"| {c['id']} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
