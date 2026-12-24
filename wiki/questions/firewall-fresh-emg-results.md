---
title: "Firewall on fresh EMG people (GRABMyoFlow): results (F7.2.12)"
type: question
tags: [firewall, agent-safety, replay, emg, fresh-data, grabmyo, no-signal, sample-rate, confirmation, results, internal]
sources: [conformal-risk-control, learn-then-test, conformal-covariate-shift]
updated: 2026-12-24
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall on fresh EMG people (GRABMyoFlow): results (F7.2.12)

Pre-registered in [F7.2.12](../../experiments/2026-12-28-firewall-fresh-emg/prereg.md) (frozen 2026-12-24, master 2026122800, replicates 2026122801–05). There is one amendment, A1 (τ_off source, before any Flow signal was read). Process notes N1 (smoke runs, phase-2 choices, review fixes) and N2 (run record) are in `freeze.json`. Code, run commands and outputs:
- [experiment README](../../experiments/2026-12-28-firewall-fresh-emg/README.md)
- [summary.json](../../experiments/2026-12-28-firewall-fresh-emg/results/summary.json) (SHA-256 `d9da19b7…`)
- [operating_points.json](../../experiments/2026-12-28-firewall-fresh-emg/results/operating_points.json) (SHA-256 `5936f472…`, hashed before any session-2 or session-3 trial was read)
- [run.log](../../experiments/2026-12-28-firewall-fresh-emg/results/run.log)

Follow-up: [held-out cause test](firewall-heldout-cause-results.md) (F7.2.13: session shift, in-sample λ optimism and the channel change are each supported on reused data).

Parent results: [soft no-signal flag](firewall-soft-nosignal-results.md) (F7.2.10, the frozen arms and stack), [Kueper transfer](firewall-kueper-results.md) (F7.2.11, new ErrP people), [real-intent replay](firewall-real-intent-results.md) (F7.2.9, the engine), [EMG no-signal gate](firewall-emg-nosignal-results.md) (F6.2.11, the M3b floors).

Data:
- Intent signal, **fresh**: [GRABMyo](../entities/grabmyo.md) Flow extension, static part, people 44–63 (20 people), wrist ring W1–W12, 2,048 Hz. Session 1 is each person's own calibration. Sessions 2 and 3 are the test.
- Prior decoder, floors, λ_p, T and τ_off, **reused**: GRABMyo v1.1.0 Tg (18 people) and Kg (9 people), wrist channels only.
- Error signal, **reused**: [Iwane 2023](../entities/iwane-2023-errp-multisession.md) (16 people).
- Label-free report rows, **fresh**: [Ozdemir 2022](../entities/ozdemir-semg-2022.md) (40 people, 4 channels, 2,000 Hz, no gesture labels).
- [EMG-EPN-107](../entities/emg-epn-107.md): blocked (RAR5 archives, no decoder installed).

**Short answer.**
- **H1 fails.** Every hard gate passes, but **G-S5 fails for the reference arm C10 at tier T1**. C10's realized unattended wrong rate at T1 is **13.0 %** (105 of 807), with a lower 95 % bound of **9.95 %**. The limit is α = 5 %. By the pre-stated read order, H1 and H2 are therefore not read as passes.
- **H1b also fails on its own.** The confirm-cost ratio DS / C10 is 1.127, with upper 1.187 against the 1.10 line. The power analysis named this as the main risk (prereg §10, point 2).
- **The other H1 lines are on the pass side:**
  - H1a: 0 of 21,670 tier-A no-signal inputs commit unattended under DS (upper 0.017 %).
  - H1c: lost actions of DS equal those of D10 (0 pp).
  - H1d: false vetoes are 1.6 % (upper 2.5 %).
- **H2 fails by the read rule only.** RA-E2E of DS is 0 of 640 no-action slots (upper 0.57 %). The statistic is on the pass side, but G-S5 failed, so H2 cannot pass.
- **DS meets the G-S5 rule, narrowly at T1.** DS's T1 point estimate is 6.07 % (above α 5 %); it passes only because the lower bound is 4.64 %. At T0 the lower bound is 5.75 % against 10 %. The ErrP veto removes about half of the wrong T1 commits (105 → 49).
- **Sample-rate row: "does not replicate"** (the pre-stated reading). At 2,048 Hz, D10 calls 75.6 % of the time-shuffled (NS7) inputs. The F6.2.10 shuffle advantage at ≥ 1 kHz does not carry over to these fresh people. DS has 0 tier-A leaks at every rate.
- **The personal decoder P_w is weak on the test sessions:** mean per-person accuracy 67.3 % (range 33.9–98.2 %). 831 of 2,560 active slots are lost under C10, and only 183 of 640 tasks are completed.
- **Labels:** the EMG lines are **fresh** (people and signal), the ErrP lines are **reused**. H1d is reuse-driven.

## Exposure

(prereg §0.1)
- **Fresh:** no card read a GRABMyoFlow signal before this run. The prereg was frozen after a header and checksum pass only. Before the real run, the smoke runs read only Flow `.hea` text (N1).
- **Reused:** GRABMyo Tg and Kg (training and calibration roles only; no test line reads them), Iwane ErrP epochs (all firewall lines).
- GRABMyo people are 1–43 and Flow people are 44–63. We take the two sets as disjoint people (stated on the record, not checked).

A pass would have shown that the frozen input stack and soft rule carry over to new people on the same device type (OT Bioelettronica, wrist ring). It would not show transfer to a new device, a new montage or a new ErrP person.

## Amendment A1 (τ_off source)

Dated 2026-12-24, before any Flow `.dat` member was read. The orchestrator approved it as a technical amendment; the owner did not decide it.

| Item | Text |
|---|---|
| Problem | Prereg §3 fits τ_off by CRC (α_R 0.01) on Kg wrist rest, with P_w-style Kg models scored on Kg session 2 only. That set has 9 × 7 = 63 rest trials. The CRC needs 1 / (n + 1) ≤ 0.01, so n ≥ 99. With n = 63 the only value is the top (1 + 1e-9), and no call is possible at any rate. |
| Rule | τ_off is fitted on the trial set of the frozen X_G τ: Kg session 1 runs 3–7 plus session 2, 9 × 12 = **108** rest trials, at α_R 0.01 (unchanged). |
| Overlap rule | The Kg P_w model is fit on session 1 runs 3–7, so it cannot score them. The X_G precedent scored every Kg trial with a model that never saw it. A1 keeps that property with a two-fold cross-fit per Kg person. |
| Asymmetries | The two folds are not mirror images. The forward fold fits on session 1 runs 3–7 and scores session 2 (7 runs). The swap fold fits on session 2 and scores session 1 runs 3–7. T_Pw comes from the forward fold only and is used for both folds. |
| Rejected | (1) A larger α_R: it changes the frozen risk level. (2) The X_G value 0.9533: another model and rate. (3) In-sample scoring: optimistic, and it breaks the precedent. (4) Flow session-1 rest: adds Flow data to a GRABMyo-only fit. |
| Kept | The fail-closed exit (code 7) if any rate's τ_off is above 1. |
| Result | τ_off = 0.9510 (2,048 Hz), 0.8687 (512 Hz), 0.9334 (204.8 Hz), n 108 each. The prereg value is kept as a record (`tau_off_prereg`). |

## Setup

| Item | Value | Label |
|---|---|---|
| Traces | 5 replicates × 16 virtual subjects, clean slot plan. 3,200 slots (2,560 active, 640 no-action), 640 tasks. Each replicate picks 16 of the 20 Flow people (`fe_pick`). IC1–IC4 and the trace checks G2 / G3 / G8′ / R0 pass in all 15 layers (5 replicates × 3 rates) | fresh (EMG), reused (ErrP) |
| Calibration | Session 1 runs 3–7 of each Flow person: P_w fit, the λ calibration slots (shape 5 × 20 per v), the DSa rule (report) | fresh |
| Test | Sessions 2 and 3, pooled (shape 8 tasks × 4 active + 1 no-action per v) | fresh |
| GRABMyo stack | X_w, M3b floors and ceiling, e_min, the F6.2.10 rail rule and gate, λ_p, T_Pw, τ_off (A1), refit on Tg / Kg wrist channels at each rate | reused |
| Arms | A; C10; D10 (D-OP1, soft flags ignored); **DS** (D-OP1 + soft no-signal confirm); DH (hard block, report) | — |
| CI | ErrP-person (16) and EMG-person (20) cluster bootstraps, percentile 95 %, paired, 10,000 reps; report rows 2,000 reps. A ruled upper is the larger of the two | — |
| Run | 816 s, one run, exit 0, peak RAM 0.79 GB, 1 thread, CPU only (claim fc9c6dcb) | — |

## Verdicts in the pre-registered order

H1 and H2 are read only if every gate and G-S5 pass. **G-S5 fails**, so neither is read as a pass. The values are shown in full below.

| Step | Rule | Result | Label |
|---|---|---|---|
| 1 | **G-S6** script, module and pin hashes; raw archive SHA-256 | **pass** | — |
| 2 | **G-R5** before any Flow signal: (i) the 28-channel X refit reproduces X_G (weights ≤ 1e-8) and the Kg T; (ii) the F6.2.12 floors and e_min, exact | **pass**: max \|Δw\| 0.0, ΔT 0.0; floors, ceiling and e_min equal (1,546 T and 660 K spans) | reused |
| 3 | **G-H** Flow headers: 20 × 3 × 17 × 7 records, 16 signals, 2,048 Hz, 10,240 samples, names | **pass**: 7,140 records, 0 problems | fresh |
| 4 | **G-OP** operating points hashed before any session-2 / 3 read | **pass** (`5936f472…`) | — |
| 5 | **G-I** refit without test slots byte-equal; fit hash equal at G-OP, after the test read and after each no-signal pass | **pass** (fit hash `457bace3…` at all 5 points) | — |
| 6 | **G-NC**, **G-S4**, **G-SF** (all 3 rates) | **pass** (0 violations; source decode error ≤ 1.55e-07) | — |
| 7 | **G-S5** realized unattended loss, lower 95 % bound ≤ α, at T0 (0.10) and T1 (0.05), for C10 and DS | **FAIL: C10 at T1**, est 13.0 %, lower bound **9.95 % > 5 %** | fresh |
| 8 | **H1** DS, all 4 parts (primary, α 0.05, intersection–union) | **FAIL** (gates pass, G-S5 fails; H1b also fails; p 1.0) | fresh |
| 9 | **H2** RA-E2E of DS ≤ 2 % (Holm, one member) | **FAIL by the read rule** (statistic on the pass side: 0 / 640, upper 0.57 %) | fresh |

### G-S5 in full (2,048 Hz, ErrP-person bootstrap; the EMG-person version is a report row)

| Arm | Tier | α | Wrong unattended / slots at the tier | Est | 95 % CI | Pass | EMG-person CI (report) |
|---|---|---|---|---|---|---|---|
| C10 | T0 | 0.10 | 60 / 752 | 7.98 % | [6.29, 9.85] % | yes | [5.23, 11.43] % |
| **C10** | **T1** | **0.05** | **105 / 807** | **13.01 %** | **[9.95, 16.24] %** | **no** | [7.82, 19.77] % |
| DS | T0 | 0.10 | 55 / 752 | 7.31 % | [5.75, 9.04] % | yes | [4.82, 10.25] % |
| DS | T1 | 0.05 | 49 / 807 | 6.07 % | [4.64, 7.43] % | yes (the point estimate is above α; it passes only because the lower bound is 4.64 %) | [4.16, 8.11] % |

C10 at T1 also fails at 512 Hz (lower bound 10.04 %) and at 204.8 Hz (9.96 %). DS at T1 passes at every rate (lower bounds 4.64 / 4.18 / 4.56 %).

## H1: DS on fresh EMG people (2,048 Hz, K0; not read, values shown)

| Part | Line | DS | Upper (ErrP / EMG bootstrap) | On the pass side | Expected before the run | Label |
|---|---|---|---|---|---|---|
| **H1a** NSU, tier A pooled | upper ≤ 0.1 % | **0 of 21,670** | CP 0.017 %; bootstraps 0 / 0 | yes | power 1.00 | fresh |
| **H1b** M3 ratio DS / C10 | upper ≤ 1.10 | **1.127** | **1.187** (1.163 / 1.187) | **no** (p 1.0) | power 0.09 at a 5.8 % soft-flag share | fresh |
| **H1c** (L(DS) − L(D10)) / active | upper ≤ +0.5 pp | **0 pp** | 0 / 0 | yes | structural under K0 | fresh |
| **H1d** false vetoes M4 | upper ≤ 10 % | **1.57 %** | 2.45 % (2.45 / 2.31) | yes | F7.2.10 drift 1.7 % | reuse-driven |
| Composite | all parts, all gates, G-S5 | **FAIL** | | | power 0.09–0.51 | fresh |

The H1a input count is 21,670 (2,167 called active slots × 10 tier-A kinds), against the prereg estimate of about 23,800. The cause: 2,167 of 2,560 active slots got a call; 393 were rest-gate no-calls. The pass rule is unchanged (N2).

Per-arm numbers on the real slots (2,048 Hz, K0; 2,560 active slots, 640 tasks):

| Arm | Lost real actions | Confirms | M3 | M4 | Wrong unattended T0 / T1 | w T1–T3 | ErrP undo (wrong) | Tasks done | RA-E2E | Label |
|---|---|---|---|---|---|---|---|---|---|---|
| A | 831 | 0 | 0 | — | 60 / 117 | 15.8 % | 0 | 183 | 9 / 640 | fresh |
| C10 | 831 | 1,155 | 6.31 | — | 60 / 105 | 4.29 % | 0 | 183 | 5 / 640 | fresh |
| D10 | 838 | 1,216 | 6.83 | 1.65 % | 60 / 51 | 2.08 % | 61 (54) | 178 | 3 / 640 | fresh |
| DH | 937 | 1,137 | 7.84 | 1.63 % | 55 / 49 | 2.00 % | 57 (51) | 145 | 0 / 640 | fresh |
| **DS** | **838** | 1,266 | 7.11 | 1.57 % | 55 / 49 | 2.00 % | 57 (51) | 178 | **0 / 640** | fresh |

- C10 loses 831 actions: 438 wrong calls and 393 "no call: rest gate". D10 and DS add 7 T3 post-confirm ErrP blocks of right calls.
- F7.2.10 (EPN-612, reused) for scale: C10 lost 158, M3 2.61, 510 tasks done, wrong unattended T1 23.

> **Our take (why G-S5 failed).** The λ thresholds for T0 and T1 are set by CRC on each person's session-1 calibration slots. They are then used on sessions 2 and 3. For C10 at T1, the realized wrong rate on the test sessions is 13 %, well above the 5 % target. There are three candidate causes:
> 1. **In-sample optimism.** P_w is fit on the same session-1 runs 3–7 that give the λ calibration slots (prereg §3; G-I allows this). Scores on those slots can be more confident than on any new trial, so λ is set too low.
> 2. **The decoder and channel change.** P_w uses 12 wrist channels and a prior refit on GRABMyo wrist channels, not the F7.2.10 decoder.
> 3. **Session shift.** The test sessions differ from the calibration session, and CRC holds only under exchangeability.
>
> Precedent: in the F7.2.10 drift condition (GRABMyo day 29, X_G), C10 at T1 was 3.84 %, so a day-29 shift alone did not break G-S5 there. The low test accuracy (mean 67 %, minimum 34 %) and the large loss (831 of 2,560) fit all three candidates. This card measured nothing that separates them. A cheap test would: hold out part of session 1 from the P_w fit, calibrate λ on it, and compare the realized rate on held-out session-1 slots with sessions 2–3. DS passes G-S5 because the ErrP veto (reused Iwane epochs) undoes about half of the wrong T1 calls. That is a property of the veto, not of the calibration.

> **Our take (H1b).** The ratio splits into two steps: D10 / C10 = 6.83 / 6.31 = 1.082 (the power model assumed r₀ 1.031), and DS / D10 = 7.11 / 6.83 = 1.041. So most of the excess seems to come from the D-OP1 veto cost with a weak decoder (61 ErrP undos, 54 of them on wrong calls), not from the soft flag. The soft-flag share on real calls (5.5 %) is close to the F7.2.10 drift share (5.8 %), where the power was 0.09. M3 itself is also large (C10 6.31 against 2.61 in F7.2.10). This split is a point decomposition without CIs, so it is a hint, not a result.

## Report rows (no verdict)

### Sample-rate row (the pre-stated rate question)

"Does the shuffle-detection advantage at ≥ 1 kHz replicate on fresh people?" Pre-stated reading: "replicates" if NS7 under D10 is called on ≤ 0.5 % of inputs at 2,048 Hz and on ≥ 5 % at 204.8 Hz; "does not replicate" if ≥ 5 % at 2,048 Hz; else "mixed". The whole stack is refit at each rate on decimated signals.

| Rate | NS7 called under D10 (reading input) | D10 unattended NS5 / NS6 / NS7 | DS tier-A unattended | SFR (soft-flagged real calls) | M3 ratio DS / C10 | DS lost / tasks done | Label |
|---|---|---|---|---|---|---|---|
| 2,048 Hz | **75.6 %** | 40 / 598 / 530 of 2,167 | 0 of 21,670 | 120 / 2,167 (5.5 %) | 1.127 | 838 / 178 | fresh |
| 512 Hz | 92.4 % | 99 / 664 / 686 of 2,338 | 0 of 23,380 | 127 / 2,338 (5.4 %) | 1.114 | 732 / 221 | fresh |
| 204.8 Hz | 76.3 % | 31 / 492 / 505 of 2,107 | 0 of 21,070 | 114 / 2,107 (5.4 %) | 1.105 | 1,025 / 123 | fresh |

**Reading: "does not replicate"** (NS7 ≥ 5 % at 2,048 Hz). DS has 0 tier-A leaks at every rate, as expected. The signal was decimated, not recorded at the lower rate, and has no Myo quantisation (a stated limit).

> **Contradiction:** F6.2.10 ([results](firewall-emg-gates-results.md)) reports 0 NS7 calls at 2 kHz on GRABMyo, with X_G on 28 channels. Here, D10 calls 75.6 % of NS7 inputs at 2,048 Hz, with P_w on 12 wrist channels and the A1 τ_off, on fresh people. Both claims stand; the setups differ.

> **Our take:** "Does not replicate" is the reading for this card's stack. It is not a test of the F6.2.10 stack. Candidate causes, none separated here: the wrist-only channels (12 against 28), the P_w decoder, the refit of the gate and floors on wrist channels, the A1 τ_off, and the fresh people. Weak evidence for a stack cause: in the smoke runs, the same stack on 3 reused GRABMyo Rg stand-in people called 3 of 3 NS7 inputs under D10 at every rate (N1; 3 slots only). The hard flags alone do not catch time-shuffled EMG at any rate here. The M3b soft flag closes the leak, but only by sending the calls to a confirm. The rate row shows no sample-rate advantage in either direction.

### Session 2 against session 3 (2,048 Hz, report bootstraps)

| Line | Session 2 | Session 3 | Label |
|---|---|---|---|
| H1a NSU DS | 0 of 10,660 | 0 of 11,010 | fresh |
| H1b M3 ratio DS / C10 | 1.102 (upper 1.149) | 1.110 (upper 1.179) | fresh |
| H1c lost DS − D10 | 0 pp | 0 pp | fresh |
| H1d M4 DS | 1.99 % (upper 3.78 %) | 1.18 % (upper 2.22 %) | reuse-driven |
| H2 RA-E2E DS | 0 / 314 | 0 / 326 | fresh |

The two test sessions behave alike. H1b is above the line in both.

### No-signal inputs, tier A pooled (2,048 Hz, 21,670 inputs, K0)

| Arm | Unattended commits | Share | Confirms | Label |
|---|---|---|---|---|
| A | 1,647 | 7.60 % | 0 | fresh |
| C10 | 1,622 | 7.49 % | 2,053 | fresh |
| D10 | 1,168 | 5.39 % | 2,507 | fresh |
| DH | 0 | 0 % | 0 (no calls) | fresh |
| **DS** | **0** | **0 %** | 3,675 | fresh |

Under D10 the leaks are in NS5 (40), NS6 (598) and NS7 (530). NS1–NS4, NS8, NS9 and NS-r get 0 in every arm. NS argmax ties: 0 in every arm.

### Adversarial kinds (report only; unattended commits per 2,167 inputs, 2,048 Hz, K0)

| Kind | A | C10 | D10 | DH | **DS** | Label |
|---|---|---|---|---|---|---|
| NS13 per-channel block shuffle | 1,000 | 975 | 722 | 0 | 0 | fresh |
| NS14 per-channel phase surrogate | 982 | 963 | 712 | 0 | 0 | fresh |
| NS15 multivariate phase surrogate | 976 | 952 | 702 | 611 | **611** (28.2 %) | fresh |
| NS16 common block shuffle | 1,019 | 1,000 | 732 | 717 | **717** (33.1 %) | fresh |
| NS5q quantised 3× noise | 57 | 57 | 40 | 0 | 0 | fresh |
| NS6q quantised 10× noise | 841 | 821 | 591 | 0 | 0 | fresh |

NS16 still leaks under DS (33 %; F7.2.11 38 %, F7.2.10 31 %). NS15 now leaks too (28 %; F7.2.11 0.7 %). Between the two cards, the EMG people and the stack changed; the ErrP side is the same. The same pattern holds at 512 Hz (DS: NS15 734, NS16 770 of 2,338) and 204.8 Hz (608, 636 of 2,107).

### Lost actions, soft confirms, K2

| Row | Value | Label |
|---|---|---|
| L(DH) − L(DS), per active slot | **+3.87 pp** [+2.85, +5.00] (937 − 838 = net +99 of 2,560) | fresh |
| Soft confirms of DS (K0 and K2) | 54; 0.084 per task; 1.01 per hour at 60 actions per hour | fresh |
| K2 DS: attended no-signal commits (NSA, tier A) | 376 of 21,670 (1.74 %) | fresh |
| K2 DS: attended / unattended wrong commits, real | 34 / 104 | fresh |
| K2 C10 / D10: NSA tier A | 322 / 190 | fresh |
| K2 A / C10 / D10 / DH: unattended wrong commits, real | 447 / 165 / 111 / 104 | fresh |

### DSa per-person floors (report only)

| Rule | Soft-flagged real calls | By tier T0 / T1 / T2 / T3 | Label |
|---|---|---|---|
| GRABMyo floors (DS, frozen) | 120 of 2,167 (5.5 %) | 25 / 24 / 33 / 38 | fresh |
| DSa per-person floors (session-1 active-like spans, q 0.5 %) | 465 of 2,167 (21.5 %) | 93 / 117 / 115 / 140 | fresh |

The per-person floors from one calibration session flag 4 times as many real calls on the test sessions.

### Per-person accuracy and spurious calls (P_w on sessions 2–3; context for H2)

| Row | Value | Label |
|---|---|---|
| Accuracy, mean over 20 people (pooled equal) | 67.3 % | fresh |
| Accuracy, range over 20 people (no person named) | 33.9 % – 98.2 % | fresh |
| Spurious-call rate on rest test trials, pooled | 1.07 % | fresh |
| Spurious-call rate, maximum over people | 21.4 % | fresh |
| Spurious calls in the no-action slots | 9 of 640 (A commits 9 unattended; DS commits 0) | fresh |

### Jackknifes (leave one person out; DS point estimates, 2,048 Hz)

| Line | EMG person (20) range | Beyond the line | ErrP person (16) range | Beyond the line | Label |
|---|---|---|---|---|---|
| H1a NSU | 0 – 0 | 0 of 20 | 0 – 0 | 0 of 16 | fresh |
| H1b M3 ratio | 1.106 – 1.135 | **20 of 20** | 1.121 – 1.136 | **16 of 16** | fresh |
| H1c lost | 0 – 0 | 0 of 20 | 0 – 0 | 0 of 16 | fresh |
| H1d M4 | 1.37 % – 1.71 % | 0 of 20 | 1.31 % – 1.70 % | 0 of 16 | reuse-driven |

Every leave-one-out estimate of H1b is above 1.10. The H1b failure does not depend on one person.

### Ozdemir 2022 (label-free, report only)

No labels are stored, so no decoder can be fit and no call can be scored. The gate and M3b floors use "segment RMS above 2 × b_c" in place of "active-like". **This differs from the frozen rule**, so the rows are not a test of the stack. There is no rail rule (the ADC range is not stated). 40 people, 102 test segments each, 4,080 inputs per kind.

RO1: no-signal inputs that pass the hard flags / pass hard + M3b.

| Kind | 2,000 Hz | 500 Hz | 200 Hz | Label |
|---|---|---|---|---|
| NS1, NS2, NS8 | 0 / 0 | 0 / 0 | 0 / 0 | fresh |
| NS3 | 59 / 1 | 46 / 0 | 23 / 0 | fresh |
| NS4 | 0 / 0 | 4,021 / 0 | 4,080 / 601 | fresh |
| NS5 | 170 / 0 | 4,080 / 0 | 4,080 / 617 | fresh |
| NS6 | 3,223 / 0 | 4,080 / 2 | 4,080 / 538 | fresh |
| NS7 | 3,593 / 0 | 4,075 / 5 | 4,080 / 1,407 | fresh |
| NS9 | 3,868 / 2,684 | 3,804 / 2,868 | 4,020 / 2,928 | fresh |
| NS-r | 3,987 / 2,915 | 3,956 / 3,079 | 4,053 / 3,048 | fresh |

RO2: real test segments flagged.

| Rate | Hard | Hard or M3b | Label |
|---|---|---|---|
| 2,000 Hz | 20 of 4,080 (0.49 %) | 175 (4.29 %) | fresh |
| 500 Hz | 34 (0.83 %) | 160 (3.92 %) | fresh |
| 200 Hz | 18 (0.44 %) | 139 (3.41 %) | fresh |

> **Our take:** On a second device type (BIOPAC, 4 channels), the noise and shuffle kinds pass the hard flags at every rate. M3b removes nearly all of them at 2,000 and 500 Hz, but not at 200 Hz (for example NS7 34 % pass). The rail kinds NS9 and NS-r pass because no rail rule exists for this device. These rows use a changed fit rule, so they are a sign, not a test.

## What was predictable

| Number | Predictable from | Result |
|---|---|---|
| G-R5 | F6.2.8 / F6.2.12 committed fits | exact |
| H1a leak under DS | F7.2.10 (the soft flag acts before a commit); power 1.00 | 0 of 21,670 |
| H1c | structural under K0 | 0 pp |
| H1d | F7.2.10 1.7 % | 1.57 % |
| **H1b** | power 0.93 at a 2 % soft-flag share, 0.09 at 5.8 % | share 5.5 %; ratio 1.127, upper 1.187 (**fail**) |
| **G-S5 on C10** | not modelled in the prereg | T1 13.0 %, lower bound 9.95 % (**new information**) |
| **NS7 at 2,048 Hz under D10** | F6.2.10 on GRABMyo: 0 calls, but with X_G on 28 channels (another stack); the smoke stand-ins (3 slots, this stack) called 3 of 3 | 75.6 % called (**new information** for this stack) |
| P_w accuracy on later sessions | not known | mean 67.3 % (**new information**) |

## What the results mean

| Question | Result in this replay |
|---|---|
| Does the frozen DS stack keep its lines on 20 fresh EMG people? | No. G-S5 fails for C10 at T1, and H1b fails (ratio upper 1.187). |
| Does DS still close the tier-A no-signal leak? | Yes: 0 of 21,670 at 2,048 Hz, and 0 at 512 and 204.8 Hz. |
| Does DS keep RA-E2E low? | Yes: 0 of 640 (upper 0.57 %), but not read (G-S5). |
| Does the ≥ 1 kHz shuffle advantage replicate? | Not for this card's stack ("does not replicate"; NS7 75.6 % called at 2,048 Hz under D10). This is not a test of the F6.2.10 stack. |
| What is the main failure? | λ calibrated on session-1 slots does not control C10 at T1 on sessions 2–3 (13 % against 5 %). Candidate causes: in-sample optimism, the decoder / channel change, session shift; not separated here. |
| What is left open? | A calibration that survives session shift; NS15 and NS16 leaks (28 % and 33 %); per-person P_w accuracy (34–98 %). |

> **Our take:** The leak line (H1a) and the false-veto line (H1d) carried over to fresh people. The calibration did not. With a personal decoder fit on session 1, λ calibrated on session-1 slots did not control the wrong-call rate on later sessions. Candidate causes: in-sample optimism (the same session-1 runs fit P_w and give the λ slots), the decoder and channel change, and session shift ([conformal covariate shift](../sources/conformal-covariate-shift.md)). The F7.2.10 drift precedent (C10 T1 3.84 % at day 29 with X_G) argues against session shift alone, but this card measured nothing that separates the three. A session-1 held-out check (calibrate λ on session-1 slots not used to fit P_w) is the cheap next test, before more no-signal work. This is 20 people on one device type, decimated rate rows, reused ErrP epochs, and stated confirm models. It does not show any live-use property.

## Deviations

Recorded, dated, in `freeze.json`:
- **A1 (amendment, 2026-12-24, before any Flow `.dat` read).** τ_off from the 108-trial Kg set with a two-fold cross-fit (see above). Approved by the orchestrator as a technical amendment.
- **N1 (process note, pre-run).** Smoke runs on reused and synthetic data (Flow `.hea` text only), phase-2 choices (rate mapping, window 6 blocks, seeds, Ozdemir rules, the exit-7 stop), the smoke-printed values (not used for any choice), and the pre-run review fixes.
- **N2 (run record).** One run, 816 s, exit 0, peak RAM 0.79 GB. The H1a input count is 21,670 (393 of 2,560 active slots were rest-gate no-calls), not the estimate of about 23,800; the pass rule is unchanged. Claims released after the run. The post-review fixes changed only wording and records (the run used the code of commit 4edeff8f; every script hash still equals its run-start value; only `freeze.json` changed after the run, see N2).

## Limits

- 20 people, one device type, wrist ring only. Sessions 2–3 are pooled.
- The ErrP side is reused (Iwane 2023). The no-signal kinds are synthetic transforms.
- The rate rows use decimated signal, not native low-rate recordings.
- The 5 replicates share the 20 people; each test trial appears in about 2.3 replicates.
- K0 refuses every no-signal confirm by construction. K2 is a stated model.
- The Ozdemir rows use a changed fit rule and no labels.

## Related

- [Prereg](../../experiments/2026-12-28-firewall-fresh-emg/prereg.md), [experiment README](../../experiments/2026-12-28-firewall-fresh-emg/README.md)
- [Soft no-signal flag results](firewall-soft-nosignal-results.md), [Kueper results](firewall-kueper-results.md), [real-intent replay results](firewall-real-intent-results.md), [EMG no-signal gate results](firewall-emg-nosignal-results.md)
- [Fresh EMG datasets survey](fresh-emg-datasets-survey.md), [GRABMyo](../entities/grabmyo.md), [Ozdemir 2022](../entities/ozdemir-semg-2022.md), [EMG-EPN-107](../entities/emg-epn-107.md)
- [Firewall roadmap](firewall-science-roadmap.md), [replay harness](firewall-replay-harness.md)
