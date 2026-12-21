---
title: Ghost ErrP top-up, fresh test on Iwane 2023 (G1.1.10 + G1.1.11)
type: question
tags: [ghost-layer, errp, error-detection, eeg, calibration, session-shift, top-up, shrinkage, replication, public-data, cc-by]
sources: []
updated: 2026-12-21
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Ghost ErrP top-up: fresh test on Iwane 2023 (G1.1.10 + G1.1.11)

> **Public data.** All numbers on this page come from [Iwane 2023](../entities/iwane-2023-errp-multisession.md) (Zenodo 6415455, **CC BY 4.0**, commercial use allowed with attribution). No weights are saved. Per-trial outputs and map parameters stay in `<bci-data>/derived/2026-12-21-ghost-iwane-fresh/`. Prereg: [prereg.md](../../experiments/2026-12-21-ghost-iwane-fresh/prereg.md) (SHA-256 `f3fc0fdc…8a9e86`, frozen before any trial EEG was read). Aggregate numbers: [summary.json](../../experiments/2026-12-21-ghost-iwane-fresh/results/summary.json), [run.log](../../experiments/2026-12-21-ghost-iwane-fresh/results/run.log).

## Question

We found two things on [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md) (6 people, NC-ND):

- [G1.1.3](ghost-topup-curve-results.md): the session-1 map is overconfident on a later session, a 20 % top-up fixes the high-p range, and the top-up overshoots.
- [G1.1.4](ghost-topup-shrink-results.md): W 0.75 and P 100 are clean (candidates only, because the scoring set was not fresh).

Do these hold for 16 new people with sessions 10–63 days apart?

## Verdict

**Detector gate: PASS.** On S1 → S2 the detector AUC is 0.898 [0.888, 0.907], above the 0.60 limit. On S3 it is 0.920 [0.911, 0.929].

| Line | S2 (primary) | S3 (≥ 20°, fixed decoder) |
|---|---|---|
| C: M0 overconfident on R | **no** (G_0.3 −0.000 [−0.020, +0.019]) | **yes** (G_0.3 +0.088 [+0.066, +0.110]) |
| Q1: top-up removes high-p overconfidence | **N/A**: no high-p overconfidence to fix (C not met); U20 did reduce a small high-range underconfidence of M0 (bins 0.5–0.9 observed − mean p ≈ +0.04 to +0.10; ΔHCE −0.029 [−0.046, −0.002]) | **NOT REPLICATED** (overconfidence removed, but ΔHCE CI includes 0) |
| Q1b: top-up overshoots | **NOT REPLICATED** | **NOT REPLICATED** |
| Q2-W: W 0.75 clean | **NOT REPLICATED** (ΔHCE upper CI +0.002) | **NOT REPLICATED** (ΔHCE CI includes 0) |
| Q2-P: P 100 clean | **NOT REPLICATED** (ΔHCE +0.001) | **NOT REPLICATED** (ΔHCE CI includes 0) |
| CV clean (reported) | yes | no |

No finding is robust (holds on S2 and on S3). No line replicates; Q1 on S2 is N/A. The task is done.

## Detector (G1.1.10 recipe)

The setup is the C2 recipe with these changes: the 8 C2 channels with the recorded left-earlobe reference, a window of 0–0.70 s (it ends before the online colour feedback), and an EOG eye null. Mean of per-person AUC on all trials of the test session, 95 % CI:

| Session | Detector | N1 shuffled | N2 EOG | N3 pre-marker | Beats all nulls |
|---|---|---|---|---|---|
| S2 | **0.898** [0.888, 0.907] | 0.522 [0.508, 0.536] | 0.638 [0.623, 0.653] | 0.500 [0.486, 0.516] | yes |
| S3 | **0.920** [0.911, 0.929] | 0.519 [0.503, 0.535] | 0.636 [0.618, 0.653] | 0.504 [0.487, 0.522] | yes |

For comparison, C2 on BNCI has 64 channels and an observation task. This set has 8 channels and an interaction task, and the AUC is higher. The two tasks are not the same, so do not read this as a better detector.

## Maps on the scoring set R (last 60 % of each test session)

HCE = calibration error for p ≥ 0.5. G_0.3 = mean p − observed error rate for p ≥ 0.3 (negative = underconfident). Beats M0 = P1–P4. P4 limit: |H| ≥ 116 (S2) or 105 (S3).

**S2** (3,840 trials, 1,160 errors; 16 people, no fallbacks)

| Map | ECE | HCE [CI] | \|H\| | Brier | G_0.3 [CI] | ΔHCE vs M0 [CI] | Beats M0 | Target | Flag | Clean |
|---|---|---|---|---|---|---|---|---|---|---|
| M0 | 0.031 | 0.056 [0.036, 0.079] | 918 | 0.1098 | −0.000 [−0.020, +0.019] | — | — | — | none | — |
| B | 0.032 | 0.062 [0.041, 0.085] | 907 | 0.1103 | −0.008 [−0.028, +0.011] | +0.006 [−0.005, +0.015] | no | yes | none | no |
| **U20** | **0.015** | **0.027** [0.016, 0.050] | 945 | **0.1001** | −0.018 [−0.038, +0.003] | **−0.029 [−0.046, −0.002]** | yes | yes | none | **yes** |
| W 0.50 | 0.018 | 0.040 [0.028, 0.064] | 936 | 0.1000 | −0.029 [−0.049, −0.010] | −0.015 [−0.029, +0.008] | no | yes | none | no |
| **W 0.75** | 0.017 | 0.032 [0.021, 0.055] | 932 | 0.0991 | −0.030 [−0.050, −0.010] | −0.024 [−0.041, +0.002] | no | yes | none | no |
| **P 100** | 0.029 | 0.057 [0.039, 0.078] | 914 | 0.1025 | −0.035 [−0.054, −0.015] | +0.001 [−0.016, +0.019] | no | yes | none | no |
| CV | 0.021 | 0.024 [0.016, 0.050] | 982 | 0.1002 | −0.001 [−0.021, +0.019] | −0.032 [−0.044, −0.005] | yes | yes | none | yes |

**S3** (3,483 trials, 823 errors; a1 falls back to M0 for U, W and CV: 9 errors in T)

| Map | ECE | HCE [CI] | \|H\| | Brier | G_0.3 [CI] | ΔHCE vs M0 [CI] | Beats M0 | Target | Flag | Clean |
|---|---|---|---|---|---|---|---|---|---|---|
| M0 | 0.054 | 0.046 [0.028, 0.075] | 757 | 0.1023 | **+0.088** [+0.066, +0.110] | — | — | — | overconfident | — |
| B | 0.058 | 0.048 [0.027, 0.077] | 747 | 0.1021 | +0.083 [+0.061, +0.104] | +0.002 [−0.017, +0.016] | no | yes | overconfident | no |
| **U20** | **0.018** | 0.026 [0.016, 0.056] | 666 | **0.0835** | −0.011 [−0.036, +0.013] | −0.020 [−0.049, +0.019] | no | yes | none | no |
| W 0.50 | 0.027 | 0.034 [0.019, 0.062] | 694 | 0.0858 | +0.016 [−0.007, +0.040] | −0.012 [−0.044, +0.019] | no | yes | none | no |
| **W 0.75** | 0.023 | 0.028 [0.019, 0.056] | 674 | 0.0834 | +0.004 [−0.020, +0.028] | −0.019 [−0.047, +0.020] | no | yes | none | no |
| **P 100** | 0.031 | 0.029 [0.020, 0.059] | 655 | 0.0891 | +0.017 [−0.006, +0.041] | −0.017 [−0.046, +0.022] | no | yes | none | no |
| CV | 0.020 | 0.026 [0.016, 0.054] | 682 | 0.0832 | +0.003 [−0.020, +0.027] | −0.020 [−0.049, +0.014] | no | yes | none | no |

Reliability of M0 on S3 R (bin: n, mean p, observed rate): 0.3–0.4: 256, 0.35, 0.19; 0.4–0.5: 261, 0.45, 0.29; 0.5–0.6: 143, 0.54, 0.45; 0.9–1.0: 254, 0.96, 0.92. So the S3 overconfidence lies mostly **below** p = 0.5, where HCE does not look.

> **Our take:** on this data the top-up does what we want **in the overall calibration** (ECE −0.017 on S2 and −0.036 on S3, Brier −0.010 and −0.019, overconfidence gone on S3, no overshoot). But the pre-registered test asks for a gain in the **high range**, and here the session-1 map is already good in that range (HCE 0.046–0.056, against about 0.25 on BNCI). On S3 the high-range error of M0 is small (HCE 0.046) and the ΔHCE CI is wide, so P1 has little room. The S3 overconfidence sits in 0.3–0.5, where HCE does not look. So "not replicated" here means "the BNCI high-range problem is not present on this data". It does not mean "the top-up is harmful". This is our reading, not a rule.

## What replicated and what did not

| BNCI finding | Here |
|---|---|
| Session-1 map overconfident on a later session (G1.1.3, G_0.3 +0.177) | S2: no. S3: yes, but smaller (+0.088) and mostly below p = 0.5. |
| 20 % top-up fixes the high range (G1.1.3) | S2: U20 beats M0 and is clean, but there was no high-p overconfidence to fix (C not met); U20 did reduce a small high-range underconfidence of M0 (bins 0.5–0.9 observed − mean p ≈ +0.04 to +0.10; ΔHCE −0.029 [−0.046, −0.002]). S3: overconfidence removed, P1 fails. |
| Top-up overshoots, G_0.3 −0.115 (G1.1.3) | **No.** U20 G_0.3 is −0.018 (S2) and −0.011 (S3); no flag. |
| W 0.75 and P 100 clean (G1.1.4 candidates) | **No** on both sessions. Both fail P1. On S2, P 100 has no high-range gain (ΔHCE +0.001). |
| CV weight never clean (G1.1.4) | S2: clean. S3: not clean. Weights spread over the whole grid (S2: 0 for 7 people, 0.75 for 5, 1.0 for 4). |

## Sensitivities (reported only)

| Arm | S2 clean maps | S3 clean maps | Change |
|---|---|---|---|
| Primary (0–0.70 s) | U20, CV | none | — |
| SW: C2 window 0–0.80 s | none | none | gate 0.904 / 0.928; U20 loses P1 on S2; CV also loses P1 |
| FBX: R without feedback before 0.70 s or before the marker (S2: 75 trials removed, S3: 94) | U20, **W 0.75**, CV | none | W 0.75 becomes clean on S2 |
| Without a4 (channel-order check ρ 0.36 < 0.5) | none | none | U20 and CV lose P1 on S2 |

So the two clean primary lines on S2 (U20, CV) are not stable across the sensitivity arms. CV loses P1 in SW (upper CI +0.011) and without a4 (+0.0015). All sensitivity arms agree on C, Q1b and Q2-P.

## S3 small rotations (reported only)

Mean per-person AUC of the S1 detector against the S3 correct trials in R:

| Rotation | Trials | AUC |
|---|---|---|
| 3–9° | 302 | 0.639 |
| 12–17° | 282 | 0.830 |
| ≥ 20° (the R errors) | 823 | 0.916 |

The error signal grows with the rotation size. This agrees with the paper's main claim (ErrPs encode error magnitude).

## Checks

- I0: all freeze hashes match. I1: the MD5-verified extracted copy is used. I2: markers equal the `.txt` trials in all 480 runs. I3: label counts equal the prereg §2b. I4: M0 equals the detector output (max |Δp| 0); W 1 = U20 and W 0 = M0 exactly. No epoch was dropped.
- Amendment A1 (in `freeze.json`, made before any score, map or metric was seen): the prereg note "MNE reads them as V, so multiply by 1e6" was wrong. MNE returns the stored µV values unchanged, and the run uses them. A first start crashed on an empty array (S2 has no small rotations) before any number was logged.
- Amendment A2 (in `freeze.json`): the P4 limit for the without-a4 subset is ⌈0.03 · \|R_subset\|⌉. This fixes a report-only detail that the prereg did not specify. It was made after the data-check flag and before any score, map or metric was seen.
- EOG rule: the "nasion" channel was EOG1 for 8 people and EOG2 for 8 people; EOG3 was never chosen. For several people the largest q was only 1.01–1.08 times the second (a1, a6, a8, b0). So the EOG channel assignment is weak, and N2 (AUC 0.64) may underestimate eye artefact. N2 is still far below the detector.

## Limits

- **HCE floor.** M0 HCE is already 0.046–0.056. The P1 rule needs a CI below zero for a small difference. The HCE bootstrap bias (see [G1.1.4 limits](ghost-topup-shrink-results.md)) works against it.
- **Interaction task with online feedback.** S2 and S3 have colour feedback from the authors' decoder (recalibrated after each run in S2, fixed in S3). FBX changes one line (W 0.75 on S2).
- **R in S2 lies inside a session whose feedback decoder changed run by run.** This is not a pure "new day" shift.
- **Reference:** one left earlobe, not symmetric.
- **Channel order** is from the paper plus a correlation check. One person is flagged, and a left-right mirror cannot be seen.
- No correction for the number of lines.

## Next

- The high-range rule (P1 on HCE) is the wrong main test when M0 is already calibrated in that range. A future card can pre-register an ECE- or G_0.3-based rule (overall calibration) beside it. A rule chosen after we saw these numbers needs fresh data again.
- G1.2 update gate: on this data a top-up never made calibration worse overall. The gate must accept a harmless top-up and must not only search for gains.
- The Liu 2026 five-day set ([candidates](ghost-errp-multisession-candidates.md)) for repeated top-ups.

Related: [Top-up size curve (G1.1.3)](ghost-topup-curve-results.md) · [Top-up shrinkage (G1.1.4)](ghost-topup-shrink-results.md) · [Iwane 2023](../entities/iwane-2023-errp-multisession.md) · [ghost science roadmap](ghost-science-roadmap.md)
