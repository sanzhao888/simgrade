"""Difficulty tags survive task rebuilds (lead, 2026-10-16): a rebuild reset e5ed66's committed "medium" to the
template's "hard". Every builder reads the existing task.toml's tag before it deletes the folder and writes it back."""

import os
import re

PAT = re.compile(r'^difficulty = "([a-z]+)"', re.M)


def read(task_dir):
    p = os.path.join(task_dir, "task.toml")
    if not os.path.exists(p):
        return None
    m = PAT.search(open(p).read())
    return m.group(1) if m else None


def write(task_dir, tag):
    p = os.path.join(task_dir, "task.toml")
    s = open(p).read()
    assert PAT.search(s), f"no difficulty line in {p}"
    open(p, "w").write(PAT.sub(f'difficulty = "{tag}"', s, count=1))
