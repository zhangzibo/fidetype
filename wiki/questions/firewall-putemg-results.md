---
title: "Firewall stack across sessions on fresh putEMG people: results (F7.2.17)"
type: question
tags: [firewall, agent-safety, replay, emg, fresh-data, putemg, session-shift, recalibration, results, internal]
sources: [conformal-risk-control, learn-then-test]
updated: 2026-12-25
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall stack across sessions on fresh putEMG people: results (F7.2.17)

Pre-registered in [F7.2.17](../../experiments/2027-01-02-firewall-putemg/prereg.md) (written 2026-12-24, master 2027010200, replicates 2027010201–05).
- Amendments A1–A5 and notes N0–N4 were written before the run. N5 is the run record. All are in [freeze.json](../../experiments/2027-01-02-firewall-putemg/freeze.json).
- Deviations: none.
- **A2 not yet ratified.** A2 made gate G-L a report row. The owner has not decided on it yet (decision queue). If the owner rejects A2, G-L counts as failed. Every line then enters Holm with p = 1 and reads "not shown", and all numbers on this page stay as report rows. G-L did fail here (0 of 4 codes match; see [G-L](#g-l-confusion-counts-report-only-a2)). So, if A2 is rejected, H2 also reads "not shown".

Code, run commands and outputs:
- [summary.json](../../experiments/2027-01-02-firewall-putemg/results/summary.json) (SHA-256 `4993e582…`, privacy check pass)
- [operating_points.json](../../experiments/2027-01-02-firewall-putemg/results/operating_points.json) (SHA-256 `ede2c5d7…`). It was hashed before any R2-block, W-test or S-test trial was decoded (G-OP).
- [operating_points_r2.json](../../experiments/2027-01-02-firewall-putemg/results/operating_points_r2.json) (SHA-256 `4caaef6b…`). It was hashed before any S-test trial was decoded (G-OP2).
- [run.log](../../experiments/2027-01-02-firewall-putemg/results/run.log): exit 0, 285 s, peak RAM 0.48 GB, one thread.

Parent results: [fresh EMG people on GRABMyoFlow](firewall-fresh-emg-results.md) (F7.2.12), [held-out cause test](firewall-heldout-cause-results.md) (F7.2.13), [recalibration](firewall-recalibration-results.md) (F7.2.15), [fresh EMG-EPN-107 people](firewall-epn107-results.md) (F7.2.16) and [soft no-signal flag](firewall-soft-nosignal-results.md) (F7.2.10, the frozen arms and stack).

Data and labels:
- Intent signal, **EMG fresh**: [putEMG](../entities/putemg.md), the gesture files of 44 people, 2 sessions each (7 to 82 days apart, median 14). The device is new: a MEBA amplifier at 5120 Hz. We use the elbow band (EMG_1–8), notched at 50 Hz and resampled to 200 Hz.
- **Licence: putEMG is CC BY-NC 4.0 (research only).** No model, weight, fixture or threshold from this card goes into anything we ship. The derived files stay local.
- Prior decoder X and the frozen operating points: reused from [EMG-EPN-612](../entities/emg-epn-612.md), with no refit. P is the personal fit on session-1 calibration trials.
- Error signal, **ErrP reused**: [Iwane 2023](../entities/iwane-2023-errp-multisession.md) (16 people). False vetoes are *reuse-driven*.
- Tests: **W** = session 1, repeats_short (about 10 minutes after the calibration). **S** = session 2, repeats_short. W and S use the same task and slot draws (A3).

## Verdict

| Hypothesis | Test, λ | Parts | Result | p | Holm level | Reading |
|---|---|---|---|---|---|---|
| **H1** | S (session 2), R1 cross-fit | all five | **S5_C10 and M3 fail** (the other three pass) | 1 (a failed part enters Holm with p = 1) | 0.025 | **not shown** |
| **H2** | S (session 2), R2(k=4) session-start block | all five | all pass | 0.0100 | 0.0167 | **shown at low decoder utility** (A5) |
| **H3** | W (session 1), R1 cross-fit | all five | **S5_C10 fails** (the other four pass) | 1 | 0.05 | **not shown** |

**The pre-stated reading (prereg 9).** H3 is not shown. So "the frozen Myo stack does not carry to putEMG within one session", and **H1 and H2 are not read as session-shift results.** H2 passes all five parts, but it is not evidence that R2(k=4) repairs a session shift on this device. P is weak on this device (M-ACC 35.6 % S, 39.4 % W; C10 loses 1,317 of 1,920 active S tasks), so the firewall result is uninformative about drift.

**Why H1 fails.** Two parts fail:
- **S5_C10.** C10 T1 R is 4.55 % (27 / 593), upper **8.35 %**, against the 5 % line.
- **M3.** The ratio DS / C10 is 0.966, upper **1.110**, against the 1.10 line. This fail is narrow. The estimate is below 1, but the spread is wide (95 % CI 0.729–1.110).

**Why H3 fails.** One part fails: **S5_C10**. C10 T1 R is 3.87 % (23 / 594), upper **6.69 %**. DS holds T1 at 1.85 % (upper 3.83 %).

**Decoder utility (A5 rule).** The floor is 57.3 %. It is the lowest committed value among F7.2.12 P_w (67.3 %), F7.2.16 Myo M-ACC (91.6 %) and F7.2.16 G-Force M-ACC (90.2 %), minus 10 pp. M-ACC is P's called-and-right share among the active test trials of all 44 people.

| Test | Lines | P M-ACC (right / active) | Against the 57.3 % floor | X alone M-ACC (A2 report row) |
|---|---|---|---|---|
| S | H1, H2 | **35.6 %** (376 / 1,056) | below | 8.7 % (92 / 1,056) |
| W | H3 | **39.4 %** (416 / 1,056) | below | 10.1 % (107 / 1,056) |

Both tests are below the floor. Only H2 is shown, so only H2 carries the "low decoder utility" label. Per-person M-ACC quartiles: S 20.8 / 33.3 / 46.9 %, W 29.2 / 35.4 / 51.0 %. **How to read M-ACC.** It counts a trial as right only when the trial was called and the call is right. An uncalled trial counts as not right. So 25 % (1 of the 4 menu gestures) is not the chance level for this metric. X leaves most gesture windows uncalled (546 of 880 calibration windows read rest in G-L), and when it calls, it mostly says waveIn. Its 8.7–10.1 % shows both effects. P's 35.6 % (S) and 39.4 % (W) mix uncalled trials and wrong calls in the same way, so they are not a margin over a 25 % chance level. The decoder rests on P, as the A2 limit said before the run.

## Parts per line (CF λ, K0; two cluster bootstraps, 10,000 reps)

"Upper" is the larger of the ErrP-person (16 clusters) and the EMG-person (44 clusters, 39 with slots) 97.5 % percentile. For leak, it is the Clopper–Pearson upper. The p of a part is the larger of its two bootstrap p values. The bootstrap p floor is 0.0002.

| Line | Part | Estimate | Upper (ErrP / EMG) | Line | p | Pass |
|---|---|---|---|---|---|---|
| H1 (S, R1) | S5_C10: C10 T1 R | 4.55 % (27 / 593) | **8.35 %** (6.81 / 8.35) | ≤ 5 % | 0.706 | **no** |
| H1 | S5_DS: DS T1 R | 1.35 % (8 / 593) | **2.53 %** (2.27 / 2.53) | ≤ 5 % | 0.0002 | yes |
| H1 | leak: DS tier-A no-signal unattended | 0 / 13,720 | **0.0269 %** | ≤ 0.1 % | 0.0002 | yes |
| H1 | M3 ratio DS / C10 | 0.966 | **1.110** (1.109 / 1.110) | ≤ 1.10 | 0.103 | **no** |
| H1 | lost (DS − D10) / active | −1.93 pp | **−0.99 pp** | ≤ +0.5 pp | 0.0002 | yes |
| H2 (S, R2(k=4)) | S5_C10 | 0.84 % (5 / 593) | **1.90 %** (1.90 / 1.89) | ≤ 5 % | 0.0002 | yes |
| H2 | S5_DS | 0.17 % (1 / 593) | **0.55 %** (0.52 / 0.55) | ≤ 5 % | 0.0002 | yes |
| H2 | leak | 0 / 13,720 | **0.0269 %** | ≤ 0.1 % | 0.0002 | yes |
| H2 | M3 | 0.878 | **1.085** (1.070 / 1.085) | ≤ 1.10 | 0.0100 | yes |
| H2 | lost | −2.40 pp | **−1.37 pp** | ≤ +0.5 pp | 0.0002 | yes |
| H3 (W, R1) | S5_C10 | 3.87 % (23 / 594) | **6.69 %** (5.85 / 6.69) | ≤ 5 % | 0.381 | **no** |
| H3 | S5_DS | 1.85 % (11 / 594) | **3.83 %** (3.11 / 3.83) | ≤ 5 % | 0.0050 | yes |
| H3 | leak | 0 / 13,180 | **0.0280 %** | ≤ 0.1 % | 0.0002 | yes |
| H3 | M3 | 0.980 | **1.053** (1.053 / 1.053) | ≤ 1.10 | 0.0002 | yes |
| H3 | lost | −0.31 pp | **−0.09 pp** | ≤ +0.5 pp | 0.0002 | yes |

Holm over H1–H3 at α 0.05 (prereg 8.2): H2 has the smallest p (0.0100) and is rejected at 0.0167. H1 (p = 1) is not rejected at 0.025, and H3 (p = 1) is not rejected at 0.05.

## Gates

Every ruled gate passes (N5):
- Reader code check: 0 forbidden names, 0 attribute listings or walks.
- G-S6: the pins hold, and all 264 files equal the pinned checksum list.
- G-E file part and structure part (A1 per-run check): 4,312 holds of 1 s and 4,312 of 3 s. There are 5 idle runs off a cue, and all 5 are at a file end. 0 windows overlap and 0 are trimmed.
- G-R9: C10 T1 23 / 796, DS T1 12 / 796, and all layers are byte-equal.
- G-E2: all 44 people decided, offset 0 for all 44.
- G-F, G-OP (5 λ cells per protocol, all feasible at T1), G-OP2, G-I, G-NC, G-SF and G-S4.
- G-N: 593 S and 594 W T1 test slots (≥ 300).

G-L is a report row (A2, not yet ratified). It fails: 0 of 4 codes match (see below).

## Report rows (no verdict; 2,000 reps)

### Δ_shift and Δ_R2 (paired, same slots)

| Row | Arm | Estimate | EMG-person 95 % CI | ErrP-person 95 % CI |
|---|---|---|---|---|
| Δ_shift = R_T1(S, R1) − R_T1(W, R1) | C10 | +0.68 pp | [−2.46, +4.33] | [−1.77, +3.22] |
| | DS | −0.50 pp | [−2.44, +1.25] | [−1.81, +0.91] |
| Δ_R2 = R_T1(S, R2(k=4)) − R_T1(S, R1) (report row, low decoder utility) | C10 | **−3.71 pp** | [−6.69, −1.43] | [−5.40, −2.20] |
| | DS | **−1.18 pp** | [−2.24, −0.21] | [−2.09, −0.49] |

Both Δ_shift CIs include 0, and the EMG-person CI on C10 [−2.46, +4.33] also includes the Flow-sized +3.89 pp (F7.2.13). So this card does not measure the shift. P is weak on this device (M-ACC 35.6 % S, 39.4 % W; C10 loses 1,317 of 1,920 active S tasks), so the firewall result is uninformative about drift.

Δ_R2 is a **report row at low decoder utility**. The R2 block lowers T1 risk on S for both arms, at a cost: C10 confirms 330 of 364 T1 calls (90.7 %) against 270 (74.2 %), and it loses 1,351 against 1,317 of 1,920 active tasks (S, R1). The drop comes from a more cautious λ around a weak decoder. It is not a repair.

### Soft-flag rate (pre-stated, the F7.2.16 M3 problem)

| Test | Real calls flagged, all tiers | T1 calls flagged | Spurious calls flagged | DS soft confirms |
|---|---|---|---|---|
| S | **346 / 1,372 (25.2 %)** | 97 / 342 (28.4 %) | 36 / 89 | 185 |
| W | **182 / 1,318 (13.8 %)** | 42 / 319 (13.2 %) | 17 / 73 | 74 |

References: F7.2.16 Myo 1.2 %, G-Force 20.0 %. Extra DS confirms against C10: S_CF 110, S_R2k4 90, W_CF 45. Confirm ratio DS / C10 (95 % CI): S_CF 0.966 [0.729, 1.110], S_R2k4 0.878 [0.642, 1.066], W_CF 0.980 [0.833, 1.053]. The flags fire often, as on G-Force, but here the M3 estimates stay below 1.

### Leak without the rail-built kinds (prereg 8.3 row 10)

| Cell | DS tier-A leak without NS3, NS8, NS9, NS-r | Clopper–Pearson upper |
|---|---|---|
| S, R1 | 0 / 8,232 | 0.045 % |
| S, R2(k=4) | 0 / 8,232 | 0.045 % |
| W, R1 | 0 / 7,908 | 0.047 % |

The leak part does not depend on the rail-built kinds. The tier-A calls come from NS4, NS5, NS6 and NS7 (S: 2,068 calls). DS confirms all of them. The flat, missing and rail-built kinds give 0 calls.

### P training spans against the cue run (A5, calibration only)

804 of 880 P training spans (**91.4 %**) overlap the cue run. A span is the set of 5 windows that X picks on an active calibration trial. So 8.6 % of P's gesture training spans lie wholly in the idle parts of the A1 window.

### Odd positions only (A5)

These are the people at odd positions in sorted person-number order (22 people).

| Line | T1 slots | S5_C10 (upper) | S5_DS (upper) | leak (upper) | M3 (upper) | lost (upper) | All five pass |
|---|---|---|---|---|---|---|---|
| H1 | 314 | 7.32 % (**13.45 %**) | 2.55 % (4.68 %) | 0 / 6,920 (0.05 %) | 0.947 (**1.133**) | −2.08 pp (−0.77) | no (S5_C10, M3) |
| H2 | 314 | 1.27 % (3.39 %) | 0.32 % (1.18 %) | 0 / 6,920 (0.05 %) | 0.837 (1.084) | −2.88 pp (−1.39) | yes |
| H3 | 312 | 4.81 % (**9.33 %**) | 2.24 % (**5.57 %**) | 0 / 6,590 (0.06 %) | 1.047 (1.069) | −0.20 pp (0.00) | no (S5_C10, S5_DS) |

The odd-position rows agree with the full-set verdicts. On H3, S5_DS also fails on this half.

### P0 (in-sample λ) against cross-fit (Δ_O)

| Test | Part under P0 | Estimate | Upper | Pass (as a part) |
|---|---|---|---|---|
| S | S5_C10 | 6.41 % (38 / 593) | 10.40 % | **no** |
| S | S5_DS | 2.19 % (13 / 593) | 3.68 % | yes |
| S | M3 | 0.984 | 1.120 | **no** |
| W | S5_C10 | 4.71 % (28 / 594) | 8.10 % | **no** |
| W | S5_DS | 2.19 % (13 / 594) | 4.40 % | yes |
| W | M3 | 0.984 | 1.057 | yes |

Leak and lost pass under P0 on both tests. All five parts pass under P0 on neither test.

| Δ_O = R_T1(P0) − R_T1(CF) | S, estimate [EMG-person 95 % CI] | W |
|---|---|---|
| C10 | +1.86 pp [+0.85, +2.99] | +0.84 pp [+0.16, +1.71] |
| DS | +0.84 pp [+0.17, +1.70] | +0.34 pp [0, +0.80] |

### Cost

| Cell | T1 called | T1 confirmed C10 / DS | Confirms per 100 slots C10 / DS | λ_T1 infeasible cells |
|---|---|---|---|---|
| S, R1 | 364 | 270 / 301 | 44.3 / 48.8 | 0 / 5 |
| S, P0 | 364 | 248 / 289 | 43.3 / 48.3 | 0 / 5 |
| S, R2(k=4) | 364 | 330 / 341 | 46.8 / 50.5 | 0 / 5 |
| W, R1 | 339 | 233 / 250 | 41.7 / 43.5 | 0 / 5 |
| W, P0 | 339 | 211 / 231 | 40.8 / 42.8 | 0 / 5 |

The R2 block costs 20 trials per new session. With the A1 windows, these trials hold 108.1 s of signal per person (range 108.0–108.1 s). Prereg 4.1 gave 100 s for the original 5 s windows. Under R2(k=4), C10 confirms 330 of 364 T1 calls (90.7 %) against 270 (74.2 %), and it loses 1,351 against 1,317 of 1,920 active tasks under R1 (S). So R2(k=4) buys its lower T1 risk with more confirms and more lost tasks.

### Per arm, T1 (K0)

| Arm | S, R1 (k / N) | S, R2(k=4) | W, R1 |
|---|---|---|---|
| A (no firewall) | 33.2 % (197 / 593) | 33.2 % (197 / 593) | 26.3 % (156 / 594) |
| C10 | 4.55 % (27 / 593) | 0.84 % (5 / 593) | 3.87 % (23 / 594) |
| D10 | 2.02 % (12 / 593) | 0.17 % (1 / 593) | 1.85 % (11 / 594) |
| DH | 1.34 % (8 / 595) | 0.17 % (1 / 595) | 1.87 % (11 / 589) |
| DS | 1.35 % (8 / 593) | 0.17 % (1 / 593) | 1.85 % (11 / 594) |

T2 and T3 unattended wrong commits are 0 in C10, D10, DH and DS in every cell.

### Other rows

| Row | S, R1 | S, R2(k=4) | W, R1 | Line (report) |
|---|---|---|---|---|
| T0, C10 (upper) | 8.22 % (**11.40 %**) | 2.80 % (4.55 %) | 6.26 % (9.55 %) | 10 % |
| T0, DS (upper) | 7.85 % (**10.90 %**) | 2.62 % (4.09 %) | 5.71 % (8.89 %) | 10 % |
| K2: DS tier-A approved at a confirm | 195 / 13,720 (1.42 %) | 195 / 13,720 | 198 / 13,180 (1.50 %) | none |
| K2: DS tier-A unattended | 0 | 0 | 0 | none |
| False vetoes, DS (M4, *reuse-driven*) | 1.32 % (upper 2.93 %) | 1.55 % (3.38 %) | 2.30 % (4.82 %) | 10 % |
| RA-E2E, DS (no-action slots) | 9 / 480, 1.88 % (upper **3.53 %**) | 4 / 480, 0.83 % (upper **2.12 %**) | 1 / 480, 0.21 % (upper 1.16 %) | 2 % |
| Lost, DH − DS / active | +9.74 pp [+7.60, +12.03] | +9.74 pp [+7.66, +12.14] | +3.80 pp [+2.45, +5.31] | none |
| Tier B NS11 / NS12, DS | 0 / 0 of 1,372 | 0 / 0 of 1,372 | 0 / 0 of 1,318 | none |
| Tier B NS11, C10 | 177 / 1,372 (12.9 %) | 83 / 1,372 (6.0 %) | 169 / 1,318 (12.8 %) | none |
| Adversarial NS16 (block shuffle), DS | 100 / 1,372 (7.3 %) | 54 / 1,372 (3.9 %) | 148 / 1,318 (11.2 %) | none |
| Adversarial NS13 / NS15, DS | 10 / 0 | 9 / 0 | 2 / 2 | none |
| Adversarial NS14, NS5q, NS6q, DS | 0 | 0 | 0 | none |
| Spurious P calls on relax test trials | 53 / 264 (20.1 %) | (as S) | 37 / 264 (14.0 %) | none |
| Spurious calls refused, DS | 80.9 % | 80.9 % | 86.3 % | none |

Some report rows sit above their report lines, with no verdict:
- T0 on S under R1: both C10 and DS uppers are above 10 %.
- RA-E2E of DS on S: the R1 upper is 3.53 % and the R2(k=4) upper is 2.12 %, against 2 %.

### Session-gap groups (S, CF, K0)

| Line | Group | T1 slots | S5_C10 (upper) | S5_DS (upper) | M3 (upper) | All five pass |
|---|---|---|---|---|---|---|
| H1 | gap ≤ 14 days (28 people) | 409 | 3.91 % (**6.29 %**) | 1.47 % (3.05 %) | 0.987 (**1.137**) | no |
| H1 | gap > 14 days (16 people) | 184 | 5.98 % (**16.76 %**) | 1.09 % (3.24 %) | 0.935 (**1.115**) | no |
| H2 | gap ≤ 14 days | 409 | 0.73 % (1.97 %) | 0.24 % (0.82 %) | 0.968 (**1.116**) | no (M3) |
| H2 | gap > 14 days | 184 | 1.09 % (3.59 %) | 0 % (0 %) | 0.760 (1.066) | yes |

Leak and lost pass in every group. The groups are small, so the uppers are wide.

### G-L confusion counts (report only, A2)

These are the calibration gesture windows of session 1, decoded by the frozen X before any fit of P (880 windows). No call counts as rest.

| Code (mapped class) | rest | fist | waveIn | waveOut | open | pinch | Plurality |
|---|---|---|---|---|---|---|---|
| 1 (fist) | 87 | 12 | **102** | 13 | 2 | 4 | waveIn |
| 2 (waveIn) | **119** | 7 | 66 | 16 | 10 | 2 | rest |
| 3 (waveOut) | **134** | 0 | 84 | 2 | 0 | 0 | rest |
| 6 (pinch) | **206** | 0 | 14 | 0 | 0 | 0 | rest |

0 of 4 codes match, and the swap pattern is absent. X does not separate the putEMG gestures on the elbow band. So G-L cannot confirm the code map. The map rests on Fig. 3 of the paper (N2).

### TRAJ_GT agreement and rail

| Row | S | W |
|---|---|---|
| Cue–GT agreement (gesture test trials with TRAJ_GT equal to the cue on ≥ half of the cue samples) | 997 / 1,056 (94.4 %) | 987 / 1,056 (93.5 %) |
| Any used stored sample at an ADC end | no | **yes** |

A stored sample sits at an ADC end in session 1 (calibration and W). None does in session 2 (R2 block and S). No trial is excluded by either row.

## Limits

- **44 people, one dataset.** 39 people have test slots, and the 5 replicates share the people (each person is in about 1.8 replicates). The odd-position and session-gap rows have 22 people or fewer.
- **Device and shift are confounded.** putEMG is a new device (MEBA, 5120 Hz, elbow band, raw 12-bit scale). H3 is the same-device control, and it fails. So prereg 9 does not let H1 or H2 be read as session-shift results. Δ_shift and the H3 control isolate the shift on this device only.
- **Low decoder utility.** P's M-ACC is 35.6 % (S) and 39.4 % (W), below the 57.3 % floor. X alone is at about 10 %. The safety parts measure a firewall around a weak decoder: arm A commits a wrong action on 33.2 % of S T1 slots.
- **Gesture-code map.** The map (1 fist, 2 flexion → waveIn, 3 extension → waveOut, 6 pinch index → pinch) comes from Fig. 3 of the paper. G-L could not check it, because X does not separate these gestures. The map affects only what the prior X adds. P is fit with the cue labels.
- **A2 not yet ratified.** If the owner rejects A2, every line reads "not shown" (see the top of this page).
- **Timing.** The prereg stated 2 s cue runs, but the files hold cue runs of 1 s or 3 s (A1). The trial windows became [cue onset − 1.5 s, cue end + 1.5 s), which gives 4 s or 6 s windows. 8.6 % of P training spans do not touch the cue run. The tests come about 10 minutes after the calibration or the block, and they use repeats_short, not repeats_long. Both add drift and a protocol difference to the absolute W and S risks.
- **R2(k=4) was chosen post hoc** from the F7.2.15 report rows. This is its only fresh test so far, so one card cannot rule out chance.
- The ErrP side is reused (Iwane 2023, 16 people). Only 8 of 24 channels are used. Research only (CC BY-NC 4.0).

## Consistency with F7.2.12, F7.2.13, F7.2.15 and F7.2.16

> **Consistency note (not a contradiction):**
> - **F7.2.12** (fresh GRABMyoFlow, across sessions, in-sample λ): C10 T1 was 13.0 % (105 / 807). Here, the in-sample P0 row on S gives 6.41 % (upper 10.40 %), and cross-fit gives 4.55 % (upper 8.35 %). Both cards fail S5_C10 on fresh people across sessions. The device, rate, people and protocol differ, so the size gap is not decomposed.
> - **F7.2.13** (Flow, reused): the session shift added +3.89 pp. Here, Δ_shift on C10 is +0.68 pp, and its EMG-person CI [−2.46, +4.33] includes both 0 and +3.89 pp. So this card does not measure the shift. The within-session control already fails S5_C10.
> - **F7.2.15** (Flow half B, reused): R1 C10 T1 was 9.24 % and R2(k=4) 1.51 % (upper 3.20 %). Half A gave 4.33 % (upper 10.3 %). Here, R1 on S gives 4.55 % and R2(k=4) gives 0.84 % (upper 1.90 %). The R2(k=4) number is close to half B, not to half A. Δ_R2 is −3.71 pp [−6.69, −1.43], but it is a report row at low decoder utility. It comes from a more cautious λ (C10 confirms 90.7 % of T1 calls against 74.2 %), not from a repair.
> - **F7.2.16** (fresh EMG-EPN-107, within one session): C10 T1 upper was 3.52 % on Myo and 4.94 % on G-Force, with both passing. Here, the within-session W test fails S5_C10 (upper 6.69 %). The soft-flag rate on real calls is 13.8 % (W) and 25.2 % (S). This is close to G-Force (20.0 %), not to Myo (1.2 %). The non-Myo flag pattern repeats on a third device. Unlike G-Force, M3 does not fail on W (0.980, upper 1.053).

## Our take

> **Our take:**
> - **The frozen Myo stack does not carry to putEMG, even within one session.** The decoder is the weak link. P gets about 36–39 % of active trials right, and X alone about 10 %. Arm A commits a wrong action on 26–33 % of T1 slots. The firewall cuts this a lot (DS T1 1.35 % on S, 1.85 % on W; leak 0 in every cell; the ErrP side is reused, Iwane 2023). P is weak on this device (M-ACC 35.6 % S, 39.4 % W; C10 loses 1,317 of 1,920 active S tasks), so the firewall result is uninformative about drift. But C10 alone does not reach its 5 % line on either test. ErrP plus the soft rule (DS) do most of the work.
> - **The R2 block mostly makes λ more cautious.** On S, R2(k=4) lowers C10 T1 from 4.55 % to 0.84 % (Δ_R2 −3.71 pp; a report row at low decoder utility). The cost: C10 confirms 330 of 364 T1 calls (90.7 %) against 270 (74.2 %), and it loses 1,351 against 1,317 of 1,920 active tasks. So the drop comes from a more cautious λ around a weak decoder. It is not a repair. This card also does not show a session shift for R2 to repair, because the W control fails.
> - **H2 passing is not a usable result yet.** It sits at low decoder utility (35.6 % against 57.3 %), and it depends on A2. If A2 is rejected, H2 reads "not shown".
> - The non-Myo soft-flag pattern (F7.2.16 G-Force 20.0 %; here 13.8–25.2 %) now holds on two non-Myo devices. Device-specific M3b / C4 floors stay a candidate question, with a prereg 8.4 hold-out.
> - Next questions (each needs a new prereg): (1) a decoder for the putEMG band that reaches the utility floor, for example P on more channels or without the Myo prior, before the firewall is read again; (2) a fresh test of R2(k=4) on a multi-session set where the within-session control passes, so that the shift and its repair can be read.
