# CPU scorer metric map

The [registered plan](../preregistration.md) defines the endpoints. The functions below are in [score.py](../score.py).

## Post-terminal handoff

Claude runs this from the repo root **after the core runner has exited** and its archive is closed. Use an authorized, read-only offline copy of the registered data tree, including the frozen input resources referenced by the config. Point `FIDETYPE_BCI_DATA` at its root. The scorer requires the exact child `derived/p19-05-multi-person` for `--out`. A pilot completion, per-unit marker or still-running core is insufficient. Never create a marker in a real archive.

Use a fresh PowerShell session. Replace the offline root below. The explicit summary and report paths keep both files in a fresh private directory outside the checkout.

```powershell
$ErrorActionPreference = 'Stop'
$env:OMP_NUM_THREADS = '1'
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:FIDETYPE_BCI_DATA = (Resolve-Path -LiteralPath '<offline-bci-data-root>').Path
$tool = 'experiments/2026-12-11-multi-person-decoder'
$run = Join-Path $env:FIDETYPE_BCI_DATA 'derived/p19-05-multi-person'
$review = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))).FullName
$summary = Join-Path $review 'summary.json'
$report = Join-Path $review 'report.md'
.venv\Scripts\python.exe -I -B "$tool/score.py" --out $run --summary $summary
$scoreExit = $LASTEXITCODE
if ($scoreExit -notin 0,5 -or !(Test-Path -LiteralPath $summary -PathType Leaf)) { throw 'No usable summary' }
$digest = (Get-FileHash -Algorithm SHA256 -LiteralPath $summary).Hash
.venv\Scripts\python.exe -I -B "$tool/render_results.py" $summary --output $report
if ($LASTEXITCODE -ne 0 -or $digest -ne (Get-FileHash -Algorithm SHA256 -LiteralPath $summary).Hash) {
    throw 'Discard report: render failed or summary changed'
}
```

Keep the summary SHA-256 with the report for recheck. The scorer independently verifies the LF-normalized plan digest (`1971de03d61d220cc17a017cb5683558d9ceef89e813a62c453ae3b42a8583cf`), control and drop-score sidecars. On a scored unit it also checks the recorded hashes of `final.pt` and `lp.npz`. A matching summary digest identifies the bytes rendered.

| Scorer outcome | Reporting action |
|---|---|
| Exit 0, core `DONE` | Report scored cells and registered verdicts with their denominators. Preserve `failed`, `cut`, `N` and `CPU cap` states, missing comparisons, observed failures and one-seed qualifiers. An absent estimate is unavailable. |
| Exit 0, sole `BUDGET_STOP` | Report the budget stop and incomplete verdicts (M-N/G-N). There are no scored conditions. |
| Exit 5, including `FAULT`, `FAILED` or conflicting markers | Render the new fault summary only. Report M-X/G-X/T-X and “No result.” Suppress measurements and the internal reason. |
| Exit 2, other unexpected exit, digest mismatch or renderer rejection | Stop. Keep diagnostics private and withhold the report. Never substitute an older summary. |

**Synthetic CLI check.** In a temporary offline tree, an empty `derived/p19-05-multi-person/BUDGET_STOP` file alone exercised score → render with exits 0 → 0 and M-N/G-N. Adding an empty `FAULT` beside it exercised conflicting markers with exits 5 → 0 and “No result.” Both checks preserved the summary digest. To repeat, use a new temporary data root in the commands above and a fresh review directory for each case. These fixtures exercise terminal handling and report transfer only.

Share only reviewed aggregate counts, rates, intervals, coverage, unit states and verdicts from the rendered report. Keep the offline tree, raw logs, per-item streams, labels, text, model files and local paths private. Publication stays with the owner.

| Plan section | Functions | Output |
|---|---|---|
| 4, 7c, 11, 13 | `verify_plan`, `load_items`, `read_states`, `score_archive` | Check plan and resource identity, cohort membership, terminal status and unit archives before assigning results. |
| 4d, 8 | `make_engine`, `score_unit` | Greedy phoneme error rate and frozen word-route word and character error counts for the primary and all-item sets. Track overlap removals and phoneme-reference exclusions. |
| 4c, 7, 8 | `precision_gate`, `replay`, `guard_counts` | Per-session thresholds, labels used before opening, commits, wrong commits, precision, coverage, one-sided binomial bounds and condition labels. Repeat the registered checks for the alternative layouts and fresh items. |
| 8 | `calibration` | Ten-bin expected calibration error, AUROC, eligible counts and observed errors at 0.90, 0.95 and 0.99. |
| 8, 9 | `paired_difference` | Paired differences for each seed and a pooled difference with one-sided 95% lower and upper bounds (5th and 95th percentiles of 10,000 whole-session resamples shared across arms and seeds). |
| 9a–9c | `hypotheses`, `conjunction` | Hypothesis outcomes and overall decoder and guard labels, including incomplete comparisons. |
