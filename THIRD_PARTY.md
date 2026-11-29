# Third-party files

| file | what | licence |
|---|---|---|
| scibench/gb/potentials/Al_ErcolessiAdams94.eam.alloy | Ercolessi-Adams Al EAM (OpenKIM MO_123629422045_005) | CDDL-1.0, text in scibench/gb/potentials/licences/ |
| scibench/gb/potentials/Ni_FoilesHoyt06.setfl | Foiles-Hoyt Ni EAM (OpenKIM MO_776437554506_001) | LGPL-2.1, text in scibench/gb/potentials/licences/ |
| scibench/gb/potentials/{Cu01,Al99,Ni99}.eam.alloy | Mishin potentials from the NIST Interatomic Potentials Repository, used by tests only | redistributed with attribution |
| tasks/gb/*/tests/*.eam.alloy | copies of the Al potential above | CDDL-1.0 |

The published grain-boundary energies (Olmsted, Foiles & Holm 2009, supplementary data) are not included. `scripts/fetch_lit.sh` downloads them and checks their hashes.

Sources and hashes for every file: `scibench/gb/potentials/PROVENANCE.md` and `lit/PROVENANCE.md`.
