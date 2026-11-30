"""Run Modal-style job files on a local machine instead, in the pinned image, a few 2-core containers at a time.

  python3 -m scibench.pucker.local_run <jobs.json> <out.jsonl> [--parallel 2]

Same job and result format as modal_app (results appended, finished ids skipped on restart). Each job
runs in its own `docker run --cpus 2` container from scibench/pucker-base:0.1 with the worktree
mounted read-only; the job JSON goes in through a temp file, the result comes back on stdout.
Stdlib only (runs from the host's python).
"""

from __future__ import annotations

import concurrent.futures as cf
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IMAGE = "scibench/pucker-base:0.1"
EXEC = (
    "import json,sys,time,importlib,os,traceback; os.chdir('/tmp'); j=json.load(open('/job.json')); "
    "m,f=j['fn'].split(':'); t=time.time()\n"
    "try:\n r=getattr(importlib.import_module(m),f)(**j.get('kwargs',{})); o={'id':j['id'],'ok':True,'result':r}\n"
    "except Exception as e:\n o={'id':j['id'],'ok':False,'error':repr(e),'trace':traceback.format_exc()[-3000:]}\n"
    "o['wall_s']=time.time()-t; o['cpu']=2; o['where']='box1'\n"
    "print('@@RESULT@@'+json.dumps(o, default=float))"
)


def run_one(job):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, dir="/tmp") as f:
        json.dump(job, f)
        jp = f.name
    os.chmod(jp, 0o644)
    cmd = [
        "docker",
        "run",
        "--rm",
        "--cpus",
        "2",
        "--network",
        "none",
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "-e",
        "HOME=/tmp",
        "-e",
        "PYTHONPATH=/work",
        "-e",
        "OMP_NUM_THREADS=1",
        "-e",
        "OPENBLAS_NUM_THREADS=1",
        "-v",
        f"{ROOT}:/work:ro",
        "-v",
        f"{jp}:/job.json:ro",
        IMAGE,
        "python",
        "-c",
        EXEC,
    ]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True)
    os.unlink(jp)
    for line in p.stdout.splitlines():
        if line.startswith("@@RESULT@@"):
            return json.loads(line[len("@@RESULT@@") :])
    return {
        "id": job["id"],
        "ok": False,
        "error": "container failed",
        "trace": (p.stdout + p.stderr)[-3000:],
        "wall_s": time.time() - t0,
        "cpu": 2,
        "where": "box1",
    }


def main(argv):
    jobs = json.load(open(argv[0]))
    out = argv[1]
    par = int(argv[argv.index("--parallel") + 1]) if "--parallel" in argv else 2
    done = set()
    if os.path.exists(out):
        for line in open(out):
            try:
                r = json.loads(line)
                if r.get("ok"):
                    done.add(r["id"])
            except ValueError:
                pass
    todo = [j for j in jobs if j["id"] not in done]
    print(f"{len(todo)} jobs on box1, {par} at a time", flush=True)
    with cf.ThreadPoolExecutor(par) as ex:
        for r in ex.map(run_one, todo):
            with open(out, "a") as f:
                f.write(json.dumps(r) + "\n")
            print(r["id"], "ok" if r["ok"] else "FAIL " + r["error"][:200], f"{r['wall_s']:.0f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
