"""Scripted solvers that do not use the exact search: the discoverability probe and ladder rungs.

vector_match  Zur-McGill style coincidence search, written independently of search.py. Enumerate
              reference-layer lattice vectors u up to a length L; for each, every lattice vector of
              every other layer whose length and direction match u within the current strain bound
              (any rotation in the twist window); then every pair of matched vectors (u1, u2) with
              positive area becomes a candidate cell. L runs through L0, 1.5 L0, 2.25 L0, 3.4 L0
              (L0 the Minkowski bound sqrt(2 A_max / sqrt3)) or until the budget runs out. No
              completeness claim: long thin cells are reached only when L covers their long side.
random_local  random reference cells (Hermite form, any index allowed by the atom cap), each other
              layer rounded at a random angle in its window, then greedy +-1 moves on all entries.
"""
from __future__ import annotations

import math
import random
import time

import numpy as np

from .search import SLACK, Problem
from .twodv import metric


def _score(spec, Ms):
    Mt = [((int(M[0][0]), int(M[0][1])), (int(M[1][0]), int(M[1][1]))) for M in Ms]
    if any(metric.det(M) <= 0 for M in Mt):
        return None
    ev = metric.evaluate(spec, Mt)
    if metric.constraints(spec, ev):
        return None
    return metric.objective(spec, ev), ev["n_atoms"], [[list(M[0]), list(M[1])] for M in Mt]


def _lattice_points(A, rmax):
    Ainv = np.linalg.inv(A)
    h = np.ceil(rmax * np.hypot(Ainv[:, 0], Ainv[:, 1])).astype(int) + 1
    g1, g2 = np.meshgrid(np.arange(-h[0], h[0] + 1), np.arange(-h[1], h[1] + 1), indexing="ij")
    K = np.stack([g1.ravel(), g2.ravel()], 1)
    V = K @ A.T
    r = np.hypot(V[:, 0], V[:, 1])
    ok = (r > 0) & (r <= rmax)
    return K[ok], V[ok], r[ok], np.arctan2(V[ok, 1], V[ok, 0])


def vector_match(spec, budget_s=600.0, eps0=None):
    """eps0: strain tolerance used to match vectors (default: max_strain, or 2% for min_strain)."""
    t0 = time.time()
    pb = Problem(spec)
    obj = spec["objective"]
    eps = eps0 or spec.get("max_strain") or 0.02
    others = [i for i in range(pb.L) if i != pb.r]
    Ar = pb.A[pb.r]
    max_aspect = spec.get("max_aspect")
    area_max = spec["max_atoms"] / pb.n[pb.r] * pb.omega[pb.r]   # loose: whole budget on the reference layer
    best, t_best = None, None
    L0 = math.sqrt(2 * area_max / math.sqrt(3))      # Minkowski bound for the shorter reduced vector
    L = L0
    tried_L = []
    while time.time() - t0 < budget_s:
        tried_L.append(L)
        Ku, Vu, ru, au = _lattice_points(Ar, L)
        # canonical half-plane: u and -u give the same cells
        keep = (Vu[:, 1] > 1e-9) | ((abs(Vu[:, 1]) <= 1e-9) & (Vu[:, 0] > 0))
        Ku, Vu, ru, au = Ku[keep], Vu[keep], ru[keep], au[keep]
        lo, hi = (1 - eps, 1 + eps) if pb.mode == "ref" else ((1 + eps) ** -2, (1 + eps) ** 2)
        # matches per other layer: list over u of (k, rotation angle)
        matches = {}
        for i in others:
            alo, ahi, g = pb.allowed[i]
            Kv, Vv, rv, av = _lattice_points(pb.A[i], L / lo * 1.0001)
            order = np.argsort(rv)
            rv_s = rv[order]
            per_u = []
            for j in range(len(ru)):
                if time.time() - t0 > budget_s:
                    break
                a, b = np.searchsorted(rv_s, ru[j] / hi * 0.9999), np.searchsorted(rv_s, ru[j] / lo * 1.0001)
                idx = order[a:b]
                rot = np.degrees(au[j] - av[idx])            # rotation taking v onto u's direction
                c = 0.5 * (alo + ahi)
                d = (rot - c + g / 2) % g - g / 2
                slack = math.degrees(math.asin(min(1, (hi - lo) / (hi + lo))))
                ok = np.abs(d) <= 0.5 * (ahi - alo) + slack
                per_u.append(Kv[idx[ok]])
            per_u += [Kv[:0]] * (len(ru) - len(per_u))     # budget hit: remaining u unmatched
            matches[i] = per_u
        has = np.ones(len(ru), bool)
        for i in others:
            has &= np.array([len(x) > 0 for x in matches[i]])
        U = np.nonzero(has)[0]
        # pairs of matched reference vectors with positive area: screened with numpy, the few
        # candidates that could improve on the incumbent are decided by the grader's code
        for p_ in range(len(U)):
            if time.time() - t0 > budget_s:
                break
            j1 = U[p_]
            detr = Ku[j1, 0] * Ku[U, 1] - Ku[U, 0] * Ku[j1, 1]
            J2 = U[(detr > 0) & (pb.n[pb.r] * detr <= spec["max_atoms"])]
            if not len(J2):
                continue
            opts = {}
            for i in others:
                lens = np.array([len(matches[i][q]) for q in J2])
                if not lens.sum() or not len(matches[i][j1]):
                    break
                V2 = np.concatenate([matches[i][q] for q in J2])
                own = np.repeat(J2, lens)
                C1 = matches[i][j1]
                n1, n2 = len(C1), len(V2)
                M = np.empty((n1, n2, 2, 2))
                M[..., 0, 0], M[..., 1, 0] = C1[:, None, 0], C1[:, None, 1]
                M[..., 0, 1], M[..., 1, 1] = V2[None, :, 0], V2[None, :, 1]
                M = M.reshape(-1, 2, 2)
                ow = np.tile(own, n1)
                Sr = np.empty_like(M)
                Sr[:, :, 0] = Vu[j1]
                Sr[:, :, 1] = Vu[ow]
                Si = pb.A[i][None] @ M
                dS = Si[:, 0, 0] * Si[:, 1, 1] - Si[:, 0, 1] * Si[:, 1, 0]
                ok = dS > 1e-9
                Sinv = np.stack([np.stack([Si[:, 1, 1], -Si[:, 0, 1]], -1), np.stack([-Si[:, 1, 0], Si[:, 0, 0]], -1)], -2)
                F = Sr @ (Sinv / np.where(ok, dS, 1.0)[:, None, None])
                a_, b_, c_, d_ = F[:, 0, 0], F[:, 0, 1], F[:, 1, 0], F[:, 1, 1]
                Q, R = np.hypot((a_ + d_) / 2, (c_ - b_) / 2), np.hypot((a_ - d_) / 2, (c_ + b_) / 2)
                th = np.degrees(np.arctan2((c_ - b_) / 2, (a_ + d_) / 2))
                st = np.maximum(Q + R - 1, 1 - (Q - R)) if pb.mode == "ref" else np.sqrt(np.maximum(Q + R, 1 / np.maximum(Q - R, 1e-12))) - 1
                alo, ahi, g = pb.allowed[i]
                dth = (th - 0.5 * (alo + ahi) + g / 2) % g - g / 2
                # hard strain cut only from the strain cap or the incumbent, as in the original probe (efd18d7):
                # eps alone (2% default without a cap) is a vector-length matching tolerance, not a bound on the
                # cell's strain (regression fix, amendment 2026-10-16b in reports/twod/amendments.md)
                cut = spec.get("max_strain") or math.inf
                if obj == "min_strain" and best is not None:
                    cut = min(cut, best[0] * (1 + 1e-9))
                ok &= (np.abs(dth) <= 0.5 * (ahi - alo) + 1e-6) & (st <= cut * (1 + 1e-7))
                if not ok.any():
                    break
                Mi = M[ok].astype(np.int64)
                opts[i] = {"M": Mi, "own": ow[ok], "st": st[ok],
                           "atoms": pb.n[i] * (Mi[:, 0, 0] * Mi[:, 1, 1] - Mi[:, 0, 1] * Mi[:, 1, 0])}
            if len(opts) != len(others):
                continue
            common = None
            for i in others:
                u_ = np.unique(opts[i]["own"])
                common = u_ if common is None else np.intersect1d(common, u_)
            cands = []
            for q in common:
                Mr = np.array([[Ku[j1, 0], Ku[q, 0]], [Ku[j1, 1], Ku[q, 1]]])
                # search.py's shape prune, before the top-20 cut (amendment 2026-10-16, reports/twod/amendments.md)
                if max_aspect is not None:  # cell shape is a property of the reference sublattice alone
                    Sr = Ar @ Mr
                    if metric.cell_shape(((Sr[0, 0], Sr[0, 1]), (Sr[1, 0], Sr[1, 1])))["aspect"] > max_aspect * (1 + SLACK):
                        continue
                nr = pb.n[pb.r] * int(round(Mr[0, 0] * Mr[1, 1] - Mr[0, 1] * Mr[1, 0]))
                per = []
                for i in others:
                    sel = np.nonzero(opts[i]["own"] == q)[0]
                    per.append([(float(opts[i]["st"][k]), int(opts[i]["atoms"][k]), opts[i]["M"][k]) for k in sel])
                combos = [[]]
                for lst in per:
                    combos = [c0 + [x] for c0 in combos for x in lst][:5000]
                for cmb in combos:
                    stv = max(x[0] for x in cmb)
                    at = nr + sum(x[1] for x in cmb)
                    if at > spec["max_atoms"]:
                        continue
                    key_ = (stv, at) if obj == "min_strain" else (at, stv)
                    cands.append((key_, Mr, [x[2] for x in cmb]))
            cands.sort(key=lambda x: x[0])
            for key_, Mr, Mo in cands[:20]:
                if best is not None and key_[0] > (best[0] if obj == "min_strain" else best[1]) * (1 + 1e-9):
                    break
                Ms = [None] * pb.L
                Ms[pb.r] = Mr
                for i, m in zip(others, Mo):
                    Ms[i] = m
                sc = _score(spec, Ms)
                if sc and (best is None or (sc[0], sc[1]) < (best[0], best[1])):
                    best, t_best = sc, time.time() - t0
                    if obj == "min_strain":
                        eps = min(eps, sc[0] * (1 + 1e-9))
        L *= 1.5
        if L > 4 * L0:          # fixed schedule: L0, 1.5 L0, 2.25 L0, 3.375 L0
            break
    return {"best": None if best is None else {"objective": best[0], "n_atoms": best[1], "matrices": best[2]},
            "wall_s": round(time.time() - t0, 2), "t_best_s": t_best and round(t_best, 2),
            "lengths_tried": [round(x, 1) for x in tried_L]}


def random_local(spec, budget_s=600.0, seed=0):
    t0 = time.time()
    rng = random.Random(seed)
    pb = Problem(spec)
    others = [i for i in range(pb.L) if i != pb.r]
    eps_cap = spec.get("max_strain") or 0.2
    D = pb.max_index(spec["max_atoms"], pb.bounds(eps_cap)[1])
    best, n = None, 0

    def key(s):
        return (s[0], s[1]) if s else (math.inf, math.inf)

    while time.time() - t0 < budget_s and D >= 1:
        dr = rng.randint(1, D)
        divs = [x for x in range(1, dr + 1) if dr % x == 0]
        a = rng.choice(divs)
        d = dr // a
        b = rng.randrange(a)
        Mr = np.array([[a, b], [0, d]])
        Ms = [None] * pb.L
        Ms[pb.r] = Mr
        for i in others:
            alo, ahi, g = pb.allowed[i]
            t = math.radians(rng.uniform(alo, ahi))
            Rm = np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]])
            Ms[i] = np.rint(pb.Ainv[i] @ Rm @ pb.A[pb.r] @ Mr).astype(int)
        cur = _score(spec, Ms)
        n += 1
        improved = True
        while improved and time.time() - t0 < budget_s:
            improved = False
            for i in others:
                for e in range(4):
                    for dlt in (-1, 1):
                        M2 = [m.copy() for m in Ms]
                        M2[i][e // 2, e % 2] += dlt
                        s = _score(spec, M2)
                        n += 1
                        if s and key(s) < key(cur):
                            cur, Ms, improved = s, M2, True
        if cur and key(cur) < key(best):
            best = cur
    return {"best": None if best is None else {"objective": best[0], "n_atoms": best[1], "matrices": best[2]},
            "wall_s": round(time.time() - t0, 2), "evaluations": n}
