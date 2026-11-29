"""Thin LAMMPS wrapper for the slab bicrystal.

Atom types encode the relaxation group (all three map to the same element):
  type 1 = bottom slab, frozen
  type 2 = free atoms
  type 3 = top slab, moves rigidly along z only
"""
from __future__ import annotations

import numpy as np
from lammps import LMP_STYLE_ATOM, LMP_TYPE_VECTOR, lammps

MIN_FTOL = 1e-6
MIN_MAXITER = 20000
MIN_MAXEVAL = 200000


class Bicrystal:
    def __init__(self, element, mass, potfile, Lx, Ly, pos, groups):
        pos = np.asarray(pos, float)
        groups = np.asarray(groups, int)
        self.n = len(pos)
        self.L = lammps(cmdargs=["-log", "none", "-screen", "none", "-nocite"])
        zlo, zhi = pos[:, 2].min() - 20.0, pos[:, 2].max() + 20.0
        c = self.L.command
        c("units metal")
        c("atom_style atomic")
        c("atom_modify map array sort 0 0.0")
        c("boundary p p s")
        c(f"region box block 0 {Lx!r} 0 {Ly!r} {zlo!r} {zhi!r}")
        c("create_box 3 box")
        c(f"mass * {mass}")
        self.L.create_atoms(self.n, list(range(1, self.n + 1)), [int(g) + 1 for g in groups],
                            pos.reshape(-1).tolist())
        c("pair_style eam/alloy")
        c(f"pair_coeff * * {potfile} {element} {element} {element}")
        c("neighbor 1.0 bin")
        c("neigh_modify every 1 delay 0 check yes")
        c("group bot type 1")
        c("group free type 2")
        c("group top type 3")
        c("compute pe all pe/atom")
        c("thermo_style custom step pe")
        c("thermo 0")
        self._constraints()

    def _constraints(self):
        c = self.L.command
        c("fix fbot bot setforce 0.0 0.0 0.0")
        c("fix ftop top aveforce 0.0 0.0 0.0")
        c("fix ftopxy top setforce 0.0 0.0 NULL")

    def minimize(self, ftol=MIN_FTOL):
        c = self.L.command
        c("min_style cg")
        c("min_modify line quadratic")
        c(f"minimize 0.0 {ftol} {MIN_MAXITER} {MIN_MAXEVAL}")

    def anneal(self, T, steps, seed, dt=0.002, T_end=None):
        """Langevin MD on free atoms, top slab rigid in z, bottom frozen. With T_end the
        thermostat target ramps linearly from T to T_end over the run."""
        c = self.L.command
        c(f"timestep {dt}")
        c(f"velocity free create {T} {seed} dist gaussian mom yes rot no")
        c("fix nvf free nve")
        c("fix nvt top nve")
        c(f"fix lan free langevin {T} {T if T_end is None else T_end} 0.1 {seed + 1}")
        c(f"run {steps}")
        c("unfix lan")
        c("unfix nvt")
        c("unfix nvf")
        c("velocity all set 0.0 0.0 0.0")

    def state(self):
        """Positions and per-atom energies ordered by atom id (= input order)."""
        self.L.command("run 0")
        ids = np.array(self.L.numpy.extract_atom("id")[: self.n]).astype(int)
        x = np.array(self.L.numpy.extract_atom("x")[: self.n], float)
        pe = np.array(self.L.numpy.extract_compute("pe", LMP_STYLE_ATOM, LMP_TYPE_VECTOR)[: self.n], float)
        order = np.argsort(ids)
        return x[order], pe[order]

    def close(self):
        self.L.close()


def bulk_reference(element, mass, potfile, a_guess):
    """Equilibrium lattice constant and cohesive energy per atom (eV, negative)."""
    L = lammps(cmdargs=["-log", "none", "-screen", "none", "-nocite"])
    c = L.command
    c("units metal")
    c("boundary p p p")
    c(f"lattice fcc {a_guess}")
    c("region b block 0 4 0 4 0 4")
    c("create_box 1 b")
    c("create_atoms 1 box")
    c(f"mass 1 {mass}")
    c("pair_style eam/alloy")
    c(f"pair_coeff * * {potfile} {element}")
    c("fix br all box/relax iso 0.0")
    c("min_style cg")
    c("minimize 0.0 1e-12 10000 100000")
    c("unfix br")
    c("minimize 0.0 1e-12 10000 100000")
    n = L.get_natoms()
    lx = L.extract_box()[1][0] - L.extract_box()[0][0]
    e = L.get_thermo("pe") / n
    L.close()
    return lx / 4.0, e


def bulk_energy_per_atom(element, mass, potfile, a):
    L = lammps(cmdargs=["-log", "none", "-screen", "none", "-nocite"])
    c = L.command
    c("units metal")
    c("boundary p p p")
    c(f"lattice fcc {a!r}")
    c("region b block 0 4 0 4 0 4")
    c("create_box 1 b")
    c("create_atoms 1 box")
    c(f"mass 1 {mass}")
    c("pair_style eam/alloy")
    c(f"pair_coeff * * {potfile} {element}")
    c("run 0")
    e = L.get_thermo("pe") / L.get_natoms()
    L.close()
    return e
