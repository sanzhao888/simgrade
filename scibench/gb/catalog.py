"""Candidate instances for the dev split and the bulk reference per potential.

Bulk values were computed once with lmp.bulk_reference (box/relax, CG to 1e-12)
in the pinned image; the verifier rechecks e_coh at a0 on every spec build.
"""

from __future__ import annotations

from . import potentials
from .spec import make_spec

BULK = {  # keyed by potential id; element symbols map to the original Mishin set
    "Cu_Mishin01": {"a0": 3.615000058215487, "ecoh": -3.539999968380859},
    "Al_Mishin99": {"a0": 4.050004661785426, "ecoh": -3.3599999881844167},
    "Ni_Mishin99": {"a0": 3.5199994375404287, "ecoh": -4.449999998349251},
}

T001 = (0, 0, 1)
T110 = (1, -1, 0)

# (element, tilt axis, boundary plane, size class, seed)
CANDIDATES = [
    ("Cu", T001, (3, 1, 0), "S", 0),
    ("Cu", T001, (2, 1, 0), "S", 0),
    ("Cu", T001, (5, 1, 0), "S", 0),
    ("Cu", T001, (5, 3, 0), "S", 0),
    ("Cu", T110, (1, 1, 3), "S", 0),
    ("Cu", T110, (2, 2, 1), "S", 0),
    ("Cu", T001, (3, 1, 0), "L", 0),
    ("Al", T001, (3, 1, 0), "S", 0),
    ("Al", T001, (3, 2, 0), "S", 0),
    ("Al", T001, (4, 1, 0), "S", 0),
    ("Al", T110, (1, 1, 2), "S", 0),
    ("Al", T110, (1, 1, 3), "S", 0),
    ("Al", T110, (3, 3, 1), "S", 0),
    ("Ni", T001, (2, 1, 0), "S", 0),
    ("Ni", T001, (5, 1, 0), "S", 0),
    ("Ni", T001, (4, 1, 0), "S", 0),
    ("Ni", T110, (2, 2, 1), "S", 0),
    ("Ni", T110, (1, 1, 4), "S", 0),
    ("Ni", T001, (3, 2, 0), "S", 0),
    ("Ni", T001, (2, 1, 0), "L", 0),
]


# Wider catalogue for screening: symmetric tilt boundaries about [001] and [110].
PLANES_001 = [
    (2, 1, 0),
    (3, 1, 0),
    (3, 2, 0),
    (5, 1, 0),
    (4, 1, 0),
    (5, 3, 0),
    (5, 2, 0),
    (7, 3, 0),
    (6, 1, 0),
    (7, 5, 0),
    (5, 4, 0),
    (9, 1, 0),
]
PLANES_110 = [
    (1, 1, 3),
    (1, 1, 2),
    (2, 2, 1),
    (1, 1, 4),
    (3, 3, 1),
    (1, 1, 5),
    (5, 5, 2),
    (1, 1, 6),
    (3, 3, 2),
    (3, 3, 4),
    (2, 2, 3),
]


def screen_candidates(elements=("Cu", "Al", "Ni"), size="S", seed=0):
    out = []
    for el in elements:
        out += [(el, T001, p, size, seed) for p in PLANES_001]
        out += [(el, T110, p, size, seed) for p in PLANES_110]
    return out


def bulk(pid):
    if pid not in BULK:  # computed once per potential and cached in bulk.json
        import json
        import os

        cache = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bulk.json")
        data = json.load(open(cache)) if os.path.exists(cache) else {}
        if pid not in data:
            from .lmp import bulk_reference

            pot = potentials.POTENTIALS[pid]
            a0, e = bulk_reference(
                pot["element"], pot["mass"], potentials.path(pid), {"Ni": 3.52, "Al": 4.05, "Cu": 3.615}[pot["element"]]
            )
            data[pid] = {"a0": a0, "ecoh": e}
            json.dump(data, open(cache, "w"), indent=1, sort_keys=True)
        BULK[pid] = data[pid]
    return BULK[pid]


def spec_for(element, axis, plane, size="S", seed=0, pot=None, rep=None):
    pid = potentials.pot_id(pot or element)
    b = bulk(pid)
    return make_spec(
        element, dict(potentials.POTENTIALS[pid], id=pid), b["a0"], b["ecoh"], axis, plane, size, seed, rep=rep
    )


def all_specs():
    return [spec_for(*c) for c in CANDIDATES]


def _vec(tok):
    if "," in tok:
        return tuple(int(c) for c in tok.split(","))
    return tuple(int(c) for c in tok)


def parse_id(text):
    """'Cu/110/115/S/0[/pot]' -> ('Cu', T110, (1, 1, 5), 'S', 0, pot). Axis '001'/'110' are the
    named tilt axes; otherwise axis and plane may be comma-separated signed integers
    ('Al/0,1,-1/6,1,1/S/0/Al_ErcolessiAdams94')."""
    el, axis, plane, size, seed, *pot = text.split("/")
    ax = {"001": T001, "110": T110}.get(axis) or _vec(axis)
    return el, ax, _vec(plane), size, int(seed), (pot[0] if pot else None)


def general_spec_for(pid, olmsted_index, g1, g2, size="S", seed=0):
    from .spec import make_spec_general

    b = bulk(pid)
    el = potentials.POTENTIALS[pid]["element"]
    return make_spec_general(
        el,
        dict(potentials.POTENTIALS[pid], id=pid),
        b["a0"],
        b["ecoh"],
        g1,
        g2,
        size,
        seed,
        olmsted_index=olmsted_index,
    )
