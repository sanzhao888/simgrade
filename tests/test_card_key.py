"""GB card cache key covers the gate, mutant, invariant and probe code (fam-2d found the hole, 2026-10-16):
editing any of those files must change card_key, so card_for re-runs the heavy gates instead of reusing
cached mutants / invariants / determinism. Runs in the gb-base image (needs numpy), as CI does.

  python -m pytest tests/test_card_key.py
"""

import importlib
import json
import os
import shutil
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IID = "gb-al-ea-s3-o5-tilt-s0"


def _gates_from(tmp):
    for m in [m for m in sys.modules if m == "scibench" or m.startswith("scibench.")]:
        del sys.modules[m]
    sys.path.insert(0, str(tmp))
    try:
        return importlib.import_module("scibench.gb.gates")
    finally:
        sys.path.remove(str(tmp))


@pytest.mark.parametrize("f", ["gates.py", "mutants.py", "tiers.py", "potentials.py", "search.py", "verify.py"])
def test_edit_changes_key(tmp_path, f):
    shutil.copytree(
        os.path.join(ROOT, "scibench"),
        tmp_path / "scibench",
        ignore=shutil.ignore_patterns("__pycache__", "potentials"),
    )
    os.symlink(os.path.join(ROOT, "scibench", "gb", "potentials"), tmp_path / "scibench" / "gb" / "potentials")
    d = os.path.join(ROOT, "refs", IID)
    s = json.load(open(os.path.join(d, "search.json")))
    k0 = _gates_from(tmp_path).card_key(d, s)
    with open(tmp_path / "scibench" / "gb" / f, "a") as fh:
        fh.write("\n# trivial edit\n")
    k1 = _gates_from(tmp_path).card_key(d, s)
    assert k0 != k1, f"editing {f} left card_key unchanged: cached heavy gates would be reused"
