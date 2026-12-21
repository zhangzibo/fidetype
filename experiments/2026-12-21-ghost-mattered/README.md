> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Ghost G2.2.2 / G2.2.3: "mattered" detector on ds009147

## Headline

FAIL by the pre-registered rule (public data, CC0): on silent words in new people, study-phase EEG adds +0.017 AUC (95 % CI +0.003 to +0.031) to artefact + word/position features; the rule needs ≥ 0.02. The shipped A+E detector reaches AUC 0.58, ECE 0.054: usable flag true with a whole-session baseline only (mean and SD over all 120 silent epochs, no labels); post-hoc, a first-30-epoch baseline gives chance, so it is not usable online yet (roadmap G2.2.5).

| File | What |
|---|---|
| [prereg.md](prereg.md) | pre-registration, frozen before any EEG feature ([freeze.json](freeze.json)) |
| [run.py](run.py) | the run: hash checks, gates, models, nulls, conditional test, secondaries (about 95 s on CPU) |
| [results/](results/) | aggregate numbers, per-person AUCs, null distributions, run log |
| [Results page](../../wiki/questions/ghost-mattered-results.md) | method, tables, verdict, limits |
| [Concept page](../../wiki/concepts/subsequent-memory-effect.md) | literature on the subsequent-memory effect (G2.2.1) |

Feature cache and per-trial predictions are in `<bci-data>/derived/2026-12-21-ghost-mattered/` (not in git).
