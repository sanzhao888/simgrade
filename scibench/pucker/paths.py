"""Single-vacancy migration pathways in phosphorene, built once and shared by every energy method.

Mechanisms (vacancy at lower-sublayer site V, its neighbours N1, N2 in the same sublayer along the
zigzag chain and N3 in the upper sublayer):

  flip    the reconstructed 5|9 vacancy switches which in-sublayer neighbour its cross-sublayer
          dangling atom bonds to (mirror image, same site): the on-site step along zigzag
  hop_zz  N1 jumps into V (vacancy moves half a zigzag period, stays in its sublayer)
  hop_x   N3 jumps into V (vacancy changes sublayer, moves along armchair within the pucker)
  hop_ac  a second-neighbour atom across the valley jumps into V (vacancy moves to the next pucker
          ridge along armchair)

Endpoints are relaxed with the method under test; the path is the linear interpolation between
endpoints with identical atom ordering, refined by climbing-image NEB with the same method.
"""

from __future__ import annotations

import numpy as np

from . import defects


def endpoints(sc, site, mech):
    """Unrelaxed (start, end, labels-of-kept-atoms, info) for mechanism `mech` at vacancy `site`.
    Starts are pre-reconstructed toward the 5|9 pairing by pulling the cross-sublayer neighbour
    toward one in-sublayer neighbour."""
    nb = defects.neighbours(sc)[site]
    sl = defects.sublayer(sc)
    intra = sorted([n for n in nb if sl[n] == sl[site]])
    inter = [n for n in nb if sl[n] != sl[site]][0]
    keep = [i for i in range(len(sc)) if i != site]
    k = {old: new for new, old in enumerate(keep)}

    def pulled(atoms, p, q, frac=0.30):
        a = atoms.copy()
        d = a.get_distance(p, q, mic=True, vector=True)
        pos = a.positions
        pos[p] += frac / 2 * d
        pos[q] -= frac / 2 * d
        a.set_positions(pos)
        return a

    base = sc[keep]
    if mech == "flip":
        a = pulled(base, k[inter], k[intra[0]])
        b = pulled(base, k[inter], k[intra[1]])
        return a, b, {"site": site, "pairs": [(inter, intra[0]), (inter, intra[1])]}
    if mech in ("hop_zz", "hop_x", "hop_ac"):
        if mech == "hop_zz":
            mover = intra[0]
        elif mech == "hop_x":
            mover = inter
        else:
            # nearest same-sublayer atom across the valley along armchair, not bonded to V
            d = sc.get_distances(site, list(range(len(sc))), mic=True, vector=True)
            cand = [
                i
                for i in range(len(sc))
                if sl[i] == sl[site] and i != site and i not in nb and abs(d[i][1]) < 0.5 and abs(d[i][0]) > 1.0
            ]
            mover = min(cand, key=lambda i: np.linalg.norm(d[i]))
        a, b, km = defects.hop(sc, site, mover)
        return (
            a,
            b,
            {
                "site": site,
                "mover": mover,
                "mover_new_index": km,
                "dist": float(sc.get_distance(site, mover, mic=True)),
            },
        )
    raise ValueError(mech)


def interpolate(a, b, n):
    """n intermediate images between a and b (minimum-image displacement)."""
    d = b.positions - a.positions
    cell = a.cell.array
    frac = np.linalg.solve(cell.T, d.T).T
    frac[:, :2] -= np.round(frac[:, :2])
    d = frac @ cell
    out = []
    for i in range(1, n + 1):
        im = a.copy()
        im.set_positions(a.positions + d * i / (n + 1))
        out.append(im)
    return out


def variants(atoms, labels):
    """Reconstruction starts for a structure with one vacancy: unpulled, plus each pairing of two
    under-coordinated atoms (pulled 30% together). labels: sublayer of each atom."""
    nb = defects.neighbours(atoms)
    dang = [i for i in range(len(atoms)) if len(nb[i]) < 3]
    out = {"open": atoms.copy()}
    for i in range(len(dang)):
        for j in range(i + 1, len(dang)):
            p, q = dang[i], dang[j]
            a = atoms.copy()
            d = a.get_distance(p, q, mic=True, vector=True)
            if np.linalg.norm(d) > 4.0:
                continue
            pos = a.positions
            pos[p] += 0.15 * d
            pos[q] -= 0.15 * d
            a.set_positions(pos)
            out[f"pair_{p}_{q}_{'x' if labels[p] != labels[q] else 's'}"] = a
    return out, dang


def mic_disp(a, b):
    """Minimum-image displacement norm between two structures with identical ordering."""
    d = b.positions - a.positions
    frac = np.linalg.solve(a.cell.array.T, d.T).T
    frac[:, :2] -= np.round(frac[:, :2])
    return float(np.linalg.norm(frac @ a.cell.array))


def closest_pair(As, Bs, window=0.10):
    """From relaxed endpoint variants {tag: (E, atoms)}, keep those within `window` eV of each
    side's minimum and return the (A, B) pair with the smallest displacement: the elementary step,
    not a step plus an unrelated reconstruction elsewhere."""
    ea = min(v[0] for v in As.values())
    eb = min(v[0] for v in Bs.values())
    best = None
    for ta, (Ea, A) in As.items():
        if Ea > ea + window:
            continue
        for tb, (Eb, B) in Bs.items():
            if Eb > eb + window:
                continue
            d = mic_disp(A, B)
            if best is None or d < best[0]:
                best = (d, ta, tb)
    return best
