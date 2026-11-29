"""Submission format: extended XYZ with a per-atom integer column `group`
(0 = bottom slab, 1 = free, 2 = top slab). Lattice gives Lx, Ly on the diagonal."""
from __future__ import annotations

import numpy as np


def write_structure(path, spec, pos, groups):
    from ase import Atoms
    from ase.io import write
    pos = np.asarray(pos, float)
    lz = float(pos[:, 2].max() - pos[:, 2].min() + 20.0)
    atoms = Atoms([spec["element"]] * len(pos), positions=pos, cell=[spec["Lx"], spec["Ly"], lz],
                  pbc=[True, True, False])
    atoms.arrays["group"] = np.asarray(groups, int)
    write(path, atoms, format="extxyz")


def read_structure(path):
    from ase.io import read
    atoms = read(path, format="extxyz")
    if "group" not in atoms.arrays:
        raise ValueError("missing per-atom 'group' column")
    return (list(atoms.get_chemical_symbols()), np.array(atoms.get_positions(), float),
            np.array(atoms.arrays["group"]).astype(int), np.array(atoms.get_cell(), float))
