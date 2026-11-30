"""Quick look: lattice, stiffness and single-vacancy energies under SW and ReaxFF."""

import json
import sys

import numpy as np

from . import classical, defects, qe


def unit(kind):
    at = qe.pristine(4.63, 3.30)
    at.positions[:, 2] -= at.positions[:, 2].mean() - 10
    at.cell[2, 2] = 20
    lab = defects.sublayer(at)
    classical.attach(at, kind, lab)
    classical.relax(at, cell_mask=[1, 1, 0, 0, 0, 0])
    return at, lab


def stiffness(at, lab, kind, h=0.005):
    A0 = at.cell[0, 0] * at.cell[1, 1]

    def E(e):
        b = qe.strained(at, *e)
        classical.attach(b, kind, lab)
        classical.relax(b)
        return b.get_potential_energy()

    E0 = E((0, 0, 0))
    out = {}
    for name, d in (("C11_ac", (1, 0, 0)), ("C22_zz", (0, 1, 0))):
        ep = E(tuple(h * x for x in d))
        em = E(tuple(-h * x for x in d))
        out[name] = (ep + em - 2 * E0) / h**2 / A0 * 16.0218  # eV/A^2 -> N/m
    epp = E((h, h, 0))
    emm = E((-h, -h, 0))
    cbi = (epp + emm - 2 * E0) / h**2 / A0 * 16.0218  # = C11 + C22 + 2 C12
    out["C12"] = (cbi - out["C11_ac"] - out["C22_zz"]) / 2
    return out


def main(kind, n_ac=4, n_zz=6):
    at, lab = unit(kind)
    res = {"kind": kind, "a": at.cell[0, 0], "b": at.cell[1, 1], "geometry": qe.geometry(at.positions, at.cell.array)}
    res.update(stiffness(at, lab, kind))
    sc = defects.supercell(at, n_ac, n_zz)
    slab = np.tile(lab, n_ac * n_zz)
    classical.attach(sc, kind, slab)
    Ep = sc.get_potential_energy()
    N = len(sc)
    site = defects.central_site(sc)
    starts, nb = defects.reconstructions(sc, site)
    keep = [i for i in range(N) if i != site]
    res["SV"] = {}
    for tag, s in starts.items():
        classical.attach(s, kind, slab[keep])
        e, f = classical.relax(s)
        res["SV"][tag] = {"Ef": e - (N - 1) / N * Ep, "fmax": f, "class": defects.classify(s)}
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main(sys.argv[1])
