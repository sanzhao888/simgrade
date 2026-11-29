"""Quantum ESPRESSO driver for the puckered-2D family.

Everything the grader computes goes through `evaluate()`: build the strained cell, relax the
internal coordinates at fixed cell, then compute the total energy and the band edges on a fixed,
stated k-grid. Axis convention everywhere: x = armchair, y = zigzag, z = vacuum.

Strain is the symmetric in-plane tensor (exx, eyy, exy) applied to the pinned reference cell:
cell = cell0 @ (I + eps)^T. exy is the tensor component (engineering shear = 2 exy).
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PSEUDO_DIR = os.path.join(HERE, "pseudos")
HA = 27.211386245988
BOHR = 0.529177210903
RY = HA / 2

# Pinned settings, chosen by the convergence study (runs/conv.jsonl, reports/pucker-phase1.md);
# changing any of them changes every reference and invalidates every card.
SETTINGS = {
    "pseudo": "P.pbe-n-rrkjus_psl.1.0.0.UPF",
    "ecutwfc": 30.0,
    "ecutrho": 240.0,
    "kscf": (10, 14),          # (armchair, zigzag) Monkhorst-Pack, Gamma-centred
    "kbands": (24, 16),        # Gamma-centred full-BZ grid for the band edges
    "vacuum": 15.0,            # cell height in Angstrom
    "conv_thr": 1e-9,          # Ry, per cell
    "nscf_conv_thr": 1e-8,     # Ry; sets the Davidson threshold of the band calculation
    "forc_conv_thr": 1e-4,     # Ry/Bohr
    "etot_conv_thr": 1e-6,     # Ry
    "nbnd": 12,
    "nocc": 10,                # 20 valence electrons, 4 P atoms
}

# Pristine monolayer from C2DB 4P-1 (PBE), fractional; only the starting guess, the cell itself is
# our own relaxed PBE cell (A0, B0 below, set by the reproduction stage).
FRAC0 = np.array([
    [0.0085255, 0.0, -0.0616600],
    [0.1861592, 0.0, 0.0616600],
    [0.5085900, 0.5, 0.0616600],
    [0.6862238, 0.5, -0.0616600],
])
C2DB_C = 17.10979291


def settings_hash(s=None):
    s = s or SETTINGS
    return hashlib.sha256(repr(sorted(s.items())).encode()).hexdigest()[:12]


def pristine(a, b, settings=None):
    """4-atom phosphorene cell, a armchair, b zigzag, layer centred at z = c/2."""
    from ase import Atoms
    s = settings or SETTINGS
    c = s["vacuum"]
    pos = FRAC0.copy()
    cart = np.zeros_like(pos)
    cart[:, 0] = pos[:, 0] * a
    cart[:, 1] = pos[:, 1] * b
    cart[:, 2] = pos[:, 2] * C2DB_C + c / 2
    at = Atoms("P4", positions=cart, cell=[[a, 0, 0], [0, b, 0], [0, 0, c]], pbc=[True, True, True])
    return at


def strained(atoms0, exx, eyy, exy):
    """Apply the in-plane strain affinely (positions follow the cell)."""
    F = np.eye(3)
    F[0, 0] += exx
    F[1, 1] += eyy
    F[0, 1] += exy
    F[1, 0] += exy
    at = atoms0.copy()
    at.set_cell(atoms0.cell.array @ F.T, scale_atoms=True)
    return at


def _kgrid_halfbz(n1, n2):
    """Gamma-centred n1 x n2 grid, one representative of each {k, -k} pair (time reversal)."""
    seen, pts = set(), []
    for i in range(n1):
        for j in range(n2):
            key = (i % n1, j % n2)
            mkey = ((-i) % n1, (-j) % n2)
            if mkey in seen:
                continue
            seen.add(key)
            pts.append((i / n1, j / n2, (2 if key != mkey else 1)))
    return pts


def kgrid_irreducible(atoms, n1, n2, symprec=1e-3):
    """Gamma-centred n1 x n2 grid reduced by the relaxed structure's own point group plus time
    reversal. Returns [(k1, k2, weight)], each representative listed once. Equivalent k carry the
    same eigenvalues, so min/max over this list equals min/max over the full grid."""
    import spglib
    cell = (atoms.cell.array, atoms.get_scaled_positions(), atoms.numbers)
    sym = spglib.get_symmetry(cell, symprec=symprec)
    rots = [R for R in sym["rotations"] if R[2, 2] == 1 and R[0, 2] == 0 and R[1, 2] == 0]
    rots2 = [np.array(R[:2, :2]) for R in rots]
    # k (fractional, reciprocal basis) transforms with the transpose-inverse of R
    ops = [np.round(np.linalg.inv(R).T).astype(int) for R in rots2]
    ops += [-o for o in ops]
    seen, pts = {}, []
    for i in range(n1):
        for j in range(n2):
            key = (i % n1, j % n2)
            if key in seen:
                continue
            orbit = set()
            for o in ops:
                ii, jj = o @ np.array([i, j])
                orbit.add((int(ii) % n1, int(jj) % n2))
            for k in orbit:
                seen[k] = key
            pts.append((i / n1, j / n2, len(orbit)))
    return pts


def _write_input(path, calc, atoms, s, prefix="p", outdir="./out", kpts=None, nbnd=None, dofree="2Dxy"):
    cell = atoms.cell.array
    lines = [
        "&CONTROL",
        f"  calculation = '{calc}'",
        f"  prefix = '{prefix}'",
        f"  outdir = '{outdir}'",
        f"  pseudo_dir = '{PSEUDO_DIR}'",
        "  tprnfor = .true.",
        "  tstress = .true.",
        f"  forc_conv_thr = {s['forc_conv_thr']}",
        f"  etot_conv_thr = {s['etot_conv_thr']}",
        "  nstep = 200",
        "  disk_io = 'low'",
        "/",
        "&SYSTEM",
        "  ibrav = 0",
        f"  nat = {len(atoms)}",
        "  ntyp = 1",
        f"  ecutwfc = {s['ecutwfc']}",
        f"  ecutrho = {s['ecutrho']}",
        "  occupations = 'fixed'",
    ]
    if nbnd:
        lines += [f"  nbnd = {nbnd}", "  nosym = .true."]
    lines += [
        "/",
        "&ELECTRONS",
        f"  conv_thr = {s.get('nscf_conv_thr', s['conv_thr']) if calc == 'nscf' else s['conv_thr']}",
        "  mixing_beta = 0.5",
        "  diago_full_acc = .true." if calc == "nscf" else "  diagonalization = 'david'",
        "/",
    ]
    if calc in ("relax", "vc-relax"):
        lines += ["&IONS", "  ion_dynamics = 'bfgs'", "/"]
    if calc == "vc-relax":
        lines += ["&CELL", "  cell_dynamics = 'bfgs'", f"  cell_dofree = '{dofree}'", "  press_conv_thr = 0.05", "/"]
    lines += ["ATOMIC_SPECIES", f"  P 30.973762 {s['pseudo']}", "CELL_PARAMETERS angstrom"]
    lines += [f"  {v[0]:.10f} {v[1]:.10f} {v[2]:.10f}" for v in cell]
    lines += ["ATOMIC_POSITIONS angstrom"]
    lines += [f"  P {p[0]:.10f} {p[1]:.10f} {p[2]:.10f}" for p in atoms.positions]
    if kpts is None:
        k1, k2 = s["kscf"]
        lines += ["K_POINTS automatic", f"  {k1} {k2} 1 0 0 0"]
    else:
        tot = sum(w for _, _, w in kpts)
        lines += ["K_POINTS crystal", f"  {len(kpts)}"]
        lines += [f"  {k1:.10f} {k2:.10f} 0.0 {w / tot:.10f}" for k1, k2, w in kpts]
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def run_pw(workdir, inp, np_=2, nk=None):
    nk = nk or np_
    cmd = ["pw.x", "-nk", str(nk), "-in", inp]
    if np_ > 1:
        cmd = ["mpirun", "-np", str(np_), "--bind-to", "none"] + cmd
    # PMIx shared-memory store fails inside gVisor (Modal); the hash store works everywhere.
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PMIX_MCA_gds="hash")
    out = os.path.join(workdir, inp + ".out")
    with open(out, "w") as f:
        r = subprocess.run(cmd, cwd=workdir, stdout=f, stderr=subprocess.STDOUT, env=env)
    if r.returncode != 0:
        tail = open(out).read()[-3000:]
        raise RuntimeError(f"pw.x failed ({r.returncode}) in {workdir}:\n{tail}")
    return out


def parse_xml(workdir, prefix="p"):
    root = ET.parse(os.path.join(workdir, "out", f"{prefix}.save", "data-file-schema.xml")).getroot()
    o = root.find("output")
    etot = float(o.find("total_energy/etot").text) * HA
    st = o.find("atomic_structure")
    pos = np.array([[float(x) for x in a.text.split()] for a in st.find("atomic_positions")]) * BOHR
    cell = np.array([[float(x) for x in st.find(f"cell/a{i}").text.split()] for i in (1, 2, 3)]) * BOHR
    fe = o.find("forces")
    forces = (np.array([float(x) for x in fe.text.split()]).reshape(-1, 3) * HA / BOHR) if fe is not None else None
    se = o.find("stress")
    stress = (np.array([float(x) for x in se.text.split()]).reshape(3, 3) * HA / BOHR**3) if se is not None else None
    bs = o.find("band_structure")
    kp, eig = [], []
    for ks in bs.findall("ks_energies"):
        kp.append([float(x) for x in ks.find("k_point").text.split()])
        eig.append([float(x) * HA for x in ks.find("eigenvalues").text.split()])
    b = np.array([[float(x) for x in bs.find(f"../basis_set/reciprocal_lattice/b{i}").text.split()] for i in (1, 2, 3)]) \
        if bs.find("../basis_set/reciprocal_lattice/b1") is not None else None
    return {"etot_eV": etot, "positions": pos, "cell": cell, "forces": forces, "stress_eV_A3": stress,
            "kpoints_cart_2pi_alat": np.array(kp), "eig_eV": np.array(eig), "recip": b}


def band_edges(eig, kfrac, nocc):
    vb, cb = eig[:, nocc - 1], eig[:, nocc]
    iv, ic = int(np.argmax(vb)), int(np.argmin(cb))
    dg = cb - vb
    idg = int(np.argmin(dg))
    return {"vbm_eV": float(vb[iv]), "cbm_eV": float(cb[ic]), "gap_eV": float(cb[ic] - vb[iv]),
            "k_vbm": [float(x) for x in kfrac[iv]], "k_cbm": [float(x) for x in kfrac[ic]],
            "direct_gap_eV": float(dg[idg]), "k_direct": [float(x) for x in kfrac[idg]],
            "indirect_by_eV": float(dg[idg] - (cb[ic] - vb[iv]))}


def relax(atoms, workdir, s=None, np_=2):
    s = s or SETTINGS
    _write_input(os.path.join(workdir, "relax.in"), "relax", atoms, s)
    run_pw(workdir, "relax.in", np_)
    r = parse_xml(workdir)
    out = atoms.copy()
    out.set_positions(r["positions"])
    return out, r


def bands(atoms, workdir, s=None, np_=2, grid=None):
    """Non-self-consistent bands on the stated Gamma-centred grid (needs the scf charge in workdir/out)."""
    s = s or SETTINGS
    n1, n2 = grid or s["kbands"]
    kp = kgrid_irreducible(atoms, n1, n2)
    _write_input(os.path.join(workdir, "nscf.in"), "nscf", atoms, s, kpts=kp, nbnd=s["nbnd"])
    run_pw(workdir, "nscf.in", np_)
    r = parse_xml(workdir)
    kfrac = np.array([[k1, k2] for k1, k2, _ in kp])
    return band_edges(r["eig_eV"], kfrac, s["nocc"]), r


def evaluate(cell0_ab, eps, start=None, s=None, np_=2, workdir=None, keep=False, want_bands=True):
    """Relax internal coordinates at strain eps=(exx, eyy, exy) and compute energy and band edges.

    cell0_ab: (a0, b0) reference cell. start: optional starting Atoms (already strained cell);
    the default start is the affinely strained pristine structure.
    """
    s = s or SETTINGS
    t0 = time.time()
    own = workdir is None
    workdir = workdir or tempfile.mkdtemp(prefix="pw_")
    try:
        base = pristine(*cell0_ab, settings=s)
        at = strained(base, *eps) if start is None else start
        rel, r = relax(at, workdir, s, np_)
        t1 = time.time()
        res = {"eps": [float(e) for e in eps], "a0b0": list(cell0_ab), "settings": settings_hash(s),
               "etot_eV": r["etot_eV"], "positions": rel.positions.tolist(), "cell": rel.cell.array.tolist(),
               "fmax_eV_A": float(np.abs(r["forces"]).max()), "stress_eV_A3": r["stress_eV_A3"].tolist(),
               "area0_A2": float(cell0_ab[0] * cell0_ab[1])}
        if want_bands:
            be, _ = bands(rel, workdir, s, np_)
            res.update(be)
        res["wall_relax_s"] = t1 - t0
        res["wall_s"] = time.time() - t0
        return res
    finally:
        if own and not keep:
            shutil.rmtree(workdir, ignore_errors=True)


def relax_cell(s=None, np_=2, a=4.63, b=3.30, workdir=None, start=None, dofree="2Dxy"):
    """Relax the in-plane lattice and the internal coordinates (cell_dofree = 2Dxy, or 'x' / 'y'
    for uniaxial stress along the other axis)."""
    s = s or SETTINGS
    own = workdir is None
    workdir = workdir or tempfile.mkdtemp(prefix="pw_")
    try:
        at = pristine(a, b, settings=s) if start is None else start
        _write_input(os.path.join(workdir, "vc.in"), "vc-relax", at, s, dofree=dofree)
        run_pw(workdir, "vc.in", np_)
        r = parse_xml(workdir)
        cell = r["cell"]
        return {"a": float(np.linalg.norm(cell[0])), "b": float(np.linalg.norm(cell[1])),
                "positions": r["positions"].tolist(), "cell": cell.tolist(), "etot_eV": r["etot_eV"],
                "stress_eV_A3": r["stress_eV_A3"].tolist(), "settings": settings_hash(s)}
    finally:
        if own:
            shutil.rmtree(workdir, ignore_errors=True)


def geometry(positions, cell):
    """Bond lengths (two kinds) and the two bond angles of the puckered layer, by neighbour search."""
    from ase import Atoms
    from ase.neighborlist import neighbor_list
    at = Atoms("P4", positions=positions, cell=cell, pbc=[True, True, False])
    i, j, d, D = neighbor_list("ijdD", at, 2.6)
    z = at.positions[:, 2]
    zc = z.mean()
    intra = [dd for ii, jj, dd in zip(i, j, d) if (z[ii] > zc) == (z[jj] > zc)]
    inter = [dd for ii, jj, dd in zip(i, j, d) if (z[ii] > zc) != (z[jj] > zc)]
    # angles at atom 0: between its two in-plane bonds (alpha) and in-plane vs inter-plane (beta)
    vec = {}
    for ii, jj, dd, DD in zip(i, j, d, D):
        if ii == 0:
            vec.setdefault("intra" if (z[ii] > zc) == (z[jj] > zc) else "inter", []).append(DD)
    ang = lambda u, v: float(np.degrees(np.arccos(np.dot(u, v) / np.linalg.norm(u) / np.linalg.norm(v))))
    v1, v2 = vec["intra"][:2]
    alpha = ang(v1, v2)
    beta = ang(v1, vec["inter"][0])
    return {"r_intra": float(np.mean(intra)), "r_inter": float(np.mean(inter)), "alpha_deg": alpha,
            "beta_deg": beta, "thickness": float(z.max() - z.min())}


def conv_point(overrides, eps=(0.0, 0.0, 0.0), a0b0=(4.626, 3.300), np_=2):
    """One convergence-study evaluation: settings = SETTINGS updated by overrides."""
    s = dict(SETTINGS)
    s.update({k: (tuple(v) if isinstance(v, list) else v) for k, v in overrides.items()})
    r = evaluate(tuple(a0b0), tuple(eps), s=s, np_=np_)
    r["overrides"] = overrides
    return r


HB2_M0 = 7.619964  # hbar^2 / m0 in eV A^2


def vacuum_level(workdir, prefix="p", np_=1):
    """Planar-averaged electrostatic potential (V_bare + V_H, pp.x plot_num 11) at the plane farthest
    from the layer, in eV on the same scale as the Kohn-Sham eigenvalues."""
    inp = os.path.join(workdir, "pp.in")
    with open(inp, "w") as f:
        f.write(f"&INPUTPP\n  prefix = '{prefix}'\n  outdir = './out'\n  filplot = 'v.dat'\n  plot_num = 11\n/\n"
                f"&PLOT\n  iflag = 3\n  output_format = 6\n  fileout = 'v.cube'\n/\n")
    cmd = ["pp.x", "-in", "pp.in"]
    with open(os.path.join(workdir, "pp.out"), "w") as f:
        r = subprocess.run(cmd, cwd=workdir, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        raise RuntimeError("pp.x failed: " + open(os.path.join(workdir, "pp.out")).read()[-2000:])
    from ase.io.cube import read_cube_data
    data, at = read_cube_data(os.path.join(workdir, "v.cube"))
    prof = data.mean(axis=(0, 1)) * RY  # pp.x writes Ry
    z = np.arange(len(prof)) / len(prof) * at.cell[2, 2]
    zc = at.positions[:, 2].mean()
    dz = np.abs(((z - zc + at.cell[2, 2] / 2) % at.cell[2, 2]) - at.cell[2, 2] / 2)
    far = dz > dz.max() - 1.0
    return float(prof[far].mean()), float(prof[far].max() - prof[far].min())


def masses(atoms, workdir, kv, kc, s=None, np_=2, dk=0.01, n=3):
    """Band-edge effective masses along armchair (x) and zigzag (y) by a quadratic fit of
    E(k0 + j*dk*e_dir), j = -n..n, dk in 1/A (Cartesian), around the VBM point kv and CBM point kc
    (fractional). Needs the scf charge in workdir/out."""
    s = s or SETTINGS
    rec = 2 * np.pi * np.linalg.inv(atoms.cell.array).T  # rows b1, b2, b3 in 1/A
    B2 = rec[:2, :2]
    pts, tags = [], []
    for name, k0 in (("v", kv), ("c", kc)):
        kcart = np.asarray(k0) @ B2
        for d, e in (("ac", np.array([1.0, 0.0])), ("zz", np.array([0.0, 1.0]))):
            for j in range(-n, n + 1):
                kk = kcart + j * dk * e
                frac = np.linalg.solve(B2.T, kk)
                pts.append((frac[0], frac[1], 1))
                tags.append((name, d, j))
    _write_input(os.path.join(workdir, "mass.in"), "nscf", atoms, s, kpts=pts, nbnd=s["nbnd"])
    run_pw(workdir, "mass.in", np_)
    r = parse_xml(workdir)
    eig = r["eig_eV"]
    out = {}
    for name, band in (("v", s["nocc"] - 1), ("c", s["nocc"])):
        for d in ("ac", "zz"):
            idx = [i for i, t in enumerate(tags) if t[0] == name and t[1] == d]
            x = np.array([tags[i][2] * dk for i in idx])
            y = eig[idx, band]
            c2 = np.polyfit(x, y, 2)[0]
            curv = 2 * c2
            m = HB2_M0 / curv if name == "c" else -HB2_M0 / curv
            out[f"m{'h' if name == 'v' else 'e'}_{d}"] = float(m)
    return out


def electronic_full(cell0_ab, eps, s=None, np_=2):
    """evaluate() plus vacuum-aligned band edges and effective masses (reproduction stage)."""
    s = s or SETTINGS
    workdir = tempfile.mkdtemp(prefix="pw_")
    try:
        r = evaluate(cell0_ab, eps, s=s, np_=np_, workdir=workdir)
        from ase import Atoms
        at = Atoms("P4", positions=r["positions"], cell=r["cell"], pbc=True)
        vac, vspread = vacuum_level(workdir)
        r["vacuum_eV"], r["vacuum_flatness_eV"] = vac, vspread
        r["vbm_vac_eV"], r["cbm_vac_eV"] = r["vbm_eV"] - vac, r["cbm_eV"] - vac
        r.update(masses(at, workdir, r["k_vbm"], r["k_cbm"], s=s, np_=np_))
        return r
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
