"""Bicrystal geometry for symmetric tilt grain boundaries in FCC metals.

Lab frame: x = tilt axis (in the boundary plane), z = boundary normal.
Grain A (bottom) has crystal direction `normal` along +z. Grain B (top) is the
mirror image of A across the boundary plane; FCC is centrosymmetric, so the
mirror equals A rotated 180 degrees about z, which keeps B a proper rotation.

Atoms live on lattice planes z = j*d. Grain A owns planes j < 0, grain B owns
j >= 0 before B is rigidly translated by t = (tx, ty, tz).
"""
from __future__ import annotations

from functools import reduce
from math import gcd

import numpy as np

FCC_BASIS = np.array([[0, 0, 0], [0, .5, .5], [.5, 0, .5], [.5, .5, 0]])
RZ180 = np.diag([-1.0, -1.0, 1.0])
EV_PER_A2_TO_MJ_PER_M2 = 16021.766340


def prim(v):
    g = reduce(gcd, [abs(int(x)) for x in v if int(x) != 0])
    return tuple(int(x) // g for x in v)


def lattice_period(d, a):
    """Shortest FCC lattice vector length along integer direction d."""
    d = np.array(prim(d))
    n = float(np.linalg.norm(d))
    return n * a / 2 if d.sum() % 2 == 0 else n * a


def sigma_symmetric(hkl):
    s = sum(int(x) ** 2 for x in hkl)
    while s % 2 == 0:
        s //= 2
    return s


def rotation(xdir, normal):
    """Rows are the lab axes expressed in crystal coordinates: r_lab = R @ p."""
    x = np.array(xdir, float)
    z = np.array(normal, float)
    if abs(x @ z) > 1e-9:
        raise ValueError("tilt axis must lie in the boundary plane")
    y = np.cross(z, x)
    return np.array([x / np.linalg.norm(x), y / np.linalg.norm(y), z / np.linalg.norm(z)])


def grain_rotation(xdir, normal, grain):
    R = rotation(xdir, normal)
    return R if grain == "A" else RZ180 @ R


def misorientation_deg(xdir, normal):
    """Disorientation angle between A and B (minimum over cubic symmetry)."""
    RA = rotation(xdir, normal)
    return disorientation(RA, RZ180 @ RA)[0]


def disorientation(RA, RB):
    """(angle in degrees, axis in grain-A crystal coordinates) of the smallest rotation taking
    A to B over the cubic symmetry operators."""
    M = RA.T @ RB  # crystal-frame rotation taking A to B
    best, axis = 180.0, None
    for op in _cubic_ops():
        Q = op @ M
        c = (np.trace(Q) - 1) / 2
        ang = float(np.degrees(np.arccos(np.clip(c, -1, 1))))
        if ang < best - 1e-9:
            best = ang
            w = np.array([Q[2, 1] - Q[1, 2], Q[0, 2] - Q[2, 0], Q[1, 0] - Q[0, 1]])
            axis = w / np.linalg.norm(w) if np.linalg.norm(w) > 1e-9 else None
    return best, axis


def sigma_of(RA, RB, smax=2000):
    """Coincidence index: smallest odd s with s * (A-to-B rotation) an integer matrix."""
    M = RA.T @ RB
    for s in range(1, smax + 1, 2):
        if np.allclose(s * M, np.round(s * M), atol=1e-6):
            return s
    return None


def common_period(p1, p2, kmax=24, tol=1e-6):
    """Smallest length that is a whole number of both periods."""
    for k in range(1, kmax + 1):
        L = k * p1
        m = L / p2
        if abs(m - round(m)) < tol * max(1.0, m):
            return L
    return None


def _cubic_ops():
    import itertools
    ops = []
    for p in itertools.permutations(range(3)):
        for s in itertools.product([1, -1], repeat=3):
            m = np.zeros((3, 3))
            for i in range(3):
                m[i, p[i]] = s[i]
            if np.linalg.det(m) > 0:
                ops.append(m)
    return ops


def wrap_xy(pos, Lx, Ly):
    pos = np.array(pos, float, copy=True)
    pos[:, 0] = np.mod(pos[:, 0], Lx)
    pos[:, 1] = np.mod(pos[:, 1], Ly)
    pos[np.isclose(pos[:, 0], Lx, atol=1e-7), 0] = 0.0
    pos[np.isclose(pos[:, 1], Ly, atol=1e-7), 1] = 0.0
    return pos


def lattice_points(R, a, Lx, Ly, zlo, zhi):
    """All lattice points of the rotated FCC lattice with 0<=x<Lx, 0<=y<Ly, zlo<=z<zhi.

    Lx, Ly must be lattice periods so the in-plane wrap is exact.
    """
    corners = np.array([[x, y, z] for x in (0, Lx) for y in (0, Ly) for z in (zlo, zhi)])
    pc = corners @ R / a  # crystal coords (R orthonormal: p = R^T r)
    lo = np.floor(pc.min(0)) - 1
    hi = np.ceil(pc.max(0)) + 1
    g = np.stack(np.meshgrid(*[np.arange(lo[i], hi[i] + 1) for i in range(3)], indexing="ij"), -1).reshape(-1, 3)
    P = (g[:, None, :] + FCC_BASIS[None]).reshape(-1, 3) * a
    r = P @ R.T
    r = r[(r[:, 2] >= zlo) & (r[:, 2] < zhi)]
    r = wrap_xy(r, Lx, Ly)
    key = np.round(r, 5)
    _, idx = np.unique(key, axis=0, return_index=True)
    r = r[np.sort(idx)]
    return r[np.lexsort((r[:, 0], r[:, 1], r[:, 2]))]


def plane_spacing(R, a, Lx, Ly):
    pts = lattice_points(R, a, Lx, Ly, -0.01, 3 * a)
    zs = np.unique(np.round(pts[:, 2], 6))
    return float(np.min(np.diff(zs)))
