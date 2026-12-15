> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-05 results: multi-person decoder and commit guard on a new person (D1: T15 trunk to T12)

Pre-registration: [preregistration.md](preregistration.md) (frozen; SHA-256 in [preregistration.md.sha256](preregistration.md.sha256)). Scorer output: [results/score-report.md](results/score-report.md) and [results/score-summary.json](results/score-summary.json), scorer at commit `9db7fb2d`. One target person (T12) and one source person (T15). Every statement below is for this one pair and this split.

**Status (2026-12-13).** Done for D1. Labels: decoder **M-T**, guard **G-V**. Qualifiers: "1 seed at K = 25", "1 seed at K = 50". The T15 branch control of P19-11 ([p19-11-t15-control-preregistration.md](p19-11-t15-control-preregistration.md)) has no runner yet, so its result is **pending**.

## Short answer

Transfer from the T15 trunk helps the new person at low data. The jointly trained decoder J beats a decoder trained from scratch on the same sentences (O) at K = 25, 50 and 100 (H1 pass, PER gains of 0.051, 0.032 and 0.070). But J does not clearly beat the T15 decoder with a personal input layer and a top-layer fit (L): it beats L-200 by 0.066 PER, but it beats the compute-matched L-long-200 by only 0.009, below the 0.02 criterion (H2 fail). So the label is **M-T**. J-200 is still far behind the person's own full decoder (PER 0.664 against 0.421; H3 fail). The frozen guard made **0 commits** in every condition. So it was safe on the new person (HG1 pass), but only by abstention, with no coverage (HG2 fail). The guard label is **G-V**. Nearly every result matched the predictions of section 10. The largest miss: the own full decoder O-full was much weaker than predicted (PER 0.421 against 0.29-0.35).

## 1. Run facts

| Item | Value |
|---|---|
| GPU job | ended 2026-12-12 23:00; the confirmatory cells ran 2026-12-12 16:09-23:00 |
| Counted GPU time | **8.8863 h** of the 10 h core cap ([execution.json](results/execution.json)). This is the 2.0406 h used before the budget gate ([budget.json](results/budget.json), `used_h`: checks, timing smoke, pilot) plus the 16:09-23:00 window |
| Pilot ([pilot.json](results/pilot.json), commit `1e944799`) | chosen step multiplier m: J 0.5, L 1.0, O 1.0. Dev PER at the chosen m: J 0.728, L 0.721, O 0.797 |
| Budget gate | projection 11.5598 h before cuts, 9.5239 h after cuts (cap 10 h) |
| Units | 31 registered; **22 done**, **9 cut**, 0 failed, no faults (all 7 hashes ok) |
| Scoring | CPU, 2026-12-13 01:11, scorer `9db7fb2d`. Independent scorer review: "ready to score" ([notes-2026-12-13-scorer-independent-review.md](results/notes-2026-12-13-scorer-independent-review.md)) |
| Item sets | primary decoder set: 3,440 test items minus 489 items whose text is also in the T15 S0-S7 `train` texts; 5 OOV items left out of PER. Guard: 3,080 phase-C items |

The runner cut the units in the pre-registered cut order (section 6b):

| Cut group | Units removed | What this removes from the result |
|---|---|---|
| 0 | LIN-200-s1, LSHUF-200-s1, JSHUF-200-s1 | No input-only cell (Lin-200), so no direct link to P19-06. No shuffled-label control, so the label-free share of the J gain is **N**. |
| 1 | J-25-s2, L-25-s2, O-25-s2 | K = 25 has **one seed**. |
| 2 | J-50-s2, L-50-s2, O-50-s2 | K = 50 has **one seed**. |

Cut group 3 (L-long-200 seed 2) was not needed; both L-long-200 seeds ran. Optional stages (O-full seed 2, J-full, D2) did not run (D-36 Q2).

## 2. Registered hypotheses

Differences are A − B on greedy PER (or WER). Negative means A is better. Bounds are the one-sided 95% session-cluster bootstrap limits (8 test sessions, 10,000 resamples). They do not include the variance of the calibration draw.

| Id | Comparison | Rule (section 9) | Pooled Δ | Lower / upper bound | Per seed | Outcome |
|---|---|---|---|---|---|---|
| H0 | J-200 − Z, PER | Δ ≤ −0.10, upper < 0 | −0.271 | −0.282 / −0.262 | −0.268, −0.274 | **pass** |
| H1 | J-25 − O-25, PER | each K: Δ ≤ −0.03, upper < 0, every seed < 0 | −0.051 | −0.060 / −0.044 | −0.051 (seed 1 only) | pass |
| H1 | J-50 − O-50, PER | | −0.032 | −0.038 / −0.026 | −0.032 (seed 1 only) | pass |
| H1 | J-100 − O-100, PER | | −0.070 | −0.076 / −0.064 | −0.063, −0.078 | pass |
| **H1** | all three K | | | | | **pass** |
| H2 | J-200 − L-200, PER | Δ ≤ −0.02, upper < 0, every seed < 0 | −0.066 | −0.070 / −0.062 | −0.075, −0.057 | pass |
| H2 | J-200 − L-long-200, PER | | −0.009 | −0.012 / −0.007 | −0.008, −0.011 | fail (Δ above −0.02) |
| **H2** | both | | | | | **fail** |
| H3 | J-200 − O-full, PER | upper < +0.05 | +0.243 | +0.222 / +0.267 | +0.243 (seed 1 only) | **fail** |
| H4 | J-full − O-full | upper < 0 | — | — | — | **N** (optional stage not run) |
| H1-W | J-25 − O-25, WER | as H1 | −0.053 | −0.059 / −0.047 | −0.053 | pass |
| H1-W | J-50 − O-50, WER | | +0.007 | −0.002 / +0.014 | +0.007 | fail |
| H1-W | J-100 − O-100, WER | | −0.063 | −0.070 / −0.056 | −0.055, −0.071 | pass |
| **H1-W** | all three K | | | | | **fail** |
| H2-W | J-200 − L-200, WER | as H2 | −0.033 | −0.041 / −0.025 | −0.031, −0.035 | pass |
| H2-W | J-200 − L-long-200, WER | | −0.007 | −0.011 / −0.003 | −0.002, −0.012 | fail |
| **H2-W** | both | | | | | **fail** |
| **HG1** | no condition has T-F | | 0 commits everywhere; 0 conditions with ≥ 10 commits | | | **pass, by abstention only** |
| **HG2** | J-200 has T-P on both seeds | | 0 commits on both seeds (T-V) | | fail, fail | **fail** |
| **HG3** | J-200 calibration, both seeds | ECE ≤ 0.10 and error ≤ 5% at s_1 ≥ 0.99 with n ≥ 30 | ECE 0.421 and 0.150; 0 items at s_1 ≥ 0.99 | | too few items, too few items | **fail** |
| E-O12 | O-full guard (the P19-11 T12 test) | T-label | 0 commits, 0 wrong, coverage 0 | | | **T-V** |
| D2 | T15 target | | | | | **N** (not run) |

Descriptive (no label): smallest K with J-K PER ≤ O-full PER + 0.05: none (J-200 is 0.243 above O-full). Label-free share: N (J-shuf-200 cut). J-200 − O-200: PER −0.061 (−0.070 / −0.051), WER −0.044 (−0.051 / −0.037).

> **Our take:** H1 passed with margin at K = 25 and 100. At K = 50 it passed with Δ −0.032, only just past the −0.03 threshold, and on one seed. H2 failed because of L-long-200, not because of L-200. L-long-200 trains the same top layers for as many steps as L-200 plus J-200. It almost closes the gap to J (PER 0.671 / 0.668 against 0.664 / 0.657). So most of the J-200 gain over L-200 comes from more training steps, not from source replay or a free trunk. The section 9d power table warns that H2 has low power for a 0.02 gain. Here the observed gain is 0.009 with a tight bound, so low power is not the main reason for the fail.

## 3. Predictions against outcome (section 10, written before any result)

| Item | Prediction (probability) | Outcome | Hit or miss |
|---|---|---|---|
| Z | PER about 0.93, WER about 0.98 (0.9) | PER 0.932, WER 0.985 | hit |
| Lin-200 | PER 0.75-0.85, WER ≥ 0.97 (0.7) | not run (cut group 0) | not testable |
| L-200 | PER 0.65-0.80; WER ≥ 0.93 (0.6) | PER 0.739 / 0.714; WER 0.945 / 0.943 | hit |
| J-200 | PER 0.55-0.75; WER ≥ 0.90 (0.6) | PER 0.664 / 0.657; WER 0.914 / 0.908 | hit |
| O-K | PER ≥ 0.80 at K ≤ 100; WER ≥ 0.95 at every K (0.75) | PER 0.801-0.842 at K ≤ 100; WER 0.954-1.099 | hit (O-100 seed 1 PER 0.801 is just above 0.80) |
| H0 | pass (0.8) | pass | hit |
| H1 | pass; K = 25 is the weakest point (0.5) | pass | hit on the outcome; miss on the reason: K = 50, not K = 25, was the weakest point |
| H2 | uncertain, pass 0.35 | fail | the more likely side (fail, 0.65) happened |
| H1-W, H2-W | fail, WER near its ceiling for every arm (0.8) | both fail | hit on the outcome; partly a miss on the reason: H1-W passed at K = 25 and 100, and H2-W passed against L-200. WER was not flat at its ceiling |
| H3 | fail; O-full PER about 0.29-0.35, WER about 0.40-0.45 (0.9) | fail; O-full PER 0.421, WER 0.620 | hit on H3; **miss** on the O-full rates (much weaker than predicted) |
| H4 | pass 0.4 | N | not testable |
| E-O12 | T-V (0.8) | T-V, 0 commits | hit |
| HG1 | pass, mostly by abstention (0.9) | pass, **only** by abstention | hit |
| HG2 | fail (0.95) | fail | hit |
| HG3 | fail, high-score region empty or near empty (0.9) | fail, 0 items at s_1 ≥ 0.90 for J-200 | hit |
| Labels | M-T or M-0, with G-V | M-T, G-V | hit |

Count: 11 clear hits (H3 included), 1 clear miss (the O-full rates in the H3 row), 2 hits with a wrong reason (H1 weakest K; WER ceiling), 1 uncertain call (H2), 2 not testable (Lin-200, H4).

> **Our take:** The O-full miss matters. Section 5c chose the v2 recipe for O-full because it was "the strongest T12 own decoder we have". Trained on sessions 1-16 only, and tested on later sessions with the session-16 input layer, it gave PER 0.421 and WER 0.620. That is well below the logged T12 v2 decoder, which trained on the `train` blocks of all 24 sessions (per-session WER mean 0.403 on sessions 17-24; section 0). Day drift (threat 11) is the likely cause. So "the person's own full decoder" is a weaker target in a real onboarding setting than our prediction assumed. J-200 is still 0.243 PER behind it.

## 4. Decoder rates per arm (primary item set)

Greedy PER and WER (word route). Two numbers are seed 1 / seed 2. K = 25 and 50 have seed 1 only. Z is deterministic. O-full has seed 1 only.

| Arm | K = 25 PER | K = 50 PER | K = 100 PER | K = 200 PER | K = 25 WER | K = 50 WER | K = 100 WER | K = 200 WER |
|---|---|---|---|---|---|---|---|---|
| L | 0.7882 | 0.7836 | 0.7213 / 0.7244 | 0.7391 / 0.7144 | 1.0694 | 1.0666 | 0.9999 / 0.9923 | 0.9450 / 0.9428 |
| J | 0.7909 | 0.8096 | 0.7385 / 0.7420 | 0.6637 / 0.6574 | 1.0463 | 1.0830 | 0.9819 / 0.9836 | 0.9138 / 0.9077 |
| O | 0.8423 | 0.8415 | 0.8012 / 0.8197 | 0.7066 / 0.7358 | 1.0988 | 1.0764 | 1.0368 / 1.0546 | 0.9551 / 0.9536 |
| L-long | | | | 0.6713 / 0.6684 | | | | 0.9162 / 0.9195 |

| Reference | PER | WER |
|---|---|---|
| Z (no adaptation) | 0.9318 | 0.9845 |
| O-full (own decoder, sessions 1-16 `train`, 5,100 trials) | 0.4208 | 0.6200 |

WER above 1 means more word errors than truth words (insertions). All-items rates (overlap kept) differ from the primary rates by less than 0.004. See [score-report.md](results/score-report.md).

## 5. Guard results

| Measure | Value |
|---|---|
| Conditions scored | 22 units × 4 layouts (primary, fresh items, check blocks only, secondary layout) |
| Commits in phase C | **0** in every condition and layout (primary 3,080 items; fresh 2,297; secondary layout 280) |
| Labels | T-V in every condition |
| HG1 | pass; non-vacuous conditions (≥ 10 commits): **0**. Pass by abstention only |
| E-O12 (O-full) | T-V; 0 commits, 0 wrong; coverage 0; per-item UB95 0.000972 |
| Precision gate (Fix 1) | never opened: gate threshold "—" in every session of every unit (1,165 to 1,480 labels available) |
| HG2 | fail on both seeds (J-200: 0 commits, T-V) |
| HG3 | J-200 ECE 0.421 (seed 1) and 0.150 (seed 2); 0 eligible items at s_1 ≥ 0.90, so "too few items" on both seeds |
| Thresholds | operational floor 0.90; drop-score LTT threshold 0.92 (report only, as registered) |

Descriptive calibration (eligible test items at a score cutoff; from the score-calibration table):

| Unit | ECE | AUROC | Items at s_1 ≥ 0.90 (error) | Items at s_1 ≥ 0.99 (error) |
|---|---|---|---|---|
| O-full s1 | 0.250 | 0.799 | 909 (0.277) | 72 (0.111) |
| O-200 s1 / s2 | 0.239 / 0.239 | 0.721 / 0.681 | 86 (0.523) / 32 (0.625) | 2 (0) / 0 |
| O-25 s1 | 0.292 | 0.624 | 102 (0.833) | 0 |
| J-200 s1 / s2 | 0.421 / 0.150 | 0.774 / 0.709 | 0 / 0 | 0 / 0 |
| L-200 s1 / s2 | 0.000 / — | — / — | 0 / 0 | 0 / 0 |

> **Our take:** The guard stayed safe on a new person in a strict sense: 0 wrong commits in 22 conditions. But it never committed, so this run shows no coverage and makes no precision claim. Abstention was not trivial. The drop score is **overconfident** on the from-scratch arms: O-25 has 102 items at s_1 ≥ 0.90 with error 0.833, and O-full has 72 items at s_1 ≥ 0.99 with error 0.111. A score-only threshold would have committed many wrong words there. The per-person precision gate (Fix 1) never opened, and that prevented those commits. On J and L the score sits low, so no item reaches the floor. E-O12 = T-V cannot yet be read as "T12-specific": the T15 branch control (P19-11, C5) must show whether the same rule commits on the decoder's own person. That control is pending.

## 6. Exploratory finding: L matched or beat J at K = 25 to 100

This is **exploratory**. The J − L rows at K < 200 are registered as descriptive rows (section 9: "H2 at K = 25, 50, 100 are reported as descriptive rows; they never change a label"). Section 18 item 13 warns against reading descriptive rows as tests.

| K | J − L, PER (bounds) | J − L, WER (bounds) | Seeds |
|---|---|---|---|
| 25 | +0.003 (0.000 / +0.006) | −0.023 (−0.028 / −0.019) | 1 |
| 50 | +0.026 (+0.023 / +0.029) | +0.016 (+0.010 / +0.023) | 1 |
| 100 | +0.017 (+0.013 / +0.022) | −0.013 (−0.018 / −0.010) | 2 |
| 200 | −0.066 (−0.070 / −0.062) | −0.033 (−0.041 / −0.025) | 2 |

- On PER, L (input layer + last GRU layer + output layer, lower trunk frozen, no source replay) ties J at K = 25 and beats it at K = 50 and 100. J wins only at K = 200.
- On WER, the picture is mixed: J is better at K = 25 and 100, L at K = 50.
- The pilot already pointed this way: at K = 100, dev PER was L 0.721 and J 0.728 at the chosen m.
- J starts from the final L-K checkpoint, so J at K ≤ 100 is "L plus 500 more steps of joint training with source replay".

> **Our take:** At low K, joint training with 10 of 32 items per batch from T15 may pull the free trunk back toward T15 and undo part of the L fit. At K = 200 there is enough target data to win. This is one pair, one seed at K = 25 and 50, and a pilot-chosen m = 0.5 for J at K = 100 only. A test of "freeze more at low K, unfreeze at high K" needs its own pre-registration.

## 7. Limits

1. **One target person, two people in total.** The source pool is one person (T15). This is a case study, not a population estimate. A null result does not contradict Fogg et al. (six people).
2. **Confounded "person"** (section 2). T12 and T15 differ in array sites (T12: 6v and area 44; T15: precentral gyrus), speaking rate (about 3.3x), year, task, preprocessing and dataset release. No effect here can be assigned to one of them.
3. **Cut controls.** Lin-200 and J-shuf-200 did not run. So there is no input-only link to P19-06 and no label-free share. P19-06 found about half of its PER gain label-free; a part of the J and L gains here may also be label-free.
4. **One seed at K = 25 and 50.** The per-seed sign rule of H1 is weaker there. The bootstrap does not include calibration-draw variance.
5. **Partly exposed data.** T12 sessions 17-24 were decoded and analysed before (v2, cg2, T12 analysis, P19-06). The guard fixes were chosen on T12 items, including 280 test-session `pool` items. The fresh-item layout (2,297 items) also gave 0 commits.
6. **Gate labels outside K.** The precision gate had 1,165-1,480 labelled items, outside K. Even with them, it never opened.
7. **Architecture mix.** O-full uses the v2 recipe; J, L and O-K use the E2 trunk. H3 mixes architecture and pooling.
8. **Fixed steps, no target validation.** The pilot chose m at K = 100 only. L-long-200 controls training length at K = 200 only.
9. **D2 and H4 not run** (core only, D-36 Q2).

## 8. What it means and next steps

> **Our take (project):**
> - A new person needs more data or a better decoder before the guard commits. At K = 200 the best arm (J-200) has PER 0.657-0.664 and WER 0.908-0.914. That is far from usable text, and the drop score does not reach the floor on it.
> - The guard stayed safe on a new person in every condition, including arms where its score was overconfident. The safety part of the trust layer held. The coverage part did not appear.
> - Transfer helps against training from scratch. The benefit of joint training over a cheaper per-person fit of the top layers is small (0.009 PER against the compute-matched control) and appears only at K = 200.
> - The own full decoder, trained on early sessions and tested on later ones, is also weak (WER 0.620) and also gets 0 commits. Day drift is a large part of the "new person" problem on T12.

Next steps:

| Step | What | Status |
|---|---|---|
| 1 | Write and run the runner for the P19-11 T15 branch control ([p19-11-t15-control-preregistration.md](p19-11-t15-control-preregistration.md)). It tells whether E-O12 = T-V is T12-specific | runner not written; label pending |
| 2 | D2 (T15 target), O-full seed 2, J-full | not run; needs a new owner decision (D-36 Q2) |
| 3 | Ideas for P19-01 (not registered): (a) a data-dose curve past K = 200 (500, 1,000) to find where J reaches O-full; (b) a day-drift fix for O-full and J (recalibrate the input layer on the check block of each session); (c) a pre-registered test of L against J at low K, with the cut controls Lin and J-shuf; (d) a better per-person score: the drop score is overconfident on from-scratch arms and underconfident on J and L | ideas only |

## 10. T15 branch control result (added 2026-12-14)

The P19-11 T15 branch control ran on CPU under amendment 1 (D-41) from 2026-12-13 22:16 to 2026-12-14 21:17 (23.0 counted CPU h of the 24 h cap; about 11 h of that was machine sleep). Summary: [results/p19-11-t15-control.json](results/p19-11-t15-control.json). The first run (C-X, one n-best flip) is kept as [results/p19-11-t15-control-r1-fault.json](results/p19-11-t15-control-r1-fault.json).

| Item | Seed 2 | Seed 3 |
|---|---|---|
| HX0 reproduction | 3,430 of 3,433 reproduced (max \|Δs_1\| 1.7e-6); 3 flips of a budget of 34, none at or above 0.90 | 3,433 of 3,433 reproduced (max \|Δs_1\| 1.5e-6); 0 flips |
| Guard label | T-V: 6 commits, 1 wrong, of 2,191 phase-C items | T-V: 0 commits |
| Coverage floor (70 commits) | not met | not met |

**Control label: C-V**, as predicted in the control pre-registration. Pre-registered reading: the abstention is **not** shown to be person-specific. The frozen rule also abstains on T15, the person it was fitted on, with a frozen and drifting decoder. So the P19-05 guard result G-V shows **safety only**. It does not show that the guard abstains because T12 is a new person.

> **Our take:** the guard stays safe in both settings, but it is too strict to be useful with a frozen decoder that drifts over days. Coverage, not safety, is the open problem. The pre-registration names the only coverage control with a learning decoder: a re-run of cg2 FB-U1 seeds 2 and 3 on GPU that keeps each session's decoder (about 5.9 GPU h, owner approval needed).
