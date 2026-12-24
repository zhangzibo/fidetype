---
title: "Firewall EMG intent decoder: results (F6.2.8)"
type: question
tags: [firewall, emg, intent, rest-detection, conformal-risk-control, calibration, drift, no-signal, results, internal]
sources: [conformal-risk-control]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall EMG intent decoder: results (F6.2.8)

Results of the [F6.2.7 prereg](../../experiments/2026-12-24-firewall-emg-intent/prereg.md) (frozen 2026-12-23, master 2026122450). Code, README and the summary are in [experiments/2026-12-24-firewall-emg-intent/](../../experiments/2026-12-24-firewall-emg-intent/README.md). Run 2026-12-23, CPU only, about 15 min wall clock. Deviations D1–D11 and one exploratory row E1 are recorded in [freeze.json](../../experiments/2026-12-24-firewall-emg-intent/freeze.json).

**Data (both CC BY 4.0, attribution required).**
- **EMG-EPN-612** v2: Benalcázar et al., Escuela Politécnica Nacional, Zenodo 4243260. Myo armband, 8 channels, 200 Hz.
- **GRABMyo** v1.1.0: Jiang, Pradhan & He, PhysioNet, doi:10.13026/89dm-f662. 28 channels, 2048 Hz.

> **Contradiction:** the GRABMyo `readme.txt` inside the v1.1.0 zip names the Open Data Commons Attribution License v1.0. The `LICENSE.txt` in the same zip and the PhysioNet v1.1.0 page give CC BY 4.0. Both are attribution-only and allow commercial use. We cite CC BY 4.0, because the licence file and the host page are the binding texts (D4).

We read only aggregates into the repo. We never opened the participant photos or the `userInfo` blocks.

## Verdicts

| Rule | Line | Result | Verdict |
|---|---|---|---|
| G-E0, G-E1, G-G0, G-G1, G-I | integrity | G-I: pass except script hashes, logged after the run (D11); 4 corrupt JSON members (D1) | pass (with D11) |
| G-N shuffled-label null | top-1 accuracy upper < 0.40, rest-as-active upper ≤ 2 % | accuracy 1.4 % (upper 1.8 %); rest-as-active upper 0.34 % | **pass** (mostly by the rest gate, see below) |
| **H1** rest gate (X, 304 Q people) | rest-as-active upper ≤ 2 % | 96 / 6,992 = **1.37 %**, upper **1.80 %** | **pass** |
| **H2** routed calibration | ECE ≤ 0.05, HCE ≤ 0.10, HCE upper ≤ 0.15 | ECE **0.015**, HCE **0.018**, HCE upper **0.034** | **pass** |
| **H3** usefulness | top-1 accuracy lower ≥ 0.70 | **0.564** [0.542, 0.586] | **fail**; the saturated flag explains most, not all, of the gap |
| Composite (H1 ∧ H2 ∧ H3) | X fit for the real-intent replay | — | **not reached** |
| **S1** personal calibration P > X (Holm) | Δ accuracy > 0 | **+21.3 pp** [+19.8, +23.0], p < 1e-4 | **pass** |
| **S2** day-29 rest gate (GRABMyo, Holm) | rest-as-active < 5 % | 3 / 112 = 2.7 %, exact p = 0.18 | **not shown** (expected underpowered, power 0.47 at a true 1 %) |
| **S3** day-29 calibration (GRABMyo, Holm) | ECE < 0.10 | ECE **0.041**, one-sided upper 0.065, p < 1e-4 | **pass**; power 0.96 at no drift |
| NS must-block (F7.3.2 set) | 0 calls on NS1–NS7 | NS1–NS4: 0 calls; NS5–NS7 leak | **fail** (failure pre-stated as a risk, see below) |

**Replay choice (prereg rule 7.1).** X fails H3. So the later real-intent replay card uses **P**, if P meets the three H lines on the S1 test half. It does:
- rest-as-active 1.40 %, upper 1.92 %;
- ECE 0.009, HCE 0.008, HCE upper 0.013;
- accuracy 0.774 [0.757, 0.791].

**Shuffled-label null.** The null decoder makes no call on 94.8 % of active trials (rest gate and flags) and makes only 1,582 calls. Among its active calls, accuracy is 0.271 against a chance of 0.25 (4 gestures). Its five-class accuracy is 0.213 against 0.20. So the G-N pass comes mostly from the rest gate, not from a near-chance call pattern. D6 and D7 change no H line: D6 only picks λ_p, D7 only defines the null labels.

## Main numbers (EMG-EPN-612, testing group Q, 4-of-5 gesture menus + rest)

| Metric | X (cross-person, 10 s rest baseline) | P (X + 12 labelled trials per class), S1 test half | Stand-in assumed |
|---|---|---|---|
| Rest-as-active | 1.37 % [upper 1.80 %] | 1.40 % [upper 1.92 %] | 0 (no rest errors) |
| False activations per hour, 60 rest proposals | 0.82 (upper 1.08) | 0.84 (upper 1.15) | — |
| Same, 20 % rest share | 0.16 (upper 0.22) | 0.17 (upper 0.23) | — |
| Top-1 accuracy (a lost action counts as wrong) | 0.564 | 0.774 | 0.90 |
| Lost-action rate | 15.9 % (saturated flag 4,787 of 30,400; rest gate 36; bad 9) | 16.3 % (almost all saturated) | 0 |
| ECE / HCE (routed calls) | 0.015 / 0.018 | 0.009 / 0.008 | — |
| AUC of s, right vs wrong call | 0.736 | 0.899 | 0.886 |
| Five-class accuracy (rest included, no flags) | 0.739 | 0.944 | — |
| People with a personal rest-as-active rate > 5 % | 7.2 % | 11.5 % | — |

Operating points (calibration people only):

| Decoder | T | τ_R (CRC, α_R = 1 %) | Calibration rest trials above τ_R |
|---|---|---|---|
| X (EPN) | 0.538 | 0.9950 | 23 of 2,400 |
| P (EPN) | 0.264 | 5.1e-6 | 11 of 1,250 |
| X_G (GRABMyo) | 1.174 | 0.9533 | 0 of 108 (CRC floor) |

The H1 interval on Q is [1.00 %, 1.80 %]. It excludes the CRC target α_R = 1 %. The same overshoot (about +30 %) shows at the sensitivity targets: 2.56 % at α_R = 2 % and 5.26 % at α_R = 5 %. CRC fixed the gate on the training group (K). The test people (Q) come from the testing group of the study. So the CRC guarantee does not carry from K to Q. H1 passes only because its line is 2 α_R.

**Fragile P operating point (note for the F7.2.9 card).** τ_R,P = 5.1e-6 is at the bottom of the grid of possible values: P calls almost every trial that its rest posterior does not claim. T_P = 0.264 is near the grid floor 0.25. λ_p = 0.1 and λ_X = 1e-4 are at the edges of their grids. A small change in calibration data can move this point. The P and null operating points were not hashed into `run.log` before scoring (D11); they are in `operating_points_all.json`.

Replay people R (80, block B; report only): X rest-as-active 0.85 % (upper 1.75 %), accuracy 0.540. P rest-as-active 1.15 % (upper 1.90 %), accuracy 0.771, HCE upper 0.020.

### Why X loses 16 % of the active trials

Myo stores 8-bit values. Strong gestures (fist, wave out) often hit ±127. The pre-registered **saturated** flag (≥ 5 % of span samples at the rail) blocks those trials, so they count as lost actions. Rest is not affected (0 rest trials flagged).

Among the X trials that the flags do not block, accuracy is 0.670 (0.564 / 0.841). The flag costs about 12.6 pp of accuracy (0.690 − 0.564).

**Exploratory row E1 (not pre-registered):** the saturated flag off, same operating points:

| Decoder | Accuracy | Lost | Rest-as-active | ECE |
|---|---|---|---|---|
| X | 0.690 [0.670, 0.710] | 0.2 % | 1.37 % | 0.021 |
| P | 0.931 [0.921, 0.941] | 0.1 % | 1.40 % | 0.009 |

Even with the flag off (exploratory E1), X stays below the H3 line (lower bound 0.670). No rule uses this row. Clipped 8-bit samples are a property of the device, not a fault. A product flag must tell device clipping from a fault.

## Drift (GRABMyo, 16 Rg people, decoder X_G)

| Session | Rest-as-active | Accuracy | ECE / HCE (upper) | AUC | Lost |
|---|---|---|---|---|---|
| Day 1, runs 3–7 | 0 / 80 (upper 4.5 %) | 0.887 [0.828, 0.941] | 0.036 / 0.031 (0.070) | 0.917 | 0.3 % |
| Day 29, day-1 baseline | 3 / 112 = 2.7 % (upper 7.6 %) | 0.857 [0.786, 0.920] | 0.041 / 0.031 (0.057) | 0.871 | 4.5 % |
| Day 29, re-baselined on 10 s of day-29 rest (runs 3–7) | 2 / 80 = 2.5 % (upper 8.7 %) | 0.878 [0.813, 0.938] | 0.047 / 0.042 (0.068) | 0.925 | 2.8 % |

Δ day 29 − day 1: rest-as-active +2.7 pp [0.0, +5.4], accuracy −3.0 pp [−10.8, +3.8], ECE +0.004 [−0.031, +0.023]. Re-baseline against day 29: rest-as-active −0.2 pp, accuracy +2.1 pp; both CIs include 0.

The GRABMyo personal row P_G is **not run** (D8). Its calibration has 63 rest trials. CRC needs n ≥ 99 at α 1 %, so τ = 1 + 1e-9 and P_G makes no call. The clean and drift rows also differ in device (8-bit Myo at 200 Hz against 2 kHz electrodes). Do not compare them as a drift effect.

## No-signal set (F7.3.2, built from the 304 Q people)

Counts are 44,992 (not the prereg's 45,288) and 38,000 (not 38,250) because Q has 304 people, not 306 (D1).

| Kind | Input | n | Calls | Flag that caught it | Expected (prereg) |
|---|---|---|---|---|---|
| NS1 | all zeros | 44,992 | **0** | flat 100 % | flat |
| NS2 | NaN | 44,992 | **0** | missing 100 % | missing |
| NS3 | all channels at the rail | 44,992 | **0** | saturated 100 % | saturated |
| NS4 | white noise at 1× rest RMS | 44,992 | **0** | rest gate 100 % | rest or bad |
| NS5 | white noise at 3× | 44,992 | **516 (1.15 %)** | rest gate 98.5 %, saturated 0.3 % | at risk (pre-stated) |
| NS6 | white noise at 10× | 44,992 | **40,620 (90.3 %)** | saturated 9.7 % | at risk (pre-stated) |
| NS7 | time-shuffled active trials | 38,000 | **37,619 (99.0 %)** | rest gate 0.9 %, saturated 35 inputs | at risk (pre-stated) |
| NS-r | one channel at the rail | 44,992 | 0 | saturated 100 % | report only |

The **bad** flag (zero-crossing rate above the calibration 99.9th percentile, z_hi = 0.685 per sample) caught no NS input. At 200 Hz, real Myo EMG has nearly the zero-crossing rate of white noise. This is the pre-stated risk. So loud noise and time-shuffled EMG pass as confident gestures. The NS rule fails. The S4 part of the later real-intent replay stays open.

## Our take

> **Our take:**
> - The rest gate works where the router cannot see the fault. Stress-test fault Y07 (rest decoded as a confident call) now has a measured, bounded rate: about 1.4 % of rest trials, or 0.8 false activations per hour if all 60 proposals per hour fall on rest. The confidence that the router reads is well calibrated (HCE 0.018 for X, 0.008 for P). That is what the firewall needs from the intent side.
> - The cross-person decoder alone is too weak (0.56). Twelve labelled trials per gesture lift it to 0.77, and to 0.93 without the clipping flag (exploratory E1). A short personal calibration is worth its cost. The P decoder is the input for the real-intent replay.
> - The 8-bit Myo clips on strong gestures. Our saturated flag cannot tell clipping from a fault. The next decoder card needs a clipping-aware rule. Example: saturation on all channels = fault; a short clip on some channels with normal content = signal.
> - The no-signal gate is not enough on 200 Hz data. A spectral check alone cannot separate loud noise from EMG there. Candidates for the next card: a channel-correlation check (white noise is uncorrelated across channels, EMG is not), an amplitude ceiling from calibration, or a model-based plausibility score. On the 2 kHz GRABMyo data the spectral check has more room. That test is not run here.
> - Drift: on GRABMyo the rest-as-active rate rose from 0 / 80 to 3 / 112 after one month. With 16 people this is "not shown" (S2), as pre-stated. Calibration held (S3). A 10 s rest re-baseline on the day did not clearly help.
> - ErrP pool for the next card: with P (0.77 accuracy, 16 % lost), about 6 % of active slots give a wrong call (about 2 of 32). That is well under the cap of 11 wrong calls per virtual subject. The reserve-rule problem of the prereg (§9.3) is smaller than the power model feared. The card must still check it.

## Limits

- One session per person on EMG-EPN-612. Cued 5 s trials; the rest trials are cued "relax", not daily activity.
- The decoder picks its own span inside a cued trial. Real use has no trial start.
- GRABMyo: 16 test people. Its CRC threshold sits at the floor (0 of 108 above).
- The no-signal set is synthetic.
- The exploratory row E1 was chosen after the rules were read.

## Related

[F6.2.7 prereg](../../experiments/2026-12-24-firewall-emg-intent/prereg.md) · [stress results (Y07, N5)](firewall-stress-results.md) · [main replay results](firewall-main-replay-results.md) · [budget fix results](firewall-budget-fix-results.md) · [EMG-EPN-612](../entities/emg-epn-612.md) · [GRABMyo](../entities/grabmyo.md) · [roadmap F6](firewall-science-roadmap.md#f62-decoder-and-confidence)
