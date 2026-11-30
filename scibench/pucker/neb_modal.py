"""The one approved Modal app for sub-family B: "pucker-neb-ok" (NEBs and divacancy relaxations only).
At most 6 containers in total, 3 h per call, no retries.

  ~/.venvs/pucker/bin/python -m scibench.pucker.neb_modal <jobs.json> <out.jsonl> <cpu>
"""

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import json
import sys

import modal

from .modal_app import _call, image

app = modal.App("pucker-neb-ok", image=image)
CPU = int(os.environ.get("PUCKER_NEB_CPU", "16"))
TIMEOUT = int(os.environ.get("PUCKER_NEB_TIMEOUT", str(3 * 3600)))  # never above 3 h


@app.function(
    cpu=float(CPU),
    memory=16384,
    timeout=min(TIMEOUT, 3 * 3600),
    retries=0,
    max_containers=6,
    nonpreemptible=os.environ.get("PUCKER_NEB_PREEMPTIBLE") != "1",
)
def run(job):
    return _call(job)


def main(jobfile, outfile):
    jobs = json.load(open(jobfile))
    done = set()
    if os.path.exists(outfile):
        done = {json.loads(l)["id"] for l in open(outfile) if json.loads(l).get("ok")}
    todo = [j for j in jobs if j["id"] not in done]
    print(f"{len(todo)} jobs, {CPU} cores each, <= 6 containers", flush=True)
    with modal.enable_output(), app.run():
        for r in run.map(todo, order_outputs=False, return_exceptions=True):
            if isinstance(r, Exception):
                print("exception", repr(r), flush=True)
                continue
            with open(outfile, "a") as f:
                f.write(json.dumps(r) + "\n")
            print(r["id"], "ok" if r["ok"] else "FAIL " + r["error"][:200], f"{r['wall_s']:.0f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
