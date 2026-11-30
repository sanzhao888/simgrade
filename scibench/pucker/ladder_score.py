"""Score the scripted ladder with the grader and write probe.json per instance.

python -m scibench.pucker.ladder_score jobs     # runs/jobs_ladder_score.json (verify every rung output)
python -m scibench.pucker.ladder_score table    # reward table from runs/ladder_score.jsonl
"""

import json
import os
import sys

from .catalog import REFS, ROOT
from .ladder import RUNGS

RUNS = os.path.join(ROOT, "runs")


def ladder_results():
    L = {}
    for line in open(os.path.join(RUNS, "ladder.jsonl")):
        r = json.loads(line)
        if r.get("ok"):
            _, iid, rung = r["id"].split("/")
            L[(iid, rung)] = r["result"]
    return L


def main(cmd):
    L = ladder_results()
    if cmd == "jobs":
        J = []
        for iid in sorted(os.listdir(REFS)):
            d = os.path.join(REFS, iid)
            if not os.path.exists(os.path.join(d, "reference.json")):
                continue
            spec = json.load(open(os.path.join(d, "spec.json")))
            ref = json.load(open(os.path.join(d, "reference.json")))
            best = L.get((iid, "probe2")) or L.get((iid, "probe"))
            if best:
                json.dump(
                    {**best, "method": "probe2" if (iid, "probe2") in L else "probe"},
                    open(os.path.join(d, "probe.json"), "w"),
                    indent=1,
                )
            for rung in RUNGS:
                e = [0.0, 0.0, 0.0] if rung == "zero" else (L.get((iid, rung)) or {}).get("eps")
                if e is None:
                    continue
                J.append(
                    {
                        "id": f"lscore/{iid}/{rung}",
                        "fn": "scibench.pucker.gates:verify_text",
                        "cpu": 2,
                        "kwargs": {
                            "spec": spec,
                            "reference": ref,
                            "tag": rung,
                            "text": json.dumps({"exx": e[0], "eyy": e[1], "exy": e[2]}),
                        },
                    }
                )
        json.dump(J, open(os.path.join(RUNS, "jobs_ladder_score.json"), "w"))
        print(len(J))
    elif cmd == "table":
        S = {}
        for line in open(os.path.join(RUNS, "ladder_score.jsonl")):
            r = json.loads(line)
            if r.get("ok"):
                _, iid, rung = r["id"].split("/")
                S[(iid, rung)] = r["result"]
        rows = []
        for iid in sorted({k[0] for k in S}):
            row = {"id": iid}
            for rung in RUNGS:
                x = S.get((iid, rung))
                row[rung] = None if x is None else x["reward"]
                if x is not None and not x.get("valid", True):
                    row[rung + "_why"] = x.get("reason")
                elif x is not None and x.get("feasible") is False:
                    row[rung + "_why"] = "infeasible"
                if rung in ("textbook_1pct", "probe", "gamma_unrelaxed") and (iid, rung) in L:
                    row[rung + "_wall_min"] = round(L[(iid, rung)]["wall_s"] / 60, 1)
            rows.append(row)
            print(iid.ljust(52), " ".join(f"{r}={row[r] if row[r] is None else round(row[r], 3)}" for r in RUNGS))
        json.dump(rows, open(os.path.join(RUNS, "ladder_table.json"), "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
