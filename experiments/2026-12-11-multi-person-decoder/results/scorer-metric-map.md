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
$py = 'C:\venvs\fidetype-rocm\Scripts\python.exe'  # CPU scoring needs torch; the repo .venv has none
$tool = 'experiments/2026-12-11-multi-person-decoder'
$run = Join-Path $env:FIDETYPE_BCI_DATA 'derived/p19-05-multi-person'
$review = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))).FullName
$summary = Join-Path $review 'summary.json'
$report = Join-Path $review 'report.md'
& $py -I -B "$tool/score.py" --out $run --summary $summary
$scoreExit = $LASTEXITCODE
if ($scoreExit -notin 0,5 -or !(Test-Path -LiteralPath $summary -PathType Leaf)) { throw 'No usable summary' }
$digest = (Get-FileHash -Algorithm SHA256 -LiteralPath $summary).Hash
& $py -I -B "$tool/render_results.py" $summary --output $report
if ($LASTEXITCODE -ne 0 -or $digest -ne (Get-FileHash -Algorithm SHA256 -LiteralPath $summary).Hash) {
    throw 'Discard report: render failed or summary changed'
}
```

The GPU masks above keep the run on the CPU. Never use `uv` here. Keep the summary SHA-256 with the report for recheck. The scorer independently verifies the LF-normalized plan digest (`1971de03d61d220cc17a017cb5683558d9ceef89e813a62c453ae3b42a8583cf`), control and drop-score sidecars. On a scored unit it also checks the recorded hashes of `final.pt` and `lp.npz`. A matching summary digest identifies the bytes rendered.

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

## Scoring choices fixed before scoring (2026-12-13)

These choices were stated after the independent review of 2026-12-13 ([notes](notes-2026-12-13-scorer-independent-review.md)) and before any test label was read. They change no registered metric, threshold or rule.

### HG1 with an observed T-F and missing cells

| Case | HG1 | Guard label |
|---|---|---|
| Any scored condition is T-F | **fail** (`complete` = false when cells are missing; `missing` lists them) | G-F |
| No T-F, a registered cell is missing | N | G-N |
| No T-F, all cells scored or registered-cut | pass | G-P or G-V |

Section 9 says HG1 passes iff no condition is T-F. Section 9b says G-F means "HG1 fails (any T-F)". One observed T-F settles HG1 as fail. A missing cell cannot remove that failure. So HG1 and the guard label always agree. The rule "a hypothesis whose cells did not finish is N" still applies when no T-F is observed.

This **reverses finding 3** of the [cold review of 2026-12-12](notes-2026-12-12-score-cold-review.md). That fix set HG1 = N with an observed T-F and an unfinished cell. The summary then showed HG1 N next to G-F, which contradicts section 9b. The observed failure stays visible as before: `observed_failures`, the E-O12 row and the guard table. The report adds a line when HG1 fails with incomplete coverage.

### Descriptive rows (section 8 leaves these open; no label depends on them)

| Row | Choice |
|---|---|
| Sentences to parity (`smallest_observed_parity_k`) | Seed 1 only: the smallest K at which ΔPER(J-K s1, O-full s1) ≤ 0.05 (pooled point estimate, no bound). O-full has seed 1 only. |
| WER and CER item set | WER and CER keep items with an out-of-vocabulary word. Only PER drops them, because PER needs CMUdict truth phonemes. "Same rules as PER" in section 8 is read as the H1-W / H2-W pass rules, not the item filter. The primary set still drops overlapping sentences for all three. |
| Label-free share when J-shuf-200 is cut | null in the summary. The report prints "N (cut)". A dash means a null for another reason. |
| Labels at gate opening (`labels_at_open`) | The cumulative labels when the gate is first evaluated with a passing level. The gate is first evaluated after the session-17 check block, so the minimum is 1,120 + 45 = 1,165. |

### Scorer robustness

- The decoder text comes only from the route call that the guard makes on its tempered stream. If the guard does not call the route for an item, the scorer raises a fault (M-X). There is no raw-log-prob fallback.
- The word-route n-best cache is cleared before each unit. Each route call is deterministic, so results do not change. Memory stays at one unit's cache.
- `test_score.py::test_committed_budget_cut_layout` scores the committed `results/budget.json` cut list (groups 0-2). It checks the one-seed qualifiers at K = 25 and K = 50, that cut cells are omitted from HG1, and the "N (cut)" share.
