"""Which HNF enumeration conventions contain the optimal supercell, per task and layer.

Matrices in refs/twod/<task>/optimum.json (and the ties in search.json) map a layer
primitive cell to the supercell: columns are the supercell vectors in that layer basis.
An enumeration contains the optimum when one of its cells spans the same lattice, i.e.
M^-1 C is an integer matrix with determinant +-1. Exact rational arithmetic, no tolerance.

    python3 reports/twod/hnf_audit.py > reports/twod/hnf_audit_lattice.txt
"""

import json
from fractions import Fraction

TASKS = [
    "twod-hard-hbn-mos2-phos-t10-n4000",
    "twod-hard-sns-grap-hbn-t5-n4000",
    "twod-hard-grap-phos-grap-t0-n6000",
    "twod-hbn-mos2-phos-n1500",
    "twod-wse2-phos-mos2-n1500",
    "twod-hbn-wse2-t10-n150",
    "twod-bp-mos2-t00-n600",
    "twod-sns-graphene-split-t10-n400",
]
# column HNF of a sublattice: [[a,b],[0,c]] with 0<=b<a, or [[a,0],[b,c]] with 0<=b<c.
# the other two bound the off-diagonal by the wrong diagonal entry (the row convention, transposed).
CONVS = {"upper_b<a": "correct", "lower_b<c": "correct", "upper_b<c": "transposed", "lower_b<a": "transposed"}


def same(P, Q):
    (a, b), (c, d) = P
    det = a * d - b * c
    inv = [[Fraction(d, det), Fraction(-b, det)], [Fraction(-c, det), Fraction(a, det)]]
    X = [[sum(inv[i][k] * Q[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
    return all(x.denominator == 1 for r in X for x in r) and abs(X[0][0] * X[1][1] - X[0][1] * X[1][0]) == 1


def cells(D, conv):
    for a in range(1, D + 1):
        if D % a:
            continue
        c = D // a
        if conv == "upper_b<a":
            yield from ([[a, b], [0, c]] for b in range(a))
        if conv == "upper_b<c":
            yield from ([[a, b], [0, c]] for b in range(c))
        if conv == "lower_b<c":
            yield from ([[a, 0], [b, c]] for b in range(c))
        if conv == "lower_b<a":
            yield from ([[a, 0], [b, c]] for b in range(a))


def det(M):
    return abs(M[0][0] * M[1][1] - M[0][1] * M[1][0])


print("task layer name(*=reference) det_opt n_optimal " + " ".join(f"{c}({CONVS[c]})" for c in CONVS))
for iid in TASKS:
    s = json.load(open(f"refs/twod/{iid}/spec.json"))
    o = json.load(open(f"refs/twod/{iid}/optimum.json"))
    sets = [o["matrices"]] + json.load(open(f"refs/twod/{iid}/search.json")).get("ties", [])
    for L in range(len(o["matrices"])):
        hits = [sum(any(same(S[L], C) for C in cells(det(S[L]), c)) for S in sets) for c in CONVS]
        name = s["layers"][L]["name"] + ("*" if s["reference_layer"] == L else "")
        print(iid, L, name, det(o["matrices"][L]), len(sets), " ".join(f"{h}/{len(sets)}" for h in hits))
