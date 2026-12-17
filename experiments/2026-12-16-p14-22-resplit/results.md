# P14-22 · Repeated splits with per-fit word settings · 2026-12-16

**No threshold crossing in the three split-dependent analyses.** Two other analyses use fixed fits. Their numeric checks passed, with limits below. This does not establish equivalence. The [paper correction](../../papers/paper1/correction-2026-11-17-p14-19.md) already distinguishes random splits, fixed fits and the affected forward chain. No change to it follows from these checks.

## Control and intervention

At repository revision `065f0bc7`, [run.py](run.py) first reproduced the committed R3 per-split records and full aggregate output for all five conditions (50 splits each), selective-risk and v3-derived. Numeric tolerance was 1e-12 absolute, with missing values checked separately. Fixed-split controls below also ran before redirection. The replay uses selected numerical functions from the historical sources without executing module setup or the writers. It keeps results in memory.

The [P14-19 loader](../2026-11-17-p14-18-19-followups/run.py) redirects 8 of the first 50 splits per B2T decoder. It reads guard-on tables for ours from `derived/p14-15-retune/tables` and for published from `derived/p14-18-19/tables`. Other splits use the original R3 tables. The script checks decoder, test assignment and, when stored, calibration assignment. It retains split order. All 234 other split records, all sEMG aggregates and the full-fit per-day output matched.

## Comparison with the original half-widths

Under [P14-19 steps 2–3](../2026-11-17-p14-18-19-followups/plan.md), a nonzero absolute change at least as large as the original 95% half-width counts. For each decoder, eight policies × five checks cover mean wrong-commit, commit rate and eWPM, pooled error among commits and share over α. The last two use Wilson half-widths. **0/80 crossed.** The largest fraction was 0.283 for published clean pure LTT, share above α from 0.06 to 0.04 (half-width 0.07078).

For downstream means use 1.96 × original sample SD / √n over finite splits, with paired differences for v3 contrasts. These measure split variation on the same data. The reported wrong-commit MC standard errors matched that calculation before multiplication by 1.96. Percentiles are descriptive. The selective view repeats fields of the full analysis, so counts overlap.

| Analysis | Changed numeric fields | Changed means with half-width | Crossings | Largest change / half-width |
|---|---:|---:|---:|---:|
| [Repeated splits](../2026-11-12-paper1-r3-analyses/repeated-splits/results.md) | 826 | 272 | 0 | 0.5102 |
| [Selective risk](../2026-11-12-paper1-r3-analyses/selective-risk/results.md) | 194 | 57 | 0 | 0.5102 |
| [v3 derived](../2026-11-12-paper1-r3-analyses/v3-derived/results.md) | 27 | 15 | 0 | 0.1892 |

- The first two maxima come from LTT-sel on our decoder at β = 0.20. Mean commit rate fell from 0.00075795 to 0 (half-width 0.00148557). Mean marginal wrong-commit tied that ratio, falling from 0.00022005 to 0 (half-width 0.00043130). Committing splits fell from one to zero. Seven error-among-commits summaries became undefined, including the pooled rate. These transitions are separate from numeric changes.
- SGR and joint each still commit in one split at β = 0.20 on our decoder, with mean commit rate 0.002103 and pooled error 0.18605. At β = 0.10 the published joint method commits in 18/50 splits with mean commit rate 0.11428 and pooled error 0.06889.
- The v3 maximum is published CRC max minus no commit, 0.54599 → 0.54915 eWPM (half-width 0.01669).
- Among descriptive fields without intervals, the first two views share maxima of 1 absolute and 100% relative (one to zero finite splits). One per-day minimum moved from zero to 0.01351, with no relative change defined. For v3 the largest absolute change was 0.02 (our plug-in positive share 1 → 0.98). The largest relative change was 5.42% (our LTT max minus CRC max fifth percentile −0.03780 → −0.03575).
- The script reports changed test statistics separately. Including them, the largest absolute shift was two ties in the published pure LTT sign test (11 → 9). The largest relative shift was in a published reused pure CRC binomial p-value (8.87e−12 → 7.17e−11). Neither enters the decision.

## Fixed fits and limits

The [plan](../2026-11-17-p14-18-19-followups/plan.md) excludes fixed A/B and full fits from redirection. Neither entry point calls the repeated-split loader.

- [Deployable rule](../2026-11-12-paper1-r3-analyses/deployable-rule/results.md) matched all eight saved-table rows including bootstrap intervals, plus full-fit trust and fit-A plug-in and CRC endpoints. Selective-risk also matched all fixed rows and the grouped MEG calculation. The two cross-over attribution fits per split require pipeline access and were not regenerated.
- [Guard controls](../2026-11-12-paper1-r4-analyses/v4-derived/guard_controls.py) uses alternate split A. Recomputing thresholds, test metrics and intervals for both decoders matched the committed guard-on rows. All 40 saved cells (two decoders × five policies × four streams, 300 trials each) reproduced commit rates and one-sided 95% Clopper–Pearson upper limits from counts. This checks arithmetic only. The saved tables cannot regenerate the trial permutations, shuffled frames, uniform streams or control decisions. A fresh end-to-end replay of these two scripts remains outside the approved input scope.

## Reproduce

From the repository root with the original numeric tables available, run the following in PowerShell. Only aggregate summaries go to stdout. The [generated tests](test_resplit.py) require no derived inputs.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-12-16-p14-22-resplit/run.py
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider --noconftest experiments/2026-12-16-p14-22-resplit/test_resplit.py
```
