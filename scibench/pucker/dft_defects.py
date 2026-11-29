"""PBE (Quantum ESPRESSO) vacancy energetics and CI-NEB barriers in phosphorene supercells.

Same pseudopotential, cutoffs and vacuum as the strain sub-family (qe.SETTINGS); the supercell
k-mesh is set by the defect convergence check. Structures arrive as plain lists (positions, cell)
so every job is a pure function of its JSON input and can run on Modal.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time

import numpy as np

from . import qe


def _engine_lines(cell, s, kpts, calc="relax", nat=None, spin=False):
    lines = (
        [
            "&CONTROL",
            f"  calculation = '{calc}'",
            "  prefix = 'd'",
            "  outdir = './out'",
            f"  pseudo_dir = '{qe.PSEUDO_DIR}'",
            "  tprnfor = .true.",
            "  disk_io = 'low'",
            "  forc_conv_thr = 1.0d-3",
            "  etot_conv_thr = 1.0d-4",
            "  nstep = 300",
            "/",
            "&SYSTEM",
            "  ibrav = 0",
            f"  nat = {nat}",
            "  ntyp = 1",
            f"  ecutwfc = {s['ecutwfc']}",
            f"  ecutrho = {s['ecutrho']}",
            "  occupations = 'smearing'",
            "  smearing = 'gaussian'",
            "  degauss = 0.005",
        ]
        + (["  nspin = 2", "  starting_magnetization(1) = 0.05"] if spin else [])
        + [
            "/",
            "&ELECTRONS",
            "  conv_thr = 1.0d-6",
            "  mixing_beta = 0.4",
            "  mixing_mode = 'local-TF'",
            "  electron_maxstep = 200",
            "/",
        ]
    )
    if calc == "relax":
        lines += ["&IONS", "  ion_dynamics = 'bfgs'", "/"]
    lines += ["ATOMIC_SPECIES", f"  P 30.973762 {s['pseudo']}", "CELL_PARAMETERS angstrom"]
    lines += [f"  {v[0]:.10f} {v[1]:.10f} {v[2]:.10f}" for v in cell]
    return lines


def _kp(kpts):
    if tuple(kpts) == (0, 0):  # Gamma point with real wavefunctions (QE gamma tricks)
        return ["K_POINTS gamma"]
    return ["K_POINTS automatic", f"  {kpts[0]} {kpts[1]} 1 0 0 0"]


def relax(positions, cell, kpts=(2, 2), np_=8, calc="relax", settings=None, spin=False):
    """Fixed-cell relaxation (or scf). Returns energy (eV), relaxed positions, max force, wall."""
    s = settings or qe.SETTINGS
    t0 = time.time()
    wd = tempfile.mkdtemp(prefix="pwd_")
    try:
        pos = np.asarray(positions)
        lines = _engine_lines(cell, s, kpts, calc, nat=len(pos), spin=spin)
        lines += ["ATOMIC_POSITIONS angstrom"] + [f"  P {p[0]:.10f} {p[1]:.10f} {p[2]:.10f}" for p in pos]
        lines += _kp(kpts)
        with open(os.path.join(wd, "r.in"), "w") as f:
            f.write("\n".join(lines) + "\n")
        qe.run_pw(wd, "r.in", np_, nk=1 if kpts[0] * kpts[1] <= 1 else 2)
        r = qe.parse_xml(wd, prefix="d")
        mag = None
        try:
            import xml.etree.ElementTree as ET

            root = ET.parse(os.path.join(wd, "out", "d.save", "data-file-schema.xml")).getroot()
            m = root.find("output/magnetization/total")
            mag = float(m.text) if m is not None else None
        except Exception:
            pass
        return {
            "etot_eV": r["etot_eV"],
            "positions": r["positions"].tolist(),
            "cell": r["cell"].tolist(),
            "mag": mag,
            "fmax_eV_A": float(np.abs(r["forces"]).max()),
            "wall_s": time.time() - t0,
            "kpts": list(kpts),
            "np": np_,
            "n_atoms": len(pos),
        }
    finally:
        shutil.rmtree(wd, ignore_errors=True)


# Owned stop flag (lead, 2026-10-16): `modal container exec <id> touch /tmp/neb.stop` makes a running neb() stop
# neb.x itself and return the last path, exactly as at the wall limit. An external SIGTERM or neb.x's EXIT file
# makes neb.x exit non-zero and loses the path (hop_ac seg2, 2026-10-16).
STOP_FILE = os.environ.get("PUCKER_NEB_STOP_FILE", "/tmp/neb.stop")


def neb(
    images,
    cell,
    kpts=(2, 2),
    np_=32,
    ni=None,
    path_thr=0.05,
    nstep=150,
    settings=None,
    ci="auto",
    spin=False,
    first_last_opt=False,
    wall_limit_s=None,
):
    """QE neb.x CI-NEB through the given images (first and last relaxed endpoints, intermediates as
    starting guesses). Returns image energies and the forward/backward barriers.

    wall_limit_s (default None: no limit, unchanged behaviour): stop neb.x after this many seconds and
    return the last written path (or the input images if none was written yet), with stopped='wall_limit'
    and converged False, so a later call can restart from it."""
    s = settings or qe.SETTINGS
    t0 = time.time()
    n = len(images)
    ni = ni or max(1, min(n - 2, np_ // 4))
    wd = tempfile.mkdtemp(prefix="neb_")
    try:
        nat = len(images[0])
        L = (
            [
                "BEGIN",
                "BEGIN_PATH_INPUT",
                "&PATH",
                "  string_method = 'neb'",
                f"  nstep_path = {nstep}",
                "  ds = 1.d0",
                "  opt_scheme = 'broyden'",
                f"  num_of_images = {n}",
                "  k_max = 0.3d0",
                "  k_min = 0.2d0",
                f"  CI_scheme = '{ci}'",
                f"  path_thr = {path_thr}d0",
            ]
            + (["  first_last_opt = .true."] if first_last_opt else [])
            + ["/", "END_PATH_INPUT", "BEGIN_ENGINE_INPUT"]
        )
        L += _engine_lines(cell, s, kpts, "scf", nat=nat, spin=spin)
        L += ["BEGIN_POSITIONS"]
        for i, im in enumerate(images):
            tag = "FIRST_IMAGE" if i == 0 else ("LAST_IMAGE" if i == n - 1 else "INTERMEDIATE_IMAGE")
            L += [tag, "ATOMIC_POSITIONS angstrom"] + [f"  P {p[0]:.10f} {p[1]:.10f} {p[2]:.10f}" for p in im]
        L += ["END_POSITIONS"] + _kp(kpts) + ["END_ENGINE_INPUT", "END"]
        with open(os.path.join(wd, "neb.in"), "w") as f:
            f.write("\n".join(L) + "\n")
        env = dict(os.environ, OMP_NUM_THREADS="1", PMIX_MCA_gds="hash")
        cmd = ["mpirun", "-np", str(np_), "--bind-to", "none", "neb.x", "-ni", str(ni), "-inp", "neb.in"]
        stopped = None
        with open(os.path.join(wd, "neb.out"), "w") as f:
            proc = subprocess.Popen(cmd, cwd=wd, stdout=f, stderr=subprocess.STDOUT, env=env, start_new_session=True)
            t_end = time.time() + wall_limit_s if wall_limit_s else None
            while proc.poll() is None:
                if t_end is not None and time.time() >= t_end:
                    stopped = "wall_limit"
                elif os.path.exists(STOP_FILE):
                    stopped = "stop_file"
                if stopped:
                    break
                time.sleep(10)
            if stopped:
                os.killpg(proc.pid, 15)
                try:
                    proc.wait(timeout=60)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, 9)
                    proc.wait()
        r = proc
        out = open(os.path.join(wd, "neb.out")).read()
        if r.returncode != 0 and not stopped:
            raise RuntimeError(f"neb.x failed ({r.returncode}):\n" + out[-3000:])
        fwd = [float(x) for x in re.findall(r"activation energy \(->\)\s*=\s*([-\d.]+)", out)]
        bwd = [float(x) for x in re.findall(r"activation energy \(<-\)\s*=\s*([-\d.]+)", out)]
        conv = "neb: convergence achieved" in out
        # final image energies and positions from the .dat / .path files
        E = None
        dat = os.path.join(wd, "d.dat")
        try:
            if os.path.exists(dat):
                E = [float(l.split()[1]) for l in open(dat) if l.strip()]
            pathpos = (
                _read_path(os.path.join(wd, "d.path"), nat) if os.path.exists(os.path.join(wd, "d.path")) else None
            )
            if pathpos is not None and len(pathpos) != n:
                pathpos = None
        except (ValueError, IndexError):  # a file cut mid-write by the stop
            if not stopped:
                raise
            E, pathpos = None, None
        if stopped:
            conv = False
            path_source = "neb.x path file" if pathpos is not None else "input images (no path written before the stop)"
            if pathpos is None:
                pathpos = [[list(map(float, p)) for p in im] for im in images]
        return {
            "stopped": stopped,
            **({"path_source": path_source} if stopped else {}),
            "image_errors": _last_error_table(out),
            "barrier_fwd": fwd[-1] if fwd else None,
            "barrier_bwd": bwd[-1] if bwd else None,
            "E_rel": E,
            "converged": conv,
            "n_iter": len(fwd),
            "images": pathpos,
            "wall_s": time.time() - t0,
            "np": np_,
            "ni": ni,
            "kpts": list(kpts),
            "tail": out[-1500:],
        }
    finally:
        shutil.rmtree(wd, ignore_errors=True)


def _last_error_table(out):
    """neb.x's last per-image table (image, energy eV, error eV/A, frozen) and the climbing image, so a result
    carries neb.x's own residual forces (the stdout tail is often all IEEE notes on Gamma runs)."""
    blocks = re.findall(
        r"image\s+energy \(eV\)\s+error \(eV/A\)\s+frozen\s*\n((?:\s+\d+\s+-?[\d.]+\s+[\d.]+\s+[TF]\s*\n)+)", out
    )
    if not blocks:
        return None
    rows = [l.split() for l in blocks[-1].strip().splitlines()]
    ci = re.findall(r"climbing image\s*=\s*(\d+)", out)
    return {
        "rows": [{"image": int(a), "E_eV": float(b), "err_eV_A": float(c), "frozen": d == "T"} for a, b, c, d in rows],
        "climbing_image": int(ci[-1]) if ci else None,
    }


def _read_path(path, nat):
    """Positions of every image from QE's .path file (Bohr), returned in Angstrom."""
    lines = open(path).read().splitlines()
    imgs, i = [], 0
    while i < len(lines):
        if lines[i].strip().startswith("Image:"):
            i += 2  # 'Image:' line then the energy line
            pos = []
            for _ in range(nat):
                pos.append([float(x) * qe.BOHR for x in lines[i].split()[:3]])
                i += 1
            imgs.append(pos)
        else:
            i += 1
    return imgs


# ---- job functions (pure JSON in, JSON out) -------------------------------------------------


def build_sc(vc, n_ac, n_zz, eps=(0.0, 0.0, 0.0)):
    from ase import Atoms

    from . import defects

    unit = Atoms("P4", positions=vc["positions"], cell=vc["cell"], pbc=True)
    unit = qe.strained(unit, *eps)
    return defects.supercell(unit, n_ac, n_zz)


def _pull(atoms, p, q, frac=0.30):
    a = atoms.copy()
    d = a.get_distance(p, q, mic=True, vector=True)
    pos = a.positions
    pos[p] += frac / 2 * d
    pos[q] -= frac / 2 * d
    a.set_positions(pos)
    return a


def sv_start(vc, n_ac, n_zz, eps, variant):
    """Single vacancy at the central lower-sublayer site. variant: open | x0 | x1 | s
    (x0/x1: cross-sublayer dangling atom pulled toward in-sublayer neighbour 0/1; s: the two
    in-sublayer neighbours pulled together)."""
    from . import defects

    sc = build_sc(vc, n_ac, n_zz, eps)
    site = defects.central_site(sc)
    nb = defects.neighbours(sc)[site]
    sl = defects.sublayer(sc)
    intra = sorted([n for n in nb if sl[n] == sl[site]])
    inter = [n for n in nb if sl[n] != sl[site]][0]
    keep = [i for i in range(len(sc)) if i != site]
    k = {o: n for n, o in enumerate(keep)}
    a = sc[keep]
    if variant == "x0":
        a = _pull(a, k[inter], k[intra[0]])
    elif variant == "x1":
        a = _pull(a, k[inter], k[intra[1]])
    elif variant == "s":
        a = _pull(a, k[intra[0]], k[intra[1]])
    return a, {"site": site, "intra": intra, "inter": inter}


def job_pristine(vc, n_ac, n_zz, kpts, eps=(0, 0, 0), np_=8):
    sc = build_sc(vc, n_ac, n_zz, eps)
    r = relax(sc.positions, sc.cell.array, kpts=tuple(kpts), np_=np_)
    r["N"] = len(sc)
    return r


def job_sv(vc, n_ac, n_zz, kpts, variant, eps=(0, 0, 0), np_=8, start=None, spin=False):
    from ase import Atoms

    from . import defects

    a, info = sv_start(vc, n_ac, n_zz, eps, variant)
    if start is not None:
        a.set_positions(start)
    r = relax(a.positions, a.cell.array, kpts=tuple(kpts), np_=np_, spin=spin)
    out = Atoms("P%d" % len(a), positions=r["positions"], cell=r["cell"], pbc=[True, True, False])
    r["class"] = defects.classify(out)
    r["info"] = info
    return r


def job_dv(vc, n_ac, n_zz, kpts, eps=(0, 0, 0), np_=8):
    from ase import Atoms

    from . import defects

    sc = build_sc(vc, n_ac, n_zz, eps)
    site = defects.central_site(sc)
    a, removed = defects.divacancy(sc, site)
    r = relax(a.positions, a.cell.array, kpts=tuple(kpts), np_=np_)
    out = Atoms("P%d" % len(a), positions=r["positions"], cell=r["cell"], pbc=[True, True, False])
    r["class"] = defects.classify(out)
    r["removed"] = list(removed)
    return r


def job_relax(positions, cell, kpts, spin=False, np_=8, tag=None):
    """Generic fixed-cell relaxation of a prepared structure (endpoint variants for NEB)."""
    from ase import Atoms

    from . import defects

    r = relax(positions, cell, kpts=tuple(kpts), np_=np_, spin=spin)
    out = Atoms("P%d" % len(positions), positions=r["positions"], cell=r["cell"], pbc=[True, True, False])
    r["class"] = defects.classify(out)
    r["tag"] = tag
    return r


def job_neb(
    images, cell, kpts, spin=False, np_=32, ni=None, path_thr=0.05, nstep=200, first_last_opt=False, wall_limit_s=None
):
    return neb(
        images,
        cell,
        kpts=tuple(kpts),
        np_=np_,
        ni=ni,
        path_thr=path_thr,
        nstep=nstep,
        spin=spin,
        first_last_opt=first_last_opt,
        wall_limit_s=wall_limit_s,
    )


def hop_structures(vc, n_ac, n_zz, eps, mech):
    """Unrelaxed start/end variants for a vacancy hop (or the on-site flip), same atom ordering."""
    from . import defects, paths

    sc = build_sc(vc, n_ac, n_zz, eps)
    site = defects.central_site(sc)
    a, b, info = paths.endpoints(sc, site, mech)
    lab = defects.sublayer(sc)
    keep = [i for i in range(len(sc)) if i != site]
    if mech == "flip":
        return {"A/x0": a, "B/x1": b}, info
    va, _ = paths.variants(a, defects.sublayer(a))
    vb, _ = paths.variants(b, defects.sublayer(b))  # geometric labels: the mover may change sublayer
    out = {f"A/{k}": v for k, v in va.items() if k == "open" or k.endswith("_x")}
    out.update({f"B/{k}": v for k, v in vb.items() if k == "open" or k.endswith("_x")})
    return out, info


def dv_start(vc, n_ac, n_zz, eps, pairing):
    """Divacancy (central site V and its cross-sublayer partner W) with the four dangling atoms
    pulled into two bonds: 'ss' pairs V's two in-sublayer neighbours and W's two (the 5|8|5
    precursor); 'x0'/'x1' pair each of V's neighbours with one of W's."""
    from . import defects

    sc = build_sc(vc, n_ac, n_zz, eps)
    site = defects.central_site(sc)
    nb = defects.neighbours(sc)
    sl = defects.sublayer(sc)
    w = [n for n in nb[site] if sl[n] != sl[site]][0]
    vi = sorted(n for n in nb[site] if n != w)
    wi = sorted(n for n in nb[w] if n != site)
    keep = [i for i in range(len(sc)) if i not in (site, w)]
    k = {o: n for n, o in enumerate(keep)}
    a = sc[keep]
    if pairing == "ss":
        pairs = [(vi[0], vi[1]), (wi[0], wi[1])]
    elif pairing == "x0":
        pairs = [(vi[0], wi[0]), (vi[1], wi[1])]
    else:
        pairs = [(vi[0], wi[1]), (vi[1], wi[0])]
    for p, q in pairs:
        a = _pull(a, k[p], k[q], 0.4)
    return a, {"removed": [site, w], "pairs": pairs}


def job_dv2(vc, n_ac, n_zz, kpts, pairing, eps=(0, 0, 0), np_=32):
    from ase import Atoms

    from . import defects

    a, info = dv_start(vc, n_ac, n_zz, eps, pairing)
    r = relax(a.positions, a.cell.array, kpts=tuple(kpts), np_=np_)
    out = Atoms("P%d" % len(a), positions=r["positions"], cell=r["cell"], pbc=[True, True, False])
    r["class"] = defects.classify(out)
    r["info"] = {k: [list(map(int, p)) for p in v] if k == "pairs" else list(map(int, v)) for k, v in info.items()}
    return r


def dv_intra_start(vc, n_ac, n_zz, eps, pairing):
    """Divacancy of two in-sublayer neighbours (V and its zigzag-chain neighbour N). The four
    dangling atoms are paired three ways: pairing 0, 1, 2 index the perfect matchings of the four."""
    from . import defects

    sc = build_sc(vc, n_ac, n_zz, eps)
    site = defects.central_site(sc)
    nb = defects.neighbours(sc)
    sl = defects.sublayer(sc)
    n = sorted(x for x in nb[site] if sl[x] == sl[site])[0]
    dang = sorted(set(x for x in nb[site] + nb[n] if x not in (site, n)))
    keep = [i for i in range(len(sc)) if i not in (site, n)]
    k = {o: m for m, o in enumerate(keep)}
    a0, a1, a2, a3 = dang
    pairs = [[(a0, a1), (a2, a3)], [(a0, a2), (a1, a3)], [(a0, a3), (a1, a2)]][pairing]
    a = sc[keep]
    for p, q in pairs:
        a = _pull(a, k[p], k[q], 0.4)
    return a, {"removed": [site, n], "pairs": pairs, "dangling": dang}


def job_dv3(vc, n_ac, n_zz, kpts, pairing, eps=(0, 0, 0), np_=32):
    from ase import Atoms

    from . import defects

    a, info = dv_intra_start(vc, n_ac, n_zz, eps, pairing)
    r = relax(a.positions, a.cell.array, kpts=tuple(kpts), np_=np_)
    out = Atoms("P%d" % len(a), positions=r["positions"], cell=r["cell"], pbc=[True, True, False])
    r["class"] = defects.classify(out)
    r["info"] = {"removed": [int(x) for x in info["removed"]], "pairs": [[int(x) for x in p] for p in info["pairs"]]}
    return r
