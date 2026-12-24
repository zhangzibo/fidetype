---
title: Firewall pooled ErrP detector with a personal top-up, conformal check and stronger nulls, results (F5.4.4–F5.4.6)
type: question
tags: [firewall, errp, error-detection, eeg, cross-subject, calibration, top-up, conformal, nulls, public-data, cc-by]
sources: []
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Pooled ErrP detector plus a personal top-up (F5.4.4–F5.4.6)

> **Public data.** All numbers on this page come from [Iwane 2023](../entities/iwane-2023-errp-multisession.md) (Zenodo 6415455) and [Kueper 2024](../entities/kueper-2024-orthosis-errp.md) (Zenodo 8345429). Both are **CC BY 4.0**: commercial use is allowed with attribution. No weights are saved. Per-person values and per-trial scores stay in `<bci-data>/derived/2026-12-24-firewall-pooled-topup/`. Prereg: [prereg.md](../../experiments/2026-12-24-firewall-pooled-topup/prereg.md) (SHA-256 `672e2206…cfff90`, frozen before any top-up map, block metric or conformal cutoff on a pooled score; no amendments). Aggregate numbers: [summary.json](../../experiments/2026-12-24-firewall-pooled-topup/results/summary.json), [run.log](../../experiments/2026-12-24-firewall-pooled-topup/results/run.log). `run.py` SHA-256 `6516fe31…0cfc3`.

## Question

The [pooled detector](firewall-pooled-errp-results.md) (F5.4.3) ranks errors for a new person, but its probability is not calibrated. This card asks three questions:

- Does a Platt map refitted on a short personal block make the pooled detector calibrated?
- Does a conformal guard keep 90 % coverage for each person?
- Is the detector real against 10 shuffle seeds and against label-free amplitude baselines?

Design: the leave-one-person-out detector of F5.4.3, unchanged. For each test person, in time order:

- T is the earliest 20 % (the top-up).
- G is 20–40 % (personal conformal calibration).
- R is the last 60 % (scoring).

Iwane uses S2: 80 / 80 / 240 trials per person. Kueper uses its sets: sets 1–2, 3–4 and 5–10, which is 60 / 60 / 180 trials.

## Verdict

| Line (prereg §6) | Iwane cursor (primary) | Kueper orthosis (second display) |
|---|---|---|
| **F5.4.4** U20 calibrated (ECE ≤ 0.05, HCE ≤ 0.10, HCE upper CI ≤ 0.15) | **PASS** (0.016 / 0.042 / 0.072) | **FAIL** (0.036 / 0.083 / **0.156**) |
| AUC kept (all slopes > 0) | PASS | PASS |
| Usable on R (AUC lower CI > 0.70) | PASS (0.856) | PASS (0.771) |
| **Top-up calibrates the pooled detector** | **yes** | **no** (narrow miss) |
| W 0.75 calibrated (secondary) | PASS | PASS |
| P 100 calibrated (secondary) | PASS (overshoot flag set) | PASS |
| M0 on R calibrated (comparator, not fresh) | FAIL (HCE upper 0.175) | FAIL (HCE upper 0.189) |
| **F5.4.5** CF-pool holds per person (day one) | **PASS** | **FAIL** |
| CF-own holds per person (after top-up) | **FAIL** | **PASS** |
| **F5.4.6** Real vs N1 × 10 seeds | **PASS** | **PASS** |
| Real vs label-free baseline (Δ lower CI > 0.05) | **PASS** (+0.051) | **FAIL** (+0.033) |
| **Real (F5.4.6)** | **yes** | **no** (Δ > 0 holds) |

**F5.4.5 verdict per display (prereg §6c):** Iwane: CF-pool (day one) holds per person; CF-own does not. Kueper: CF-own (after the top-up) holds per person; CF-pool does not.

Integrity I0–I7 all pass:

- The refitted pooled scores equal the parent scores exactly (max |Δs| 0). They reproduce AUC 0.887 / 0.818.
- N1 seed 1 reproduces 0.691 / 0.550.
- The blend endpoints are exact.
- The constant-0.5 conformal control gives full sets.
- No T block falls back to M0, and no epoch was dropped.

I4 and I6 are partly structural checks. T ∩ G was not checked (it is empty by construction; T ∩ R and G ∩ R were checked). The block counts were checked on the totals per display, not per person. The fold train lists were asserted, not logged.

> **Deviation (noted after the run, no rerun):** prereg §3d asks for the nulls and baselines on R and also reported on all test trials. N1 was computed on both. The label-free baselines (LF-var, LF-ga, LF-p2p) were computed on R only. Every pass line uses R, so no line is affected.

## Maps on R (F5.4.4)

Pooled over test people. CI = 95 % person-level bootstrap (2,000 reps, seed 0). Δ = map − M0, paired.

**Iwane** (3,840 trials, 1,160 errors; pooled AUC on R 0.892 [0.856, 0.926])

| Map | ECE [CI] | HCE [CI] | \|H\| | Brier | G_0.3 [CI] | ΔHCE [CI] | ΔBrier [CI] | Abstain | Calibrated |
|---|---|---|---|---|---|---|---|---|---|
| M0 | 0.040 [0.025, 0.070] | 0.083 [0.027, 0.175] | 856 | 0.1197 | −0.053 [−0.151, +0.027] | — | — | 0.154 | no |
| B | 0.045 [0.029, 0.074] | 0.093 [0.029, 0.183] | 843 | 0.1202 | −0.059 [−0.156, +0.021] | +0.010 [−0.002, +0.013] | +0.0006 | 0.154 | no |
| **U20** | **0.016** [0.013, 0.033] | **0.042** [0.027, 0.072] | 881 | **0.1055** | −0.026 [−0.070, +0.016] | −0.041 [−0.123, +0.022] | −0.014 [−0.020, −0.009] | 0.190 | **yes** |
| W 0.75 | 0.023 [0.017, 0.039] | 0.055 [0.033, 0.087] | 875 | 0.1058 | −0.035 [−0.073, −0.000] | −0.028 [−0.104, +0.023] | −0.014 [−0.019, −0.009] | 0.182 | yes |
| P 100 | 0.042 [0.033, 0.056] | 0.095 [0.053, 0.146] | 823 | 0.1111 | −0.062 [−0.123, −0.009] | +0.012 [−0.046, +0.054] | −0.009 [−0.011, −0.006] | 0.192 | yes (overshoot) |

**Kueper** (1,440 trials, 288 errors; pooled AUC on R 0.814 [0.771, 0.855])

| Map | ECE [CI] | HCE [CI] | \|H\| | Brier | G_0.3 [CI] | ΔHCE [CI] | ΔBrier [CI] | Abstain | Calibrated |
|---|---|---|---|---|---|---|---|---|---|
| M0 | 0.029 [0.019, 0.076] | 0.081 [0.036, 0.189] | 141 | 0.1303 | +0.030 [−0.088, +0.119] | — | — | 0.217 | no |
| B | 0.026 [0.020, 0.072] | 0.062 [0.043, 0.169] | 134 | 0.1300 | +0.014 [−0.102, +0.102] | −0.019 [−0.027, +0.051] | −0.0003 | 0.219 | no |
| **U20** | 0.036 [0.027, 0.057] | 0.083 [0.045, **0.156**] | 114 | 0.1244 | −0.018 [−0.074, +0.031] | +0.001 [−0.110, +0.092] | −0.006 [−0.012, −0.001] | 0.206 | **no** |
| W 0.75 | 0.029 [0.017, 0.058] | 0.033 [0.029, 0.122] | 120 | 0.1245 | −0.022 [−0.069, +0.019] | −0.048 [−0.117, +0.050] | −0.006 [−0.011, −0.001] | 0.187 | yes |
| P 100 | 0.027 [0.016, 0.062] | 0.047 [0.029, 0.127] | 114 | 0.1255 | −0.022 [−0.081, +0.027] | −0.034 [−0.108, +0.053] | −0.005 [−0.010, −0.001] | 0.188 | yes |

- On Iwane the top-up removes the high-range underconfidence of M0. No map is overconfident. As on the [within-person test](ghost-iwane-fresh-results.md), the top-up does not overshoot (G_0.3 −0.026). P 100 has the overshoot flag (G_0.3 −0.062, upper CI < 0).
- On Kueper every top-up lowers the Brier score. U20 misses the HCE upper bound by 0.006. Only 114 trials of 8 people are above p = 0.5, so the HCE interval is wide.
- No ΔHCE CI is fully below 0. The calibration pass comes from the absolute rule, not from a proven gain over M0. The Brier gains are significant on both displays.

> **Our take:** on the cursor task, 80 labelled trials (17–28 errors) of the new person are enough to make the pooled probability usable. On the orthosis, the shrunk maps (W 0.75, P 100) pass and U20 does not. With 12 errors in T, a pure top-up is likely noisy, and a shrinkage toward the pooled map likely helps. A firewall default of "pooled start + blended top-up" (W 0.75) passes on both displays. This is a secondary line, so it is a candidate for the next card, not a finding.

## Conformal guard per person (F5.4.5)

α = 0.10, `SplitConformal` `lac` / `conditional`. CF-pool: map M0, cutoff from the training people's cal trials (no data of the test person). CF-own: map U20, cutoff from the person's G block. "Kept" = a singleton set with the native abstain off. Rates are over all R events. Means are equal-person means.

| Arm | Display | Mean coverage [CI] | People ≥ 90 % | Significantly below (Bonferroni) | Error-class coverage | Kept [CI] | Error among kept | Holds per person |
|---|---|---|---|---|---|---|---|---|
| **CF-pool** | Iwane | **93.0 %** [91.2, 94.7] | 14 / 16 | 0 | 80.1 % | 67.3 % [59.9, 73.8] | 8.9 % | **yes** |
| CF-own | Iwane | 89.4 % [87.1, 91.5] | 8 / 16 | 3 | 74.7 % | 70.8 % [64.8, 76.5] | 7.8 % | no |
| **CF-pool** | Kueper | **87.0 %** [85.0, 89.0] | 2 / 8 | 1 | **43.8 %** | 67.3 % [56.9, 77.4] | 12.4 % | **no** |
| CF-own | Kueper | 91.5 % [90.3, 92.6] | 6 / 8 | 0 | 60.4 % | 63.8 % [59.4, 69.2] | 8.1 % | yes |

- CF-pool on Iwane: the cutoff from 15 other people transfers. Correct trials are covered 98.4 % of the time, error trials 80.1 %.
- CF-own on Iwane fails. The cutoff varies a lot across people (0.19–0.86), and some sets are empty (3.4 % of events).

> **Our take:** the likely cause is the small G block (80 trials); the day-one cutoff uses about 1,200 cal trials and is more stable. An untested alternative is drift in time from G to R inside S2.
- CF-pool on Kueper fails. Error trials are covered only 43.8 %. A personal cutoff fixes the mean (91.5 %), but error-class coverage stays at 60.4 %.

> **Our take:** the pooled map likely gives the errors of new people too low a p on this display (not tested directly).

> **Our take:** a 90 % guard is a statement about all events, not about errors. On both displays the error class has coverage well below 90 % (44–80 %). For a veto that must catch errors, the next step is a class-conditional (Mondrian) cutoff. That was not run here (prereg §5).

## Nulls and label-free baselines (F5.4.6)

Per-person AUC on R, mean over people, person-level CI.

| Line | Iwane | Kueper |
|---|---|---|
| Pooled detector | 0.892 [0.856, 0.926] | 0.814 [0.771, 0.855] |
| N1, 10 seeds (values) | 0.694, 0.404, 0.547, 0.584, 0.425, 0.718, 0.672, 0.647, 0.526, 0.593 | 0.551, 0.476, 0.589, 0.544, 0.478, 0.480, 0.507, 0.607, 0.477, 0.523 |
| N1 min / median / max (SD) | 0.404 / 0.589 / 0.718 (0.108) | 0.476 / 0.515 / 0.607 (0.048) |
| Largest N1 upper CI | 0.758 | 0.699 |
| LF-var (epoch variance) | 0.761 [0.720, 0.801] | 0.687 [0.615, 0.762] |
| **LF-ga** (grand-average projection, training people only) | **0.805** [0.744, 0.856] | **0.723** [0.642, 0.811] |
| LF-p2p (Cz peak-to-peak, reported) | 0.744 [0.705, 0.780] | 0.673 [0.626, 0.723] |
| Detector − LF-ga (paired) | **+0.087** [+0.051, +0.128] | **+0.090** [+0.033, +0.151] |

No label-free score needed a sign flip.

- The Iwane N1 spread over seeds (0.40–0.72) repeats the post-hoc review (0.42–0.72 on all S2). One seed can land near 0.72 by chance. The 10-seed rule removes that luck.
- With a template from training people only, the grand-average projection reaches 0.805 on Iwane. This matches the post-hoc estimate (about 0.81), which included the test person in its template. So supervision adds about 0.09 AUC over label-free evoked structure on both displays.
- On Kueper the gain is the same size (+0.090), but 8 people give a wide CI. The lower bound (+0.033) misses the 0.05 margin. The gain is still above 0 (Real-LF0 holds).

> **Our take:** the pooled detector is not "just amplitude". Its real contribution is about 0.09 AUC above a no-label template, not 0.3–0.4 above chance. Public claims should give both numbers.

## Detector top-up DT20 (reported only)

Detector refitted with the test person's T trials added to the pooled fit set:

| Display | DT20 AUC on R | Δ vs pooled [CI] |
|---|---|---|
| Iwane | 0.894 | +0.002 [−0.000, +0.004] |
| Kueper | 0.827 | +0.014 [+0.009, +0.021] |

Kueper gains slightly; Iwane does not.

> **Our take:** 80 or 60 personal trials among 4,800 or 1,680 pooled ones likely change the filters little. A weighted personal refit (as in [G1.3.3](ghost-science-roadmap.md#g13-learning-the-detector-itself-not-only-calibration)) is a separate question.

## What this means for the firewall

- **Cursor-like preview (Iwane):** "pooled start, 80 labelled personal trials, Platt top-up" gives a calibrated probability. The day-one conformal guard holds per person at 90 % overall.
- **Felt error (Kueper):** a blended top-up (W 0.75 or P 100) is a **candidate** (secondary line, needs a fresh prereg); the pure refit U20 missed the rule narrowly. The day-one guard does not hold. Plan for a personal cutoff (60 more labelled trials).
- **Both:** a 90 % guard covers errors much less often than correct trials. Do not read it as "90 % of errors are caught".
- F5.3.4 can use AUC 0.892 / 0.814 on R and the U20 map (calibrated on Iwane) as the measured cross-person setting; W 0.75 is a candidate only.

## Limits

- 16 + 8 people. The Kueper lines rest on 36 errors per person in R and 7 training people per fold.
- R is a subset of the F5.4.3 test set, so M0 on R is not a fresh test. The top-up maps, the conformal cutoffs, the 10-seed nulls and the training-only template are fresh.
- The 0.05 label-free margin was set after we saw the post-hoc margin of about 0.08 (prereg §0).
- The calibration rule is absolute. No map shows a ΔHCE that is surely below 0.
- The per-person binomial test treats trials as independent. Adjacent trials share drift.
- Both displays are lab tasks with a time-locked marker. Neither one is an agent preview.
- No correction for the number of lines.

Related: [prereg](../../experiments/2026-12-24-firewall-pooled-topup/prereg.md) · [F5.4.3 pooled detector](firewall-pooled-errp-results.md) · [Iwane fresh test](ghost-iwane-fresh-results.md) · [conformal on ghost events](ghost-conformal-application.md) · [error-related potentials](../concepts/error-related-potentials.md) · [firewall roadmap](firewall-science-roadmap.md)
