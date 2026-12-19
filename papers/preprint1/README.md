> **Internal: paper draft. Not needed to use Fidetype.** To use Fidetype, start at the [README](../../README.md).

# Preprint 1: how much of a brain-to-text score needs no signal

| File | What it holds |
|---|---|
| [manuscript.md](manuscript.md) | Draft v0. Methods from the frozen pre-registration; results filled from the committed audit files; Discussion is a draft |
| [make_figures.py](make_figures.py) | Fig. 2–4, Table 2 and Table S13 from the aggregate result files only |

Study: [experiments/2026-12-13-preprint1-lm-share-audit](../../experiments/2026-12-13-preprint1-lm-share-audit/prereg.md).

Make the figures (repo root):

```powershell
.venv\Scripts\python.exe -I papers\preprint1\make_figures.py <results folder> papers\preprint1\figures
```

The results folder holds `<ds>-report.json`, `<ds>-words.json` and `family.json` (counts and scores, no text). On dev items every figure carries the label "DEV ITEMS - NOT A RESULT"; such output is not committed.
