# Third-party files

Machine-readable licence information for every file is in `REUSE.toml`; the licence texts are in `LICENSES/`.

| file | what | licence |
|---|---|---|
| scibench/gb/potentials/Al_ErcolessiAdams94.eam.alloy | Ercolessi-Adams Al EAM (OpenKIM MO_123629422045_005) | CDDL-1.0 |
| scibench/gb/potentials/Ni_FoilesHoyt06.setfl | Foiles-Hoyt Ni EAM (OpenKIM MO_776437554506_001) | LGPL-2.1 |
| scibench/gb/potentials/{Cu01,Al99,Ni99}.eam.alloy | Mishin potentials from the NIST Interatomic Potentials Repository, used by tests only | no licence stated; redistributed with attribution (`LICENSES/LicenseRef-NIST-IPR.txt`) |
| tasks/gb/*/tests/*.eam.alloy, tasks/gb/*/environment/task/*.eam.alloy | copies of the Al potential above | CDDL-1.0 |
| scibench/pucker/pseudos/*psl.1.0.0.UPF and the copies inside tasks/pucker/*/ | pslibrary 1.0.0 pseudopotentials (A. Dal Corso; the H file by L. Paulatto) | GPL-2.0-or-later |
| scibench/pucker/pseudos/P.pd-nc-sr-04-pbe-std.upf | PseudoDojo norm-conserving P, used by a cross-check only | CC BY 4.0 (as stated by the project; confirm before release) |
| scibench/pucker/potentials/ffield.reax.PHCO.Xiao2017 | ReaxFF parameters from OpenKIM, used by a classical comparison only | CDDL-1.0 |
| lit/twod/cod/*.csv | query results from the Crystallography Open Database | public domain (CC0-1.0) |

Not included, fetched or cited instead:

- The Stillinger-Weber phosphorene parameters of Jiang (2015), which carry no licence statement. `scibench/pucker/classical.py` needs them for its comparison runs; the graders do not.
- The published grain-boundary energies (Olmsted, Foiles & Holm 2009, supplementary data). `scripts/fetch_lit.sh` downloads them and checks their hashes.
- The papers the 2D reproduction gate checks against. `lit/twod/SOURCES.md` gives the citations and the table values compared.

Sources and hashes for every file: `scibench/gb/potentials/PROVENANCE.md`, `lit/PROVENANCE.md` and `lit/twod/SOURCES.md`.
