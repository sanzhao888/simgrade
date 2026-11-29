"""The 2D family's instances: the screened candidates that are kept (selection in report/twod)."""

from __future__ import annotations

from .candidates import CANDIDATES, CAPPED, EXTRA, HARD, SMALL

_ALL = {s["id"]: s for s in CANDIDATES + SMALL + CAPPED + EXTRA + HARD}
# output of `python -m scibench.twod.select` on reports/twod/screen*.jsonl (rules in select.py)
SELECTED = [
    "bp-gr-t00-n500",
    "bp-mos2-t00-n600",
    "gese-mos2-split-t15-n400",
    "gese-mos2-t15-e0.01",
    "gese-mos2-t22-e0.01",
    "hbn-gr-bp-n600",
    "hbn-graphene-split-t13.9-n150",
    "hbn-graphene-t10-e0.01",
    "hbn-graphene-t13.9-n150",
    "hbn-graphene-t22-e0.005",
    "hbn-graphene-t27-n150",
    "hbn-mos2-phos-n1500",
    "hbn-mos2-t13.9-n300",
    "hbn-mos2-t27-n300",
    "hbn-wse2-split-t10-n150",
    "hbn-wse2-t10-e0.01",
    "hbn-wse2-t10-n150",
    "hbn-wse2-t15-e0.01",
    "hbn-wse2-t17.5-n300",
    "mos2-graphene-t10-e0.01",
    "mos2-graphene-t15-e0.01",
    "mos2-graphene-t27-n300",
    "mos2-phos-mos2-e0.01",
    "mote2-graphene-t17.5-n150",
    "phos-grap-phos-e0.01",
    "phos-grap-phos-n1500",
    # "phosphorene-graphene-split-t0-n500",  dropped 2026-10-16 (lead): gap 0 under the aspect cap (optimum = baseline)
    "phosphorene-graphene-t10-e0.01",
    "phosphorene-graphene-t5-e0.01",
    "phosphorene-hbn-split-t15-n400",
    "phosphorene-hbn-t15-e0.01",
    "phosphorene-hbn-t22-e0.01",
    "phosphorene-mos2-split-t0-n600",
    # "phosphorene-mos2-t22-e0.01",  dropped 2026-10-16 (lead): no capped textbook cell (baseline None under the aspect cap)
    "phosphorene-mos2-t30-e0.005",
    "sns-graphene-split-t10-n400",
    "sns-graphene-t10-e0.01",
    "sns-graphene-t15-e0.01",
    "ws2-mose2-t17.5-n300",
    "ws2-mose2-t27-n300",
    "wse2-graphene-t15-e0.01",
    "wse2-mos2-t17.5-n300",
    "wse2-phos-mos2-n1500",
    # hard-tier screen (reports/twod/screen_hard.jsonl): trilayers where the rounding scan stops short of the optimum
    "hard-grap-phos-grap-t0-n6000",
    "hard-hbn-mos2-phos-t10-n4000",
    "hard-sns-grap-hbn-t5-n4000",
]


# reduced common cell |v2| / |v1| <= 4: no thin strips (lead, 2026-10-15; reports/twod/shape_census.json)
MAX_ASPECT = 4


def _named(cid):
    s = dict(_ALL[cid])
    s["id"] = "twod-" + cid
    s["max_aspect"] = MAX_ASPECT
    return s


CATALOG = [_named(c) for c in SELECTED]
