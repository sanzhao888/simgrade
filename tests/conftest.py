import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scibench.gb import catalog, potentials  # noqa: E402


@pytest.fixture(scope="session")
def cu310():
    spec = catalog.spec_for("Cu", catalog.T001, (3, 1, 0), "S", 0)
    return spec, potentials.path("Cu")
