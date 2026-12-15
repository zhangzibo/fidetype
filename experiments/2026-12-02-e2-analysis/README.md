# P15-49 (E2) final-results analysis (gap 371 / P15-82)

**PowerShell paths**

Set `$BciData` to the data folder used by the runner. This setting only affects the examples in this guide.

```powershell
$BciData = Join-Path $HOME 'bci-data'
```

Read-only analysis of the finished E2 run (`$BciData\derived\p15-49`). It imports the frozen runner
[`../2026-11-23-e2-self-teaching-t15/e2.py`](../2026-11-23-e2-self-teaching-t15/e2.py) and changes nothing there.

| file | what it does |
|---|---|
| `analyze.py` | reads the run folder (never writes into it); `e2.verdict` gives the pre-registered P1-P5, both outcome readings and the CR / FBX blocks; adds the pre-registered reports without a fixed method and an exploratory vacuity note; writes `analysis.json` + `analysis.md` |
| `make_synthetic.py` | builds a synthetic run tree in the schema of `e2.py`'s writers (default: 0 commits in every run) |
| `test_analysis.py` | CPU tests on synthetic trees (zero commits, missing runs, output guard) |

## How it relates to the runner
`e2.py all` already ends with `stage_summary`: it writes `summary.json` in the run folder and `results/results.json`
in the E2 folder. `analyze.py` recomputes the same verdict (same code, same bootstrap: 2,000 session-cluster
resamples, seed 0) and checks it against `summary.json` (`crosscheck_with_summary_json`). Do not run
`e2.py summary` on the real folder: it would write into it.

## Labels in the output
| block | status |
|---|---|
| `preregistered` | `e2.verdict`, unchanged (plan.md 29c1dc9 + amendments 1-3) |
| `reports.per_run` | pre-registered reports (commits per session, silent errors, labels used, learning view, check-block split, binding, external rule) |
| `items.*.ewpm` | exploratory: the timing model is our choice (aac-gaze constants), named in the block |
| `items.*.safe_wpm_v0_2` | descriptive; the guarantee read (block LTT, alpha 0.05, delta 0.1) is our choice |
| `reports.predictions_amendment_2` | the amendment-2 predictions, checked as stated |
| `exploratory.vacuity` | not pre-registered: which rules hold only because nothing was committed. It never changes a rule value or an outcome |

## Command (repo root, CPU only, about 10 s on the synthetic tree)
```powershell
$env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-02-e2-analysis\analyze.py --run "$BciData\derived\p15-49" --out experiments\2026-12-02-e2-analysis\results
C:\venvs\fidetype-rocm\Scripts\python.exe -I -m pytest -q -p no:cacheprovider experiments\2026-12-02-e2-analysis\test_analysis.py
```
The torch venv is needed only because `e2.py` imports torch; the script hides the GPU itself. "Failed to get
device count" on stderr is expected.
