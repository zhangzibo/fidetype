# Conformal abstention on three binary event streams

2026-12-21 · G6.2.2–3 · [Application and limits](../../wiki/questions/ghost-conformal-application.md)

Does a nominal 90% prediction set cover the truth after a change of visit, run or person? How many usable answers survive? This is an offline reanalysis of previously studied data. Parent methods and cache schemas informed this plan. No private observations or predictions were inspected for this plan. Review and commit both this registration with [its pins](freeze.json) and the implementation independently before reading values. Amendments require a dated, reviewed commit before use.

## Frozen inputs and roles

Use the existing held-out probabilities and native abstention flags. Leave all classifiers, preprocessing, probability maps and native cutoffs fixed. No raw recordings, refits, label-based tuning, filtering on confidence or substituting another cache. All paths below start under the private data root's `derived/`. Use every registered row including native abstentions. Only conformal calibration labels enter the new cutoff. Derive membership from predetermined keys, never scores. Keep evaluation labels out of predictions.

### ErrP · actual visits

Use the [three-visit study](../2026-12-21-ghost-iwane-fresh/prereg.md) (Zenodo 6415455, CC BY 4.0). Read only `person,index,y,M0__p,M0__abstain` from `2026-12-21-ghost-iwane-fresh/per_trial_primary_S2.npz` and its S3 counterpart. Require the same 16 ordinal people, 3,840 and 3,483 rows respectively, globally unique indices in increasing order per person, S2 before S3 within person. Positive means nonzero rotation. Use the 358-sample primary model per person, fitted on S1 runs before its last two and Platt-calibrated on those last two. No top-up. Each cache contains the valid tail R after skipping ceil(40% of trials) before quality drops. S3 already excludes rotations strictly between 0 and 20 degrees in magnitude before splitting. Task mix can change with visit.

Per person calibrate on all S2 R and evaluate all S3 R. Separately compare equal calibration budgets on identical late S3 rows. Set m = floor(size of S3 R / 2), require 0 < m ≤ size of S2 R. Compare the latest m S2 rows against the earliest m S3 rows, testing both on the remaining S3 rows. Report within-visit minus across-visit differences. The within-visit control spends new labels and never contributes to the primary cutoff. Also report the chronological half split within S2 alone (floor for calibration).

### P300 · later runs in one visit

Use the [bigP3BCI Study A RC replay](../2026-12-21-ghost-confirm-p300/prereg.md) (CC BY 4.0). Require the sole completed cache under `2026-12-21-ghost-confirm-p300/`. Match both NPZ byte hashes to `cache.json` and both bindings to its binding and SHA-256 of the pinned aggregate's `provenance` serialized by Python `json.dumps(..., sort_keys=True).encode()`. Require exact private/public aggregate JSON equality. Join `policy.npz` and `truth.npz` by identical ordered unique (person, run, trial) keys, 13 ordinal people × 36 trials each, runs 6–10 increasing with consecutive trials from zero per run. Require the parent's onset and rate checks.

Use full-montage post-onset `probability,abstain` (468 × 7 × 17), fitted on Train01–04, mapped on Train05 per person. Verify occurrences 1–7, nine rows then eight columns with zero-based groups on each axis. For target cell t in 0–71, only slots t // 8 and 9 + t % 8 are positive in each occurrence. Require 55,692 flashes and two positives per 17. Calibrate per person on Test06–07. Evaluate Test08–10 pooled and separately with the same cutoff. Whole runs stay together. The unit is one flash, with repeated targets and overlapping response windows. No selection or confirmation claims.

### Workload · new people (STEW, internal benchmark)

Mark every STEW output **internal benchmark**. Use the [fit-normalized model](../2026-12-20-ghost-workload/prereg.md) in `ghost-workload/per_window_predictions.npz`, fields `subject,y,window,AE__p,AE__abstain`. Require exactly 48 people × both conditions (0 rest, 1 task) × windows 0–36, each four seconds, 3,552 distinct keys. This measures condition discrimination.

Recreate the parent's eight consecutive blocks of six from `default_rng(0).permutation(arange(1,49))`. For zero-based block k, permute the sorted complement with seed 100+k. Its leading eight people supplied Platt labels, the other 34 supplied model fitting and normalization. Verify all roles against the parent. Within each held-out block use the leading three in original permutation order for conformal calibration and evaluate the other three, then reverse. Use both conditions throughout. Each person's predictions use a cutoff from other people scored by that same model. Score each person once. Never combine models to fit a cutoff. These recordings cannot test visit transfer.

## Rule and controls

Use [SplitConformal](../../src/fidetype/trust/conformal.py) with alpha 0.10, score `lac`, mode `conditional`, float64 vector (1−p, p), true index y. Both labels are always candidates. For n calibration scores 1−vector[y], take one-based rank ceil((n+1) × 0.90), infinity if above n. Include j when 1−vector[j] ≤ cutoff + 1e−12. Freeze per split. No adaptive updates. Retain only a singleton with native abstain false. Never act on a score.

On identical test rows compare singleton argmax everywhere (ties to absence) and that same rule with native veto. These are common probability baselines. Compare always predicting absence without veto to expose class imbalance. Verify that a constant p = 0.5 on both sides of the conformal split gives the full set everywhere, covers all and retains none. No control selects a rule.

## Endpoints and checks

For each signal separately the primary endpoint is equal-person mean raw set coverage on its full evaluation split. Mark **observed target met** iff this unrounded mean ≥ 0.90, otherwise **below target**. A completely abstaining rule can meet coverage. Flag zero retained answers explicitly. No pooled cross-signal verdict, safety claim or exchangeability assumption for these dependent streams.

* Keep private counts by person, split and visit or run where present. Report group totals, pooled rates, equal-person means and numbers of people reaching 90% coverage. Repeat for each true class to reveal missed targets. Never release individual rows or values.
* Divide coverage, empty, both, singleton, wrong singleton, native abstention, retention and wrong retained counts by all events in the stratum. Also report risk among singletons and among retained answers using their respective counts as denominators. Verify misses = empty + wrong singletons and coverage count = both + correct singletons. Report controls where defined. Undefined ratios are JSON null. Average only defined ratios and give contributor counts. Pair differences on common contributors.
* For each main split give 95% descriptive percentile intervals for mean coverage, singleton risk, retention and retained risk, plus matched S3 differences for those metrics. In each domain restart NumPy `default_rng(621)`, draw 10,000 rows of K indices uniformly with replacement via `integers(0,K,(10000,K))`. Use K sorted people for ErrP and P300, K = 8 entire blocks in original order for STEW (internal benchmark). Keep all linked rows, directions and paired arms together. Hold fits and cutoffs fixed. Use linear 2.5% and 97.5% quantiles, count undefined draws and return null intervals if any draw is undefined. Overlapping training sets and few clusters limit inference.

## Execution gate

The planned entry runs from the repository root on one CPU.

```powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
.venv\Scripts\python.exe -I -B experiments/2026-12-21-ghost-conformal/run.py --output new-replay
```

Before loading values verify all LF-normalized source pins, record reviewed code and environment versions and hash the exact private input bytes. Recheck at completion. Load without pickle. Require aligned shapes and keys, finite probabilities in [0,1], binary labels, Boolean flags and nonempty disjoint calibration and test roles per split. Reproduce parent pooled Brier and abstention rate within 1e−8 absolute for each M0 visit and primary AE, and parent target/other flash and abstention counts exactly for P300. Any failed check invalidates the replay. Stop without reporting partial findings.

Test synthetic ranks, ties, infinity, empty/both, native veto, grouping, target mapping, held-out label mutation, count identities and paired intervals before replay. Use a fresh private output directory under the study's derived root. Keep byte receipts there. Only reviewed aggregate summaries may enter Git.
