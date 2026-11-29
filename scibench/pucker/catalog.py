"""Instance generator for sub-family A. Deterministic: spec_for(objective, params, box, seed) rebuilds
any instance. The validated region (VALID_BOX) is where the reproduction stage and the oracle sweep
both ran; every instance box must lie inside it.
"""

from __future__ import annotations

import hashlib
import json
import os

from . import qe

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REFS = os.path.join(ROOT, "refs", "pucker")
VALID_BOX = {"exx": [-0.04, 0.10], "eyy": [-0.04, 0.08], "exy": [-0.04, 0.04]}
FMAX_MAX = 0.01  # eV/A, grader rejects a relaxation that ends above this


def pinned_reference(vc):
    """The pinned reference cell (our PBE vc-relax), re-centred in the pinned vacuum."""
    import numpy as np

    pos = np.array(vc["positions"])
    c = qe.SETTINGS["vacuum"]
    pos[:, 2] += c / 2 - pos[:, 2].mean()
    return {"a0": vc["a"], "b0": vc["b"], "c": c, "positions": pos.tolist()}


def spec_for(objective, params, box, cell0, E0, seed=0, material="P"):
    for k in ("exx", "eyy", "exy"):
        lo, hi = box[k]
        assert VALID_BOX[k][0] - 1e-12 <= lo <= hi <= VALID_BOX[k][1] + 1e-12, (k, box[k])
    pp = os.path.join(qe.PSEUDO_DIR, qe.SETTINGS["pseudo"])
    s = {k: (list(v) if isinstance(v, tuple) else v) for k, v in qe.SETTINGS.items()}
    spec = {
        "family": "pucker",
        "subfamily": "strain",
        "material": material,
        "objective": objective,
        "params": params,
        "box": box,
        "cell0": cell0,
        "E0_eV": E0,
        "settings": s,
        "settings_hash": qe.settings_hash(),
        "settings_checks": {"fmax_max": FMAX_MAX},
        "pseudo_sha256": hashlib.sha256(open(pp, "rb").read()).hexdigest(),
        "seed": seed,
    }
    spec["id"] = instance_id(spec)
    return spec


def instance_id(spec):
    p = "-".join(f"{k}{v}" for k, v in sorted(spec["params"].items())).replace("_eV", "").replace(".", "p")
    h = hashlib.sha256(
        json.dumps([spec["objective"], spec["params"], spec["box"], spec["seed"]], sort_keys=True).encode()
    ).hexdigest()[:6]
    return f"pucker-{spec['material'].lower()}-{spec['objective'].replace('_', '')}-{p}-{h}".rstrip("-")
