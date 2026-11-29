"""The naive baseline: the best admissible cell from the two textbook constructions.

  symmetric  (only when every layer is hexagonal) each layer's supercell is spanned by one lattice
             vector m*a1 + n*a2 and its 60-degree rotation, M = [[m, -n], [n, m + n]]. This is the
             (m, n) construction used for twisted graphene and in most heterostructure tables; it
             contains every commensurate twisted-bilayer-graphene cell.
  rounding   the reference layer takes a p x q multiple of its primitive cell, M_r = diag(p, q), and
             every other layer takes the nearest integer matrix at the centre of its twist window,
             M_i = round(A_i^-1 R(-theta_c) A_r M_r).

Both are enumerated completely up to the instance's atom cap, so the baseline is well defined.
"""
from __future__ import annotations

import math

import numpy as np

from .search import Problem
from .twodv import metric


def _consider(spec, Ms, best):
    Mt = [((int(M[0][0]), int(M[0][1])), (int(M[1][0]), int(M[1][1]))) for M in Ms]
    if any(metric.det(M) <= 0 for M in Mt):
        return best
    ev = metric.evaluate(spec, Mt)
    if metric.constraints(spec, ev):
        return best
    f = metric.objective(spec, ev)
    key = (f, ev["n_atoms"])
    if best is None or key < best[0]:
        return (key, [[list(M[0]), list(M[1])] for M in Mt], ev)
    return best


def sym(m, n):
    return np.array([[m, -n], [n, m + n]], dtype=np.int64)


def symmetric(spec, pb=None, incumbent=None):
    """incumbent: (objective, n_atoms) of a known admissible cell; only better cells matter."""
    pb = pb or Problem(spec)
    if any(l["lattice"] != "hexagonal" for l in spec["layers"]):
        return None
    eps = spec.get("max_strain") or 0.2
    ncap = spec["max_atoms"]
    if incumbent is not None:
        if spec["objective"] == "min_strain":
            eps = incumbent[0] * (1 + 1e-9)
        else:
            ncap = min(ncap, int(incumbent[0]))
    bnd = pb.bounds(eps)
    D = pb.max_index(ncap, bnd[1])
    best = None
    others = [i for i in range(pb.L) if i != pb.r]
    R = int(math.isqrt(D)) + 2
    for m in range(-2 * R, 2 * R + 1):
        for n in range(-2 * R, 2 * R + 1):
            dr = m * m + m * n + n * n
            if dr == 0 or dr > D:
                continue
            col1 = (pb.A[pb.r] @ np.array([m, n], float))[None]
            cands = {}
            for i in others:
                _, k = pb.match(i, col1, bnd)
                cands[i] = k
            if any(len(cands[i]) == 0 for i in others):
                continue
            combos = [[]]
            for i in others:
                combos = [c + [tuple(v)] for c in combos for v in cands[i]]
            for cmb in combos:
                Ms = [None] * pb.L
                Ms[pb.r] = sym(m, n)
                for i, v in zip(others, cmb):
                    Ms[i] = sym(int(v[0]), int(v[1]))
                best = _consider(spec, Ms, best)
                if best is not None and spec["objective"] == "min_strain" and best[0][0] < eps:
                    eps = best[0][0] * (1 + 1e-9)
                    bnd = pb.bounds(eps)
    return best


def rounding(spec, pb=None):
    pb = pb or Problem(spec)
    eps = spec.get("max_strain") or 0.2
    D = pb.max_index(spec["max_atoms"], pb.bounds(eps)[1])
    best = None
    others = [i for i in range(pb.L) if i != pb.r]
    for p in range(1, D + 1):
        for q in range(1, D // p + 1):
            Mr = np.array([[p, 0], [0, q]], dtype=np.int64)
            Sr = pb.A[pb.r] @ Mr
            Ms = [None] * pb.L
            Ms[pb.r] = Mr
            for i in others:
                alo, ahi, g = pb.allowed[i]
                t = math.radians(0.5 * (alo + ahi))
                Rm = np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]])  # R(-t)
                Ms[i] = np.rint(pb.Ainv[i] @ Rm @ Sr).astype(np.int64)
            best = _consider(spec, Ms, best)
    return best


def baseline(spec):
    pb = Problem(spec)
    out = {}
    b = rounding(spec, pb)
    if b is not None:
        out["rounding"] = {"objective": b[0][0], "n_atoms": b[0][1], "matrices": b[1], "eval": b[2]}
    # the symmetric family only needs to be searched below the rounding result
    b = symmetric(spec, pb, incumbent=b[0] if b is not None else None)
    if b is not None:
        out["symmetric"] = {"objective": b[0][0], "n_atoms": b[0][1], "matrices": b[1], "eval": b[2]}
    if not out:
        return None
    name = min(out, key=lambda k: (out[k]["objective"], out[k]["n_atoms"]))
    res = dict(out[name])
    res["construction"] = name
    res["families"] = {k: {"objective": v["objective"], "n_atoms": v["n_atoms"]} for k, v in out.items()}
    return res
