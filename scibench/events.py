"""Append-only event log for the live progress board: runs/events.jsonl.

One JSON object per line, keys fixed by the board:
  ts, family, instance, stage, iter, status, summary, metrics, flaw, fix, commit
Stdlib only, safe to call from several processes (flock around the append).
"""

from __future__ import annotations

import fcntl
import json
import os
from datetime import UTC, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVENTS = os.path.join(ROOT, "runs", "events.jsonl")
STAGES = {
    "generate",
    "reproduce",
    "numerics",
    "domain",
    "baseline",
    "oracle",
    "discoverability",
    "mutants",
    "determinism",
    "tamper",
    "card",
    "ladder",
    "infra",
}
STATUSES = {"pass", "fail", "drop", "fixed", "info"}


def head_commit(root=ROOT):
    """Short hash of HEAD read from .git directly (the images have no git binary)."""
    try:
        with open(os.path.join(root, ".git", "HEAD")) as f:
            ref = f.read().strip()
        if ref.startswith("ref: "):
            p = os.path.join(root, ".git", ref[5:])
            if os.path.exists(p):
                with open(p) as f:
                    return f.read().strip()[:7]
            with open(os.path.join(root, ".git", "packed-refs")) as f:
                for line in f:
                    if line.strip().endswith(ref[5:]):
                        return line.split()[0][:7]
            return None
        return ref[:7]
    except OSError:
        return None


def _clean(x):
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if hasattr(x, "item"):  # numpy scalar
        return _clean(x.item())
    return x


def log_event(
    instance,
    stage,
    status,
    summary,
    metrics=None,
    flaw=None,
    fix=None,
    family="gb",
    iter=None,
    ts=None,
    commit="HEAD",
    path=EVENTS,
):
    if stage not in STAGES or status not in STATUSES:
        raise ValueError(f"bad stage/status {stage}/{status}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            if iter is None:
                f.seek(0)
                n = 0
                for line in f:
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    if e.get("family") == family and e.get("instance") == instance and e.get("stage") == stage:
                        n += 1
                iter = n + 1
            ev = {
                "ts": ts or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "family": family,
                "instance": instance,
                "stage": stage,
                "iter": int(iter),
                "status": status,
                "summary": summary,
                "metrics": _clean(metrics or {}),
                "flaw": flaw,
                "fix": fix,
                "commit": head_commit() if commit == "HEAD" else commit,
            }
            f.seek(0, os.SEEK_END)
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
            f.flush()
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
    return ev
