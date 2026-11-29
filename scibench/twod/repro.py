"""Reproduction gate: our geometry (twodv.metric) and exhaustive search (search) against published
commensurate-cell results. Writes refs/twod/repro.json; reports/twod/reproduction.md is written
from it by report.py.

  python -m scibench.twod.repro

Sources (arXiv full texts fetched 2026-10-13, text excerpts in lit/twod/; the journal versions were not
read, so every citation is to the arXiv version). Anchor rule (lead, 2026-10-16): only a computation or
table we read in the source gates; anything resting on an inferred input or on a statement the paper
cites from other work is recorded as "unverified" and does not gate.
  LdS12  J. M. B. Lopes dos Santos, N. M. R. Peres, A. H. Castro Neto, arXiv:1202.1088 (published as
         PRB 86, 155449 (2012), not read). Eq. 5: commensurate angles cos(theta) =
         (3m^2+3mr+r^2/2)/(3m^2+3mr+r^2), m, r coprime; Eqs. 6-7: the superlattice basis for
         gcd(r,3) = 1 and 3. The paper does not print N; N = 4 det(basis) is our derivation.
  CC12   E. Cisternas, J. D. Correa, arXiv:1202.2612 (Chem. Phys. 2012), Table 1: (m, n), N, theta, D.
  Can20  G. Cantele et al., arXiv:2004.14323 (published as PRR 2, 043127 (2020), not read): (n, m) = (31,30), (21,20),
         (13,12), (9,8); N = 11164, 5044, 1876, 868; supercell a = 129.75, 87.21, 53.19, 36.18 A.
  Nai21  T. Naimer, K. Zollner, M. Gmitra, J. Fabian, arXiv:2108.06126 (published as PRB 104, 195156
         (2021), not read), Table I (graphene/TMDC supercells, |Theta|, strain in graphene, N_at)
         with Table II lattice constants.
  NB20   T. Necio, M. Birowska, supercell-core, arXiv:2008.00852, Table I (twisted bilayer graphene
         supercells from the supercell-core tool).
"""

from __future__ import annotations

import json
import math
import os
import time

from . import ev as events
from . import materials as mt
from .search import solve
from .twodv import metric

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "refs", "twod", "repro.json")


def bilayer(l0, l1, window, obj="min_atoms", ncap=10**6, cap=1e-10, r=0, mode="ref"):
    return {
        "layers": [l0, l1],
        "reference_layer": r,
        "strain_mode": mode,
        "twist_windows": [window],
        "objective": obj,
        "max_atoms": ncap,
        "max_strain": cap,
    }


def sym(m, n):
    return ((m, -n), (n, m + n))


# ---- R1: the full set of commensurate TBG cells vs the Lopes dos Santos formula ----------------
def ldsformula(nmax):
    out = {}
    for m in range(1, 400):
        for r in range(1, 400):
            if math.gcd(m, r) != 1:
                continue
            q = 3 * m * m + 3 * m * r + r * r
            n = 4 * q if r % 3 else 4 * q // 3
            if n > nmax:
                continue
            th = math.degrees(math.acos((3 * m * m + 3 * m * r + r * r / 2) / q))
            out.setdefault(round(th, 7), (n, m, r))
            out[round(th, 7)] = min(out[round(th, 7)], (n, m, r))
    return out


def enumerate_zero_strain(nmax):
    """Every graphene/graphene twist in (0, 60) deg admitting a zero-strain cell (< 1e-10) with
    N <= nmax, and the smallest such N. Complete: a cell of N atoms has area N/4 * Omega, so its
    reduced basis has a vector u with |u|^2 <= (2/sqrt3) * N/4 * Omega, and u = R(theta) v for a
    lattice vector v of the other layer with |v| = |u|. So theta is the angle between two lattice
    vectors of equal norm q = i^2 + ij + j^2 <= Q; each such angle is then solved exactly."""
    g = mt.layer("graphene")
    Q = int(2 / math.sqrt(3) * (nmax / 4) * (math.sqrt(3) / 2)) + 1  # in units of a^2
    R = math.isqrt(4 * Q) + 2
    by_q = {}
    for i in range(-R, R + 1):
        for j in range(-R, R + 1):
            q = i * i + i * j + j * j
            if 0 < q <= Q:
                by_q.setdefault(q, []).append(math.atan2(j * math.sqrt(3) / 2, i + j / 2))
    angles = set()
    for q, angs in by_q.items():
        for x in angs:
            for y in angs:
                t = math.degrees(x - y) % 60.0
                if 1e-6 < t < 60 - 1e-6:
                    angles.add(round(t, 9))
    found = {}
    for t in sorted(angles):
        res = solve(bilayer(g, g, [t - 1e-7, t + 1e-7], ncap=nmax))
        if res["best"] is not None:
            found[round(res["best"]["eval"]["twists_deg"][0], 7)] = (
                res["best"]["eval"]["n_atoms"],
                res["best"]["matrices"],
            )
    return found, len(angles)


def r1(nmax=3000):
    t0 = time.time()
    f = ldsformula(nmax)
    e, n_angles = enumerate_zero_strain(nmax)
    fset = {(k, v[0]) for k, v in f.items()}
    eset = {(k, v[0]) for k, v in e.items()}
    # the LdS basis for each (m, r), converted to our basis (their a1 = our a2, their a2 = our a2 - a1)
    basis_ok, basis_rows = 0, []
    g = mt.layer("graphene")
    for th, (n, m, r) in sorted(f.items()):
        if r % 3:
            t1, t2 = (m, m + r), (-(m + r), 2 * m + r)
        else:
            t1, t2 = (m + r // 3, r // 3), (-r // 3, m + 2 * r // 3)
        conv = lambda x, y: (-y, x + y)
        c1, c2 = conv(*t1), conv(*t2)
        M0 = ((c1[0], c2[0]), (c1[1], c2[1]))
        if metric.det(M0) < 0:
            M0 = ((c2[0], c1[0]), (c2[1], c1[1]))
        # partner layer: same superlattice seen from a layer rotated by theta (exact rotation of the basis)
        spec = bilayer(g, g, [th - 1e-5, th + 1e-5], ncap=nmax)
        res = solve(spec)  # smallest zero-strain cell at this angle
        ok = res["best"] is not None and res["best"]["eval"]["n_atoms"] == n and abs(metric.det(M0)) * 4 == n
        basis_ok += ok
        if len(basis_rows) < 12:
            basis_rows.append(
                {
                    "m": m,
                    "r": r,
                    "theta": th,
                    "N_formula": n,
                    "N_ours": res["best"] and res["best"]["eval"]["n_atoms"],
                    "LdS_cell_det_x4": abs(metric.det(M0)) * 4,
                }
            )
    return {
        "name": "R1 commensurate TBG cells: exhaustive enumeration vs Lopes dos Santos 2012 formula",
        "nmax": nmax,
        "candidate_angles": n_angles,
        "n_formula": len(fset),
        "n_enumerated": len(eset),
        "only_formula": sorted(fset - eset)[:10],
        "only_enumerated": sorted(eset - fset)[:10],
        "basis_check": f"{basis_ok}/{len(f)}",
        "rows": basis_rows,
        "pass": fset == eset and basis_ok == len(f),
        "wall_s": round(time.time() - t0, 1),
    }


# ---- R2/R3: tabulated TBG cells -----------------------------------------------------------------
CC12 = [
    (2, 1, 28, 21.8, 0.65),
    (3, 2, 76, 13.2, 1.05),
    (4, 3, 148, 9.4, 1.50),
    (5, 4, 244, 7.3, 1.91),
    (6, 5, 364, 6.0, 2.30),
]
CAN20 = [
    (31, 30, 11164, 1.08, 129.75),
    (21, 20, 5044, 1.61, 87.21),
    (13, 12, 1876, 2.65, 53.19),
    (9, 8, 868, 3.89, 36.18),
]


def tbg_table(rows, a, theta_dp, d_dp, d_unit):
    g = mt.layer("graphene", a=a)
    out, ok = [], True
    for m, n, N, th, D in rows:
        # layer 1 vector m a1 + n a2 is rotated onto layer 0 vector n a1 + m a2
        Ms = [sym(n, m), sym(m, n)]
        spec = bilayer(g, g, [-30, 30])
        ev = metric.evaluate(spec, Ms)
        period = a * math.sqrt(n * n + n * m + m * m)
        dval = period / 10 if d_unit == "nm" else period
        thv = abs(ev["twists_deg"][0])
        sm = solve(bilayer(g, g, [thv - 1e-4, thv + 1e-4]))
        row = {
            "m": m,
            "n": n,
            "N_pub": N,
            "N_ours": ev["n_atoms"],
            "theta_pub": th,
            "theta_ours": round(thv, 4),
            "D_pub": D,
            "D_ours": round(dval, d_dp + 2),
            "strain": ev["strain"],
            "N_min_enumerated": sm["best"]["eval"]["n_atoms"],
        }
        row["D_agree"] = abs(round(dval, d_dp) - D) < 10**-d_dp / 2 + 1e-12
        # D = a / (2 sin(theta/2)), the formula the CC12 paper states, evaluated at its own angle
        row["D_from_paper_formula"] = round(
            a / (2 * math.sin(math.radians(thv) / 2)) / (10 if d_unit == "nm" else 1), d_dp + 2
        )
        row["agree"] = (
            ev["n_atoms"] == N
            and round(thv, theta_dp) == th
            and ev["strain"] < 1e-12
            and sm["best"]["eval"]["n_atoms"] == N
        )
        ok &= row["agree"]
        out.append(row)
    return out, ok


def r2():
    rows, ok = tbg_table(CC12, 2.46, 1, 2, "nm")
    bad_d = [r for r in rows if not r["D_agree"]]
    explained = all(abs(r["D_from_paper_formula"] - r["D_ours"]) < 1e-3 for r in bad_d)
    # gates on N and theta (their Table 1). The D column is not gated (anchor rule 2026-10-16): the D formula
    # D = a0/[2 sin(theta/2)] is one the paper cites from its refs [12, 15], not its own computation.
    return {
        "name": "R2 Cisternas & Correa 2012 Table 1 (a = 2.46 A as stated)",
        "rows": rows,
        "pass": ok,
        "unverified_not_gating": [
            "D column and its consistency with D = a0/[2 sin(theta/2)] (formula cited from the paper's refs [12, 15])"
        ],
        "D_disagreements": len(bad_d),
        "D_disagreements_explained": explained,
        "D_note": "Where our period D differs from the table, the paper's own formula D = a0/[2 sin(theta/2)] "
        "at its own angle gives our value, so the tabulated D is inconsistent with the paper. N and theta agree on every row.",
        "note": "Their text gives t2 = -a1 + (m+n) a2, which spans a cell of det m*n + n^2 + m (5 for (2,1), not 7); "
        "the tabulated N = 4(m^2+mn+n^2) is the 60-degree-rotation cell we check against.",
    }


def r3():
    rows, _ = tbg_table(CAN20, 2.456, 2, 2, "A")
    # anchor rule 2026-10-16: the supercell constants need a, which the paper does not state (2.456 A is
    # inferred), and the (9,8) angle conflicts within the paper, so neither gates. N gates on every row,
    # theta on the three rows the paper states once.
    ok = True
    for r in rows:
        if r["m"] == 9:
            r["note"] = "Methods text says 3.698 deg; abstract, figures and the (9,8) indices give 3.89"
            r["gated"] = r["N_pub"] == r["N_ours"] and r["N_min_enumerated"] == r["N_pub"] and r["strain"] < 1e-12
        else:
            r["gated"] = r["agree"]
        ok &= r["gated"]
    return {
        "name": "R3 Cantele et al. 2020 (N on all four cells; theta where stated once)",
        "rows": rows,
        "pass": ok,
        "unverified_not_gating": [
            "supercell constants 129.75/87.21/53.19/36.18 A (need a; 2.456 A inferred, not stated)",
            "theta of (9,8): 3.698 deg in the methods, 3.89 deg in abstract and figures",
        ],
        "D_agree_with_inferred_a": all(r["D_agree"] for r in rows),
    }


# ---- R4: Naimer et al. 2021 graphene/TMDC table -----------------------------------------------------
NAI_A = {"graphene": 2.46, "MoS2": 3.185, "WS2": 3.18, "MoSe2": 3.319, "WSe2": 3.319}
NAI21 = [  # |Theta|, (n,m) graphene, (n',m') TMDC, eps MoS2, WS2, MoSe2, WSe2 (%), N_at
    (0.0, (4, 0), (3, 0), -2.9, -3.05, 1.19, 1.19, 59),
    (0.0, (0, 5), (0, 4), 3.58, 3.41, 7.93, 7.93, 98),
    (5.2, (3, 1), (2, 1), -4.99, -5.14, -1.0, -1.0, 47),
    (6.6, (3, 2), (2, 2), 2.89, 2.73, 7.22, 7.22, 74),
    (9.5, (3, 2), (3, 1), 7.1, 6.93, 11.6, 11.6, 77),
    (10.9, (2, 1), (1, 1), -15.24, -15.37, -11.67, -11.67, 23),
    (13.9, (3, 1), (3, 0), 7.73, 7.56, 12.26, 12.26, 53),
    (13.9, (0, 4), (1, 3), 16.7, 16.52, 21.61, 21.61, 71),
    (13.9, (5, 0), (3, 1), -6.64, -6.78, -2.71, -2.71, 89),
    (19.1, (2, 1), (2, 0), -2.13, -2.28, 1.99, 1.99, 26),
    (22.7, (3, 2), (1, 3), 7.1, 6.93, 11.6, 11.6, 77),
    (23.4, (3, 2), (3, 0), -10.89, -11.03, -7.14, -7.14, 65),
    (27.0, (3, 1), (1, 2), -4.99, -5.14, -1.0, -1.0, 47),
    (30.0, (2, 0), (1, 1), 12.13, 11.95, 16.84, 16.84, 17),
    (30.0, (5, 0), (2, 2), -10.3, -10.44, -6.53, -6.53, 86),
]


def r4():
    rows, n_ok, n_all, better = [], 0, 0, []
    for th, nm, nm2, *eps, N in NAI21:
        for tm, e in zip(("MoS2", "WS2", "MoSe2", "WSe2"), eps):
            g = mt.layer("graphene", a=NAI_A["graphene"])
            t = mt.layer(tm, a=NAI_A[tm])
            spec = bilayer(g, t, [-90, 90], r=1)  # TMDC unstrained (reference), graphene strained
            ev = metric.evaluate(spec, [sym(*nm), sym(*nm2)])
            pr = ev["strain_per_layer"][0]["principal"]
            e_ours = 100 * pr[0]
            agree = (
                abs(e_ours - e) <= 0.006 + 1e-9
                and abs(pr[0] - pr[1]) < 1e-12
                and ev["n_atoms"] == N
                and abs(abs(ev["twists_deg"][0]) - th) <= 0.05 + 1e-9
            )
            n_ok += agree
            n_all += 1
            rows.append(
                {
                    "theta": th,
                    "gr": nm,
                    "tmdc": nm2,
                    "material": tm,
                    "eps_pub": e,
                    "eps_ours": round(e_ours, 3),
                    "_strain": ev["strain"],
                    "theta_ours": round(abs(ev["twists_deg"][0]), 3),
                    "N_pub": N,
                    "N_ours": ev["n_atoms"],
                    "agree": agree,
                }
            )
        # exhaustive search, same angle (+-0.05 deg) and atom budget, MoS2: is there a lower-strain cell?
        g = mt.layer("graphene", a=NAI_A["graphene"])
        t = mt.layer("MoS2", a=NAI_A["MoS2"])
        thv = rows[-4]["theta_ours"]
        sp = bilayer(g, t, [thv - 0.05, thv + 0.05], obj="min_strain", ncap=N, cap=None, r=1)
        if thv < 0.05:
            sp["twist_windows"] = [[-0.05, 0.05]]
        res = solve(sp, init_bound=rows[-4]["_strain"] * (1 + 1e-9))
        better.append(
            {
                "theta": th,
                "N_cap": N,
                "eps_pub_MoS2": rows[-4]["eps_pub"],
                "gr": nm,
                "tmdc": nm2,
                "best_matrices": res["best"]["matrices"] if res["best"] else None,
                "eps_best_general_cell": round(100 * res["best"]["objective"], 4) if res["best"] else None,
                "N_best": res["best"]["eval"]["n_atoms"] if res["best"] else None,
            }
        )
    return {
        "name": "R4 Naimer et al. 2021 Table I (graphene/TMDC; lattice constants from their Table II)",
        "agree": f"{n_ok}/{n_all}",
        "rows": rows,
        "pass": n_ok == n_all,
        "general_cells": better,
    }


# ---- R5: supercell-core Table I ------------------------------------------------------------------------
NB20 = [  # theta, M (substrate), N (top), atoms, max |strain component| %
    (1.1, ((30, 60), (-60, -29)), ((29, 60), (-60, -30)), 10920, 0.027),
    (2.0, ((50, 33), (-49, -16)), ((49, 33), (-50, -17)), 3268, 0.01),
    (3.9, ((9, 17), (-17, -8)), ((8, 17), (-17, -9)), 868, 0.019),
    (6.0, ((12, 37), (21, 57)), ((21, 62), (12, 31)), 364, 0.019),
    (17.9, ((12, 37), (21, 57)), ((21, 62), (12, 31)), 372, 0.006),
    (21.8, ((59, 55), (13, 12)), ((73, 68), (-16, -15)), 28, 0.025),
    (27.8, ((9, 11), (42, 47)), ((33, 38), (21, 23)), 156, 0.008),
    (29.4, ((19, 49), (-14, -31)), ((14, 39), (-19, -46)), 388, 0.028),
]


def r5():
    """Atom counts from |det| are basis-independent; strain and twist need their basis, which the
    paper does not print. We evaluate both hexagonal conventions (60 and 120 degrees between a1 and
    a2) with the polar decomposition and report both."""
    rows, ok = [], True
    for th, M, Nm, atoms, smax in NB20:
        dm, dn = abs(metric.det(M)), abs(metric.det(Nm))
        row = {
            "theta_pub": th,
            "atoms_pub": atoms,
            "atoms_ours": 2 * dm + 2 * dn,
            "det_M": metric.det(M),
            "det_N": metric.det(Nm),
        }
        for name, A in (
            ("60", ((2.46, 1.23), (0.0, 2.46 * math.sqrt(3) / 2))),
            ("120", ((2.46, -1.23), (0.0, 2.46 * math.sqrt(3) / 2))),
        ):
            Sa, Sb = metric.mul(A, M), metric.mul(A, Nm)
            F = metric.mul(Sa, metric.inv(Sb))
            if metric.det(F) <= 0:
                row["basis_" + name] = "det F < 0"
                continue
            t, s1, s2, _ = metric.polar(F)
            row["basis_" + name] = {"twist": round(t, 3), "strain_pct": round(100 * max(s1 - 1, 1 - s2), 4)}
        row["atoms_agree"] = row["atoms_ours"] == atoms
        b60 = row.get("basis_60")
        row["twist_agree"] = isinstance(b60, dict) and abs(b60["twist"] - th) <= 0.05 + 1e-9
        dup = [r for r in rows if r["M"] == M and r["N"] == Nm]
        row["M"], row["N"] = M, Nm
        if not (row["atoms_agree"] and row["twist_agree"]):
            if dup:
                row["erratum"] = (
                    f"matrices identical to the {dup[0]['theta_pub']} deg row (det {metric.det(M)}, "
                    f"{row['atoms_ours']} atoms, twist {b60['twist']} deg); the {atoms}-atom {th} deg cell "
                    "is the (6,5) commensurate cell checked in R2, so this row's matrices are a copy error"
                )
            else:
                ok = False
        rows.append(row)
    for r in rows:
        if not (r["atoms_agree"] and r["twist_agree"]) and "erratum" not in r:
            dup = [q for q in rows if q is not r and q["M"] == r["M"] and q["N"] == r["N"]]
            if dup:
                r["erratum"] = (
                    f"matrices identical to the {dup[0]['theta_pub']} deg row ({r['atoms_ours']} atoms, twist "
                    f"{r['basis_60']['twist']} deg); the {r['atoms_pub']}-atom cell at {r['theta_pub']} deg is the "
                    "(6,5) commensurate cell checked in R2, so this row's printed matrices are a copy error"
                )
    ok = all((r["atoms_agree"] and r["twist_agree"]) or "erratum" in r for r in rows)
    return {
        "name": "R5 Necio & Birowska 2020 (supercell-core) Table I",
        "rows": rows,
        "pass": ok,
        "note": "Atom counts checked exactly; twist with a 60-degree hexagonal basis agrees within their 0.1 deg grid. Their strain is defined at a fixed twist on a 0.1 deg grid "
        "(eq. 2 of the paper), so it includes residual rotation; ours removes rotation by polar "
        "decomposition. Compared qualitatively only.",
    }


def main():
    res = {"generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    for fn in (r1, r2, r3, r4, r5):
        t = time.time()
        out = fn()
        out["wall_s"] = round(time.time() - t, 1)
        res[fn.__name__] = out
        print(out["name"], "PASS" if out["pass"] else "FAIL", out["wall_s"], "s", flush=True)
        summ = {
            k: v
            for k, v in out.items()
            if k not in ("rows", "general_cells", "name", "only_formula", "only_enumerated")
        }
        events.log(
            "reproduction-" + fn.__name__.upper(),
            "reproduce",
            "pass" if out["pass"] else "fail",
            out["name"] + (": agrees." if out["pass"] else ": disagreement."),
            summ,
            flaw=None if out["pass"] else "Published values not reproduced.",
        )
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(res, f, indent=1, default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x))
    return res


if __name__ == "__main__":
    main()
