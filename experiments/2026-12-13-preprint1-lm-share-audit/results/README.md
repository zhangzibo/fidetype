# Preprint 1 audit: aggregate results

These files are the aggregate outputs of the frozen audit (finished 2026-12-18). They hold counts and scores only, no sentence text.

| File | What it holds |
|---|---|
| `<ds>-report.json` | Shares, floors, contrasts and intervals for one data set |
| `<ds>-words.json` | Per-word rates and the surprisal slope for one data set |
| `<ds>-tool.json` | The output of the audit tool for one data set |
| `family.json` | H1 (pooled Δ) and H2 (per data set, Holm) for the main analysis and the sensitivity analyses |

Data sets: `t15`, `t12`, `hw`, `ge`, `e2q`, `sb` (see [prereg.md](../prereg.md), section 3a).

**To rerun the audit**, check out the code commit in [freeze.json](../freeze.json) (`code_commit`). The harness refuses to run when the frozen files differ from `freeze.json`. Later fixes to the library (for example, safe saves on Windows and checkpoint fields) change those files on `main`.

Figures and tables: [papers/preprint1/figures](../../../papers/preprint1/figures/).
