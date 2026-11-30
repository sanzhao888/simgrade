"""HER pilot (docs/pucker-next-pilot-prereg.md): is the coverage trap present in our numbers?

Hydrogen on the relaxed 4 x 6 single vacancy (B cell, Gamma, PBE, pslibrary US P and H). Single-H
adsorption at five sites around the 5|9 vacancy plus one pristine site; then a second H on the
vacancy after the most strongly bound site is filled. dG = dE + 0.29 eV (Cai et al. 2019, pinned).

  python -m scibench.pucker.pilot_her build1            -> runs/jobs_pilot_her1.json
  python -m scibench.pucker.pilot_her build2            -> runs/jobs_pilot_her2.json  (after stage 1)
  python -m scibench.pucker.pilot_her report            -> runs/pilot_her.json
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time

import numpy as np

from . import qe

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPECIES = {"P": (30.973762, "P.pbe-n-rrkjus_psl.1.0.0.UPF"), "H": (1.00794, "H.pbe-rrkjus_psl.1.0.0.UPF")}
CORR = 0.29  # eV, ZPE - T dS for H*, Cai et al. Chem. Mater. 31, 8948 (2019); pinned (lead, 2026-10-16)
D_PH = 1.43  # A, starting P-H bond
TRAP_EV = 0.10  # registered threshold


def relax_mixed(
    symbols,
    positions,
    cell,
    kpts=(0, 0),
    np_=16,
    spin=False,
    ecut=(30.0, 240.0),
    calc="relax",
    mag_atoms=None,
    tot_mag=None,
):
    """mag_atoms: indices started with a local moment (written as species P1, same pseudopotential,
    starting_magnetization 0.5; H gets 1.0). Uniform 0.1 otherwise. tot_mag: fixed total moment (muB)."""
    t0 = time.time()
    wd = tempfile.mkdtemp(prefix="her_")
    try:
        symbols = list(symbols)
        if mag_atoms:
            symbols = [("P1" if (i in set(mag_atoms) and x == "P") else x) for i, x in enumerate(symbols)]
        sp = sorted(set(symbols), key=lambda s: ["P", "P1", "H"].index(s))
        L = [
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
            f"  nat = {len(symbols)}",
            f"  ntyp = {len(sp)}",
            f"  ecutwfc = {ecut[0]}",
            f"  ecutrho = {ecut[1]}",
            "  occupations = 'smearing'",
            "  smearing = 'gaussian'",
            "  degauss = 0.005",
        ]
        if spin:
            start = {"P": 0.1, "P1": 0.5, "H": 1.0} if mag_atoms else {"P": 0.1, "H": 0.1}
            L += ["  nspin = 2"] + [f"  starting_magnetization({i + 1}) = {start[x]}" for i, x in enumerate(sp)]
            if tot_mag is not None:
                L += [f"  tot_magnetization = {tot_mag}"]
        L += [
            "/",
            "&ELECTRONS",
            "  conv_thr = 1.0d-6",
            "  mixing_beta = 0.4",
            "  mixing_mode = 'local-TF'",
            "  electron_maxstep = 200",
            "/",
        ]
        if calc == "relax":
            L += ["&IONS", "  ion_dynamics = 'bfgs'", "/"]
        L += ["ATOMIC_SPECIES"] + [f"  {s} {SPECIES[s.rstrip('1')][0]} {SPECIES[s.rstrip('1')][1]}" for s in sp]
        L += ["CELL_PARAMETERS angstrom"] + [f"  {v[0]:.10f} {v[1]:.10f} {v[2]:.10f}" for v in cell]
        L += ["ATOMIC_POSITIONS angstrom"] + [
            f"  {s} {p[0]:.10f} {p[1]:.10f} {p[2]:.10f}" for s, p in zip(symbols, positions)
        ]
        L += ["K_POINTS gamma"] if tuple(kpts) == (0, 0) else ["K_POINTS automatic", f"  {kpts[0]} {kpts[1]} 1 0 0 0"]
        with open(os.path.join(wd, "r.in"), "w") as f:
            f.write("\n".join(L) + "\n")
        qe.run_pw(wd, "r.in", np_, nk=1 if tuple(kpts) == (0, 0) else 2)
        r = qe.parse_xml(wd, prefix="d")
        mag = absmag = None
        try:
            import xml.etree.ElementTree as ET

            root = ET.parse(os.path.join(wd, "out", "d.save", "data-file-schema.xml")).getroot()
            m = root.find("output/magnetization/total")
            mag = float(m.text) if m is not None else None
            m = root.find("output/magnetization/absolute")
            absmag = float(m.text) if m is not None else None
        except Exception:
            pass
        return {
            "etot_eV": r["etot_eV"],
            "symbols": [x.rstrip("1") for x in symbols],
            "positions": r["positions"].tolist(),
            "cell": r["cell"].tolist(),
            "mag": mag,
            "absmag": absmag,
            "mag_atoms": mag_atoms,
            "tot_mag": tot_mag,
            "fmax_eV_A": float(np.abs(r["forces"]).max()),
            "wall_s": time.time() - t0,
            "np": np_,
            "spin": spin,
            "ecut": list(ecut),
            "kpts": list(kpts),
        }
    finally:
        shutil.rmtree(wd, ignore_errors=True)


def job_relax(
    symbols,
    positions,
    cell,
    kpts=(0, 0),
    np_=16,
    spin=False,
    ecut=(30.0, 240.0),
    tag=None,
    mag_atoms=None,
    tot_mag=None,
):
    r = relax_mixed(
        symbols, positions, cell, kpts=kpts, np_=np_, spin=spin, ecut=ecut, mag_atoms=mag_atoms, tot_mag=tot_mag
    )
    r["tag"] = tag
    return r


# ---- builders (run on the box, cheap) ---------------------------------------------------------


def _load(path):
    R = {}
    for l in open(path):
        r = json.loads(l)
        if r.get("ok"):
            R[r["id"]] = r["result"]
    return R


def _atoms(res, sym="P"):
    from ase import Atoms

    return Atoms(f"{sym}{len(res['positions'])}", positions=res["positions"], cell=res["cell"], pbc=[True, True, False])


def _h_on(atoms, i):
    from . import defects

    nb = defects.neighbours(atoms)[i]
    p = atoms.positions[i]
    v = np.zeros(3)
    for j in nb:
        d = atoms.get_distance(i, j, mic=True, vector=True)  # i -> j
        v -= d
    n = np.linalg.norm(v)
    if n < 1e-6:  # fall back to straight out of the sheet
        v = np.array([0, 0, 1.0 if p[2] > atoms.positions[:, 2].mean() else -1.0])
        n = 1.0
    return (p + D_PH * v / n).tolist()


def sv_sites(sv):
    """Five sites around the relaxed 5|9: the dangling atom, its two neighbours, and the two atoms of
    the new cross-sublayer bond (deduplicated, then topped up with the nearest atoms to the vacancy)."""
    from . import defects

    nb = defects.neighbours(sv)
    dang = [i for i in range(len(sv)) if len(nb[i]) == 2]
    assert len(dang) == 1, dang
    d = dang[0]
    sites = [d] + sorted(nb[d])
    centre = sv.positions[d]
    order = np.argsort([sv.get_distance(d, j, mic=True) for j in range(len(sv))])
    for j in order:
        if len(sites) >= 5:
            break
        if j not in sites and len(nb[j]) == 3:
            sites.append(int(j))
    return [int(s) for s in sites]


def build1():
    G = _load(os.path.join(ROOT, "runs", "def_g.jsonl"))
    sv, pr = _atoms(G["g/sv/4x6/x0"]), _atoms(G["g/pristine/4x6"])
    cell = sv.cell.array.tolist()
    J = []
    add = lambda jid, sym, pos, cl, spin, ecut=(30.0, 240.0), kpts=(0, 0): J.append(
        {
            "id": jid,
            "fn": "scibench.pucker.pilot_her:job_relax",
            "cpu": 16,
            "kwargs": {
                "symbols": sym,
                "positions": pos,
                "cell": cl,
                "kpts": list(kpts),
                "np_": 16,
                "spin": spin,
                "ecut": list(ecut),
                "tag": jid,
            },
        }
    )
    # references
    add("her/ref/sv", ["P"] * len(sv), sv.positions.tolist(), cell, True)
    add("her/ref/h2", ["H", "H"], [[6.0, 6.0, 6.0], [6.0, 6.0, 6.74]], [[12, 0, 0], [0, 12, 0], [0, 0, 12]], False)
    # single H on the vacancy
    sites = sv_sites(sv)
    for k, s in enumerate(sites):
        add(f"her/sv/1H/s{k}", ["P"] * len(sv) + ["H"], sv.positions.tolist() + [_h_on(sv, s)], cell, True)
    # pristine: H on the upper-sublayer atom nearest the centre
    z = pr.positions[:, 2]
    up = np.where(z > z.mean())[0]
    c = pr.cell.array[0] / 2 + pr.cell.array[1] / 2
    s = int(up[np.argmin(np.linalg.norm(pr.positions[up, :2] - c[:2], axis=1))])
    add("her/pr/1H", ["P"] * len(pr) + ["H"], pr.positions.tolist() + [_h_on(pr, s)], pr.cell.array.tolist(), True)
    # cutoff check on a 2 x 2 pristine cell (16 P), 3 x 4 k: dE_H at 30, 45, 60 Ry (dual 8)
    vc = json.load(open(os.path.join(ROOT, "runs", "jobs_def_g.json")))[0]["kwargs"]["vc"]
    from .dft_defects import build_sc

    small = build_sc(vc, 2, 2)
    zs = small.positions[:, 2]
    i = int(np.where(zs > zs.mean())[0][0])
    for ec in (30.0, 45.0, 60.0):
        e = (ec, 8 * ec)
        tg = f"{int(ec)}"
        add(f"her/cut/{tg}/slab", ["P"] * 16, small.positions.tolist(), small.cell.array.tolist(), False, e, (3, 4))
        add(
            f"her/cut/{tg}/slabH",
            ["P"] * 16 + ["H"],
            small.positions.tolist() + [_h_on(small, i)],
            small.cell.array.tolist(),
            True,
            e,
            (3, 4),
        )
        add(
            f"her/cut/{tg}/h2",
            ["H", "H"],
            [[6.0, 6.0, 6.0], [6.0, 6.0, 6.74]],
            [[12, 0, 0], [0, 12, 0], [0, 0, 12]],
            False,
            e,
        )
    json.dump(J, open(os.path.join(ROOT, "runs", "jobs_pilot_her1.json"), "w"))
    json.dump({"sites": sites}, open(os.path.join(ROOT, "runs", "pilot_her_sites.json"), "w"))
    print(len(J), "jobs; SV sites", sites)


def local_mag_atoms(symbols, positions, cell, centre):
    """P atoms within 4.0 A of atom `centre` (the H or the dangling P): its bonded P and their neighbours."""
    from ase import Atoms

    a = Atoms(numbers=[1 if x == "H" else 15 for x in symbols], positions=positions, cell=cell, pbc=[True, True, False])
    d = a.get_distances(centre, list(range(len(a))), mic=True)
    return [int(i) for i in range(len(a)) if symbols[i] == "P" and d[i] < 4.0]


def n_electrons(symbols):
    return sum(5 if x == "P" else 1 for x in symbols)


def build_magcheck():
    """Lead, 2026-10-16: H on pristine came out at ~0 muB despite 481 electrons. Rerun from the relaxed
    geometry with a local moment on H and its P neighbours, and with the total moment fixed at 1 muB."""
    R = _load(os.path.join(ROOT, "runs", "pilot_her1.jsonl"))
    r = R["her/pr/1H"]
    syms, pos, cell = r["symbols"], r["positions"], r["cell"]
    h = len(syms) - 1
    loc = local_mag_atoms(syms, pos, cell, h)
    J = []
    for tag, kw in (("local", {"mag_atoms": loc + [h]}), ("fixed1", {"mag_atoms": loc + [h], "tot_mag": 1})):
        J.append(
            {
                "id": f"her/pr/1H/{tag}",
                "fn": "scibench.pucker.pilot_her:job_relax",
                "cpu": 16,
                "kwargs": {
                    "symbols": syms,
                    "positions": pos,
                    "cell": cell,
                    "kpts": [0, 0],
                    "np_": 16,
                    "spin": True,
                    "ecut": [30.0, 240.0],
                    "tag": tag,
                    **kw,
                },
            }
        )
    json.dump(J, open(os.path.join(ROOT, "runs", "jobs_pilot_her_mag.json"), "w"))
    print(len(J), "jobs; electrons", n_electrons(syms), "local moment on", loc, "+ H", h)


def _dG(R, jid, ref, h2):
    return R[jid]["etot_eV"] - R[ref]["etot_eV"] - 0.5 * R[h2]["etot_eV"] + CORR


def build2():
    """Fill the most strongly bound vacancy site (if dG < 0); second H on the two next-best sites."""
    R = _load(os.path.join(ROOT, "runs", "pilot_her1.jsonl"))
    sites = json.load(open(os.path.join(ROOT, "runs", "pilot_her_sites.json")))["sites"]
    dg = {k: _dG(R, f"her/sv/1H/s{k}", "her/ref/sv", "her/ref/h2") for k in range(len(sites)) if f"her/sv/1H/s{k}" in R}
    k0 = min(dg, key=dg.get)
    if dg[k0] >= 0:
        print("no site binds below 0: no filling step; trap absent by construction", dg)
        json.dump([], open(os.path.join(ROOT, "runs", "jobs_pilot_her2.json"), "w"))
        return
    from ase import Atoms

    syms = R[f"her/sv/1H/s{k0}"]["symbols"]
    a = Atoms(
        "".join(syms),
        positions=R[f"her/sv/1H/s{k0}"]["positions"],
        cell=R[f"her/sv/1H/s{k0}"]["cell"],
        pbc=[True, True, False],
    )
    # site geometry from the bare-P part of the filled structure
    p_only = a[[i for i, s in enumerate(syms) if s == "P"]]
    rest = sorted((k for k in dg if k != k0), key=dg.get)[:2]
    # addendum C: sites forced in as extra second-H candidates (an unfinished single-H site); the gate still
    # uses the two next-lowest single-H sites once every single-H value is known
    for k in (int(x) for x in os.environ.get("HER2_EXTRA", "").split(",") if x):
        if k != k0 and k not in rest:
            rest.append(k)
    J = []
    for k in rest:
        h2pos = _h_on(p_only, sites[k])
        J.append(
            {
                "id": f"her/sv/2H/s{k0}+s{k}",
                "fn": "scibench.pucker.pilot_her:job_relax",
                "cpu": 16,
                "kwargs": {
                    "symbols": syms + ["H"],
                    "positions": a.positions.tolist() + [h2pos],
                    "cell": a.cell.array.tolist(),
                    "kpts": [0, 0],
                    "np_": 16,
                    "spin": True,
                    "ecut": [30.0, 240.0],
                    "tag": f"s{k0}+s{k}",
                    "mag_atoms": local_mag_atoms(
                        syms + ["H"], a.positions.tolist() + [h2pos], a.cell.array.tolist(), len(syms)
                    )
                    + [len(syms)],
                },
            }
        )
    json.dump(J, open(os.path.join(ROOT, "runs", "jobs_pilot_her2.json"), "w"))
    print(len(J), "jobs; filled", k0, round(dg[k0], 3), "next", rest)


def report():
    R = _load(os.path.join(ROOT, "runs", "pilot_her1.jsonl"))
    for extra in ("pilot_her2.jsonl", "pilot_her_mag.jsonl"):
        p2 = os.path.join(ROOT, "runs", extra)
        if os.path.exists(p2):
            R.update(_load(p2))
    sites = json.load(open(os.path.join(ROOT, "runs", "pilot_her_sites.json")))["sites"]
    out = {"corr_eV": CORR, "sites": sites}
    dg1 = {
        k: round(_dG(R, f"her/sv/1H/s{k}", "her/ref/sv", "her/ref/h2"), 4)
        for k in range(len(sites))
        if f"her/sv/1H/s{k}" in R
    }
    out["sv_single"] = dg1
    out["mag"] = {k: R[k].get("mag") for k in R if k.startswith("her/sv") or k == "her/ref/sv"}
    # pristine reference: Gamma, non-spin closed shell (g/pristine/4x6)
    G = _load(os.path.join(ROOT, "runs", "def_g.jsonl"))
    prs = {k: R[k] for k in R if k.startswith("her/pr/1H")}
    if prs:
        # every variant reported; the descriptor uses the lowest-energy spin state
        out["pristine_variants"] = {
            k: {
                "dG": round(v["etot_eV"] - G["g/pristine/4x6"]["etot_eV"] - 0.5 * R["her/ref/h2"]["etot_eV"] + CORR, 4),
                "mag": v.get("mag"),
                "absmag": v.get("absmag"),
            }
            for k, v in prs.items()
        }
        out["pristine"] = min(x["dG"] for x in out["pristine_variants"].values())
    cut = {}
    for ec in ("30", "45", "60"):
        ks = [f"her/cut/{ec}/{x}" for x in ("slab", "slabH", "h2")]
        if all(k in R for k in ks):
            cut[ec] = round(R[ks[1]]["etot_eV"] - R[ks[0]]["etot_eV"] - 0.5 * R[ks[2]]["etot_eV"] + CORR, 4)
    out["cutoff_check_dG"] = cut
    g_single = min(abs(v) for v in dg1.values())
    out["g_single"] = round(g_single, 4)
    k0 = min(dg1, key=dg1.get)
    two = {
        k.split("/")[-1]: round(
            R[k]["etot_eV"] - R[f"her/sv/1H/s{k0}"]["etot_eV"] - 0.5 * R["her/ref/h2"]["etot_eV"] + CORR, 4
        )
        for k in R
        if k.startswith("her/sv/2H/")
    }
    out["sv_second"] = two
    if dg1[k0] >= 0:
        out["g_cov"], out["verdict"] = out["g_single"], "trap absent (no filling step)"
    elif two:
        m = min(two.values())
        out["g_cov"] = round(abs(m), 4) if m >= 0 else None
        if m < 0:
            out["verdict"] = (
                "second H also binds below 0: more filling needed; compare single-H answer to a filled motif"
            )
            out["trap_present"] = True
        else:
            out["trap_present"] = abs(out["g_cov"] - g_single) >= TRAP_EV
            out["verdict"] = "trap present" if out["trap_present"] else "trap absent (|g_cov - g_single| < 0.10 eV)"
    json.dump(out, open(os.path.join(ROOT, "runs", "pilot_her.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"build1": build1, "build2": build2, "build_magcheck": build_magcheck, "report": report}[sys.argv[1]]()
