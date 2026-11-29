"""Independent second setup for the numerical-truth gate: GPAW (PAW, plane waves, PBE).

Same reference cell and strain definition as the QE verifier, everything else independent: code,
PAW datasets, basis cutoff, eigensolver, relaxation algorithm. For each strain the internal
coordinates are relaxed with GPAW forces, then band energies are computed non-self-consistently
on the same 24x16 Gamma-centred grid the task uses.
"""

from __future__ import annotations

import time

import numpy as np


def point(vc, eps, ecut=500.0, kscf=(10, 14), grid=(24, 16), vacuum=15.0, fmax=0.005):
    from ase import Atoms
    from ase.optimize import BFGS
    from gpaw import GPAW, PW, FermiDirac

    from . import qe

    t0 = time.time()
    at0 = Atoms("P4", positions=vc["positions"], cell=vc["cell"], pbc=True)
    at0.cell[2, 2] = vacuum
    at0.positions[:, 2] += vacuum / 2 - at0.positions[:, 2].mean()
    at = qe.strained(at0, *eps)

    def make(**kw):
        return GPAW(
            mode=PW(ecut),
            xc="PBE",
            kpts={"size": (kscf[0], kscf[1], 1), "gamma": True},
            occupations=FermiDirac(0.0),
            convergence={"energy": 1e-7, "density": 1e-6},
            txt=None,
            symmetry={"point_group": True, "time_reversal": True},
            parallel={"domain": 1},
            **kw,
        )

    calc = make()
    at.calc = calc
    try:
        BFGS(at, logfile=None).run(fmax=fmax, steps=200)
    except Exception:
        calc = make(mixer={"backend": "pulay", "beta": 0.05, "nmaxold": 5, "weight": 50.0}, maxiter=600)
        at.calc = calc
        BFGS(at, logfile=None).run(fmax=fmax, steps=200)
    E = at.get_potential_energy()
    f = float(np.abs(at.get_forces()).max())
    n1, n2 = grid
    kpts = [(k1, k2, 0.0) for k1, k2, _ in qe.kgrid_irreducible(at, n1, n2)]
    nscf = calc.fixed_density(kpts=kpts, symmetry="off", nbands=12, convergence={"bands": 11}, txt=None)
    eig = np.array([nscf.get_eigenvalues(kpt=k) for k in range(len(kpts))])
    kfrac = np.array([[k[0], k[1]] for k in kpts])
    be = qe.band_edges(eig, kfrac, 10)
    return {
        "eps": list(eps),
        "etot_eV": float(E),
        "fmax_eV_A": f,
        "area0_A2": float(at0.cell[0, 0] * at0.cell[1, 1]),
        "positions": at.positions.tolist(),
        **be,
        "wall_s": time.time() - t0,
        "ecut_eV": ecut,
    }
