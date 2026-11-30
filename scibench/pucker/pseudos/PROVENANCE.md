# Pseudopotential provenance

Both files are unmodified copies of pslibrary 1.0.0 pseudopotentials, byte for byte the files
Quantum ESPRESSO serves on its pseudopotential site (hashes checked 2026-11-30). The phosphorene
tasks use only the P file; `pilot_her.py` also uses the H file.

| file | element | author | source | sha256 |
|---|---|---|---|---|
| P.pbe-n-rrkjus_psl.1.0.0.UPF | P | A. Dal Corso | https://pseudopotentials.quantum-espresso.org/upf_files/P.pbe-n-rrkjus_psl.1.0.0.UPF | fc3b01584723ceebf4f0dcc0f3b5b0dba0f000b63b56021d6f372fedc78f2bb7 |
| H.pbe-rrkjus_psl.1.0.0.UPF | H | L. Paulatto | https://pseudopotentials.quantum-espresso.org/upf_files/H.pbe-rrkjus_psl.1.0.0.UPF | e03cd098d78e3eeb37cc9f790690f5827234cbc019fb621913391689a9ddacf7 |

The same P file is copied into each task, under `environment/task/pucktools/pseudos/` and
`tests/pv/pseudos/`. The grader (`cli.py`) checks its sha256 on every run, and
`tests/test_frozen.py` fails if any file of a task changes.

## Licence

pslibrary is free software under the GNU General Public License, version 2 or (at your option)
any later version. That is stated at the end of pslibrary's `AAREADME`, and the licence text is in
its `License` file (https://github.com/dalcorso/pslibrary). Our copy of the licence text is
`LICENSES/GPL-2.0-or-later.txt`. `REUSE.toml` marks these files GPL-2.0-or-later, including
the copies inside the tasks.

Redistributing them in this repository:

- They are separate data files that Quantum ESPRESSO's `pw.x` reads at run time. No code in this
  repository is derived from them or linked with them, so they sit next to the Apache-2.0 code as
  an aggregate (GPL-2.0, section 2, last paragraph). The rest of the repository keeps its own
  licences.
- They are passed on verbatim, with their author lines and this licence notice (section 1).
- Source: each file carries its own generation input in its `<PP_INPUTFILE>` block. Anyone can
  regenerate or change the file from that input with `ld1.x`, the atomic code that ships with
  Quantum ESPRESSO (GPL). Quantum ESPRESSO 7.5 is in the task image. pslibrary's own input
  collections are at https://github.com/dalcorso/pslibrary (section 3).

Removed before release: a PseudoDojo norm-conserving P file (`P.pd-nc-sr-04-pbe-std.upf`). No code
here used it, and its licence was recorded as CC BY 4.0, though the file's own header refers to the
GNU GPL.
