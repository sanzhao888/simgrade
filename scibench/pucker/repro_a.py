"""Reproduction stage for sub-family A (pristine and strained phosphorene), pinned settings.

Job functions (run on Modal via modal_app) and the scorer that compares against
lit/pucker/repro_targets.json. The "continuous" literature quantities (gap, band-edge positions,
direct/indirect) are evaluated on a dense REPRO_GRID, not the task's coarser grading grid.

Operational definitions, fixed before any strained result existed (2026-10-13):
  - uniaxial stress along one axis = that axis strained, the other relaxed (QE cell_dofree x / y)
  - "turns indirect" = the first strain on a 0.5% scan at which the gap is indirect by more than
    10 meV on REPRO_GRID (pristine phosphorene is already indirect by < 1 meV, VBM slightly off
    Gamma, which every paper still calls direct); the transition strain is the midpoint of the
    bracketing pair
  - stiffness from a quadratic fit of E(eps) at eps = 0, +-0.5%, +-1% (internal coordinates relaxed)
"""

from __future__ import annotations

import shutil
import tempfile

import numpy as np

from . import qe

REPRO_GRID = (48, 32)
INDIRECT_MEV = 10.0


def vc_pinned():
    r = qe.relax_cell()
    r["geometry"] = qe.geometry(r["positions"], r["cell"])
    return r


def _unit_from(vc):
    from ase import Atoms

    return Atoms("P4", positions=vc["positions"], cell=vc["cell"], pbc=True)


def point(vc, eps, full=False, grid=REPRO_GRID):
    """Relaxed-ion energy and band edges on the dense grid at strain eps of the vc cell."""
    s = dict(qe.SETTINGS)
    s["kbands"] = tuple(grid)
    at0 = _unit_from(vc)
    a0, b0 = at0.cell[0, 0], at0.cell[1, 1]
    start = qe.strained(at0, *eps)
    if full:
        wd = tempfile.mkdtemp(prefix="pw_")
        try:
            r = qe.evaluate((a0, b0), eps, start=start, s=s, workdir=wd)
            vac, spread = qe.vacuum_level(wd)
            r["vacuum_eV"], r["vacuum_flatness_eV"] = vac, spread
            r["vbm_vac_eV"], r["cbm_vac_eV"] = r["vbm_eV"] - vac, r["cbm_eV"] - vac
            at = _unit_from(r)
            r.update(qe.masses(at, wd, r["k_vbm"], r["k_cbm"], s=s))
            return r
        finally:
            shutil.rmtree(wd, ignore_errors=True)
    return qe.evaluate((a0, b0), eps, start=start, s=s)


def uniaxial(vc, axis, strain, grid=REPRO_GRID):
    """Uniaxial stress: strain `axis` ('ac' or 'zz') by `strain`, relax the other lattice vector."""
    s = dict(qe.SETTINGS)
    s["kbands"] = tuple(grid)
    at0 = _unit_from(vc)
    eps = (strain, 0.0, 0.0) if axis == "ac" else (0.0, strain, 0.0)
    start = qe.strained(at0, *eps)
    wd = tempfile.mkdtemp(prefix="pw_")
    try:
        r = qe.relax_cell(s=s, start=start, dofree="y" if axis == "ac" else "x", workdir=wd)
        at = _unit_from(r)
        be, _ = qe.bands(at, wd, s)
        r.update(be)
        r["eps_other"] = (r["b"] / at0.cell[1, 1] - 1) if axis == "ac" else (r["a"] / at0.cell[0, 0] - 1)
        r["axis"], r["strain"] = axis, strain
        return r
    finally:
        shutil.rmtree(wd, ignore_errors=True)


def jobs(vc):
    """Every reproduction job given the pinned vc-relax result."""
    J = []
    J.append(
        {
            "id": "repro/full/e0",
            "fn": "scibench.pucker.repro_a:point",
            "kwargs": {"vc": vc, "eps": [0, 0, 0], "full": True},
        }
    )
    for h in (0.005, 0.01):
        for name, e in (
            ("ac", [h, 0, 0]),
            ("acm", [-h, 0, 0]),
            ("zz", [0, h, 0]),
            ("zzm", [0, -h, 0]),
            ("bi", [h, h, 0]),
            ("bim", [-h, -h, 0]),
            ("sh", [0, 0, h]),
        ):
            J.append(
                {
                    "id": f"repro/stiff/{name}/{h}",
                    "fn": "scibench.pucker.repro_a:point",
                    "kwargs": {"vc": vc, "eps": e, "grid": [12, 8]},
                }
            )
    for e in (-0.06, -0.04, 0.04, 0.055):
        J.append(
            {"id": f"repro/biax/{e}", "fn": "scibench.pucker.repro_a:point", "kwargs": {"vc": vc, "eps": [e, e, 0]}}
        )
    for axis, lo, hi in (("zz", -0.12, 0.14), ("ac", -0.10, 0.10)):
        for st in np.round(np.arange(lo, hi + 1e-9, 0.005), 4):
            J.append(
                {
                    "id": f"repro/uni/{axis}/{st:+.3f}",
                    "fn": "scibench.pucker.repro_a:uniaxial",
                    "kwargs": {"vc": vc, "axis": axis, "strain": float(st)},
                }
            )
    for j in J:
        j["cpu"] = 2
    return J
