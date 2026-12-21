> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card G1.1.2: ErrP top-up size curve (pre-registration)

**FROZEN 2026-12-20** (folder date 2026-12-21 is the planned run day). `freeze.json` holds the SHA-256 of this file, of the C2 prereg and of the C2b prereg. This file was written before any top-up map was fitted and before any score-based number on the scoring set was computed. Roadmap task: [G1.1.2](../../wiki/questions/ghost-science-roadmap.md#g11-session-top-up-design); the run is G1.1.3. Parent experiments: [C2](../2026-12-19-ghost-errp/prereg.md) (SHA-256 `4b4d3be3…1cec69`) and [C2b](../2026-12-20-ghost-errp-recal/prereg.md) (SHA-256 `ef82f10b…c037`). Dataset: [BNCI 013-2015](../../wiki/entities/bnci-013-2015-errp-dataset.md), **CC BY-NC-ND 4.0: every number from this card is an "internal benchmark"**. No weights are committed. Data and per-trial outputs stay in `<bci-data>/derived/2026-12-21-ghost-topup-curve/`.

## 0. Motivation and exposure (honest statement)

| Item | Statement |
|---|---|
| Why this card exists | C2b M4 ([results](../../wiki/questions/ghost-errp-recal-results.md#m4-same-person-short-top-up-from-the-new-session)) refitted the Platt map on the first 20 % of session 2. On the later 80 %, high-range calibration error (HCE) went from 0.256 to 0.073. But M4 **overshot**: above p ≈ 0.3 it became underconfident (bin 0.3–0.4: mean p 0.346, observed 0.509; bin 0.4–0.5: 0.440 vs 0.549), and the trials with p ≥ 0.5 fell from 468 to 181. C2b fixed one size only. This card measures how calibration and the overshoot change with the top-up size. |
| C2 and C2b verdicts | **They stand.** This card does not change any C2 or C2b number, rule or result. |
| Not a fresh test | The scoring set R (§2) is a subset of the C2 test split and of the C2b M4 scoring set. We saw the C2 and C2b aggregate results and reliability bins on those sets. So the 20 % point repeats C2b M4 on a smaller set, and a PASS at 20 % is expected. The new information is at 5 %, 10 % and 40 %, in the overshoot shape and in the recency arm (§3c). |
| Looked at before the freeze | Labels only: the number of trials and errors in each top-up set and in R, per person (§2a). No classifier score, no map, no metric on R was computed: not for a top-up, not for M0, not for the C2b beta map. |

## 1. Question

Per person, the classifier stays fixed and only the Platt map is refitted on a labelled top-up from the start of session 2. How do calibration error (ECE, HCE), Brier score and AUC on the same later trials change with the top-up size (5, 10, 20, 40 % of session 2)? What is the smallest size that beats the session-1 map? Does a larger top-up reduce or increase the overshoot?

## 2. What stays the same as C2 / C2b

| Item | Rule |
|---|---|
| Data, epochs | C2 prereg §2. Same epoch cache (`<bci-data>/derived/2026-12-19-ghost-errp/epochs_cache.npz`) and the C2b `run.py` preprocessing path. |
| Classifier | **Unchanged (C2):** `xdawn-ts` + L2 logistic regression, λ = 1.0, class-balanced, `ErrPDetector(calibration="platt").fit_classifier_arrays`, fitted per person on session 1 runs 1–8 only. The classifier never sees session 2. |
| Split | subject-specific only (C2 prereg §5). LOSO and generic: not run. |
| Threshold τ | C2 rule: error base rate of the fit + calibration labels (session 1). Not changed by any map. |
| Map family | Platt, p = σ(a·s + c), fitted with C2 `platt_fit` (L2 1e-3 on a), on the raw decision score *s*. The same family as C2b M4. |
| Abstain band δ | C2 rule (20th percentile of \|logit(p) − logit(τ)\|), recomputed on each map's own fit set. |
| Time order | per person, session-2 trials in recording order: run index, then marker order inside the run (C2 cache order). |

**Fixed scoring set R.** Per person, n₂ = number of session-2 trials and b = ⌈0.40 · n₂⌉. R = session-2 trials at positions b … n₂ − 1 (the last ≈ 60 %). **Every map and every size is scored on the same R.** No top-up trial is ever in R.

**Top-up sets.** For size f ∈ {0.05, 0.10, 0.20, 0.40}, T_f = the first ⌈f · n₂⌉ session-2 trials (positions 0 … ⌈f · n₂⌉ − 1). So T_0.05 ⊂ T_0.10 ⊂ T_0.20 ⊂ T_0.40, and T_0.40 ends just before R.

### 2a. Label counts (computed before the freeze; labels only)

Trials (errors).

| Person | n₂ | T_0.05 | T_0.10 | T_0.20 | T_0.40 | R |
|---|---|---|---|---|---|---|
| 1 | 555 | 28 (3) | 56 (8) | 111 (16) | 222 (39) | 333 (78) |
| 2 | 574 | 29 (2) | 58 (10) | 115 (28) | 230 (50) | 344 (79) |
| 3 | 538 | 27 (3) | 54 (8) | 108 (17) | 216 (32) | 322 (57) |
| 4 | 559 | 28 (4) | 56 (9) | 112 (19) | 224 (41) | 335 (67) |
| 5 | 558 | 28 (6) | 56 (11) | 112 (24) | 224 (52) | 334 (70) |
| 6 | 546 | 28 (7) | 55 (10) | 110 (21) | 219 (39) | 327 (53) |
| All | 3,330 | 168 (25) | 335 (56) | 668 (125) | 1,335 (253) | **1,995 (404)** |

The T_0.20 sizes (111, 115, 108, 112, 112, 110) are the C2b M4 top-up sizes. No C2b person needed the extension rule, so T_0.20 equals the C2b top-up set T.

Recency arm (§3c) top-up sets L_f = the ⌈f · n₂⌉ trials just before R. Errors per person (1–6): L_0.05: 2, 5, 4, 3, 4, 4; L_0.10: 13, 11, 7, 10, 14, 9; L_0.20: 23, 22, 15, 22, 28, 18; L_0.40 = T_0.40.

## 3. Maps scored on R

| Id | Role | Map |
|---|---|---|
| **U_f** (f = 5, 10, 20, 40 %) | **PRIMARY curve** | Platt refitted on T_f, with the minimum-error rule (§3a) |
| M0 | baseline: no top-up | C2 Platt map, fitted on the session-1 calibration split (runs 9–10). Reproduces the C2 per-trial p. |
| B | baseline: C2b beta | C2b M1 beta map, fitted on the session-1 calibration split by the C2b `fit_beta` rule (the shipped `ErrPDetector` default). Reproduces the C2b M1 per-trial p. |
| F_f | secondary: forced fit | Platt refitted on T_f with no minimum-error rule (needs only ≥ 1 error and ≥ 1 correct trial; all T_f meet this, §2a) |
| L_f | secondary: recency arm | Platt refitted on L_f (§2a), with the minimum-error rule |

### 3a. Minimum-error rule and fallback (U_f and L_f)

- A top-up set is **usable** if it has **≥ 10 error trials and ≥ 10 correct trials**. This is the C2b M4 minimum.
- The set is **not extended**. The size is the variable under test, so C2b's "extend up to 40 %" rule does not apply here.
- If a person's set is not usable, that person **falls back to M0** for that size (M0 map and M0 δ). We report each fallback.
- Effect, known from §2a before the freeze: U_0.05 falls back for all 6 people, so **U_0.05 = M0 by construction** and cannot pass. U_0.10 fits for persons 2, 5 and 6 and falls back for 1, 3 and 4. U_0.20 and U_0.40 fit for all 6. F_f shows what an unguarded fit does at 5 % and 10 %. L_0.05 falls back for all; L_0.10 fits for persons 1, 2, 4 and 5.

### 3b. Why Platt and not beta for the top-up

The task is the C2b M4 question at more sizes. M4 used Platt. A 2-parameter map is also the safer choice for top-ups with 10–50 errors. A beta top-up or a shrinkage between the old and the new map is G1.1.4, with its own prereg.

### 3c. Why the recency arm

In the primary curve, a larger T_f also ends closer to R. So size and recency change together. L_f has the same size as T_f but always ends just before R. If drift inside session 2 is the cause of the overshoot, L_f must be better calibrated than U_f at the same size. **Reported only.** It does not change the verdict.

## 4. Metrics (on R, pooled over the 6 people unless stated)

Binning is the C2 `ece()` rule: edges 0.0, 0.1, …, 1.0; bin index = `np.digitize(p, [0.1, …, 0.9])`, clipped to 0–9; empty bins are skipped.

| Metric | Exact rule |
|---|---|
| ECE | Σₖ (nₖ / N) · \|mean pₖ − observed rateₖ\| over the 10 bins, N = \|R\| = 1,995. |
| **HCE** | as C2b: H = trials in R with p ≥ 0.5 under the map being scored (bins 5–9). HCE = Σ_{k=5..9} (nₖ / \|H\|) · \|mean pₖ − observed rateₖ\|. Undefined if \|H\| = 0. |
| \|H\| | number of trials in H. |
| Brier | mean (p − y)². |
| AUC | mean of per-person AUC (C2 prereg §6). A Platt map with a > 0 does not change AUC; we report it as a check. |
| Signed gap G_0.3 (overshoot) | over trials in R with p ≥ 0.3 under the map being scored: mean p − observed error rate. Negative = underconfident. |
| Signed gap G_H | the same over H. |
| Also reported | reliability bins (n, n_errors, mean p, observed rate), balanced accuracy at τ, abstain rate, fallback count and fitted (a, c) per person and size. |

### 4a. Bootstrap

Paired, stratified bootstrap over R: in each rep, resample the R trials of each person with replacement, within that person. The same indices score every map. 2,000 reps, `numpy.random.default_rng(0)`, 95 % percentile interval. We compute the CI of each metric, of Δ = metric(map) − metric(M0) and of Δ = metric(map) − metric(B), for every map in §3. Also Δ between adjacent sizes of U (U_0.10 − U_0.05, U_0.20 − U_0.10, U_0.40 − U_0.20). A rep with an undefined HCE or G_0.3 is dropped for that metric; the number of dropped reps is reported.

## 5. Rules

### 5a. Integrity rules (fail = stop and report a bug, not a FAIL verdict)

| Id | Rule |
|---|---|
| I0 | `freeze.json` matches this file, the C2 prereg and the C2b prereg before the run. |
| I1 | M0 p on R equals the C2 per-trial p (`subject_specific__detector_xdawn_ts__p` in `<bci-data>/derived/2026-12-19-ghost-errp/per_trial_predictions.npz`) restricted to R: max \|Δp\| ≤ 1e-9. |
| I2 | B p on R equals the C2b M1 per-trial p (`subject_specific__M1_beta__p` in `<bci-data>/derived/2026-12-20-ghost-errp-recal/per_trial_predictions.npz`) restricted to R: max \|Δp\| ≤ 1e-9. |
| I3 | For every person, the U_0.20 map (a, c) equals the C2b M4 map (`map_params.json`, key `M4`): max \|Δ\| ≤ 1e-9. |
| I4 | The trial and error counts of every T_f, L_f and R equal §2a. |

### 5b. Verdict rules (primary curve U_f against M0, on R)

For each size f, **"U_f beats M0"** only if all of these hold:

| Id | Rule |
|---|---|
| P1 | ΔHCE (U_f − M0): the upper 95 % CI bound is **< 0**. |
| P2 | ΔECE (U_f − M0) point estimate ≤ **+0.010**. |
| P3 | ΔBrier (U_f − M0) point estimate ≤ **+0.002**. |
| P4 | U_f \|H\| ≥ **60** (3 % of R; the same share as the C2b P4 limit, 100 of 3,330). |

Headline outputs, all fixed now:

| Output | Rule |
|---|---|
| **S_min** (minimum useful top-up) | the smallest f for which U_f beats M0; "none" if no f does. |
| **S_target** | the smallest f for which U_f has HCE point estimate **≤ 0.10**, HCE upper 95 % CI bound **≤ 0.15**, and P2–P4. "none" if no f does. |
| Overshoot flag | per f: G_0.3 point estimate **≤ −0.05** and G_0.3 upper 95 % CI bound **< 0**. |
| **S_clean** | the smallest f that meets S_target **and** has no overshoot flag. "none" if no f does. |
| Against C2b beta | per f, "U_f beats B": P1–P3 with B in place of M0, plus P4. Reported for every f. |

**Card verdict.** **G1.1.3 PASS** if S_min exists. **G1.1.3 FAIL** if no size beats M0. Both are complete, valid results. S_target, S_clean, the overshoot flags and the B line are reported in either case. They answer the size question and feed G1.1.4 (shrinkage).

Pre-stated reading (an expectation, not a rule):

| Result | Reading |
|---|---|
| S_min = 10 % | a top-up of about 55 trials (≥ 10 errors) is enough for a gain, if the person makes enough errors early. |
| S_min = 20 % | the C2b size is the smallest useful size in this grid. |
| S_min = 40 % or none | the C2b M4 gain does not hold on the later 60 %, or needs a large top-up. |
| Overshoot flag at all fitted sizes | the overshoot does not come from a small top-up. Shrinkage (G1.1.4) or a different map is needed. |
| L_f better than U_f at the same size | drift inside session 2 matters. A rolling top-up beats a one-time top-up. |

The secondary arms (F_f, L_f) get the same per-size lines, reported only. They do not change the card verdict or S_min. We do not correct the CIs for the number of sizes. U_0.05 equals M0 by construction, so 3 sizes can pass.

## 6. What ships

Nothing ships from this card. `src/fidetype/ghost/detectors/errp.py` does not change. The result is input for G1.1.4 (a fixed-weight shrinkage between the session-1 map and the top-up map) and for the G1.2 update gate.

## 7. Outputs

| Output | Place |
|---|---|
| `run.py` | this folder; written after the freeze (task G1.1.3); its SHA-256 goes into `results/summary.json` |
| `results/summary.json` | this folder; aggregate numbers only |
| per-trial p for each map, fitted map parameters, fallback list | `<bci-data>/derived/2026-12-21-ghost-topup-curve/` (outside the repo) |
| results page | `wiki/questions/ghost-topup-curve-results.md` (task G1.1.3) |

## 8. Not changed after results

The sizes, the scoring set R, the time order, the map family, the minimum-error rule and fallback, the baselines, the metrics, the bins, the bootstrap, the integrity rules, the verdict rules and the HCE, CI and overshoot thresholds are fixed here. Any change needs a dated amendment in `freeze.json` before a re-run, and the first-run numbers stay in the results.
