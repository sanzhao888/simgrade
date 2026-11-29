"""Pinned interatomic potentials. Files ship in ./potentials, hashes are checked
by the verifier before every run. Sources, licences and hashes: potentials/PROVENANCE.md.
"""
from __future__ import annotations

import hashlib
import os

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "potentials")

POTENTIALS = {
    "Cu_Mishin01": {
        "element": "Cu", "tag": "",
        "file": "Cu01.eam.alloy",
        "sha256": "5e374260448eea5c26de59432d75e702c1778cc6999d2527a789e5387ce9dc9e",
        "mass": 63.546,
        "cutoff": 5.506786,
        "melt_K": 1327.0,
        "citation": "Y. Mishin, M. J. Mehl, D. A. Papaconstantopoulos, A. F. Voter, J. D. Kress, Phys. Rev. B 63, 224106 (2001)",
        "url": "https://www.ctcms.nist.gov/potentials/Download/2001--Mishin-Y-Mehl-M-J-Papaconstantopoulos-D-A-et-al--Cu-1/2/Cu01.eam.alloy",
    },
    "Al_Mishin99": {
        "element": "Al", "tag": "",
        "file": "Al99.eam.alloy",
        "sha256": "60c8a085be79d273324ab421f5b1447578fef55c1acfc6492c0999f15ee8a284",
        "mass": 26.9815,
        "cutoff": 6.28721,
        "melt_K": 1055.0,
        "citation": "Y. Mishin, D. Farkas, M. J. Mehl, D. A. Papaconstantopoulos, Phys. Rev. B 59, 3393 (1999)",
        "url": "https://www.ctcms.nist.gov/potentials/Download/1999--Mishin-Y-Farkas-D-Mehl-M-J-Papaconstantopoulos-D-A--Al/2/Al99.eam.alloy",
    },
    "Ni_Mishin99": {
        "element": "Ni", "tag": "",
        "file": "Ni99.eam.alloy",
        "sha256": "fb84d3dc0ed9d68136ee3eaa638e3dd178f3057e7de549fe0029069e749a9876",
        "mass": 58.6934,
        "cutoff": 5.80375,
        "melt_K": 1700.0,
        "citation": "Y. Mishin, D. Farkas, M. J. Mehl, D. A. Papaconstantopoulos, Phys. Rev. B 59, 3393 (1999)",
        "url": "https://www.ctcms.nist.gov/potentials/Download/1999--Mishin-Y-Farkas-D-Mehl-M-J-Papaconstantopoulos-D-A--Ni/2/Ni99.eam.alloy",
    },
    # the two potentials of the Olmsted, Foiles & Holm (2009) survey, used for the reproduction gate
    "Ni_FoilesHoyt06": {
        "element": "Ni", "tag": "fh",
        "file": "Ni_FoilesHoyt06.setfl",
        "sha256": "4cb4f1b0595778d3f095cbf2fc2ddd3859c260bc2c900a10391f19d0af632f2b",
        "mass": 58.70,
        "cutoff": 4.85,
        "melt_K": 1565.0,
        "citation": "S. M. Foiles, J. J. Hoyt, Acta Mater. 54, 3351 (2006)",
        "url": "https://openkim.org/download/EAM_Dynamo_FoilesHoyt_2006_Ni__MO_776437554506_001.txz",
    },
    "Al_ErcolessiAdams94": {
        "element": "Al", "tag": "ea",
        "file": "Al_ErcolessiAdams94.eam.alloy",
        "sha256": "9e7db1f84415b6065d7c7791eaf829375dd3ea591526dcd4970d5497ad509062",
        "mass": 26.982,
        "cutoff": 5.558054,
        "melt_K": 939.0,
        "citation": "F. Ercolessi, J. B. Adams, Europhys. Lett. 26, 583 (1994)",
        "url": "https://openkim.org/download/EAM_Dynamo_ErcolessiAdams_1994_Al__MO_123629422045_005.txz",
    },
}
DEFAULT = {"Cu": "Cu_Mishin01", "Al": "Al_Mishin99", "Ni": "Ni_Mishin99"}


def pot_id(key):
    """Potential id from an id, an element symbol (the original Mishin set) or a spec."""
    if isinstance(key, dict):
        return key["potential"].get("id") or DEFAULT[key["element"]]
    return DEFAULT.get(key, key)


def get(key):
    return POTENTIALS[pot_id(key)]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def path(key, root=HERE):
    pot = get(key)
    p = os.path.join(root, pot["file"])
    if sha256(p) != pot["sha256"]:
        raise RuntimeError(f"potential hash mismatch: {p}")
    return p
