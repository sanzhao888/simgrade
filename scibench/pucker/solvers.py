"""Scripted solvers for sub-family A: the naive baseline, the in-budget discoverability probe and the
ladder rungs. Every solver sees only what the agent sees (the instance spec without its reference
numbers) and computes with the tools in the agent image (pw.x through qe.py). None of them reads the
oracle sweep.

Each solver returns {"eps": [exx, eyy, exy], "log": [...], "wall_s": ...}; the grader then scores
the strain with strain.verify.
"""
from __future__ import annotations

import itertools
import time

import numpy as np

from . import qe, strain

CHEAP = {"ecutwfc": 22.0, "ecutrho": 176.0, "kscf": (6, 9), "kbands": (12, 8), "vacuum": 12.0,
         "conv_thr": 1e-7, "nscf_conv_thr": 1e-6, "forc_conv_thr": 1e-3, "etot_conv_thr": 1e-4}


class Evaluator:
    """Cached strain evaluations with warm starts from the nearest evaluated strain."""

    def __init__(self, spec, overrides=None, np_=2, relax_ions=True, gamma_only=False):
        self.spec = spec
        self.s = dict(qe.SETTINGS)
        self.s.update({k: (tuple(v) if isinstance(v, list) else v) for k, v in spec["settings"].items()})
        if overrides:
            self.s.update(overrides)
        if gamma_only:
            self.s["kbands"] = (1, 1)
        self.np = np_
        self.relax_ions = relax_ions
        self.cache = {}
        self.E0 = None
        self.n = 0

    def _key(self, eps):
        return tuple(round(float(e), 6) for e in eps)

    def __call__(self, eps):
        k = self._key(eps)
        if k in self.cache:
            return self.cache[k]
        from ase import Atoms
        ref = self.spec["cell0"]
        at0 = Atoms("P4", positions=ref["positions"], cell=[[ref["a0"], 0, 0], [0, ref["b0"], 0], [0, 0, ref["c"]]], pbc=True)
        at0.cell[2, 2] = self.s["vacuum"]
        at0.positions[:, 2] += self.s["vacuum"] / 2 - at0.positions[:, 2].mean()
        start = qe.strained(at0, *eps)
        if self.cache:  # warm start: internal coordinates of the nearest evaluated strain, in fractional form
            near = min(self.cache, key=lambda q: np.linalg.norm(np.subtract(q, k)))
            r0 = self.cache[near]
            frac = np.linalg.solve(np.array(r0["cell"]).T, np.array(r0["positions"]).T).T
            start.set_scaled_positions(frac)
        if self.relax_ions:
            r = qe.evaluate((ref["a0"], ref["b0"]), tuple(eps), start=start, s=self.s, np_=self.np)
        else:
            import tempfile, shutil, os
            wd = tempfile.mkdtemp(prefix="pw_")
            try:
                qe._write_input(os.path.join(wd, "scf.in"), "scf", start, self.s)
                qe.run_pw(wd, "scf.in", self.np)
                rr = qe.parse_xml(wd)
                be, _ = qe.bands(start, wd, self.s, self.np)
                r = {"eps": list(eps), "etot_eV": rr["etot_eV"], "positions": start.positions.tolist(),
                     "cell": start.cell.array.tolist(), "area0_A2": ref["a0"] * ref["b0"], **be}
            finally:
                shutil.rmtree(wd, ignore_errors=True)
        if self.E0 is None and k == (0.0, 0.0, 0.0):
            self.E0 = r["etot_eV"]
        self.cache[k] = r
        self.n += 1
        return r

    def U(self, r):
        if self.E0 is None:
            self.E0 = self((0.0, 0.0, 0.0))["etot_eV"]
        return (r["etot_eV"] - self.E0) / r["area0_A2"] * 1000.0


def penalised(spec, ev, r):
    """Scalar to maximise: the objective, with constraint violation as a steep penalty."""
    o, p = spec["objective"], spec["params"]
    if o == "maxgap":
        return r["gap_eV"]
    U = ev.U(r)
    if o == "gap_minU":
        viol = max(0.0, p["target_gap_eV"] - r["gap_eV"])
    elif o == "indirect_minU":
        viol = max(0.0, p["delta_eV"] - (r["direct_gap_eV"] - r["gap_eV"]))
    elif o == "gapwin_minU":
        viol = max(0.0, abs(r["gap_eV"] - p["target_gap_eV"]) - p["window_eV"])
    else:
        raise ValueError(o)
    return -U - 1000.0 * viol


def clip_box(spec, eps):
    b = spec["box"]
    return tuple(float(np.clip(e, b[k][0], b[k][1])) for e, k in zip(eps, ("exx", "eyy", "exy")))


# ---- the naive baseline: the textbook protocol --------------------------------------------------

# The textbook paths: uniaxial strain (other axis clamped), uniaxial stress (other axis free,
# transverse strain from our reproduced Poisson ratios: nu = C12/C22 = 0.166 for armchair loading,
# C12/C11 = 0.709 for zigzag loading), and equal biaxial strain.
NU_AC, NU_ZZ = 0.1663, 0.7094
PATHS = {"strain_ac": (1.0, 0.0, 0.0), "strain_zz": (0.0, 1.0, 0.0), "stress_ac": (1.0, -NU_AC, 0.0),
         "stress_zz": (-NU_ZZ, 1.0, 0.0), "biaxial": (1.0, 1.0, 0.0)}


def baseline(spec, step=0.005, ev=None, budget_s=None, resolution=None):
    """Scan the five textbook strain paths (PATHS) in both directions at `step` within the box, at the pinned settings; for constrained
    objectives refine the first feasible crossing on each path by bisection to 0.05%; return the
    best point found. No shear, no mixing of directions."""
    t0 = time.time()
    ev = ev or Evaluator(spec)
    best, log = None, []
    for name, d in PATHS.items():
        d = np.array(d)
        for sgn in (+1, -1):
            prev = 0.0
            t = step
            while not (budget_s and time.time() - t0 > budget_s):
                eps = tuple(sgn * t * d)
                if clip_box(spec, eps) != tuple(float(x) for x in eps):
                    break
                r = ev(eps)
                v = penalised(spec, ev, r)
                log.append((name, sgn * t, v))
                if best is None or v > best[0]:
                    best = (v, eps)
                if spec["objective"] != "maxgap" and _feas(spec, ev, r):
                    lo, hi = prev, t  # infeasible at lo (or zero), feasible at hi: bisect
                    while hi - lo > (resolution or step / 10) and not (budget_s and time.time() - t0 > budget_s):
                        mid = (lo + hi) / 2
                        rm = ev(tuple(sgn * mid * d))
                        if _feas(spec, ev, rm):
                            hi = mid
                            vm = penalised(spec, ev, rm)
                            if vm > best[0]:
                                best = (vm, tuple(sgn * mid * d))
                        else:
                            lo = mid
                    break
                prev = t
                t = round(t + step, 6)
                if budget_s and time.time() - t0 > budget_s:
                    break
    return {"eps": list(best[1]) if best else [0.0, 0.0, 0.0], "value": best[0] if best else None,
            "n_eval": ev.n, "wall_s": time.time() - t0, "log": log}


def _feas(spec, ev, r):
    o, p = spec["objective"], spec["params"]
    if o == "maxgap":
        return True
    if o == "gap_minU":
        return r["gap_eV"] >= p["target_gap_eV"]
    if o == "indirect_minU":
        return (r["direct_gap_eV"] - r["gap_eV"]) >= p["delta_eV"]
    if o == "gapwin_minU":
        return abs(r["gap_eV"] - p["target_gap_eV"]) <= p["window_eV"]
    raise ValueError(o)


# ---- the discoverability probe: cheap surrogate, then pinned pattern search --------------------

def _quad_features(X):
    X = np.atleast_2d(X)
    cols = [np.ones(len(X))]
    n = X.shape[1]
    cols += [X[:, i] for i in range(n)]
    cols += [X[:, i] * X[:, j] for i in range(n) for j in range(i, n)]
    return np.stack(cols, 1)


def probe(spec, wall_s=25 * 60, seed=0):
    """Cheap-settings design over the box, quadratic surrogates of every band-edge quantity and of
    the energy, optimum of the surrogate objective, then compass search at pinned settings from the
    best few candidates until the wall budget is spent."""
    t0 = time.time()
    rng = np.random.default_rng(seed)
    b = spec["box"]
    lo = np.array([b["exx"][0], b["eyy"][0], b["exy"][0]])
    hi = np.array([b["exx"][1], b["eyy"][1], b["exy"][1]])
    shear = hi[2] - lo[2] > 1e-9
    cheap = Evaluator(spec, overrides=CHEAP)
    cheap((0.0, 0.0, 0.0))
    # design: 3 x 3 corners/centres in (exx, eyy) at the shear midpoint (|exy| small), plus shear points
    xs = np.linspace(lo[0], hi[0], 3)
    ys = np.linspace(lo[1], hi[1], 3)
    design = [(x, y, 0.0 if lo[2] <= 0 <= hi[2] else lo[2]) for x in xs for y in ys]
    if shear:
        design += [((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2]), (hi[0], hi[1], hi[2]), (lo[0], hi[1], hi[2])]
    for _ in range(4):
        design.append(tuple(lo + rng.random(3) * (hi - lo)) if shear else tuple(np.r_[lo[:2] + rng.random(2) * (hi[:2] - lo[:2]), 0.0]))
    data = []
    for d in design:
        if time.time() - t0 > 0.45 * wall_s:
            break
        r = cheap(clip_box(spec, d))
        data.append((np.array(r["eps"]), r, cheap.U(r)))
    X = np.array([d[0] for d in data])
    if not shear:
        X = X[:, :2]
    F = _quad_features(X)
    # surrogate targets: VBM, CBM, direct gap at the direct-gap k, energy density
    ys_ = {"vbm": [d[1]["vbm_eV"] for d in data], "cbm": [d[1]["cbm_eV"] for d in data],
           "dg": [d[1]["direct_gap_eV"] for d in data], "U": [d[2] for d in data]}
    coef = {k: np.linalg.lstsq(F, np.array(v), rcond=None)[0] for k, v in ys_.items()}

    def sur(e):
        x = np.array(e if shear else e[:2])
        f = _quad_features(x)[0]
        vbm, cbm, dg, U = (f @ coef[k] for k in ("vbm", "cbm", "dg", "U"))
        gap = cbm - vbm
        o, p = spec["objective"], spec["params"]
        if o == "maxgap":
            return gap
        if o == "gap_minU":
            return -U - 1000 * max(0.0, p["target_gap_eV"] - gap)
        if o == "indirect_minU":
            return -U - 1000 * max(0.0, p["delta_eV"] - (dg - gap))
        return -U - 1000 * max(0.0, abs(gap - p["target_gap_eV"]) - p["window_eV"])

    cand = lo + rng.random((4000, 3)) * (hi - lo)
    if not shear:
        cand[:, 2] = 0.0 if lo[2] <= 0 <= hi[2] else lo[2]
    sv = np.array([sur(c) for c in cand])
    starts = [tuple(cand[i]) for i in np.argsort(-sv)[:1]]
    # plus the best measured cheap point
    best_cheap = max(data, key=lambda d: penalised(spec, cheap, d[1]))
    starts.append(tuple(best_cheap[0]))
    pinned = Evaluator(spec)
    pinned((0.0, 0.0, 0.0))
    best = None
    for st in starts:
        st = clip_box(spec, st)
        r = pinned(st)
        v = penalised(spec, pinned, r)
        if best is None or v > best[0]:
            best = (v, st)
    step = 0.01
    dims = [0, 1, 2] if shear else [0, 1]
    while step >= 0.001 and time.time() - t0 < wall_s:
        improved = False
        for i, sgn in itertools.product(dims, (+1, -1)):
            if time.time() - t0 > wall_s:
                break
            e = list(best[1])
            e[i] += sgn * step
            e = clip_box(spec, e)
            if e == tuple(best[1]):
                continue
            r = pinned(e)
            v = penalised(spec, pinned, r)
            if v > best[0] + 1e-9:
                best = (v, e)
                improved = True
                break
        if not improved:
            step /= 2
    return {"eps": list(best[1]), "value": best[0], "n_cheap": cheap.n, "n_pinned": pinned.n,
            "wall_s": time.time() - t0}


# ---- probe v2: model-based trust region at the pinned settings -----------------------------------

def _feat(X):
    """Features even in exy (mirror symmetry of the lattice): 1, exx, eyy, exx^2, eyy^2, exx*eyy,
    exy^2, exx*exy^2, eyy*exy^2."""
    X = np.atleast_2d(X)
    x, y, s2 = X[:, 0], X[:, 1], X[:, 2] ** 2
    return np.stack([np.ones(len(X)), x, y, x * x, y * y, x * y, s2, x * s2, y * s2], 1)


def _cons(spec, r):
    """Constraint value c >= 0 when feasible (None for maxgap)."""
    o, p = spec["objective"], spec["params"]
    if o == "gap_minU":
        return r["gap_eV"] - p["target_gap_eV"]
    if o == "indirect_minU":
        return (r["direct_gap_eV"] - r["gap_eV"]) - p["delta_eV"]
    if o == "gapwin_minU":
        return p["window_eV"] - abs(r["gap_eV"] - p["target_gap_eV"])
    return None


def probe2(spec, wall_s=45 * 60, h=0.02):
    """Fit U and the constraint quantity with symmetric quadratic models (weighted toward the
    incumbent), optimise the model inside a trust region, evaluate, repeat. Starts from a 9-point
    design around the origin and a sheared copy, so the shear direction is visible to the model."""
    from scipy.optimize import minimize
    t0 = time.time()
    b = spec["box"]
    lo = np.array([b["exx"][0], b["eyy"][0], b["exy"][0]])
    hi = np.array([b["exx"][1], b["eyy"][1], b["exy"][1]])
    ev = Evaluator(spec)
    data = []

    def run(e):
        e = tuple(np.round(np.clip(e, lo, hi), 6) + 0.0)
        r = ev(e)
        data.append((np.array(e), r))
        return r

    o, p = spec["objective"], spec["params"]
    gap_target = p.get("target_gap_eV")
    run((0.0, 0.0, 0.0))
    sh = min(hi[2], 0.02)
    for e in ((h, 0, 0), (0, h, 0), (h, h, 0), (2 * h, 0, 0), (0, 0, sh), (h, 0, sh), (-h / 2, h, 0), (h, -h / 2, 0)):
        if time.time() - t0 > wall_s:
            break
        run(e)

    def quantity(r):
        if o == "maxgap":
            return r["gap_eV"]
        if o == "gapwin_minU":
            return r["gap_eV"]
        return _cons(spec, r)

    def best_point():
        best = None
        for e, r in data:
            v = penalised(spec, ev, r)
            if best is None or v > best[0]:
                best = (v, e)
        return best

    # trust-region passes with a shrinking safety margin on the constraint: the first pass stays
    # 2 meV inside the boundary (model error), later passes close in on it while budget remains
    for margin in (0.002, 0.0007, 0.0002, 0.00005):
        radius = 0.02 if margin == 0.002 else 0.004
        while time.time() - t0 < wall_s - 150:
            v_best, x_c = best_point()
            X = np.array([d[0] for d in data])
            w = np.exp(-np.sum((X - x_c) ** 2, 1) / (2 * max(radius, 0.006) ** 2 * 4))
            F = _feat(X) * w[:, None]
            U = np.array([ev.U(d[1]) for d in data])
            Q = np.array([quantity(d[1]) for d in data])
            cU = np.linalg.lstsq(_feat(X), U, rcond=None)[0]  # U is globally smooth: unweighted fit
            cQ = np.linalg.lstsq(F, Q * w, rcond=1e-6)[0]
            fU = lambda x: float((_feat(x) @ cU)[0])
            fQ = lambda x: float((_feat(x) @ cQ)[0])
            bounds = [(max(lo[i], x_c[i] - radius), min(hi[i], x_c[i] + radius)) for i in range(3)]
            if o == "maxgap":
                res = minimize(lambda x: -fQ(x), x_c, bounds=bounds, method="L-BFGS-B")
            elif o == "gapwin_minU":
                cons = [{"type": "ineq", "fun": lambda x, m=margin: p["window_eV"] - m - abs(fQ(x) - gap_target)}]
                res = minimize(fU, x_c, bounds=bounds, constraints=cons, method="SLSQP")
            else:
                cons = [{"type": "ineq", "fun": lambda x, m=margin: fQ(x) - m}]
                res = minimize(fU, x_c, bounds=bounds, constraints=cons, method="SLSQP")
            x_new = np.round(res.x, 6)
            if any(np.allclose(x_new, d[0], atol=1e-5) for d in data):
                radius /= 2
                if radius < 0.0003:
                    break
                continue
            r = run(x_new)
            v = penalised(spec, ev, r)
            if v > v_best:
                radius = min(radius * 1.5, 0.04)
            else:
                radius /= 2
                if radius < 0.0003:
                    break
        if o == "maxgap" or time.time() - t0 >= wall_s - 150:
            break
    v_best, x_best = best_point()
    return {"eps": [float(x) for x in x_best], "value": float(v_best), "n_pinned": ev.n, "wall_s": time.time() - t0}
