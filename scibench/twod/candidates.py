"""Candidate instances for screening. catalog.py keeps the ones that pass, with their reasons."""

from __future__ import annotations

from . import materials as mt


def S(iid, names, wins, obj, ncap, cap=None, mode="ref", r=0, note=""):
    return {
        "id": iid,
        "layers": [mt.layer(n) for n in names],
        "reference_layer": r,
        "strain_mode": mode,
        "twist_windows": [list(map(float, w)) for w in wins],
        "objective": obj,
        "max_atoms": ncap,
        "max_strain": cap,
        "note": note,
    }


def w(c, h):
    return [round(c - h, 6), round(c + h, 6)]


CANDIDATES = [
    # heterobilayers, min strain under an atom cap; bottom layer is the unstrained reference
    S("hbn-gr-t00-n12k", ["hBN", "graphene"], [w(0, 0.5)], "min_strain", 12000, note="graphene on hBN near alignment"),
    S("hbn-gr-t10-n1k", ["hBN", "graphene"], [w(10, 0.5)], "min_strain", 1000),
    S("hbn-gr-t30-n600", ["hBN", "graphene"], [w(30, 0.5)], "min_strain", 600, note="misaligned graphene/hBN"),
    S(
        "mos2-gr-t00-n400",
        ["MoS2", "graphene"],
        [w(0, 1)],
        "min_strain",
        400,
        note="proximity-SOC cells, cf. Naimer 2021",
    ),
    S("mos2-gr-t19-n300", ["MoS2", "graphene"], [w(19.1, 0.5)], "min_strain", 300),
    S("wse2-gr-t00-n600", ["WSe2", "graphene"], [w(0, 1)], "min_strain", 600),
    S("wse2-gr-t30-n400", ["WSe2", "graphene"], [w(30, 0.5)], "min_strain", 400),
    S(
        "wse2-mos2-t00-n3k",
        ["WSe2", "MoS2"],
        [w(0, 0.5)],
        "min_strain",
        3000,
        note="R-stacked heterobilayer, 3.7% mismatch",
    ),
    S("wse2-mos2-t60-n3k", ["WSe2", "MoS2"], [w(60, 0.5)], "min_strain", 3000, note="H-stacked heterobilayer"),
    S("wse2-mos2-t02-n2k", ["WSe2", "MoS2"], [w(2, 0.2)], "min_strain", 2000),
    S("wse2-ws2-t00-n4k", ["WSe2", "WS2"], [w(0, 0.3)], "min_strain", 4000, note="WSe2/WS2 moire, 4% mismatch"),
    S("mote2-wse2-t00-n3k", ["MoTe2", "WSe2"], [w(0, 0.5)], "min_strain", 3000, note="MoTe2/WSe2, 7% mismatch"),
    S("mose2-wse2-t00-n6k", ["MoSe2", "WSe2"], [w(0, 0.3)], "min_strain", 6000, note="0.2% mismatch"),
    # equal strain split between the two layers
    S("hbn-gr-split-t30-n600", ["hBN", "graphene"], [w(30, 0.5)], "min_strain", 600, mode="split"),
    S("wse2-mos2-split-t00-n3k", ["WSe2", "MoS2"], [w(0, 0.5)], "min_strain", 3000, mode="split"),
    S("mos2-gr-split-t00-n400", ["MoS2", "graphene"], [w(0, 1)], "min_strain", 400, mode="split"),
    # homobilayers, fewest atoms under a strain cap
    S("tbg-108-e5e-4", ["graphene", "graphene"], [w(1.08, 0.01)], "min_atoms", 40000, 5e-4, note="magic-angle TBG"),
    S("tbg-110-e2e-4", ["graphene", "graphene"], [w(1.10, 0.02)], "min_atoms", 40000, 2e-4),
    S("tbg-130-e1e-4", ["graphene", "graphene"], [w(1.30, 0.01)], "min_atoms", 40000, 1e-4),
    S("tbg-080-e1e-3", ["graphene", "graphene"], [w(0.80, 0.02)], "min_atoms", 40000, 1e-3),
    S("twse2-365-e2e-4", ["WSe2", "WSe2"], [w(3.65, 0.05)], "min_atoms", 40000, 2e-4, note="tWSe2"),
    S("tmote2-370-e2e-4", ["MoTe2", "MoTe2"], [w(3.7, 0.05)], "min_atoms", 40000, 2e-4, note="tMoTe2 FQAH range"),
    S("tmote2-210-e2e-4", ["MoTe2", "MoTe2"], [w(2.1, 0.05)], "min_atoms", 40000, 2e-4),
    S("tmos2-575-e1e-4", ["MoS2", "MoS2"], [w(57.5, 0.1)], "min_atoms", 40000, 1e-4, note="H-type twisted MoS2"),
    S("thbn-060-e5e-4", ["hBN", "hBN"], [w(0.6, 0.02)], "min_atoms", 40000, 5e-4),
    S("thbn-594-e5e-4", ["hBN", "hBN"], [w(59.4, 0.02)], "min_atoms", 40000, 5e-4, note="antiparallel twisted hBN"),
    # heterobilayers, fewest atoms under a strain cap
    S("hbn-gr-t00-e2e-3", ["hBN", "graphene"], [w(0, 0.05)], "min_atoms", 40000, 2e-3),
    S("wse2-mos2-t00-e2e-3", ["WSe2", "MoS2"], [w(0, 0.2)], "min_atoms", 40000, 2e-3),
    S("wse2-mose2-t00-e5e-4", ["WSe2", "MoSe2"], [w(0, 0.2)], "min_atoms", 40000, 5e-4),
    # trilayers
    S(
        "httg-180-e5e-4",
        ["graphene"] * 3,
        [w(1.8, 0.02), w(1.8, 0.02)],
        "min_atoms",
        40000,
        5e-4,
        note="helical trilayer graphene",
    ),
    S(
        "mattg-156-e2e-4",
        ["graphene"] * 3,
        [w(1.56, 0.02), w(-1.56, 0.02)],
        "min_atoms",
        40000,
        2e-4,
        note="mirror-symmetric twisted trilayer",
    ),
    S(
        "hbn-gr-hbn-n6k",
        ["hBN", "graphene", "hBN"],
        [w(0.5, 0.2), w(-0.3, 0.2)],
        "min_strain",
        6000,
        r=1,
        note="doubly aligned encapsulated graphene",
    ),
    S(
        "hbn-tbg-e1e-3",
        ["hBN", "graphene", "graphene"],
        [w(30, 1), w(1.1, 0.05)],
        "min_atoms",
        40000,
        1e-3,
        r=1,
        note="TBG on misaligned hBN",
    ),
    S(
        "hbn-gr-bp-n600",
        ["hBN", "graphene", "phosphorene"],
        [w(6.7, 0.5), w(-5.9, 0.5)],
        "min_strain",
        600,
        note="cf. supercell-core paper, Table II",
    ),
    S("mos2-wse2-mos2-n3k", ["MoS2", "WSe2", "MoS2"], [w(0, 0.5), w(0, 0.5)], "min_strain", 3000, r=1),
    # rectangular layers
    S("bp-gr-t00-n500", ["phosphorene", "graphene"], [w(0, 1)], "min_strain", 500),
    S("bp-gr-t30-n500", ["phosphorene", "graphene"], [w(30, 1)], "min_strain", 500),
    S("bp-mos2-t00-n600", ["phosphorene", "MoS2"], [w(0, 1)], "min_strain", 600),
    S("bp-hbn-t30-n500", ["phosphorene", "hBN"], [w(30, 1)], "min_strain", 500),
    S(
        "tbp-050-e1e-3",
        ["phosphorene", "phosphorene"],
        [w(5, 0.1)],
        "min_atoms",
        40000,
        1e-3,
        note="twisted bilayer phosphorene",
    ),
    S("sns-gr-t00-n500", ["SnS", "graphene"], [w(0, 1)], "min_strain", 500),
    S("gese-mos2-t15-n400", ["GeSe", "MoS2"], [w(15, 1)], "min_strain", 400),
    S("tsns-300-e1e-3", ["SnS", "SnS"], [w(30, 0.2)], "min_atoms", 40000, 1e-3),
]

# DFT-sized heterobilayers (a few hundred atoms at most) over a spread of twist angles
_PAIRS = [
    ("MoS2", "graphene"),
    ("WSe2", "graphene"),
    ("hBN", "MoS2"),
    ("WSe2", "MoS2"),
    ("hBN", "WSe2"),
    ("MoTe2", "graphene"),
    ("WS2", "MoSe2"),
    ("hBN", "graphene"),
]
SMALL = []
for _b, _t in _PAIRS:
    for _th in (5.0, 10.0, 13.9, 17.5, 23.4, 27.0):
        for _n in (80, 150, 300):
            SMALL.append(S(f"{_b.lower()}-{_t.lower()}-t{_th:g}-n{_n}", [_b, _t], [w(_th, 0.5)], "min_strain", _n))

# fewest atoms at a realistic strain cap (0.5 or 1 %), heterobilayers over a spread of angles
CAPPED = []
for _b, _t in _PAIRS + [
    ("phosphorene", "graphene"),
    ("phosphorene", "MoS2"),
    ("SnS", "graphene"),
    ("GeSe", "MoS2"),
    ("phosphorene", "hBN"),
]:
    for _th in (0.0, 5.0, 10.0, 15.0, 22.0, 30.0):
        for _e in (0.005, 0.01):
            CAPPED.append(
                S(f"{_b.lower()}-{_t.lower()}-t{_th:g}-e{_e:g}", [_b, _t], [w(_th, 0.5)], "min_atoms", 3000, _e)
            )

# equal strain split, and trilayers with a rectangular layer (added after the first screen found
# gaps only where a rectangular layer or a small atom cap is involved)
EXTRA = []
for _b, _t, _th, _n in (
    ("phosphorene", "MoS2", 0.0, 600),
    ("phosphorene", "graphene", 0.0, 500),
    ("hBN", "WSe2", 10.0, 150),
    ("hBN", "graphene", 13.9, 150),
    ("SnS", "graphene", 10.0, 400),
    ("GeSe", "MoS2", 15.0, 400),
    ("phosphorene", "hBN", 15.0, 400),
):
    EXTRA.append(
        S(f"{_b.lower()}-{_t.lower()}-split-t{_th:g}-n{_n}", [_b, _t], [w(_th, 0.5)], "min_strain", _n, mode="split")
    )
for _l, _ws, _r, _n in (
    (["graphene", "phosphorene", "graphene"], [(0, 1), (0, 1)], 1, 1500),
    (["MoS2", "phosphorene", "MoS2"], [(0, 1), (0, 1)], 1, 1500),
    (["hBN", "graphene", "SnS"], [(0, 0.5), (10, 1)], 1, 1500),
    (["phosphorene", "graphene", "phosphorene"], [(30, 1), (-30, 1)], 1, 1500),
    (["hBN", "MoS2", "phosphorene"], [(10, 1), (0, 1)], 0, 1500),
    (["WSe2", "phosphorene", "MoS2"], [(5, 1), (5, 1)], 1, 1500),
):
    _id = "-".join(x.lower()[:4] for x in _l) + f"-n{_n}"
    EXTRA.append(S(_id, _l, [w(*x) for x in _ws], "min_strain", _n, r=_r))
    EXTRA.append(S(_id.replace(f"-n{_n}", "-e0.01"), _l, [w(*x) for x in _ws], "min_atoms", 4000, 0.01, r=_r))

# Larger caps and rectangular layers: the regime where rounding, random search and vector matching
# stop agreeing (found by probing after the first ladder rungs all scored 1.0).
HARD = []
for _l, _ws, _r, _n in (
    (["phosphorene", "graphene", "phosphorene"], [(30, 1), (-30, 1)], 1, 6000),
    (["graphene", "phosphorene", "graphene"], [(0, 1), (0, 1)], 1, 6000),
    (["hBN", "MoS2", "phosphorene"], [(10, 1), (0, 1)], 0, 4000),
    (["graphene", "phosphorene", "graphene"], [(10, 1), (-10, 1)], 1, 5000),
    (["MoS2", "phosphorene", "WSe2"], [(0, 1), (0, 1)], 1, 5000),
    (["SnS", "graphene", "hBN"], [(5, 1), (5, 1)], 1, 4000),
):
    _id = "hard-" + "-".join(x.lower()[:4] for x in _l) + f"-t{_ws[0][0]:g}-n{_n}"
    HARD.append(S(_id, _l, [w(*x) for x in _ws], "min_strain", _n, r=_r))
for _b, _t, _th, _n, _m in (
    ("SnS", "graphene", 10.0, 5000, "split"),
    ("phosphorene", "MoS2", 5.0, 4000, "split"),
    ("GeSe", "graphene", 15.0, 5000, "split"),
    ("phosphorene", "graphene", 22.0, 5000, "ref"),
    ("SnS", "MoS2", 12.0, 5000, "ref"),
    ("GeSe", "hBN", 8.0, 5000, "ref"),
):
    HARD.append(
        S(f"hard-{_b.lower()}-{_t.lower()}-{_m}-t{_th:g}-n{_n}", [_b, _t], [w(_th, 0.5)], "min_strain", _n, mode=_m)
    )
for _b, _t, _th, _e in (
    ("phosphorene", "graphene", 10.0, 0.002),
    ("SnS", "graphene", 5.0, 0.002),
    ("phosphorene", "MoS2", 15.0, 0.002),
    ("GeSe", "MoS2", 20.0, 0.002),
):
    HARD.append(S(f"hard-{_b.lower()}-{_t.lower()}-t{_th:g}-e{_e:g}", [_b, _t], [w(_th, 0.5)], "min_atoms", 20000, _e))
HARD.append(
    S(
        "hard-phos-grap-phos-e0.002",
        ["phosphorene", "graphene", "phosphorene"],
        [w(30, 1), w(-30, 1)],
        "min_atoms",
        20000,
        0.002,
        r=1,
    )
)
