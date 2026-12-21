> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P21-10c (card C5c): does the EEG block add information beyond the artefact features? Conditional permutation test (pre-registration)

**FROZEN 2026-12-20.** `freeze.json` holds the SHA-256 of this file and of the C5 and C5b pre-registrations. No null Δ and no EEG-related number of this card was computed before the freeze. Parent cards: C5 ([prereg](../2026-12-20-ghost-workload/prereg.md), [results](../../wiki/questions/ghost-workload-results.md)) and C5b ([prereg](../2026-12-20-ghost-workload-gain/prereg.md), [results](../../wiki/questions/ghost-workload-gain-results.md)). Dataset: [STEW](../../wiki/entities/stew-dataset.md). Every number is an **"internal benchmark"** until the STEW licence version is confirmed.

## 0. Status and exposure (honest statement)

- This is a **new** pre-registered test. It was written **after** the C5 and C5b results were seen. The C5b result motivated it: the C5b null (EEG blocks swapped between recordings, class ignored) gave p = 0.001, but with the null re-centred on 0 the p is 0.049. The margin is thin because a no-information EEG block costs AUC (C5b null mean −0.064).
- **The C5 verdict (FAIL) and the C5b verdict (PASS) stand.** C5c does not change, re-score or amend them. C5c has its own verdict.
- Already known before this freeze (from C5 and C5b): Δ = +0.0462 [+0.0168, +0.0781]; Δ_strict = +0.0377 [+0.0159, +0.0621]; the per-person AUCs of A, A+E and A+E_strict; the C5 null; the C5b nulls P, S1, S2.
- **Looked at before the freeze, for this card (A-only, no EEG):** the file `<bci-data>/derived/ghost-workload/per_window_predictions.npz` was opened. Its key names were printed. Only the arrays `A__p` (the C5 A-only out-of-fold test probability), `y` and `subject` were read. No other array was read. For each C5 fold, the 444 test windows were sorted by `A__p` and cut into B = 5, 10 or 20 equal bins. For each bin the fraction of "hi" windows was printed. Result:

| B | Bin size (test role) | Share of test windows in bins with hi fraction in [0.2, 0.8] | Mean hi fraction by bin rank (over folds) |
|---|---|---|---|
| 5 | 88–89 | 0.501 | 0.07, 0.29, 0.57, 0.74, 0.84 |
| 10 | 44–45 | 0.561 | 0.05, 0.09, 0.20, 0.38, 0.53, 0.61, 0.70, 0.79, 0.82, 0.85 |
| 20 | 22–23 | 0.546 | 0.04 … 0.87 |

  Quantiles of `A__p` (0, 5, 25, 50, 75, 95, 100 %): 0.010, 0.059, 0.287, 0.499, 0.707, 0.915, 1.000. B = 10 was chosen from this table (§3). Nothing else was computed.

## 1. Question

Does the EEG block E add information about the class **beyond the artefact features A**? In terms of a null: is the C5 gain Δ larger than the gain from an EEG block that keeps its link to A and keeps the class information that A carries, but has no class information of its own?

H0 (conditional independence): Y ⊥ E | A. The test is conditional on **the 14 artefact features A as measured** (C5 §3a). It is not conditional on all eye, muscle or recording artefacts.

A negative result (FAIL) **counts as done** for card C5c.

## 2. Reused from C5 without change

| Item | C5 prereg section |
|---|---|
| Data, windows, preprocessing, no rejection | §2 |
| Artefact features A (14), EEG primary block (56), EEG strict block (24) | §3a, §3b, §3c |
| Primary normalisation: fit-split mean and SD only (the transductive variant is not used) | §3d (primary) |
| Model: L2 logistic regression, λ 0.1, class-balanced; Platt on the calibration split | §4, §5 |
| Splits: 8 folds of 6 test people (seed 0); calibration 8 / fit 34 (seed 100 + k) | §5 |
| Metric: mean over the 48 people of per-person AUC; Δ = mean of [AUC_{A+E}(s) − AUC_A(s)]; paired subject bootstrap 10,000, `default_rng(0)` | §6 |

The observed statistic is the C5 Δ (and Δ_strict), recomputed. The C5 feature cache (`<bci-data>/derived/ghost-workload/features_cache.npz`, read-only), the C5 `run.py` functions and `WorkloadDetector` are reused. Null arrays go to `<bci-data>/derived/ghost-workload-conditional/`. Only aggregate numbers go to `results/`.

## 3. Primary null: residual permutation within A-score strata ("CP")

The null is built **per fold k**, separately for each role (fit, calibration, test) of that fold. A and the labels never change.

| Step | Rule |
|---|---|
| 1. A-score | Fit the C5 A-only model of fold k exactly as in C5 (fit rows; Platt on calibration rows). s_k = its probability on every row of fold k (fit, calibration and test). s_k is a function of A only (its weights come from fit-row A and labels). On test rows, s_k equals the C5 `A__p` (gate G0). |
| 2. Strata | For each role ρ of fold k: sort the rows of ρ by s_k (`numpy.argsort(kind="stable")` on rows in cache order), then `numpy.array_split` into **B = 10** bins. Bin sizes: test 444 → 44–45; calibration 592 → 59–60; fit 2,516 → 251–252. |
| 3. Residualise | Regress each EEG column on A on the **fit rows of fold k**: OLS with intercept on the raw (unstandardised) C5 design columns, `numpy.linalg.lstsq(rcond=None)`. Ê_k(A) = the prediction on every row of fold k. R = E − Ê_k(A). |
| 4. Permute | Inside each (role, bin): R_null[bin] = R[bin[π]], π a permutation of the bin. E_null = Ê_k(A) + R_null. |
| 5. Refit | Fit A+E_null on fit rows (C5 standardisation and model), Platt on calibration rows, predict the test rows of fold k. |
| 6. Score | After all 8 folds: Δ_null = mean over the 48 people of [AUC_{A+E_null}(s) − AUC_A(s)]. AUC_A is the C5 value. |

Why this design:

- **Strata on the A-only score.** If the A-only model is close to well specified (Y depends on A only through s), then H0 implies Y ⊥ E | s. So rows in one s-bin can exchange their EEG part under H0. Inside a bin the class mix is kept, so the permuted block keeps the class information that A carries (through s). It loses only class information that A does not carry. This is the property the C5b null P did not have.
- **Residual, not raw E.** E is strongly linked to A (the 4 frontal delta features are in both blocks; volume conduction puts eye and muscle power into many E features). A raw-E swap inside a bin breaks this link and adds noise relative to A. That noise costs AUC, as in C5b. Keeping Ê_k(A) on its own row and permuting only R keeps the linear E–A link exactly (the frontal delta copies stay exact copies). This is the Smith (orthogonalise then permute) approach from permutation inference with nuisance variables.
- **Inside the fold's roles.** Fit, calibration and test rows never mix. No test row receives EEG from a fit or calibration row, and the reverse.
- **B = 10.** Of the three values tried, B = 10 gave the highest share of test windows in mixed bins (hi fraction 0.2–0.8): 0.561 (§0). More bins condition better on s, but B = 20 gives 22-row test bins and no higher mix.

| Item | Rule |
|---|---|
| Permutations | **999** for CP (full block); 999 for CP strict; 199 for S1. |
| Seeds | CP and CP strict: 1 … 999. S1: 10001 … 10199. One `numpy.random.default_rng(seed)` per rep, used in this order: fold 0 … 7, role fit, calibration, test, bin 0 … 9; one `rng.permutation(n_bin)` per bin. |
| p value | p = (1 + #{Δ_null ≥ Δ_obs}) / (N + 1), N = 999. |
| Strict | the same CP scheme on the strict block (regressed on A the same way), with Δ_strict. |

## 4. Secondary analyses (reported only, never change the verdict)

| Name | Rule | What it shows |
|---|---|---|
| S1: raw-E stratified swap | as CP, but step 3 is skipped: raw E rows are permuted inside each (fold, role, bin). | how much of the null cost comes from breaking the E–A link |
| S2: held-out residualised control | per fold: R from §3 step 3 (fit-row regression, applied to calibration and test rows). Model A+R = A (14) + R (56) through the C5 pipeline. Δ_R = mean of [AUC_{A+R}(s) − AUC_A(s)], with the C5 §6 paired bootstrap CI. Also the R-only model (56 features): mean per-person AUC and CI. Residual columns with fit-row SD < 1e-6 × the fit-row SD of the original E column are dropped (expected: the 4 frontal delta copies); the count is reported. | whether the part of E that is linearly new relative to A separates the classes in new people |
| Diagnostics | null mean, 2.5 / 97.5 % and max for each null; Δ_obs − mean(Δ_null); hi fraction per (role, bin) pooled over folds; the per-fold count of dropped residual columns. | |

## 5. Gates

| Gate | Rule | If it fails |
|---|---|---|
| G0 strata reproduction | on the test rows, s_k equals the C5 `A__p` within 1e-9 (all 3,552 windows) | **INVALID** |
| G1 Δ reproduction | Δ_obs and Δ_strict,obs equal the C5 values within 1e-9 | **INVALID** |
| G2 null sanity | mean of Δ_null under CP (full block) is in **[−0.0642, +0.020]** | **INVALID** |
| G3 stratum mix | for each role (fit, calibration, test), pooled over folds, ≥ 40 % of the rows lie in bins with hi fraction in [0.2, 0.8] | **INVALID** |

Why: G2 lower bound = the C5b null-P mean. A conditional null that costs more than a no-information block means a bug (the A-link or class link was broken). G2 upper bound = the C5 size threshold 0.02. If a block with no own class information adds ≥ 0.02 on average, the strata leak class information. G3: if most bins are of one class, the permutation can not separate E from the class, and the test has no power. The test-role value seen before the freeze is 0.561 (§0); fit and calibration roles were not looked at.

An INVALID run is reported as INVALID. A fix needs a dated amendment before a re-run.

## 6. PASS / FAIL rules

| Check | Rule |
|---|---|
| **C5c PASS** ("the EEG block adds class information beyond the measured artefact features") | G0–G3 hold, **and** p ≤ 0.05 under CP, **and** Δ_obs − mean(Δ_null under CP) ≥ **0.02**, **and** the C5 Δ CI lower bound > 0, **and** C5 Δ ≥ 0.02. |
| Note | the last two conditions are already met by the C5 numbers. The margin rule (≥ 0.02 above the null centre) answers the C5b weakness: a PASS must be at least the C5 size threshold above the conditional null, not only above its tail. |
| C5c PASS (strict) | C5c PASS, and the same rules hold for Δ_strict under CP strict (C5 CI lower +0.0159 > 0; +0.0377 ≥ 0.02). A label only. |
| **C5c FAIL** | G0–G3 hold, and p > 0.05 or the margin rule fails. Reported as "the C5 EEG gain is not measurably larger than the gain of an EEG block that carries only the class information already in the artefact features". A negative result counts as done. |

## 7. Limits (stated before the run)

- **A PASS does not show a brain source.** All C5 confounds hold (C5 prereg §1a; C5 results "Confounds"): the label is task vs rest, not graded workload; each person has **one recording per class**, so a recording-level change (time on the headset, electrode drying, posture) is also a class difference; volume conduction spreads eye and muscle activity to all channels.
- **Conditional on A as measured.** The 14 features are proxies. Eye and muscle activity that A does not capture (other EMG bands, other channels, nonlinear forms) is not conditioned on. A PASS means "information beyond these 14 features", not "beyond artefacts".
- **Approximate conditioning.** The strata use a 1-D score with 10 bins, and the residual step is linear. If the A-only model is misspecified, or E depends on A in a nonlinear way, H0 does not imply exact exchangeability inside a bin. Inside a bin, s still varies a little, so part of the class link of R can survive the swap (this makes the test conservative).
- **Window-level swap.** CP swaps residual rows between windows, also across recordings. It breaks recording-level structure in R. Under H0, recording-level noise in R costs AUC in the real data but less in the null. This also makes the test conservative. A recording-level conditional swap is not done: recording-level A-score strata would be close to pure in class (A separates recordings well), so it would have almost no power.
- **Multiplicity.** C5, C5b and C5c test related questions on the same data. Each has its own pre-registered verdict; no correction across cards is made. C5c was designed after the C5 and C5b numbers were known.
- One dataset, one headset (Emotiv EPOC, 48 people). Internal benchmark.

## 8. Not changed after results

Strata, B, the residual step, N, seeds, gates, rules and secondaries are fixed here. Any change needs a dated amendment before a re-run, and the first-run numbers stay in the results. `run.py` is written after the freeze. It checks the SHA-256 of this file, of the C5 and C5b preregs and of the STEW zip against `freeze.json`, stops on a mismatch, and writes them, its own SHA-256 and the C5 `run.py` SHA-256 into `results/aggregate.json`.
