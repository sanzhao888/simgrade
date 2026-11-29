# Potential provenance

All files are unmodified copies, redistributed with attribution. Hashes are pinned in
`scibench/gb/potentials.py` and checked by the verifier on every run.

## Family potentials (passed the reproduction gate, see lit/repro/)

| file | element | paper | source | licence | sha256 |
|---|---|---|---|---|---|
| Ni_FoilesHoyt06.setfl | Ni | S. M. Foiles, J. J. Hoyt, Acta Mater. 54, 3351 (2006) | OpenKIM EAM_Dynamo_FoilesHoyt_2006_Ni__MO_776437554506_001 (file Ni1.set), downloaded 2026-10-13 | LGPL-2.1 (LICENSES/LGPL-2.1-only.txt at the repository root) | 4cb4f1b0595778d3f095cbf2fc2ddd3859c260bc2c900a10391f19d0af632f2b |
| Al_ErcolessiAdams94.eam.alloy | Al | F. Ercolessi, J. B. Adams, Europhys. Lett. 26, 583 (1994) | OpenKIM EAM_Dynamo_ErcolessiAdams_1994_Al__MO_123629422045_005 (file Al_EA.eam.alloy), downloaded 2026-10-13 | CDDL-1.0 (LICENSES/CDDL-1.0.txt at the repository root) | 9e7db1f84415b6065d7c7791eaf829375dd3ea591526dcd4970d5497ad509062 |

These are the potentials of the Olmsted, Foiles & Holm (2009) survey that the reproduction gate
compares against.

## v1 potentials (retired from the family; kept for archive/v1)

Downloaded 2026-10-12 from the NIST Interatomic Potentials Repository (setfl conversions by
C. A. Becker of Y. Mishin's files). NIST IPR files are redistributed here with attribution. They are out of the family's domain because no published GB energy
survey with these exact potentials was available to reproduce.

| file | element | paper | source URL | sha256 |
|---|---|---|---|---|
| Cu01.eam.alloy | Cu | Y. Mishin, M. J. Mehl, D. A. Papaconstantopoulos, A. F. Voter, J. D. Kress, Phys. Rev. B 63, 224106 (2001) | https://www.ctcms.nist.gov/potentials/Download/2001--Mishin-Y-Mehl-M-J-Papaconstantopoulos-D-A-et-al--Cu-1/2/Cu01.eam.alloy | 5e374260448eea5c26de59432d75e702c1778cc6999d2527a789e5387ce9dc9e |
| Al99.eam.alloy | Al | Y. Mishin, D. Farkas, M. J. Mehl, D. A. Papaconstantopoulos, Phys. Rev. B 59, 3393 (1999) | https://www.ctcms.nist.gov/potentials/Download/1999--Mishin-Y-Farkas-D-Mehl-M-J-Papaconstantopoulos-D-A--Al/2/Al99.eam.alloy | 60c8a085be79d273324ab421f5b1447578fef55c1acfc6492c0999f15ee8a284 |
| Ni99.eam.alloy | Ni | same as Al | https://www.ctcms.nist.gov/potentials/Download/1999--Mishin-Y-Farkas-D-Mehl-M-J-Papaconstantopoulos-D-A--Ni/2/Ni99.eam.alloy | fb84d3dc0ed9d68136ee3eaa638e3dd178f3057e7de549fe0029069e749a9876 |

Bulk properties in the pinned image (box/relax, CG to 1e-12), a0 / e_coh:
Ni (Foiles-Hoyt) 3.520000 A / -4.450000 eV; Al (Ercolessi-Adams) 4.032082 A / -3.360000 eV;
Cu (Mishin) 3.615000 / -3.540000; Al (Mishin) 4.050005 / -3.360000; Ni (Mishin) 3.519999 / -4.450000.
