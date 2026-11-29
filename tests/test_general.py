"""General (two-orientation) boundaries: the builder, the verifier and the domain record."""
import numpy as np
import pytest

from scibench.gb import catalog, potentials
from scibench.gb import verify as V
from scibench.gb.repro import olmsted
from scibench.gb.search import _relaxed_state
from scibench.gb.spec import build, top_slab

PID = "Al_ErcolessiAdams94"


@pytest.fixture(scope="module")
def geo():
    return olmsted()[1]


def test_symmetric_boundary_through_general_path_is_the_same_bicrystal(geo):
    """Olmsted #41 is Al Sigma29 (730): both builders must place exactly the same atoms."""
    g1, g2 = geo[41]
    gen = catalog.general_spec_for(PID, 41, g1, g2)
    sym = catalog.spec_for("Al", catalog.T001, (7, 3, 0), "S", 0, PID)
    assert gen["symmetric"] and gen["sigma"] == sym["sigma"] == 29
    assert (gen["Lx"], gen["Ly"], gen["n_reference"]) == pytest.approx((sym["Lx"], sym["Ly"], sym["n_reference"]))
    a, b = build(gen, (1.0, 2.0, 0.5))[0], build(sym, (1.0, 2.0, 0.5))[0]
    key = lambda p: p[np.lexsort(np.round(p, 4).T[::-1])]  # noqa: E731
    assert np.allclose(key(a), key(b), atol=1e-6)


@pytest.fixture(scope="module")
def mixed(geo):
    """The smallest boundary in the first 80 whose two grains face it with different planes."""
    best = None
    for idx in sorted(geo)[:80]:
        sp = catalog.general_spec_for(PID, idx, *geo[idx])
        asym = sorted(map(abs, sp["plane"])) != sorted(map(abs, sp["plane_B"]))  # different planes, different spacings
        if asym and not sp["symmetric"] and (best is None or sp["n_reference"] < best["n_reference"]):
            best = sp
    return best


def test_general_boundary_is_periodic_and_verifiable(mixed):
    sp, pot = mixed, potentials.path(PID)
    assert sp["grains"]["A"]["d"] != pytest.approx(sp["grains"]["B"]["d"])
    pos, g = build(sp, (0.3, 0.7, 1.0))
    x, _ = _relaxed_state(sp, pos, g, pot)
    r = V.verify_arrays(sp, ["Al"] * len(x), x, g, None, pot)
    assert r["valid"], r
    assert 0 < r["gamma_mJ_m2"] < 1500
    # the top slab is a rigid copy of grain B: found at the translation it was built with
    assert np.allclose(np.mod(r["translation_in"][:2], [sp["Lx"], sp["Ly"]]), [0.3, 0.7], atol=1e-6)


def test_general_top_slab_must_be_grain_B(mixed):
    """Swapping grain B's slab for grain A's lattice (a single crystal on top) is rejected."""
    sp, pot = mixed, potentials.path(PID)
    pos, g = build(sp, (0.0, 0.0, 1.0))
    q = pos.copy()
    top = np.where(g == 2)[0]
    q[top[0]] += [0.2, 0.0, 0.0]
    r = V.verify_arrays(sp, ["Al"] * len(q), q, g, None, pot)
    assert not r["valid"] and "rigid translation" in r["reason"]
    assert len(top_slab(sp)) == len(top)
