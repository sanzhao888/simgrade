"""Screen candidate instances on the oracle sweep (interpolated): textbook-path baseline vs the
best point anywhere in the box. Screening only; references come from real pinned evaluations."""

import itertools
import json

import numpy as np
from scipy.interpolate import RegularGridInterpolator

from .solvers import PATHS


def load(path):
    R = {}
    for l in open(path):
        r = json.loads(l)
        if r["ok"]:
            x = r["result"]
            R[tuple(round(e, 3) for e in x["eps"])] = x
    # mirror shear
    for k, v in list(R.items()):
        if k[2] > 0:
            R[(k[0], k[1], -k[2])] = v
    xs = sorted({k[0] for k in R})
    ys = sorted({k[1] for k in R})
    ss = sorted({k[2] for k in R})
    E0 = R[(0.0, 0.0, 0.0)]["etot_eV"]
    A0 = R[(0.0, 0.0, 0.0)]["area0_A2"]

    def grid(f):
        return np.array([[[f(R[(x, y, s)]) for s in ss] for y in ys] for x in xs])

    G = {
        "gap": grid(lambda r: r["gap_eV"]),
        "dg": grid(lambda r: r["direct_gap_eV"]),
        "U": grid(lambda r: (r["etot_eV"] - E0) / A0 * 1000),
    }
    I = {k: RegularGridInterpolator((xs, ys, ss), v, method="cubic") for k, v in G.items()}
    return I, (xs, ys, ss)


def objective(I, spec, P):
    o, p = spec["objective"], spec["params"]
    g, dg, U = I["gap"](P), I["dg"](P), I["U"](P)
    if o == "maxgap":
        return g
    if o == "gap_minU":
        feas = g >= p["target_gap_eV"]
    elif o == "indirect_minU":
        feas = (dg - g) >= p["delta_eV"]
    else:
        feas = np.abs(g - p["target_gap_eV"]) <= p["window_eV"]
    return np.where(feas, -U, -np.inf)


def screen(I, spec, n=81):
    b = spec["box"]
    ax = [np.linspace(b[k][0], b[k][1], n if b[k][1] > b[k][0] else 1) for k in ("exx", "eyy", "exy")]
    P = np.array(list(itertools.product(*ax)))
    v = objective(I, spec, P)
    i = int(np.argmax(v))
    best = (float(v[i]), P[i].tolist())
    base = (-np.inf, None, None)
    for name, d in PATHS.items():
        d = np.array(d)
        for sgn in (1, -1):
            t = np.linspace(0, 0.2, 2001)[1:]
            Q = sgn * t[:, None] * d[None, :]
            ok = np.all(
                [
                    (Q[:, j] >= b[k][0] - 1e-12) & (Q[:, j] <= b[k][1] + 1e-12)
                    for j, k in enumerate(("exx", "eyy", "exy"))
                ],
                axis=0,
            )
            Q = Q[ok]
            if len(Q) == 0:
                continue
            vv = objective(I, spec, Q)
            j = int(np.argmax(vv))
            if vv[j] > base[0]:
                base = (float(vv[j]), Q[j].tolist(), name)
    return best, base
