"""Classical-potential vacancy energetics and migration barriers (ReaxFF, SW), any strain.

python -m scibench.pucker.classical_neb <sw|reaxff> [exx eyy] > out.json
"""

import json
import sys

import numpy as np

from . import classical, defects, paths, qe

N_AC, N_ZZ = 4, 6


def unit(kind):
    at = qe.pristine(4.63, 3.30)
    at.positions[:, 2] -= at.positions[:, 2].mean() - 10
    at.cell[2, 2] = 20
    lab = defects.sublayer(at)
    classical.attach(at, kind, lab)
    classical.relax(at, cell_mask=[1, 1, 0, 0, 0, 0])
    return at, lab


def relax_all(atoms, labels, kind):
    vs, dang = paths.variants(atoms, labels)
    out, rows = {}, {}
    for tag, a in vs.items():
        classical.attach(a, kind, labels)
        e, f = classical.relax(a)
        rows[tag] = {"E": e, "fmax": f, "class": defects.classify(a)}
        out[tag] = (e, a)
    return out, rows


def neb(a, b, labels, kind, n=7, fmax=0.05):
    from ase.mep import NEB
    from ase.optimize import FIRE

    images = [a] + paths.interpolate(a, b, n) + [b]
    for im in images:
        classical.attach(im, kind, labels)
    band = NEB(images, climb=True, method="improvedtangent", allow_shared_calculator=False)
    conv = FIRE(band, logfile=None).run(fmax=fmax, steps=2000)
    E = [im.get_potential_energy() for im in images]
    return {
        "E_rel": [e - E[0] for e in E],
        "barrier_fwd": max(E) - E[0],
        "barrier_bwd": max(E) - E[-1],
        "converged": bool(conv),
    }


def main(kind, exx=0.0, eyy=0.0):
    at0, lab = unit(kind)
    at = qe.strained(at0, exx, eyy, 0.0)
    classical.attach(at, kind, lab)
    classical.relax(at)
    sc = defects.supercell(at, N_AC, N_ZZ)
    slab = np.tile(lab, N_AC * N_ZZ)
    classical.attach(sc, kind, slab)
    Ep = sc.get_potential_energy()
    N = len(sc)
    site = defects.central_site(sc)
    keep = [i for i in range(N) if i != site]
    out = {"kind": kind, "strain": [exx, eyy], "cell": sc.cell.array.tolist(), "N": N, "mech": {}}
    for mech in ("flip", "hop_zz", "hop_x", "hop_ac"):
        a, b, info = paths.endpoints(sc, site, mech)
        if mech == "flip":
            ea = []
            for x in (a, b):
                classical.attach(x, kind, slab[keep])
                ea.append(classical.relax(x)[0])
            A, B = a, b
            ends = {"a": {"E": ea[0]}, "b": {"E": ea[1]}}
        else:
            As, rA = relax_all(a, slab[keep], kind)
            Bs, rB = relax_all(b, slab[keep], kind)
            d, tA, tB = paths.closest_pair(As, Bs)
            (eA, A), (eB, B) = As[tA], Bs[tB]
            ends = {"a": {"E": eA, "variant": tA, "all": rA}, "b": {"E": eB, "variant": tB, "all": rB, "disp": d}}
        r = neb(A, B, slab[keep], kind)
        r.update(
            {
                "info": {k: v for k, v in info.items() if k != "pairs"},
                "Ef_a": ends["a"]["E"] - (N - 1) / N * Ep,
                "Ef_b": ends["b"]["E"] - (N - 1) / N * Ep,
                "ends": ends,
            }
        )
        out["mech"][mech] = r
        print(
            mech,
            f"Ef_a={r['Ef_a']:.3f} Ef_b={r['Ef_b']:.3f} Eb_fwd={r['barrier_fwd']:.3f} Eb_bwd={r['barrier_bwd']:.3f} conv={r['converged']}",
            file=sys.stderr,
            flush=True,
        )
    print(json.dumps(out, default=float))


if __name__ == "__main__":
    main(sys.argv[1], *[float(x) for x in sys.argv[2:4]])
