---
title: Ghost ErrP top-up shrinkage (G1.1.4, internal benchmark)
type: question
tags: [ghost-layer, errp, error-detection, eeg, calibration, session-shift, top-up, shrinkage, internal-benchmark]
sources: []
updated: 2026-12-20
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Ghost ErrP top-up shrinkage (G1.1.4)

> **Internal benchmark.** All numbers on this page come from [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md) (CC BY-NC-ND 4.0, non-commercial, no derivatives). They must not back a shipped model or a commercial claim. No weights are saved or committed. Per-trial outputs and map parameters stay in `<bci-data>/derived/2026-12-21-ghost-topup-shrink/`.

**Verdict: G1.1.4 FAIL.** The primary map (a half-way blend, w = 0.50, of the session-1 map and the 20 % top-up map) is not clean. It misses on two narrow counts. It stays slightly overconfident (G_0.3 +0.051, CI [+0.005, +0.095]). Its HCE upper CI is 0.152, just above the limit 0.15. Several secondary maps are clean, but the prereg fixed the primary, so they do not change the verdict. **The weight picked from the top-up data alone (CV arm) is not clean at any size.**

| Item | Where |
|---|---|
| Question | does a blend of the session-1 map M0 and the top-up map U stop the overshoot that every fitted top-up showed in [G1.1.3](ghost-topup-curve-results.md)? The C2, C2b and G1.1.3 verdicts stand. |
| Pre-registration | [prereg.md](../../experiments/2026-12-21-ghost-topup-shrink/prereg.md), SHA-256 `ac9b0427…03ed` in [freeze.json](../../experiments/2026-12-21-ghost-topup-shrink/freeze.json), with the C2, C2b and G1.1.2 prereg hashes. It was committed before run.py existed. |
| Run script and numbers | [run.py](../../experiments/2026-12-21-ghost-topup-shrink/run.py) (SHA-256 `583c79ea…8488`), [results/summary.json](../../experiments/2026-12-21-ghost-topup-shrink/results/summary.json), [results/run.log](../../experiments/2026-12-21-ghost-topup-shrink/results/run.log). Runtime 48 s on the CPU. |
| Integrity checks | I0: the four freeze hashes match (working-tree bytes). I1: M0 reproduces the C2 per-trial p on R (max \|Δp\| = 0). I2: w = 1 reproduces the G1.1.3 U maps at 10, 20 and 40 % (max \|Δp\| = 0); w = 0 equals M0. I3: all label counts match the G1.1.2 prereg. |
| Code change | none (prereg §5). |

## Arms

R is the G1.1.3 scoring set (the last 60 % of session 2, 1,995 trials, 404 errors). Classifier, τ, metrics and bootstrap are the G1.1.2 ones.

| Arm | Map | Minimum-error rule |
|---|---|---|
| **W_w** (primary w = 0.50 at 20 %) | a = w·a_T + (1 − w)·a_0, c likewise (a blend of the two logits) | yes (else M0) |
| P_n0, n0 = 50, 100, 200 | Platt fitted on the top-up plus the session-1 calibration split, which counts as n0 pseudo-trials | no (the prior is the guard) |
| CV | w from {0, 0.25, 0.5, 0.75, 1}, chosen by 5-block inner cross-validation on the top-up only | yes (else M0) |

A map is **clean** if it beats M0 (P1–P4), meets the HCE target (≤ 0.10, upper CI ≤ 0.15), and has no flag. Overshoot flag: G_0.3 ≤ −0.05 with upper CI < 0. Overconfidence flag: G_0.3 ≥ +0.05 with lower CI > 0. G_0.3 = mean p − observed error rate for p ≥ 0.3.

## Weight sensitivity at 20 % (the primary size)

| Map | ECE | HCE [CI] | trials p ≥ 0.5 | Brier | G_0.3 [CI] | Flag | Clean |
|---|---|---|---|---|---|---|---|
| w = 0 (M0) | 0.054 | 0.252 [0.203, 0.302] | 351 | 0.1350 | +0.177 [+0.138, +0.219] | overconfident | no |
| w = 0.25 | 0.034 | 0.181 [0.128, 0.234] | 299 | 0.1264 | +0.115 [+0.072, +0.155] | overconfident | no |
| **w = 0.50 (primary)** | **0.021** | **0.093 [0.051, 0.152]** | **240** | **0.1201** | **+0.051 [+0.005, +0.095]** | **overconfident** | **no** |
| w = 0.75 | 0.023 | 0.043 [0.027, 0.112] | 188 | 0.1171 | −0.023 [−0.071, +0.026] | none | **yes** |
| w = 1 (U, G1.1.3) | 0.033 | 0.083 [0.052, 0.154] | 141 | 0.1183 | −0.115 [−0.169, −0.063] | overshoot | no |

- G_0.3 falls steadily with w and crosses 0 between w = 0.50 and 0.75. Only w = 0.75 is clean at 20 %.
- Every blend with w ≥ 0.25 beats M0 (P1–P4). The primary has ΔHCE −0.159 [−0.188, −0.114] against M0.
- Against U, w = 0.75 has a smaller \|G_0.3\| (−0.092, CI [−0.117, −0.040]). Its HCE is not clearly lower (−0.040, CI [−0.095, +0.038]).

> **Our take:** the truth lies between the two maps, and closer to the top-up map than to the session-1 map. A fixed half-way blend still trusts session 1 too much. The clean range in this grid is narrow (one weight), so a fixed weight is risky.

## All arms and sizes

Clean maps are in bold. "fb" = people who fell back to M0.

| Size | W 0.25 | W 0.50 | W 0.75 | U (w = 1) | P 50 | P 100 | P 200 | CV |
|---|---|---|---|---|---|---|---|---|
| 10 % (fb 3 of 6, except P; also CV) | 0.225 / +0.151 | 0.201 / +0.128 | 0.195 / +0.111 | 0.210 / +0.106 | **0.021 / −0.011** | **0.063 / +0.037** | 0.122 / +0.078 | 0.203 / +0.100 |
| 20 % | 0.181 / +0.115 | 0.093 / +0.051 | **0.043 / −0.023** | 0.083 / −0.115 | 0.055 / −0.051 | **0.012 / −0.021** | **0.064 / +0.028** | 0.080 / −0.090 |
| 40 % | 0.184 / +0.118 | 0.102 / +0.060 | **0.022 / −0.011** | 0.077 / −0.106 | 0.056 / −0.068 | **0.034 / −0.047** | **0.037 / −0.008** | 0.072 / −0.095 |

Each cell: HCE / G_0.3. Smallest clean size per arm: W 0.75: 20 %; P 50: 10 %; P 100: 10 %; P 200: 20 %; W 0.25, W 0.50, U and CV: none.

- **Pooling prior (P).** P 100 is clean at all three sizes. Its strength is fixed in trial units, so a short top-up moves the map less. At 10 % it fits all 6 people (no minimum rule) and is clean, while every W map at 10 % keeps 3 people on M0. So part of the 10 % gain is "no fallback", not only shrinkage.
- **P 100 at 20 % sits well toward U.** Example slope a, person 5: M0 3.76, U 1.78, W 0.50 2.77, P 100 1.99. So P 100 being clean mostly reflects a larger effective weight on the top-up (near w = 0.75), not a better shrinkage form.
- **Larger top-up.** At 40 %, P 100, P 200 and W 0.75 are clean; P 50 overshoots.

> **Our take:** at 40 % the weakest prior (P 50) overshoots, while P 100 and P 200 stay clean. This hints that a pooling prior may need to grow with the top-up to keep the same balance. Three sizes on 6 people cannot show this.

## CV arm: the weight picked without R

This arm is the most honest test here. Its weight choice uses only the top-up data. It never sees R. (The grid was set after G1.1.3, and it is scored on the same R.)

| Size | Chosen w per person (1–6) | HCE [CI] | G_0.3 [CI] | Clean |
|---|---|---|---|---|
| 10 % | —, 0, —, —, 1, 0 (— = fallback) | 0.203 [0.147, 0.261] | +0.100 [+0.056, +0.146] | no (overconfident) |
| 20 % | 0.75, 0, 1, 0.5, 1, 0.5 | 0.080 [0.051, 0.150] | −0.090 [−0.143, −0.040] | no (overshoot) |
| 40 % | 0.75, 0.5, 1, 0.75, 1, 0 | 0.072 [0.039, 0.141] | −0.095 [−0.144, −0.045] | no (overshoot) |

The chosen weights spread over the whole grid. On average CV leans toward the top-up map, so it keeps most of the overshoot (G_0.3 −0.090 at 20 % against −0.115 for U). It beats M0 at every size.

> **Our take:** the top-up set cannot tell how far to trust itself. The overshoot comes from a difference between the early and the later part of session 2. A cross-validation inside the early part cannot see that difference. So a weight or a prior strength must come from outside the person's top-up: from other people, other sessions or other datasets.

## Limits

- **Not a fresh test.** R is the G1.1.3 scoring set. We saw M0 and U on R before the prereg, so the grid and the pooling strengths were not chosen blind. Clean secondary maps (W 0.75, P 100) are candidates, not findings. Only the CV arm is free of this exposure, and it is not clean.
- **Licence:** CC BY-NC-ND 4.0. Every number is an internal benchmark. It cannot back a shipped default.
- **6 people**, one dataset, one task. At 10 % the W and CV arms rest on 3 people.
- The primary misses by small margins (G_0.3 lower CI +0.005; HCE upper CI 0.152 against 0.15).
- No correction for the number of maps (27 maps besides M0, incl. the anchors).
- HCE is an absolute error, so it is biased upward in the bootstrap. For the best maps the point value lies below the CI (for example P 100 at 20 %: 0.012, CI [0.024, 0.095]). The target rule uses the CI upper bound, so this makes the rule stricter, not looser. Part of the primary's HCE target miss (upper CI 0.152) may come from this bias. The verdict stands, because the primary also fails on its overconfidence flag alone.
- run.py does not log the L-BFGS-B convergence status of the pooling fits. The fitted values look sane (for example the slopes above). Log it next time.

## Next

- Fix a pooling strength (for example n0 = 100) from other people or another dataset, then test it on fresh data: a licence-clean multi-session set ([inventory](ghost-multisession-inventory.md)) or the P300 repeat (G1.1.5).
- G1.1.6: a label-free shift fix.
- G1.2: the update gate must catch a top-up that overshoots.

Fresh test on new data: [Iwane 2023 fresh test (G1.1.11)](ghost-iwane-fresh-results.md). W 0.75 and P 100 are not clean there.

Related: [Top-up size curve (G1.1.3)](ghost-topup-curve-results.md) · [Iwane fresh test (G1.1.11)](ghost-iwane-fresh-results.md) · [C2b ErrP recalibration](ghost-errp-recal-results.md) · [ghost science roadmap](ghost-science-roadmap.md) · [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md)
