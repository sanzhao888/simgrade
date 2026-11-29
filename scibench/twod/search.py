"""Exhaustive, provably complete search for the optimal commensurate supercell.

Why the search is finite and complete (recorded with every result as `proof`):

1. Basis freedom. Replacing every M_i by M_i G with the same G in SL(2, Z) changes no scored
   quantity: F_i = S_r G (S_i G)^-1 = S_r S_i^-1, and det(M_i G) = det(M_i). So the reference
   layer's matrix can be taken in column Hermite normal form M_r = [[a, b], [0, d]], a, d >= 1,
   0 <= b < a (every full-rank sublattice of Z^2 has exactly one such basis). Its columns are
   a*a1 and b*a1 + d*a2 of the reference lattice.
2. Index bound. det F_i = area(S_r) / area(S_i) = s1*s2 <= hi^2, where hi bounds the principal
   stretches allowed by the strain bound, so det M_i >= ceil(a*d * Omega_r / (Omega_i * hi^2)) and
   N >= LB(a*d) = n_r*a*d + sum_i n_i * ceil(a*d * Omega_r / (Omega_i * hi^2)), increasing in a*d.
   Every a*d with LB(a*d) > N_cap (or > the incumbent atom count) is excluded.
3. Column bound. Column k of S_i is F_i^-1 times column k of S_r. With singular values of F_i in
   [lo, hi], |s_i,k| lies in [|s_r,k| / hi, |s_r,k| / lo], and its direction differs from that of
   R(-theta_i) s_r,k by at most asin((hi - lo)/(hi + lo)) (largest angle a symmetric matrix with
   eigenvalue ratio hi/lo can turn a vector). theta_i lies in a known union of intervals (the twist
   windows summed along the stack, modulo the stacking periods). So each column of M_i is one of the
   finitely many lattice vectors of layer i in an annular sector, all of which are enumerated.
5. Sector replicates. theta_i is allowed modulo g, so the sector is searched at theta_c + m g for
   each m. If (m - m') g is a rotation Q of layer i's lattice (60 deg hexagonal, 180 deg
   rectangular) and a multiple of the stacking period of each adjacent pair containing layer i,
   then M_i -> P_Q M_i (P_Q the integer matrix of Q) maps the solutions of sector m onto those of
   sector m' with the same strain (Q is orthogonal), the same atom count and the same reduced
   twists, so only one sector per equivalence class is searched.
4. For min_strain the strain bound is the incumbent (initially the naive baseline), so a cell
   better than the incumbent cannot be missed. For min_atoms the strain bound is the cap.
Candidates pass the screen with a relative slack of 1e-7; the decision on each one is made by the
grader's own code (twodv.metric).
"""
from __future__ import annotations

import math
import time

import numpy as np

from .twodv import metric

SLACK = 1e-7


def _wrap(x):
    """wrap radians to (-pi, pi]"""
    return x - 2 * np.pi * np.floor((x + np.pi) / (2 * np.pi))


def stretch_bounds(mode, eps):
    if mode == "ref":
        return max(1.0 - eps, 1e-6), 1.0 + eps
    return (1.0 + eps) ** -2, (1.0 + eps) ** 2


def layer_strain(mode, smax, smin):
    if mode == "ref":
        return np.maximum(smax - 1.0, 1.0 - smin)
    return np.sqrt(np.maximum(smax, 1.0 / smin)) - 1.0


def inv2(S):
    """closed-form inverse of a stack of 2x2 matrices"""
    a, b, c, d = S[..., 0, 0], S[..., 0, 1], S[..., 1, 0], S[..., 1, 1]
    det = a * d - b * c
    out = np.empty_like(S)
    out[..., 0, 0], out[..., 0, 1], out[..., 1, 0], out[..., 1, 1] = d / det, -b / det, -c / det, a / det
    return out


def polar_np(F):
    a, b, c, d = F[..., 0, 0], F[..., 0, 1], F[..., 1, 0], F[..., 1, 1]
    E, Fh, G, H = (a + d) / 2.0, (a - d) / 2.0, (c + b) / 2.0, (c - b) / 2.0
    Q, R = np.hypot(E, H), np.hypot(Fh, G)
    return np.degrees(np.arctan2(H, E)), Q + R, Q - R


class Problem:
    def __init__(self, spec):
        self.spec = spec
        self.L = len(spec["layers"])
        self.r = spec["reference_layer"]
        self.mode = spec["strain_mode"]
        self.A = [np.array(metric.lattice(l), dtype=float) for l in spec["layers"]]
        self.Ainv = [np.linalg.inv(A) for A in self.A]
        self.n = [l["atoms_per_cell"] for l in spec["layers"]]
        self.omega = [abs(np.linalg.det(A)) for A in self.A]
        self.k = [l["rot_order"] for l in spec["layers"]]
        W = spec["twist_windows"]
        self.P = [None] + [metric.period_deg(self.k[j], self.k[j - 1]) for j in range(1, self.L)]
        # allowed rotation of each layer relative to r: [lo, hi] + g Z (degrees)
        self.allowed = {}
        for i in range(self.L):
            if i == self.r:
                continue
            js = range(self.r + 1, i + 1) if i > self.r else range(i + 1, self.r + 1)
            sgn = 1 if i > self.r else -1
            lo = sum(W[j - 1][0] if sgn > 0 else -W[j - 1][1] for j in js)
            hi = sum(W[j - 1][1] if sgn > 0 else -W[j - 1][0] for j in js)
            lcm = 1
            for j in js:
                l = int(round(360.0 / self.P[j]))
                lcm = lcm * l // math.gcd(lcm, l)
            g = 360.0 / lcm
            if hi - lo >= g:
                raise ValueError("twist window wider than the stacking period")
            self.allowed[i] = (lo, hi, g)
        # replicate sectors theta_c + m g, m = 0 .. 360/g - 1, up to equivalence (docstring point 5):
        # m ~ m' when (m - m') g is a rotation symmetry of layer i's lattice and a multiple of the
        # stacking period of every adjacent pair that contains layer i.
        self.reps = {}
        for i, (lo, hi, g) in self.allowed.items():
            q = 60 if spec["layers"][i]["lattice"] == "hexagonal" else 180
            Ps = [int(round(self.P[j])) for j in (i, i + 1) if 1 <= j < self.L]
            gi, nrep = int(round(g)), int(round(360 / g))
            reps = []
            for m in range(nrep):
                if not any(((m - m2) * gi) % q == 0 and all(((m - m2) * gi) % P == 0 for P in Ps) for m2 in reps):
                    reps.append(m)
            self.reps[i] = reps

    # ---- bounds -------------------------------------------------------------------------------
    def bounds(self, eps):
        lo, hi = stretch_bounds(self.mode, eps)
        lo, hi = lo * (1 - SLACK), hi * (1 + SLACK)
        phi = math.asin(min(1.0, (hi - lo) / (hi + lo))) + SLACK
        return lo, hi, phi

    def lb_atoms(self, dr, hi):
        n = self.n[self.r] * dr
        for i in range(self.L):
            if i != self.r:
                n += self.n[i] * max(1, math.ceil(dr * self.omega[self.r] / (self.omega[i] * hi * hi) - 1e-9))
        return n

    def max_index(self, ncap, hi):
        lo_d, hi_d = 1, 1
        if self.lb_atoms(1, hi) > ncap:
            return 0
        while self.lb_atoms(hi_d * 2, hi) <= ncap:
            hi_d *= 2
        hi_d *= 2
        lo_d = hi_d // 2
        while hi_d - lo_d > 1:
            m = (lo_d + hi_d) // 2
            if self.lb_atoms(m, hi) <= ncap:
                lo_d = m
            else:
                hi_d = m
        return lo_d

    # ---- annular-sector lattice search -----------------------------------------------------------
    def match(self, i, T, bnd):
        """For target vectors T (K x 2, Cartesian, reference frame) return (idx, k) with k integer
        lattice coordinates of layer-i vectors v satisfying the column bound of the docstring."""
        lo, hi, phi = bnd
        alo, ahi, g = self.allowed[i]
        w = math.radians(0.5 * (ahi - alo))
        beta = w + phi
        rho = np.hypot(T[:, 0], T[:, 1])
        alpha = np.arctan2(T[:, 1], T[:, 0])
        Ai, Aiv = self.A[i], self.Ainv[i]
        rown = np.hypot(Aiv[:, 0], Aiv[:, 1])
        out_idx, out_k = [], []
        for m in self.reps[i]:
            tc = math.radians(0.5 * (alo + ahi) + m * g)
            c, s = math.cos(tc), math.sin(tc)
            p0 = np.stack([c * T[:, 0] + s * T[:, 1], -s * T[:, 0] + c * T[:, 1]], axis=1)  # R(-tc) T
            x0 = p0 @ Aiv.T
            rcov = rho * (2 * math.sin(beta / 2) / lo + max(1 / lo - 1, 1 - 1 / hi)) + 1e-9
            h = np.ceil(rcov.max() * rown).astype(int) + 1
            g1, g2 = np.meshgrid(np.arange(-h[0], h[0] + 1), np.arange(-h[1], h[1] + 1), indexing="ij")
            off = np.stack([g1.ravel(), g2.ravel()], axis=1)
            base = np.rint(x0).astype(np.int64)
            # chunk to bound memory
            step = max(1, 4_000_000 // len(off))
            for s0 in range(0, len(T), step):
                K = base[s0:s0 + step, None, :] + off[None, :, :]
                V = K @ Ai.T
                vr = np.hypot(V[..., 0], V[..., 1])
                r0 = rho[s0:s0 + step, None]
                ok = (vr >= r0 / hi) & (vr <= r0 / lo) & (vr > 0)
                if not ok.any():
                    continue
                da = _wrap(alpha[s0:s0 + step, None] - np.arctan2(V[..., 1], V[..., 0]) - tc)
                ok &= np.abs(da) <= beta
                ii, jj = np.nonzero(ok)
                if len(ii):
                    out_idx.append(ii + s0)
                    out_k.append(K[ii, jj])
        if not out_idx:
            return np.zeros(0, int), np.zeros((0, 2), np.int64)
        idx, kk = np.concatenate(out_idx), np.concatenate(out_k)
        # replicate sectors can overlap at the edges: dedupe
        key = np.unique(np.concatenate([idx[:, None], kk], axis=1), axis=0)
        return key[:, 0], key[:, 1:]

    # ---- per-layer options for a row of reference cells (fixed a, d; several b) -----------------
    def layer_options(self, i, a, d, C1, bl2, C2, bnd, eps_max):
        """C1: candidate first columns (shared by all b); (bl2, C2): candidate second columns with the
        b they belong to. Returns the admissible pairs with their b label, or None."""
        lo, hi, phi = bnd
        n1, n2 = len(C1), len(C2)
        if not n1 or not n2:
            return None
        M = np.empty((n2, n1, 2, 2), dtype=np.int64)
        M[..., 0, 0] = C1[None, :, 0]
        M[..., 1, 0] = C1[None, :, 1]
        M[..., 0, 1] = C2[:, None, 0]
        M[..., 1, 1] = C2[:, None, 1]
        bl = np.repeat(bl2, n1)
        M = M.reshape(-1, 2, 2)
        dt = M[:, 0, 0] * M[:, 1, 1] - M[:, 0, 1] * M[:, 1, 0]
        keep = dt > 0
        M, bl = M[keep], bl[keep]
        if not len(M):
            return None
        Ar = self.A[self.r]
        Sr = np.empty((len(M), 2, 2))
        Sr[:, :, 0] = a * Ar[:, 0]
        Sr[:, :, 1] = bl[:, None] * Ar[:, 0][None] + d * Ar[:, 1][None]
        F = Sr @ inv2(self.A[i][None] @ M.astype(float))
        th, smax, smin = polar_np(F)
        ok = (smax <= hi) & (smin >= lo)
        alo, ahi, g = self.allowed[i]
        c = 0.5 * (alo + ahi)
        dth = (th - c + g / 2) % g - g / 2
        ok &= np.abs(dth) <= 0.5 * (ahi - alo) + 1e-6
        st = layer_strain(self.mode, smax, smin)
        ok &= st <= eps_max * (1 + SLACK) + 1e-15
        if not ok.any():
            return None
        M = M[ok]
        return {"M": M, "b": bl[ok], "theta": th[ok], "strain": st[ok],
                "atoms": self.n[i] * (M[:, 0, 0] * M[:, 1, 1] - M[:, 0, 1] * M[:, 1, 0])}


def solve(spec, init_bound=None, time_limit=None, log=None):
    """Exact optimum. init_bound: for min_strain an upper bound on the optimal strain (a known
    admissible cell's strain); for min_atoms an upper bound on the optimal atom count.

    Screening is vectorized; only candidates that could improve on the incumbent by more than the
    tie tolerance are decided by the grader's code. Cells tying the incumbent are counted from the
    screen (n_ties) and up to 20 are kept."""
    pb = Problem(spec)
    obj = spec["objective"]
    ncap = spec["max_atoms"]
    t0 = time.time()
    if obj == "min_strain":
        eps = init_bound if init_bound is not None else 0.5
        nbest = ncap
    else:
        eps = spec["max_strain"]
        nbest = min(ncap, init_bound) if init_bound is not None else ncap
    bnd = pb.bounds(eps)
    D = pb.max_index(ncap if obj == "min_strain" else nbest, bnd[1])
    best = None          # (objective, matrices, eval)
    ties, n_ties = [], 0
    stats = {"index_bound_initial": D, "hnf_cells_bounded": 0, "col1_hits": 0, "pairs_screened": 0,
             "candidates_exact": 0, "improvements": []}
    Ar = pb.A[pb.r]
    others = [i for i in range(pb.L) if i != pb.r]
    adj = [j for j in range(1, pb.L) if j != pb.r and j - 1 != pb.r]   # twist pairs not involving r
    max_aspect = spec.get("max_aspect")

    def exact(Ms):
        ev = metric.evaluate(spec, [((int(M[0, 0]), int(M[0, 1])), (int(M[1, 0]), int(M[1, 1]))) for M in Ms])
        return ev, metric.constraints(spec, ev)

    a = 0
    while a < D:
        a += 1
        if time_limit and time.time() - t0 > time_limit:
            stats["timed_out"] = True
            break
        col1 = (a * Ar[:, 0])[None]
        c1 = {}
        for i in others:
            _, k = pb.match(i, col1, bnd)
            c1[i] = k
        if any(len(c1[i]) == 0 for i in others):
            continue
        stats["col1_hits"] += 1
        for d in range(1, D // a + 1):
            if obj == "min_atoms" and pb.lb_atoms(a * d, bnd[1]) > nbest:
                break
            if a * d > D:
                break
            bs = np.arange(a)
            T = bs[:, None] * Ar[:, 0][None] + d * Ar[:, 1][None]
            stats["hnf_cells_bounded"] += a
            c2 = {}
            alive = np.ones(a, bool)
            for i in others:
                idx, k = pb.match(i, T, bnd)
                c2[i] = (idx, k)
                has = np.zeros(a, bool)
                has[idx] = True
                alive &= has
            if not alive.any():
                continue
            row = {}
            for i in others:
                idx, k = c2[i]
                sel_b = alive[idx]
                stats["pairs_screened"] += len(c1[i]) * int(sel_b.sum())
                o = pb.layer_options(i, a, d, c1[i], idx[sel_b], k[sel_b], bnd, eps)
                if o is None:
                    break
                row[i] = o
            if len(row) != len(others):
                continue
            common = None
            for i in others:
                u = np.unique(row[i]["b"])
                common = u if common is None else np.intersect1d(common, u)
            for b in common:
                Mr = np.array([[a, b], [0, d]], dtype=np.int64)
                if max_aspect is not None:  # cell shape is a property of the reference sublattice alone
                    Sr = Ar @ Mr
                    if metric.cell_shape(((Sr[0, 0], Sr[0, 1]), (Sr[1, 0], Sr[1, 1])))["aspect"] > max_aspect * (1 + SLACK):
                        stats["shape_skipped"] = stats.get("shape_skipped", 0) + 1
                        continue
                opts = {}
                for i in others:
                    sb = row[i]["b"] == b
                    opts[i] = {k_: v[sb] for k_, v in row[i].items()}
                # vectorized product over the other layers' options
                sizes = [len(opts[i]["M"]) for i in others]
                if np.prod(sizes) > 5_000_000:
                    raise RuntimeError(f"combination blow-up {sizes}")
                grid = np.meshgrid(*[np.arange(n) for n in sizes], indexing="ij")
                sel = {i: g.ravel() for i, g in zip(others, grid)}
                st = np.max(np.stack([opts[i]["strain"][sel[i]] for i in others]), axis=0)
                atoms = pb.n[pb.r] * a * d + sum(opts[i]["atoms"][sel[i]] for i in others)
                ok = atoms <= ncap
                th = {pb.r: np.zeros(len(st))}
                for i in others:
                    th[i] = opts[i]["theta"][sel[i]]
                for j in adj:
                    w = spec["twist_windows"][j - 1]
                    P = pb.P[j]
                    c = 0.5 * (w[0] + w[1])
                    dt = th[j] - th[j - 1]
                    dt = dt - P * np.floor((dt - c) / P + 0.5)
                    ok &= (dt >= w[0] - 1e-6) & (dt <= w[1] + 1e-6)
                if obj == "min_strain":
                    f = st
                    ok &= st <= eps * (1 + SLACK)
                else:
                    f = atoms.astype(float)
                    ok &= (st <= eps * (1 + SLACK)) & (atoms <= nbest)
                if not ok.any():
                    continue
                fb = best[0] if best is not None else (eps if obj == "min_strain" else float(nbest))
                cand = np.nonzero(ok)[0]
                tie = ok & (f <= fb * (1 + metric.SNAP)) & (f >= fb * (1 - metric.SNAP))
                imp = np.nonzero(ok & (f < fb * (1 - metric.SNAP) * (1 + 1e-12)))[0] if best is not None else cand
                if best is not None:
                    n_ties += int(tie.sum())
                    for t in np.nonzero(tie)[0][: max(0, 20 - len(ties))]:
                        ties.append([None])  # placeholder filled below
                        Ms = [Mr if q == pb.r else opts[q]["M"][sel[q][t]] for q in range(pb.L)]
                        ties[-1] = [m.tolist() for m in Ms]
                for t in imp[np.argsort(f[imp], kind="stable")]:
                    Ms = [Mr if q == pb.r else opts[q]["M"][sel[q][t]] for q in range(pb.L)]
                    stats["candidates_exact"] += 1
                    ev, bad = exact(Ms)
                    if bad:
                        continue
                    fv = metric.objective(spec, ev)
                    if best is not None and fv >= best[0] * (1 - metric.SNAP):
                        continue
                    best = (fv, [m.tolist() for m in Ms], ev)
                    ties, n_ties = [best[1]], 1
                    stats["improvements"].append({"t": round(time.time() - t0, 3), "objective": fv,
                                                  "n_atoms": ev["n_atoms"], "hnf": [a, int(b), d]})
                    if log:
                        log(f"improved: {fv} N={ev['n_atoms']} hnf=({a},{b},{d})")
                    if obj == "min_strain":
                        eps = fv
                        bnd = pb.bounds(eps)
                        D = min(D, pb.max_index(ncap, bnd[1]))
                    else:
                        nbest = int(fv)
                        D = min(D, pb.max_index(nbest, bnd[1]))
                    break   # remaining candidates of this cell are re-screened against the new bound below
                else:
                    continue
                # re-screen this reference cell's remaining candidates against the improved incumbent
                rest = ok & (f < best[0] * (1 - metric.SNAP) * (1 + 1e-12))
                for t in np.nonzero(rest)[0][np.argsort(f[rest], kind="stable")]:
                    Ms = [Mr if q == pb.r else opts[q]["M"][sel[q][t]] for q in range(pb.L)]
                    stats["candidates_exact"] += 1
                    ev, bad = exact(Ms)
                    if bad:
                        continue
                    fv = metric.objective(spec, ev)
                    if fv < best[0] * (1 - metric.SNAP):
                        best = (fv, [m.tolist() for m in Ms], ev)
                        ties, n_ties = [best[1]], 1
                        stats["improvements"].append({"t": round(time.time() - t0, 3), "objective": fv,
                                                      "n_atoms": ev["n_atoms"], "hnf": [a, int(b), d]})
                if obj == "min_strain":
                    eps = best[0]
                    bnd = pb.bounds(eps)
                    D = min(D, pb.max_index(ncap, bnd[1]))
                else:
                    nbest = int(best[0])
                    D = min(D, pb.max_index(nbest, bnd[1]))
    stats["index_bound_final"] = D
    stats["n_ties_screened"] = n_ties
    stats["wall_s"] = round(time.time() - t0, 3)
    return {"best": None if best is None else {"objective": best[0], "matrices": best[1], "eval": best[2]},
            "ties": ties[:20], "stats": stats, "complete": not stats.get("timed_out", False),
            "proof": __doc__.split("\n\n", 1)[1].strip()}
