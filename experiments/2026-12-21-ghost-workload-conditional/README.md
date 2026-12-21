> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P21-10c (card C5c): conditional EEG-gain test on STEW

## Headline

PASS (internal benchmark): under a null that keeps the class information of the artefact features, the C5 EEG gain (+0.046) is +0.051 above the null mean, p 0.001 (strict also PASS); no brain-source claim.

| File | What |
|---|---|
| [prereg.md](prereg.md) | pre-registration, frozen before any null ([freeze.json](freeze.json)) |
| [run.py](run.py) | the test (reuses the C5 feature cache and functions; 96 s on CPU) |
| [results/](results/) | aggregate numbers, null distributions, run log |
| [Results page](../../wiki/questions/ghost-workload-conditional-results.md) | method, tables, verdict, limits |

Per-row null arrays are in `<bci-data>/derived/ghost-workload-conditional/` (not in git).

The folder date (2026-12-21) was set when the card was planned; the prereg was frozen on 2026-12-20.
