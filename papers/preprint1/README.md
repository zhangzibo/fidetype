> **Internal: paper draft. Not needed to use Fidetype.** To use Fidetype, start at the [README](../../README.md).

# Preprint 1: how much of a brain-to-text score needs no signal

**Status: on hold (owner decision, 2026-12-19).** We do not plan to post this preprint on bioRxiv. The study results stay in the repository as research records ([study folder](../../experiments/2026-12-13-preprint1-lm-share-audit/prereg.md)). The files below are kept as they are.

| File | What it holds |
|---|---|
| [manuscript.md](manuscript.md) | Draft v0. Methods from the frozen pre-registration; results filled from the committed audit files; Discussion is a draft |
| [supplement.md](supplement.md) | Tables S1 (per-word measures) and S2 (sensitivities of the pooled test) |
| [make_figures.py](make_figures.py) | Fig. 2–4, Table 7 and Tables S1–S2 (`figures/table7-main.md`, `table-s1-words.md`, `table-s2-sensitivity.md`) from the aggregate result files only |
| [figures/make_fig1.py](figures/make_fig1.py) | Fig. 1, the method overview (a schematic, no data) |
| [biorxiv/](biorxiv/SUBMIT.md) | bioRxiv PDF build (`build_pdf.py`) and the submission sheet. Not used: the preprint is on hold |

Study: [experiments/2026-12-13-preprint1-lm-share-audit](../../experiments/2026-12-13-preprint1-lm-share-audit/prereg.md).

Make the figures (repo root):

```powershell
.venv\Scripts\python.exe -I papers\preprint1\make_figures.py <results folder> papers\preprint1\figures
```

Make Fig. 1: `.venv\Scripts\python.exe -I papers\preprint1\figures\make_fig1.py`.

The results folder holds `<ds>-report.json`, `<ds>-words.json` and `family.json` (counts and scores, no text). On dev items every figure carries the label "DEV ITEMS - NOT A RESULT"; such output is not committed.
