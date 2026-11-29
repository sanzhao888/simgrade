# General-boundary reproduction gate: 30-boundary re-measure (registration)

Registered 2026-10-17 on the lead's instruction, before any of the 16 new searches below has started.
Nothing in this file changes after the data exists. Misses are recorded as written.

## Why

The general-boundary (irregular seam) reproduction gate was first measured as a screen with the short search: 23 of 30
agree, a fail (994eb88). It was then re-measured with the full reference search on 14 of the 30: the 7 screen misses
plus 7 screen passes picked with seed 20261014 (84a97b0). That gave 12 of 14, a pass, and the domain gate has used it
since 510807f. The switch from the screen to the full search was never registered before the screen data existed.
This registration makes it a clean claim over all 30.

## Rule

- **What decides it:** the general-boundary gate for Al_ErcolessiAdams94 is judged on the full reference search over
  all 30 Olmsted 2009 general boundaries of the screen (lit/repro/Al_ErcolessiAdams94_general.json).
- **Tolerance and bar, unchanged (scibench/gb/repro.py judge):**
  - a boundary agrees if it is within max(2%, 10 mJ/m2) of the published value
  - the gate passes if at least 80% agree, none is more than 5% above, and the median signed error is within 1%
- **The 14 already re-measured count as they are** (lit/repro/Al_ErcolessiAdams94_general_full.json, 510807f).
- **The other 16 get one full-search run each, with no repeats:**
  - Olmsted #162, 344, 141, 31, 105, 349, 129, 11, 119, 333, 382, 75, 192, 2, 168, 23
  - specs from refs_screen/<id>/spec.json
- **Full reference search, the same as the 7 controls:**
  - pipeline.run_instance: 800 GRIP + 600 refine main search, then alt_large (180 s wall) on 4 workers
  - "ours" is the lower of the main search and alt_large, as in scripts/repro_remeasure.py
  - nothing else counts: no probes, ladders or agent submissions
- **Compute:**
  - a Modal workspace, app gb-seeds-ok, function `seed`: 4 CPUs, 6 h timeout
  - the main search is bounded by trial count, not wall, so it always runs to completion
  - alt_large keeps its registered 180 s wall on 4 workers, the same as the controls
  - no hard limit below the search
- **Infra losses:** a run lost to infrastructure (preemption, vanished container, no result) is resubmitted. That is
  not a repeat. The first completed result for each boundary is the one that counts.
- **Adoption:** every structure is re-verified on box1 by pipeline.adopt_search before it counts.
- **Verdict:**
  - scripts/repro_general30.py writes lit/repro/Al_ErcolessiAdams94_general_30.json
  - scibench/gb/domain.py judges general boundaries on that file once it exists
- **Pass or fail, recorded as written.** If the 30-boundary verdict fails, every irregular seam goes back to
  provisional on method grounds.
