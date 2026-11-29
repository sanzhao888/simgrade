"""Classical potentials for phosphorene through LAMMPS, for the classical-vs-DFT comparison.

sw     Stillinger-Weber, Jiang, Nanotechnology 26, 315706 (2015) (potentials/bp.sw.Jiang2015).
       Atoms carry a fixed top/bottom type (T, B), assigned from the pristine sublayer.
reaxff ReaxFF-lg P/H/O/C, Xiao et al., JPCA 121, 6135 (2017), from OpenKIM SM_424780295507_000
       (potentials/ffield.reax.PHCO.Xiao2017), with the KIM model's own pair_style and QEq settings.
"""

from __future__ import annotations

import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
POT = os.path.join(HERE, "potentials")


def calculator(kind, types=None):
    from ase.calculators.lammpslib import LAMMPSlib

    if kind == "sw":
        cmds = ["pair_style sw", f"pair_coeff * * {POT}/bp.sw.Jiang2015 T B"]
        return LAMMPSlib(
            lmpcmds=cmds,
            atom_types={"P": 1},
            keep_alive=True,
            lammps_header=["units metal", "atom_style atomic", "atom_modify map array sort 0 0"],
            create_atoms=True,
            log_file=None,
        )
    if kind == "reaxff":
        cmds = [
            "pair_style reaxff NULL lgvdw yes safezone 10 mincap 100",
            f"pair_coeff * * {POT}/ffield.reax.PHCO.Xiao2017 P",
            "fix reaxqeq all qeq/reaxff 1 0.0 10.0 1.0e-8 reaxff",
        ]
        return LAMMPSlib(
            lmpcmds=cmds,
            atom_types={"P": 1},
            keep_alive=True,
            lammps_header=["units real", "atom_style charge", "atom_modify map array sort 0 0"],
            lammps_units="real",
            create_atoms=True,
            log_file=None,
        )
    raise ValueError(kind)


class SWCalc:
    """SW needs two atom types (T/B) on one element; LAMMPSlib maps types by element, so the
    sublayer label is carried as a fake element (P -> T as As, B as P) only inside this wrapper."""

    def __init__(self, labels):
        from ase.calculators.lammpslib import LAMMPSlib

        self.labels = np.asarray(labels)
        cmds = ["pair_style sw", f"pair_coeff * * {POT}/bp.sw.Jiang2015 B T"]
        self.calc = LAMMPSlib(
            lmpcmds=cmds,
            atom_types={"P": 1, "As": 2},
            keep_alive=True,
            lammps_header=["units metal", "atom_style atomic", "atom_modify map array sort 0 0"],
            create_atoms=True,
            log_file=None,
        )

    def attach(self, atoms):
        sym = np.where(self.labels == 1, "As", "P")
        atoms.set_chemical_symbols(list(sym))
        atoms.set_masses([30.973762] * len(atoms))
        atoms.calc = self.calc
        return atoms


def attach(atoms, kind, labels=None):
    """Attach the potential; for SW, labels = sublayer (0 bottom B, 1 top T) of each atom."""
    if kind == "sw":
        return SWCalc(labels).attach(atoms)
    atoms.calc = calculator(kind)
    return atoms


def relax(atoms, fmax=1e-3, steps=5000, cell_mask=None):
    from ase.optimize import BFGS, FIRE

    if cell_mask is not None:
        from ase.filters import FrechetCellFilter

        obj = FrechetCellFilter(atoms, mask=cell_mask)
        FIRE(obj, logfile=None).run(fmax=fmax, steps=steps)
        BFGS(obj, logfile=None).run(fmax=fmax, steps=steps)
    else:
        FIRE(atoms, logfile=None).run(fmax=fmax, steps=steps)
        BFGS(atoms, logfile=None).run(fmax=fmax, steps=steps)
    return atoms.get_potential_energy(), float(np.abs(atoms.get_forces()).max())
