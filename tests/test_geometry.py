import numpy as np
import pytest

from scibench.gb import catalog
from scibench.gb.geometry import misorientation_deg, sigma_symmetric
from scibench.gb.spec import bottom_slab, build, top_slab
from scibench.gb.verify import min_distance


@pytest.mark.parametrize(
    "axis,plane,sigma,theta",
    [
        ((0, 0, 1), (3, 1, 0), 5, 36.8699),
        ((0, 0, 1), (5, 1, 0), 13, 22.6199),
        ((0, 0, 1), (4, 1, 0), 17, 28.0725),
        ((1, -1, 0), (1, 1, 3), 11, 50.4788),
        ((1, -1, 0), (2, 2, 1), 9, 38.9424),
        ((1, -1, 0), (1, 1, 2), 3, 60.0),
        ((1, -1, 0), (1, 1, 1), 3, 60.0),
    ],
)
def test_sigma_and_misorientation(axis, plane, sigma, theta):
    assert sigma_symmetric(plane) == sigma
    assert misorientation_deg(axis, plane) == pytest.approx(theta, abs=1e-3)


@pytest.mark.parametrize("cand", catalog.CANDIDATES, ids=lambda c: f"{c[0]}-{c[2]}-{c[3]}")
def test_bicrystal_is_sound(cand):
    spec = catalog.spec_for(*cand)
    pos, g = build(spec, (0.0, 0.0, 1.0))
    dnn = spec["a0"] / np.sqrt(2)
    # each grain on its own is perfect FCC: no duplicates across the periodic wrap
    A = pos[pos[:, 2] < 0]
    assert min_distance(A, spec["Lx"], spec["Ly"]) == pytest.approx(dnn, abs=1e-6)
    # density: atoms per plane times planes
    nplanes = 2 * (spec["n_fix_planes"] + spec["n_free_planes"])
    assert len(pos) == pytest.approx(nplanes * spec["atoms_per_plane"], abs=0.05)
    assert len(bottom_slab(spec)) == len(top_slab(spec)) == int((g == 0).sum()) == int((g == 2).sum())
    assert spec["n_max"] > spec["n_reference"]


def test_seed_is_deterministic():
    a = catalog.spec_for("Ni", catalog.T001, (2, 1, 0), "L", 3)
    b = catalog.spec_for("Ni", catalog.T001, (2, 1, 0), "L", 3)
    assert a == b
