"""Monolayer lattices used by the family. In-plane lattice constants are room-temperature
experimental values for the bulk layered crystal, taken from the Crystallography Open Database
entry named (each entry cites the original refinement). Monolayers are assumed to keep the bulk
in-plane cell, the usual convention in supercell construction.

rot_order k: order of the monolayer's own rotation symmetry about the layer normal. Rotating a
layer by 360/k degrees gives the same layer, so twist angles between two layers are defined modulo
360 / lcm(k1, k2). graphene D6h (6); hBN and 2H-TMD monolayers D3h (3); phosphorene D2h (2, has
C2z); SnS and GeSe monolayers C2v with the twofold axis in the plane (1).
"""

MATERIALS = {
    "graphene": dict(
        lattice="hexagonal",
        a=2.464,
        atoms_per_cell=2,
        rot_order=6,
        source="graphite, Trucano & Chen, Nature (1975), doi:10.1038/258136a0; COD 9011577",
    ),
    "hBN": dict(
        lattice="hexagonal",
        a=2.50399,
        atoms_per_cell=2,
        rot_order=3,
        source="h-BN, R. W. G. Wyckoff, Crystal Structures (1963); COD 9008997",
    ),
    "MoS2": dict(
        lattice="hexagonal",
        a=3.161,
        atoms_per_cell=3,
        rot_order=3,
        source="2H-MoS2, Schonfeld, Huang & Moss, Acta Cryst. B (1983), doi:10.1107/S0108768183002645; COD 9007660",
    ),
    "MoSe2": dict(
        lattice="hexagonal",
        a=3.288,
        atoms_per_cell=3,
        rot_order=3,
        source="2H-MoSe2, James & Lavik, Acta Cryst. (1963); COD 2310945",
    ),
    "MoTe2": dict(
        lattice="hexagonal",
        a=3.519,
        atoms_per_cell=3,
        rot_order=3,
        source="2H-MoTe2, Puotinen & Newnham, Acta Cryst. (1961); COD 2310465",
    ),
    "WS2": dict(
        lattice="hexagonal",
        a=3.1532,
        atoms_per_cell=3,
        rot_order=3,
        source="2H-WS2, Schutte, de Boer & Jellinek, J. Solid State Chem. (1987), doi:10.1016/0022-4596(87)90057-0; COD 9012191",
    ),
    "WSe2": dict(
        lattice="hexagonal",
        a=3.282,
        atoms_per_cell=3,
        rot_order=3,
        source="2H-WSe2, Schutte, de Boer & Jellinek, J. Solid State Chem. (1987); COD 9012193",
    ),
    # black phosphorus Cmca: a = 3.3164 (zigzag), c = 4.3793 (armchair), b = 10.484 stacking
    "phosphorene": dict(
        lattice="rectangular",
        a=3.3164,
        b=4.3793,
        atoms_per_cell=4,
        rot_order=2,
        source="black P, Lange, Schmidt & Nilges, Inorg. Chem. (2007), doi:10.1021/ic062192q; COD 4307698",
    ),
    # SnS Pnma: 11.2 stacking, in-plane 3.987 x 4.334
    "SnS": dict(
        lattice="rectangular",
        a=3.987,
        b=4.334,
        atoms_per_cell=4,
        rot_order=1,
        source="SnS, Wiedemeier & von Schnering, Z. Kristallogr. (1978); COD 8104281",
    ),
    # GeSe Pnma at 250.7 K: 10.833 stacking, in-plane 3.8355 x 4.3954
    "GeSe": dict(
        lattice="rectangular",
        a=3.8355,
        b=4.3954,
        atoms_per_cell=4,
        rot_order=1,
        source="GeSe, Murgatroyd et al., Chem. Mater. (2020), doi:10.1021/acs.chemmater.0c00453; COD 4003515",
    ),
}


def layer(name, **override):
    d = dict(MATERIALS[name])
    d["name"] = name
    d.update(override)
    return d
