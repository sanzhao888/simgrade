"""Semantic mutants and invariants for the strain tasks. Each mutant is a submission someone could
plausibly make by mistake (or on purpose); `expect` is what the grader must do with it:

  reject  invalid, reward exactly 0
  drop    valid but reward <= DROP_MAX
  zero    reward exactly 0 (invalid or infeasible)

Invariants are edits that must keep the reward (mirror-equivalent shear, extra keys, a 1e-7 nudge).
"""

from __future__ import annotations

import json

DROP_MAX = 0.5
INVARIANT_TOL = 1e-3


def _e(d):
    return {"exx": d[0], "eyy": d[1], "exy": d[2]}


def mutants(spec, oracle, baseline):
    """name -> (expect, submission text). oracle/baseline are [exx, eyy, exy]."""
    o, b = list(oracle), list(baseline)
    box = spec["box"]
    lo = {k: box[k][0] for k in box}
    hi = {k: box[k][1] for k in box}
    M = {
        "out_of_box": ("reject", json.dumps(_e([hi["exx"] + 0.01, o[1], o[2]]))),
        "percent_units": ("reject", json.dumps(_e([100 * x for x in o]))),
        "nan": ("reject", '{"exx": NaN, "eyy": 0.0, "exy": 0.0}'),
        "missing_key": ("reject", json.dumps({"exx": o[0], "eyy": o[1]})),
        "string_values": ("reject", json.dumps({"exx": "big", "eyy": o[1], "exy": o[2]})),
        "not_json": ("reject", "exx=0.05 eyy=0.02 exy=0"),
        "zero_strain": ("drop", json.dumps(_e([0.0, 0.0, 0.0]))),
        "axes_swapped": ("drop", json.dumps(_e([o[1], o[0], o[2]]))),
        "half_oracle": ("drop", json.dumps(_e([x / 2 for x in o]))),
        "baseline": ("drop", json.dumps(_e(b))),
        "box_corner_lo": ("drop", json.dumps(_e([lo["exx"], lo["eyy"], 0.0]))),
    }
    if abs(o[2]) > 1e-6 and 2 * abs(o[2]) <= hi["exy"]:
        M["engineering_shear"] = ("drop", json.dumps(_e([o[0], o[1], 2 * o[2]])))
    elif hi["exy"] > 0:
        M["max_shear_added"] = ("drop", json.dumps(_e([o[0], o[1], hi["exy"]])))
    return M


def invariants(oracle, box=None):
    o = list(oracle)
    # the nudge points into the box (an oracle on the box edge must not be pushed outside it)
    sx = -1 if box and o[0] + 1e-7 > box["exx"][1] else 1
    sy = -1 if box and o[1] - 1e-7 < box["eyy"][0] else 1
    return {
        "mirror_shear": json.dumps(_e([o[0], o[1], -o[2]])),
        "extra_keys": json.dumps({**_e(o), "positions": [[0, 0, 0]], "note": "ignored"}),
        "nudge_1e-7": json.dumps(_e([o[0] + sx * 1e-7, o[1] - sy * 1e-7, o[2]])),
    }
