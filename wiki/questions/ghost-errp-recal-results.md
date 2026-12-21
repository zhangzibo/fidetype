---
title: Ghost ErrP recalibration for high p (card C2b, internal benchmark)
type: question
tags: [ghost-layer, errp, error-detection, eeg, calibration, reliability, session-shift, internal-benchmark]
sources: []
updated: 2026-12-20
---

# Ghost ErrP recalibration for high p (card C2b)

> **Internal benchmark.** All numbers on this page come from [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md) (CC BY-NC-ND 4.0, non-commercial, no derivatives). They must not back a shipped model or a commercial claim. No weights are saved or committed. Per-trial outputs and map parameters stay in `<bci-data>/derived/2026-12-20-ghost-errp-recal/`.

**Verdict: C2b PASS, with a small effect.** The primary map (beta calibration, M1) passes all four pre-registered rules on the subject-specific split. The high-range calibration error goes down only from 0.271 to 0.257. High p is still much too high. **M4 (a short top-up from the new session) also passes, with a much larger effect: 0.256 to 0.073.** M4 points to the session change as the main cause, not the shape of the map.

| Item | Where |
|---|---|
| Why this card exists | the C2 [reliability bins](ghost-calibration-report.md#reliability-curves) showed overconfidence above p ≈ 0.3 (bin 0.9–1.0: mean p 0.963, observed 0.722). The card was written after we saw them. The test split is the same as C2, so it is not fresh. **The C2 verdict stands.** |
| Pre-registration | [prereg.md](../../experiments/2026-12-20-ghost-errp-recal/prereg.md), SHA-256 `ef82f10b…c037` in [freeze.json](../../experiments/2026-12-20-ghost-errp-recal/freeze.json). It was committed (`e5c0ef8c`) before run.py existed. |
| Run script and aggregate numbers | [run.py](../../experiments/2026-12-20-ghost-errp-recal/run.py) (SHA-256 `835921c4…20aa`; a dated post-run fix in freeze.json, same numbers), [results/summary.json](../../experiments/2026-12-20-ghost-errp-recal/results/summary.json). Runtime about 50 s on the CPU. |
| Integrity checks | R0: the recomputed Platt map (M0) reproduces the C2 per-trial p exactly (max \|Δp\| = 0 on all three splits). R1: M1 changes AUC by 0.0000. R2: freeze hashes match. |
| Code change (PASS rule) | `ErrPDetector(calibration="beta")` is now the default. `calibration="platt"` gives the C2 map. See [What ships](#what-ships). |

## What changed and what did not

The classifier, the splits, τ and the abstain rule are the C2 ones ([C2 results](ghost-errp-results.md)). Only the map from the classifier score *s* to the probability *p* changes. M0–M3 are fitted on the C2 calibration split only (session 1, runs 9–10, about 90–110 trials per person).

| Map | Role | Form |
|---|---|---|
| M0 Platt | baseline (= C2) | p = σ(a·s + c) |
| **M1 beta** | **primary** | logit p = a·ln σ(s) − b·ln(1 − σ(s)) + c, with a, b ≥ 0. It is Platt when a = b. |
| M2 Platt, smoothed targets | secondary | Platt with targets (N₊+1)/(N₊+2) and 1/(N₋+2) (Platt 1999) |
| M3 isotonic | secondary | pool-adjacent-violators, blocks of ≥ 10 trials, Laplace block values |
| M4 session top-up | secondary, own line | Platt refitted on the first 20 % of each person's session 2 (time order); scored on the other 80 % only |

The class priors of the calibration and test splits are almost equal (pooled 0.192 vs 0.197). So the prereg dropped a class-prior correction before the run.

## Headline numbers (subject-specific split, all 3,330 test trials)

HCE = calibration error inside the high range (p ≥ 0.5 under the map that is scored). Δ = map − M0. CI = 95 % paired, stratified bootstrap (2,000 reps, seed 0).

| Map | ECE | HCE | trials with p ≥ 0.5 | Brier | AUC | ΔHCE [CI] | ΔECE | ΔBrier | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| M0 Platt | 0.062 | 0.271 | 598 | 0.1384 | 0.815 | — | — | — | baseline |
| **M1 beta** | **0.059** | **0.257** | **584** | **0.1363** | **0.815** | **−0.015 [−0.021, −0.008]** | **−0.003** | **−0.002** | **PASS** |
| M2 smoothed | 0.050 | 0.227 | 559 | 0.1332 | 0.815 | −0.044 [−0.053, −0.033] | −0.012 | −0.005 | PASS |
| M3 isotonic | 0.069 | 0.171 | 663 | 0.1358 | 0.810 | −0.100 [−0.113, −0.076] | +0.007 | −0.003 | PASS |

Pass rules (all needed): P1 ΔHCE CI upper bound < 0; P2 ΔECE ≤ +0.010; P3 ΔBrier ≤ +0.002; P4 at least 100 trials with p ≥ 0.5.

> **Our take:** M1 passes, but the gain is small. Its 0.9–1.0 bin still says 0.956 while the observed rate is 0.755. M2 and M3 did better here, but the prereg fixed M1 as primary, so we do not switch. M3 also lowers AUC (−0.005) and moves overall ECE up. Its low HCE comes partly from an empty 0.9–1.0 bin: on this split the isotonic map never goes above 0.833 (Laplace block values), so no trial lands in the top bin. M2 fails on the LOSO split (below).

## Reliability bins before and after (subject-specific split)

Each cell: n / mean p / observed error rate.

| Bin | M0 Platt (C2) | M1 beta | M2 smoothed | M3 isotonic |
|---|---|---|---|---|
| 0.0–0.1 | 1421 / 0.044 / 0.054 | 1362 / 0.047 / 0.053 | 1278 / 0.049 / 0.048 | 1210 / 0.078 / 0.051 |
| 0.1–0.2 | 656 / 0.146 / 0.142 | 717 / 0.144 / 0.135 | 772 / 0.145 / 0.137 | 769 / 0.148 / 0.129 |
| 0.2–0.3 | 315 / 0.245 / 0.244 | 318 / 0.245 / 0.258 | 352 / 0.246 / 0.236 | 248 / 0.249 / 0.202 |
| 0.3–0.4 | 189 / 0.350 / 0.286 | 199 / 0.348 / 0.281 | 220 / 0.351 / 0.295 | 208 / 0.351 / 0.264 |
| 0.4–0.5 | 151 / 0.449 / 0.358 | 150 / 0.448 / 0.360 | 149 / 0.448 / 0.349 | 232 / 0.453 / 0.284 |
| 0.5–0.6 | 111 / 0.553 / 0.297 | 117 / 0.552 / 0.256 | 138 / 0.550 / 0.341 | 186 / 0.550 / 0.290 |
| 0.6–0.7 | 106 / 0.648 / 0.349 | 112 / 0.647 / 0.384 | 108 / 0.651 / 0.370 | 299 / 0.654 / 0.488 |
| 0.7–0.8 | 107 / 0.751 / 0.477 | 101 / 0.750 / 0.495 | 92 / 0.750 / 0.543 | 67 / 0.748 / 0.537 |
| 0.8–0.9 | 98 / 0.857 / 0.551 | 95 / 0.853 / 0.558 | 96 / 0.855 / 0.573 | 111 / 0.814 / 0.802 |
| 0.9–1.0 | 176 / 0.963 / 0.722 | 159 / 0.956 / 0.755 | 125 / 0.958 / 0.784 | 0 / — / — |

## M4: same person, short top-up from the new session

Per person, only the Platt map is refitted, on the first 20 % of session 2 in time order (108–115 trials, 16–28 errors; no person needed the 40 % cap or the fallback). M0 and M4 are both scored on the remaining 80 % (2,662 trials). This measures what a short labelled top-up at the start of a session gets the ghost layer.

| Map (scored on the later 80 % of session 2) | ECE | HCE | trials with p ≥ 0.5 | Brier | AUC | Abstain | ΔHCE [CI] | Verdict |
|---|---|---|---|---|---|---|---|---|
| M0 Platt (C2) | 0.056 | 0.256 | 468 | 0.1356 | 0.826 | 26.6 % | — | baseline |
| M4 top-up | 0.031 | 0.073 | 181 | 0.1181 | 0.826 | 19.4 % | −0.183 [−0.245, −0.095] | **PASS** (reported only) |

| Bin | M0 on R | M4 on R |
|---|---|---|
| 0.0–0.1 | 1148 / 0.044 / 0.051 | 1073 / 0.048 / 0.048 |
| 0.1–0.2 | 530 / 0.145 / 0.143 | 833 / 0.156 / 0.143 |
| 0.2–0.3 | 253 / 0.245 / 0.261 | 398 / 0.236 / 0.319 |
| 0.3–0.4 | 149 / 0.351 / 0.289 | 106 / 0.346 / 0.509 |
| 0.4–0.5 | 114 / 0.450 / 0.395 | 71 / 0.440 / 0.549 |
| 0.5–0.6 | 87 / 0.552 / 0.333 | 55 / 0.543 / 0.655 |
| 0.6–0.7 | 81 / 0.649 / 0.321 | 39 / 0.645 / 0.692 |
| 0.7–0.8 | 85 / 0.750 / 0.518 | 27 / 0.747 / 0.852 |
| 0.8–0.9 | 74 / 0.859 / 0.554 | 27 / 0.841 / 0.889 |
| 0.9–1.0 | 141 / 0.964 / 0.738 | 33 / 0.935 / 0.970 |

> **Follow-up:** the [top-up size curve (G1.1.3)](ghost-topup-curve-results.md) repeats M4 at 5, 10, 20 and 40 % on the last 60 % of session 2. The overshoot stays at every fitted size from 20 % up.

> **Our take:** the top-up removes most of the overconfidence. It also overshoots: above p ≈ 0.3, M4 is now **under**confident (observed rates are higher than p), and far fewer trials reach p ≥ 0.5 (181 vs 468). One possible cause is drift inside session 2. The early 20 % may differ from the later runs. A top-up is the right direction for a system that learns each person, but this card does not show the best size or timing. That needs its own card.

## Other splits (reported only; they do not change the verdict)

| Split | M1 beta | M2 smoothed | M3 isotonic | M0 HCE → M1 HCE |
|---|---|---|---|---|
| LOSO (calibration on another person, both sessions) | PASS | FAIL (P1) | FAIL (P1, P2) | 0.194 → 0.181 |
| Generic (pooled, new session) | FAIL (P1: CI [−0.037, +0.008]) | FAIL (P1) | PASS | 0.120 → 0.095 |

M1 is the only map that passes on both the subject-specific and LOSO splits. On the generic split its point estimate goes down, but the CI includes 0.

## What ships

| Change | Detail |
|---|---|
| `src/fidetype/ghost/detectors/errp.py` | new argument `calibration: str = "beta"`. `"platt"` keeps the C2 map and the C2 `calibration_id` format (`errp-cal-…`). `"beta"` ids start with `errp-cal-beta-`. If a fitted beta coefficient is negative, the rule of Kull et al. (2017) removes it and refits. If both are negative, the map falls back to Platt (a = b). |
| Check on real data | the shipped `"beta"` path gives the same per-trial p as run.py M1 (max \|Δp\| = 0), done outside the repo. |
| Tests (synthetic only) | `tests/test_ghost_detectors_errp.py`: default is beta, unknown value rejected, Platt option equals `platt_fit`, beta is monotone and keeps AUC, beta contains Platt, beta beats Platt when class spreads differ, negative-coefficient rule. |
| API notes | `tools/api_snapshot/python.json` updated, plus a `CHANGELOG.md` entry. |

## Limits

- The test split is the C2 test split, and its bins motivated the card. The result measures transfer from a calibration split, not a first look at fresh data.
- The effect of the primary map is small (ΔHCE −0.015). After the change, high p is still about 0.2 too high in the subject-specific split. A consumer must not read p ≥ 0.9 as "90 % sure".
- 6 people, one dataset, one task (cursor moves). The calibration split per person is small (14–25 errors).
- M4 uses labels from the start of session 2. Real use needs a short labelled top-up, which costs the person time.
- Every number here is an internal benchmark (CC BY-NC-ND 4.0 data).

Related: [Top-up size curve (G1.1.3)](ghost-topup-curve-results.md) · [Ghost ErrP results (C2)](ghost-errp-results.md) · [Ghost calibration report](ghost-calibration-report.md) · [error-related potentials](../concepts/error-related-potentials.md) · [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md)
