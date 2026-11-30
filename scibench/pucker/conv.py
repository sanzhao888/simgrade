"""Convergence study helpers (run on Modal through modal_app)."""

from . import qe


def vc(overrides):
    s = dict(qe.SETTINGS)
    s.update({k: (tuple(v) if isinstance(v, list) else v) for k, v in overrides.items()})
    r = qe.relax_cell(s)
    r["geometry"] = qe.geometry(r["positions"], r["cell"])
    r["overrides"] = overrides
    return r
