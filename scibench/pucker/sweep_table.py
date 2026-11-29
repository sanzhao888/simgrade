"""Print sweep maps (gap, indirectness, U) at each shear value."""

import json
import sys

R = {}
for l in open(sys.argv[1] if len(sys.argv) > 1 else "runs/sweep.jsonl"):
    r = json.loads(l)
    if r["ok"]:
        x = r["result"]
        R[tuple(round(e, 3) for e in x["eps"])] = x
E0 = R[(0.0, 0.0, 0.0)]["etot_eV"]
xs = sorted({k[0] for k in R})
ys = sorted({k[1] for k in R})
ss = sorted({k[2] for k in R})
for s in ss:
    for name, f in (
        ("gap eV", lambda x: f"{x['gap_eV']:.3f}{'*' if x['indirect_by_eV'] > 0.01 else ' '}"),
        ("U meV/A2", lambda x: f"{(x['etot_eV'] - E0) / x['area0_A2'] * 1000:6.2f}"),
    ):
        print(f"\n{name} at exy={s}   rows eyy (zz), cols exx (ac); * = indirect by >10 meV")
        print("       " + " ".join(f"{x:+.2f} " for x in xs))
        for y in ys[::-1]:
            print(f"{y:+.2f}  " + " ".join(f(R[(x, y, s)]) if (x, y, s) in R else "   ?  " for x in xs))
