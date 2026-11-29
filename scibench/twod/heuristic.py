"""Rounding heuristic over every reference-layer supercell: for each Hermite normal form
M_r = [[a, b], [0, d]] within the atom bound and each angle on a grid over the twist window, take
M_i = round(A_i^-1 R(-theta) A_r M_r). No optimality claim. Used as the warm start (incumbent)
for the exact search, and as a rung of the scripted-solver ladder."""

from __future__ import annotations

import math
import time

import numpy as np

from .search import Problem, inv2, layer_strain, polar_np
from .twodv import metric


def rounding_all(spec, ngrid=7, time_limit=None, max_index=None):
    pb = Problem(spec)
    obj = spec["objective"]
    eps_cap = spec.get("max_strain") or 0.2
    D = pb.max_index(spec["max_atoms"], pb.bounds(eps_cap)[1])
    if max_index:
        D = min(D, max_index)
    others = [i for i in range(pb.L) if i != pb.r]
    grids = {}
    for i in others:
        lo, hi, g = pb.allowed[i]
        grids[i] = np.radians(np.linspace(lo, hi, ngrid))
    Ar = pb.A[pb.r]
    best, t0, n_eval = None, time.time(), 0
    for a in range(1, D + 1):
        if time_limit and time.time() - t0 > time_limit:
            break
        for d in range(1, D // a + 1):
            if obj == "min_atoms" and best is not None and pb.n[pb.r] * a * d >= best[0]:
                break
            b = np.arange(a)
            Mr = np.zeros((a, 2, 2), np.int64)
            Mr[:, 0, 0], Mr[:, 0, 1], Mr[:, 1, 1] = a, b, d
            Sr = Ar[None] @ Mr.astype(float)
            per = {}
            for i in others:
                cands = []
                for t in grids[i]:
                    Rm = np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]])
                    Mi = np.rint(pb.Ainv[i][None] @ Rm[None] @ Sr).astype(np.int64)
                    det = Mi[:, 0, 0] * Mi[:, 1, 1] - Mi[:, 0, 1] * Mi[:, 1, 0]
                    good = det > 0
                    F = np.full((a, 2, 2), np.nan)
                    F[good] = Sr[good] @ inv2(pb.A[i][None] @ Mi[good].astype(float))
                    th, smax, smin = polar_np(F)
                    st = np.where(good, layer_strain(pb.mode, smax, smin), np.inf)
                    cands.append((st, Mi, det))
                n_eval += a * len(grids[i])
                st = np.stack([c[0] for c in cands])
                j = np.argmin(st, axis=0)
                per[i] = (
                    st[j, np.arange(a)],
                    np.stack([c[1] for c in cands])[j, np.arange(a)],
                    np.stack([c[2] for c in cands])[j, np.arange(a)],
                )
            st = np.max(np.stack([per[i][0] for i in others]), axis=0)
            atoms = pb.n[pb.r] * a * d + sum(pb.n[i] * per[i][2] for i in others)
            ok = np.isfinite(st) & (atoms <= spec["max_atoms"])
            if obj == "min_atoms":
                ok &= st <= eps_cap * (1 + 1e-7)
                key = np.where(ok, atoms + st, np.inf)
            else:
                key = np.where(ok, st, np.inf)
            for idx in np.argsort(key)[:3]:
                if not np.isfinite(key[idx]):
                    break
                Ms = [None] * pb.L
                Ms[pb.r] = Mr[idx]
                for i in others:
                    Ms[i] = per[i][1][idx]
                Mt = [((int(M[0, 0]), int(M[0, 1])), (int(M[1, 0]), int(M[1, 1]))) for M in Ms]
                ev = metric.evaluate(spec, Mt)
                if metric.constraints(spec, ev):
                    continue
                f = metric.objective(spec, ev)
                if best is None or (f, ev["n_atoms"]) < (best[0], best[1]):
                    best = (f, ev["n_atoms"], [[list(M[0]), list(M[1])] for M in Mt], ev)
    return {
        "best": None if best is None else {"objective": best[0], "n_atoms": best[1], "matrices": best[2]},
        "wall_s": round(time.time() - t0, 3),
        "evaluated": n_eval,
        "index_bound": D,
    }
