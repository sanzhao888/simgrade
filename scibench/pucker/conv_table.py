"""Print the convergence table from runs/conv.jsonl."""

import json
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "runs/conv.jsonl"
rows = {}
for l in open(path):
    r = json.loads(l)
    if not r["ok"]:
        print("FAIL", r["id"], r["error"][:100])
        continue
    x = r["result"]
    if r["id"].startswith("vc/"):
        g = x["geometry"]
        print(
            r["id"],
            f"a={x['a']:.4f} b={x['b']:.4f} r1={g['r_intra']:.4f} r2={g['r_inter']:.4f} al={g['alpha_deg']:.2f} be={g['beta_deg']:.2f}",
        )
        continue
    tag, en = r["id"].split("/")[1:]
    rows.setdefault(tag, {})[en] = x
for tag in sorted(rows):
    d = rows[tag]
    e0 = d.get("e0")
    s = tag[:28].ljust(28)
    for en in ["e0", "ac3", "zz3", "sh3", "mix"]:
        if en in d:
            x = d[en]
            U = (x["etot_eV"] - e0["etot_eV"]) / x["area0_A2"] * 1000 if (e0 and en != "e0") else 0
            s += f" {en}:{x['gap_eV']:.4f}{'i' if x['indirect_by_eV'] > 1e-4 else ' '} U{U:6.3f} {x['wall_relax_s']:3.0f}/{x['wall_s']:3.0f}|"
        else:
            s += " " * 34 + "|"
    print(s)
