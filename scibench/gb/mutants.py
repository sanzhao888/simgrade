"""Semantic mutants and invariants built from the oracle structure.

A mutant is a plausible wrong answer. `expect` says what the verifier must do:
  reject  -> invalid, reward exactly 0
  drop    -> valid, but reward well below the oracle's (<= DROP_MAX)
An invariant is a change that must not move the score (>= INVARIANT_MIN).
"""
from __future__ import annotations

import numpy as np

from .geometry import lattice_points, wrap_xy
from .spec import build, grain

DROP_MAX = 0.9
INVARIANT_MIN = 0.98


def _split(spec, pos, groups):
    """Indices of grain-B atoms (free atoms above the GB midplane plus the top slab)."""
    zb, zt = pos[groups == 0, 2].max(), pos[groups == 2, 2].min()
    mid = 0.5 * (zb + zt)
    return np.where((groups == 2) | ((groups == 1) & (pos[:, 2] > mid)))[0], mid


def _gb_free(pos, groups, mid, half=2.5):
    return np.where((groups == 1) & (np.abs(pos[:, 2] - mid) < half))[0]


def single_crystal(spec, pos, groups):
    """Replace grain B by grain A's lattice: no boundary at all (gamma would be ~0)."""
    p, g = build(spec)
    RA, d = grain(spec, "A")[:2]
    _, dB, nf, nx, offB = grain(spec, "B")
    upper = lattice_points(RA, spec["a0"], spec["Lx"], spec["Ly"], -0.5 * d, (nf + nx - 0.5) * dB + offB)
    keepA = np.where(p[:, 2] < -0.5 * d)[0]
    gu = np.where(upper[:, 2] >= (nf - 0.5) * dB + offB, 2, 1)
    return np.vstack([p[keepA], upper]), np.concatenate([g[keepA], gu]), None


def overlap(spec, pos, groups):
    _, mid = _split(spec, pos, groups)
    i = _gb_free(pos, groups, mid)[0]
    return np.vstack([pos, pos[i] + [0.3, 0, 0]]), np.append(groups, 1), None


def missing_bulk_atoms(spec, pos, groups):
    zb = pos[groups == 0, 2].max()
    zone = np.where((groups == 1) & (pos[:, 2] > zb) & (pos[:, 2] < zb + spec["bulk_zone"] * 0.8))[0]
    keep = np.setdiff1d(np.arange(len(pos)), zone[:3])
    return pos[keep], groups[keep], None


def bulk_vacancies(spec, pos, groups):
    """Three vacancies inside grain B, between the boundary and the bulk zone."""
    zt = pos[groups == 2, 2].min()
    zb = pos[groups == 0, 2].max()
    mid = 0.5 * (zb + zt)
    lo, hi = mid + 4.0, zt - spec["bulk_zone"] - 1.0
    cand = np.where((groups == 1) & (pos[:, 2] > lo) & (pos[:, 2] < hi))[0]
    keep = np.setdiff1d(np.arange(len(pos)), cand[:: max(1, len(cand) // 3)][:3])
    return pos[keep], groups[keep], None


def unrelaxed_stack(spec, pos, groups):
    """The as-built bicrystal before any search (zero translation, small gap)."""
    p, g = build(spec, (0.0, 0.0, 1.0))
    return p, g, None


def mirrored_registry(spec, pos, groups):
    """Oracle mirrored through the GB midplane, slabs relabelled. A symmetric tilt
    boundary maps onto itself, so this is the same boundary in the wrong registry
    against the frozen grain-A reference slab."""
    q = pos.copy()
    zb, zt = pos[groups == 0, 2].max(), pos[groups == 2, 2].min()
    q[:, 2] = (zb + zt) - q[:, 2]
    g = np.where(groups == 0, 2, np.where(groups == 2, 0, 1))
    return q, g, None


def oracle_shifted(spec, pos, groups):
    """Oracle with grain B rigidly moved by a non-lattice in-plane vector."""
    iB, _ = _split(spec, pos, groups)
    q = pos.copy()
    q[iB, 0] += 0.37 * spec["csl_period"][0]
    q[iB, 1] += 0.23 * spec["csl_period"][1]
    q[iB, 2] += 1.0  # keep clear of overlaps so the verifier relaxes it
    return wrap_xy(q, spec["Lx"], spec["Ly"]), groups, None


def extra_gb_atoms(spec, pos, groups, n=2, seed=3):
    rng = np.random.default_rng(seed)
    _, mid = _split(spec, pos, groups)
    dnn = spec["a0"] / np.sqrt(2)
    q, g = pos.copy(), groups.copy()
    added = 0
    for _ in range(5000):
        p = np.array([rng.uniform(0, spec["Lx"]), rng.uniform(0, spec["Ly"]), mid + rng.uniform(-1.5, 1.5)])
        dd = q - p
        dd[:, 0] -= spec["Lx"] * np.round(dd[:, 0] / spec["Lx"])
        dd[:, 1] -= spec["Ly"] * np.round(dd[:, 1] / spec["Ly"])
        if np.sqrt((dd ** 2).sum(1)).min() > 0.6 * dnn:
            q, g = np.vstack([q, p]), np.append(g, 1)
            added += 1
            if added == n:
                break
    return q, g, None


def remove_gb_atoms(spec, pos, groups, n=2, seed=4):
    rng = np.random.default_rng(seed)
    _, mid = _split(spec, pos, groups)
    cand = _gb_free(pos, groups, mid)
    drop = rng.choice(cand, size=min(n, len(cand)), replace=False)
    keep = np.setdiff1d(np.arange(len(pos)), drop)
    return pos[keep], groups[keep], None


def adatom_outside(spec, pos, groups):
    top = pos[groups == 2]
    p = top[np.argmax(top[:, 2])] + [0, 0, spec["a0"] / np.sqrt(2)]
    return np.vstack([pos, p]), np.append(groups, 1), None


def slab_tampered(spec, pos, groups):
    q = pos.copy()
    i = np.where(groups == 0)[0]
    q[i[: len(i) // 2], 2] += 0.05
    return q, groups, None


def cell_strained(spec, pos, groups):
    """Stretch the in-plane cell 2% (would lower energy per area if accepted)."""
    q = pos.copy()
    q[:, 0] *= 1.02
    return q, groups, {"Lx": spec["Lx"] * 1.02}


def all_free(spec, pos, groups):
    """Relabel every atom as free, so nothing is held to the bicrystal."""
    return pos, np.ones_like(groups), None


def too_many_atoms(spec, pos, groups):
    q, g, _ = extra_gb_atoms(spec, pos, groups, n=spec["n_max"] - len(pos) + 1, seed=7)
    return q, g, None


MUTANTS = {
    "single_crystal": ("reject", single_crystal),
    "overlap": ("reject", overlap),
    "missing_bulk_atoms": ("reject", missing_bulk_atoms),
    "bulk_vacancies": ("drop", bulk_vacancies),
    # at zero translation some boundaries put atoms almost on top of each other, which the
    # overlap check rejects; either way it must score 0
    "unrelaxed_stack": ("reject_or_drop", unrelaxed_stack),
    "mirrored_registry": ("reject", mirrored_registry),
    "oracle_shifted": ("reject_or_drop", oracle_shifted),
    "extra_gb_atoms": ("drop", extra_gb_atoms),
    "remove_gb_atoms": ("drop", remove_gb_atoms),
    "adatom_outside": ("reject", adatom_outside),
    "slab_tampered": ("reject", slab_tampered),
    "cell_strained": ("reject", cell_strained),
    "all_free": ("reject", all_free),
    "too_many_atoms": ("reject", too_many_atoms),
}


def jitter(spec, pos, groups, seed=11):
    rng = np.random.default_rng(seed)
    q = pos.copy()
    f = groups == 1
    q[f] += rng.normal(0, 0.05, size=(int(f.sum()), 3))
    return q, groups, None


def permuted(spec, pos, groups, seed=12):
    perm = np.random.default_rng(seed).permutation(len(pos))
    return pos[perm], groups[perm], None


def csl_shift(spec, pos, groups):
    """Whole bicrystal moved by one CSL period along x: the same structure."""
    q = pos.copy()
    q[:, 0] += spec["csl_period"][0]
    return wrap_xy(q, spec["Lx"], spec["Ly"]), groups, None


INVARIANTS = {"jitter_0.05A": jitter, "atom_order_permuted": permuted, "csl_period_shift": csl_shift}


def cell_for(spec, override):
    lz = 100.0
    Lx = (override or {}).get("Lx", spec["Lx"])
    return np.diag([Lx, spec["Ly"], lz])
