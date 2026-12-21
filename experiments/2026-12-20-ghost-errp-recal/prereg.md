> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card C2b: ErrP detector recalibration for the high-p range (pre-registration)

**FROZEN 2026-12-20.** `freeze.json` holds the SHA-256 of this file and of the C2 prereg. This file was written before any recalibration map was fitted and before any new test metric was computed. Parent experiment: [C2, 2026-12-19-ghost-errp](../2026-12-19-ghost-errp/prereg.md) (C2 prereg SHA-256 `4b4d3be3…1cec69`). Dataset: [BNCI 013-2015](../../wiki/entities/bnci-013-2015-errp-dataset.md), **CC BY-NC-ND 4.0: every number from this experiment is an "internal benchmark"**. No weights are committed. Data and per-trial outputs stay in `<bci-data>/derived/2026-12-20-ghost-errp-recal/`.

## 0. Exposure (honest statement)

| Item | Statement |
|---|---|
| Why this card exists | We wrote it **after** we saw the C2 reliability bins ([calibration report](../../wiki/questions/ghost-calibration-report.md); `reliability_bins` in [C2 summary.json](../2026-12-19-ghost-errp/results/summary.json)). Above p ≈ 0.3 the C2 Platt output is overconfident: bin 0.9–1.0 has mean p 0.963 and observed error rate 0.722 (n 176); bin 0.8–0.9 has 0.857 and 0.551 (n 98). ECE 0.062 hides this, because 62 % of test epochs have p < 0.2. |
| Test set is not fresh | The test split is the same C2 test split. Its pooled reliability bins are known. This card can find out if a different map, fitted on the calibration split only, transfers better. It cannot give an unbiased first look at the test data. |
| C2 verdict | **C2's verdict stands.** This card does not change any C2 number, rule or result. |
| Looked at before the freeze | Class counts (labels only) of the fit, calibration and test splits (§2). No classifier score, no calibration map and no test metric was computed for this card. |

## 1. Question

Does a different calibration map, fitted on the C2 calibration split only, reduce the overconfidence in the high-p range (p ≥ 0.5) on the C2 test split, without making overall calibration, Brier score or ranking (AUC) worse?

## 2. What stays the same as C2

| Item | Rule |
|---|---|
| Data, epochs | C2 prereg §2 (events, window (0.0, 0.8) s, no rejection). Same epoch cache. |
| Detector and classifier | C2 prereg §3: primary model `xdawn-ts` + L2 logistic regression, λ = 1.0, class-balanced. Code path: `ErrPDetector.fit_classifier_arrays` as in C2 `run.py`. Fitted on the fit split only. |
| Splits | C2 prereg §5. **Primary: subject-specific** (fit = session 1 runs 1–8; calibration = session 1 runs 9–10; test = session 2). LOSO and generic: reported only. |
| Threshold τ | C2 prereg §4: error base rate of fit + calibration labels. Not changed by the map. |
| Abstain band | C2 prereg §4 rule (20th percentile of \|logit(p) − logit(τ)\| on the calibration split), **recomputed with each map's own calibration-split p**. |
| Only change | the map from the classifier decision score *s* to the probability *p*. Maps M0–M3 are fitted on the **calibration split only**, per fold. The classifier never sees the calibration split. For M0–M3, test labels are never used for fitting. The one exception is the secondary M4 (§3a). It refits the map on a fixed early part of session 2, and that part is then removed from scoring. |

### 2a. Split class priors (labels only, computed before the freeze)

| Subject | Fit error rate (n) | Calibration error rate (n) | Test error rate (n) | Calibration − test |
|---|---|---|---|---|
| 1 | 0.251 (398) | 0.198 (91) | 0.211 (555) | −0.013 |
| 2 | 0.226 (411) | 0.211 (95) | 0.225 (574) | −0.014 |
| 3 | 0.209 (406) | 0.152 (92) | 0.165 (538) | −0.013 |
| 4 | 0.212 (401) | 0.196 (92) | 0.193 (559) | +0.003 |
| 5 | 0.208 (453) | 0.223 (112) | 0.219 (558) | +0.005 |
| 6 | 0.212 (449) | 0.168 (107) | 0.168 (546) | 0.000 |
| Pooled | 0.219 (2518) | 0.192 (589) | 0.197 (3330) | −0.005 |

The calibration and test error rates are almost the same (largest per-subject difference 0.014; pooled 0.005). A prior shift between calibration and test cannot explain the high-p gap (0.96 vs 0.72). A class-prior correction would also need the test prior, which a live detector does not know. **Decision: Platt with a class-prior correction is not a candidate.** We record this as a checked and closed option.

> **Our take:** the most likely cause is a session shift. The calibration split is in session 1 (same session as the fit split). The test split is session 2, where the classifier scores separate the classes less well. A map fitted on session 1 cannot see that shift. So a PASS is not likely. A negative result is useful: it tells us the fix must come from somewhere else (cross-session calibration data, or a session-adaptive map). This is an expectation, not a rule.

## 3. Calibration maps

All maps take the raw classifier decision score *s* (`logistic_score` output, the same input C2 gives to Platt). numpy/scipy only. Optimizer: `scipy.optimize.minimize`, L-BFGS-B, start at zero, `maxiter` 1000.

| Id | Role | Map | Fit rule (calibration split only) |
|---|---|---|---|
| **M1 `beta`** | **PRIMARY** | Beta calibration (Kull, Silva Filho, Flach 2017): logit(p) = a · ln σ(s) − b · ln(1 − σ(s)) + c | Unweighted logistic MLE on the 2 features [ln σ(s), −ln(1 − σ(s))] with intercept c; L2 1e-3 on (a, b), c not penalized (same penalty as C2 `platt_fit`). If a < 0 (or b < 0), refit with that feature removed (coefficient fixed at 0), as in Kull et al. If both are < 0, use M0. |
| M0 `platt` | baseline | C2 Platt: p = σ(a · s + c) | exactly C2 `platt_fit` (L2 1e-3). Must reproduce C2 (see §5 rule R0). |
| M2 `platt-smoothed` | secondary | same form as M0 | Platt (1999) target smoothing: targets t₊ = (N₊ + 1)/(N₊ + 2) for errors and t₋ = 1/(N₋ + 2) for correct trials; soft-target cross-entropy; L2 1e-3 on a. |
| M3 `isotonic` | secondary | step map, monotone non-decreasing in *s* | Pool-adjacent-violators (unweighted) on (s, y). Then merge blocks until each block has ≥ 10 trials: take the leftmost block with < 10 trials and merge it with its right neighbour (the last block merges with its left neighbour); repeat. Block value = (k + 1)/(n + 2) (k errors, n trials), then cumulative maximum to keep it monotone. Prediction: linear interpolation of block value against block mean score, between block mean scores; constant outside the end blocks. |
| M4 `platt-session-topup` | secondary (own section §3a) | same form as M0 | C2 `platt_fit` refitted on the first part of session 2 (the "top-up"), not on the calibration split. |
| — temperature | not run | for one binary score with an intercept, temperature scaling is the same as Platt (M0) | — |
| — Platt + class-prior correction | not run | see §2a | — |

### Why M1 is primary (a-priori reasons)

1. **It contains Platt.** With a = b, M1 reduces to logit(p) = a · s + c, which is M0. So M1 only bends the map where the calibration data asks for it.
2. **It targets this failure.** Platt is a sigmoid in *s*. It assumes the two classes give scores of equal spread. When the spreads differ, the high and low tails need different slopes. Beta calibration was made for this case.
3. **It is small and monotone.** 3 parameters fit on about 90–110 calibration trials per subject (14–25 errors). With a, b ≥ 0 and not both 0, the map is strictly increasing in *s*, so AUC does not change.
4. **Isotonic is not primary**, because it needs much larger calibration sets to be stable (Niculescu-Mizil and Caruana 2005), and its ties change AUC. M2 is a small change to Platt; we report it to see if plain shrinkage is enough.

We do not pick the primary after the results. If a secondary map does better, that is a finding for a new prereg, not a new primary.

### 3a. M4: same person, new session, short recalibration ("top-up")

**Why it matters.** The ghost layer must learn each person. In real use, a person can give a short labelled top-up at the start of a new session. M4 measures what such a top-up gets us. It also tests the session-shift cause directly. If M4 fixes the high range and M1 does not, the problem is the session, not the shape of the map.

| Item | Rule |
|---|---|
| Split | subject-specific only (LOSO and generic: M4 not run). |
| Classifier | unchanged: the same C2 classifier, fitted on session 1 runs 1–8. Only the Platt map is refitted. |
| Time order | per subject, session-2 trials in recording order: run index, then marker order inside the run (the order of the C2 epoch cache). |
| Top-up set T | the first **20 %** of that subject's session-2 trials in time order (round up to a whole trial). |
| Minimum errors | T must hold **≥ 10 error trials**. If not, extend T in time order, one trial at a time, until it has 10 errors, up to a cap of **40 %** of the session-2 trials. If 40 % still has < 10 errors, that subject uses M0 for M4 (no refit). We report each subject's final T size, its error count and any fallback. |
| Map fit | `platt_fit` (L2 1e-3) on the T scores and labels. τ stays as C2 (fit + calibration base rate). The abstain band δ is recomputed on T with the C2 rule. |
| Scoring set R | the session-2 trials after T (per subject; pooled over subjects). M0 and M4 are **both** scored on R only. The T trials are never scored. |
| Metrics, bootstrap | same as §4 and §4a, on R. The paired bootstrap resamples R within each subject. |
| Verdict line | "M4 PASS" if P1–P4 (§5b) hold for M4 against M0 on R. **Reported only. It does not change the C2b verdict, and it does not ship by itself.** A PASS is input for a later card on in-session recalibration. |

## 4. Metrics (test split, pooled over the 6 test subjects unless stated)

Binning is the C2 `run.py` `ece()` rule: edges 0.0, 0.1, …, 1.0; bin index = `np.digitize(p, [0.1, …, 0.9])`, clipped to 0–9. Empty bins are skipped.

| Metric | Exact rule |
|---|---|
| ECE | C2 rule: Σₖ (nₖ / N) · \|mean pₖ − observed rateₖ\| over the 10 bins, N = all test trials. |
| **HCE (high-range calibration error)** | Let H = test trials with p ≥ 0.5 **under the map being scored** (bins 5–9 exactly). HCE = Σ_{k=5..9} (nₖ / \|H\|) · \|mean pₖ − observed rateₖ\|. Undefined if \|H\| = 0. |
| \|H\| | number of test trials in the high range, reported for each map. |
| Fixed-set gap (secondary) | on the fixed set S = trials with C2 Platt p ≥ 0.5 (same set for all maps): mean p − observed error rate over S. |
| Brier | mean (p − y)², pooled. |
| AUC | C2 rule: mean of per-subject AUC (C2 prereg §6). |
| Reliability bins | n, n_errors, mean p, observed rate per bin, per map. |
| Also reported | balanced accuracy at τ, abstain rate, balanced accuracy on non-abstained trials (C2 rules). Not in the pass rule. |

### 4a. Bootstrap

Paired, stratified bootstrap: in each rep, resample test trials with replacement within each test subject (C2 prereg §6 scheme); the same resampled indices score every map. 2,000 reps, `numpy.random.default_rng(0)`, 95 % percentile interval. We compute the CI of each metric and of each difference Δ = metric(map) − metric(M0). A rep with an undefined HCE is dropped; the number of dropped reps is reported.

## 5. Rules

### 5a. Integrity rules (fail = stop and report a bug, not a FAIL verdict)

| Id | Rule |
|---|---|
| R0 | Recomputed M0 p on the subject-specific test split matches the C2 per-trial p (`subject_specific__detector_xdawn_ts__p` in `<bci-data>/derived/2026-12-19-ghost-errp/per_trial_predictions.npz`): max \|Δp\| ≤ 1e-9. |
| R1 | For M1 with a, b ≥ 0: \|ΔAUC\| ≤ 0.005 versus M0 (point estimate). A strictly increasing map cannot change AUC except through ties and float rounding. |
| R2 | `freeze.json` matches this file and the C2 prereg before the run. |

### 5b. Verdict (primary map M1, subject-specific split, pooled test)

**C2b PASSES** only if **all** of these hold:

| Id | Rule |
|---|---|
| P1 | ΔHCE (M1 − M0): the upper 95 % CI bound is **< 0** (M1 reduces high-range error; CI excludes 0). |
| P2 | ΔECE (M1 − M0) point estimate ≤ **+0.010** (overall ECE gets worse by at most 0.010). |
| P3 | ΔBrier (M1 − M0) point estimate ≤ **+0.002**. |
| P4 | M1 \|H\| ≥ **100** test trials (the high range is not emptied). |

Otherwise **C2b FAILS**. A FAIL is a complete, valid result and closes the card. M4 has its own verdict line on the scoring set R (§3a). The secondary maps (M2, M3) and the LOSO and generic splits get the same rules and are reported with their own PASS/FAIL. They do not change the C2b verdict.

## 6. What ships

| Result | Action |
|---|---|
| PASS | `src/fidetype/ghost/detectors/errp.py` gains a `calibration` option with values `"platt"` and `"beta"`. **The default becomes `"beta"`.** `"platt"` stays available and reproduces C2 exactly. The `calibration_id` prefix shows the map (e.g. `errp-cal-beta-…`). Tests cover both. |
| FAIL | `errp.py` does not change. Platt stays the only map. The result page records the negative result and the next idea (for example, calibration data from a second session). |
| Secondary map passes, M1 fails | no code change. It can be a new card with its own prereg. |

## 7. Outputs

| Output | Place |
|---|---|
| `run.py` | this folder; written after the freeze; its SHA-256 goes into `results/summary.json` |
| `results/summary.json` | this folder; aggregate numbers only |
| per-trial p for each map, fitted map parameters | `<bci-data>/derived/2026-12-20-ghost-errp-recal/` (outside the repo) |

## 8. Not changed after results

The primary map, the candidate maps and their fit rules, the minimum block count, the M4 top-up fraction, minimum error count, cap and fallback, the metrics, the bins, the bootstrap and the PASS/FAIL thresholds are fixed here. Any change needs a dated amendment in `freeze.json` before a re-run, and the first-run numbers stay in the results.
