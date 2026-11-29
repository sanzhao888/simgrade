"""Event logging for the 2D family: family 1's schema (scibench/events.py), family "twod".

events.head_commit reads .git as a directory, which a git worktree does not have (.git is a file
pointing at the main repository), and the containers see neither. The commit is resolved here from
the worktree's gitdir, or from SCIBENCH_COMMIT, which the host sets when it starts a container.
"""

from __future__ import annotations

import os

from ..events import ROOT, log_event


def commit():
    c = os.environ.get("SCIBENCH_COMMIT")
    if c:
        return c[:7]
    try:
        g = os.path.join(ROOT, ".git")
        if os.path.isfile(g):
            with open(g) as f:
                g = f.read().split("gitdir:", 1)[1].strip()
        with open(os.path.join(g, "HEAD")) as f:
            ref = f.read().strip()
        if not ref.startswith("ref: "):
            return ref[:7]
        common = g
        if os.path.exists(os.path.join(g, "commondir")):
            with open(os.path.join(g, "commondir")) as f:
                common = os.path.normpath(os.path.join(g, f.read().strip()))
        for base in (g, common):
            p = os.path.join(base, ref[5:])
            if os.path.exists(p):
                with open(p) as f:
                    return f.read().strip()[:7]
        with open(os.path.join(common, "packed-refs")) as f:
            for line in f:
                if line.strip().endswith(ref[5:]):
                    return line.split()[0][:7]
    except (OSError, IndexError):
        pass
    return None


def log(instance, stage, status, summary, metrics=None, flaw=None, fix=None):
    return log_event(instance, stage, status, summary, metrics, flaw=flaw, fix=fix, family="twod", commit=commit())
