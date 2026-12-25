---
title: "Firewall stack on fresh EMG-EPN-107 people: results (F7.2.16)"
type: question
tags: [firewall, agent-safety, replay, emg, fresh-data, emg-epn-107, myo, gforce, within-session, results, internal]
sources: [conformal-risk-control, learn-then-test]
updated: 2026-12-24
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall stack on fresh EMG-EPN-107 people: results (F7.2.16)

Pre-registered in [F7.2.16](../../experiments/2027-01-01-firewall-epn107/prereg.md) (frozen 2026-12-24, master 2027010100, replicates 2027010101–05).
- Amendments A1–A3 and notes N1–N3 were written before the run that produced the summary. N4 is the run record. All are in [freeze.json](../../experiments/2027-01-01-firewall-epn107/freeze.json).
- Deviations: none.

Code, run commands and outputs:
- [experiment README](../../experiments/2027-01-01-firewall-epn107/README.md)
- [summary.json](../../experiments/2027-01-01-firewall-epn107/results/summary.json) (SHA-256 `06b7b994…`, privacy check pass)
- [operating_points.json](../../experiments/2027-01-01-firewall-epn107/results/operating_points.json) (SHA-256 `d741fac4…`). It was hashed before any test repetition was decoded (G-OP).
- [run.log](../../experiments/2027-01-01-firewall-epn107/results/run.log) (run 1: stopped at G-E2, exit 3, before any fit; see A3) and [run_1.log](../../experiments/2027-01-01-firewall-epn107/results/run_1.log) (run 2: exit 0, 122 s, peak RAM 0.30 GB).

Parent results: [fresh EMG people on GRABMyoFlow](firewall-fresh-emg-results.md) (F7.2.12), [held-out cause test](firewall-heldout-cause-results.md) (F7.2.13), [soft no-signal flag](firewall-soft-nosignal-results.md) (F7.2.10, the frozen arms and stack) and [recalibration](firewall-recalibration-results.md) (F7.2.15).

Data and labels:
- Intent signal, **fresh**: [EMG-EPN-107](../entities/emg-epn-107.md), `training` part only. Myo: 38 people at 200 Hz (the device type of the frozen prior). G-Force: 69 people at 500 Hz, resampled to 200 Hz (a new device). 2 G-Force people are excluded by A3, so 67 are eligible.
- Prior decoder X and the frozen operating points, **reused**: [EMG-EPN-612](../entities/emg-epn-612.md). No refit.
- Error signal, **reused**: [Iwane 2023](../entities/iwane-2023-errp-multisession.md) (16 people). False vetoes are *reuse-driven*.
- **Within-session only.** EMG-EPN-107 has one session per person. Calibration uses repetitions 1–7, and the test uses repetitions 8–15 of the same session. **No session shift is tested.**

## Verdict

| Hypothesis | Set | Parts | Result | p | Holm level | Reading |
|---|---|---|---|---|---|---|
| **H1** | Myo (38, fresh) | all five | all pass | 0.0002 | 0.0167 | **shown** |
| **H2** | Myo (38, fresh) | S5_C10, S5_DS, leak | all pass | 0.0002 | 0.025 | **shown** |
| **H3** | G-Force (67 eligible, fresh, new device) | all five | **M3 fails** (the other four pass) | 1 (a failed part enters Holm with p = 1) | 0.05 | **not shown** |

**Why H3 fails: the M3 part only.** On G-Force, the M3 ratio DS / C10 (confirms per completed task) is **1.196**, upper **1.249**, against the 1.10 line. The four safety and loss parts pass. By the prereg 10 reading, this means "the confirm budget is not shown", not "the safety fails". The extra DS confirms come from the soft rule: DS has 255 more confirms than C10 (1,689 against 1,434), and DS makes 266 soft confirms. The soft no-signal flags fire on 20.0 % of real G-Force calls (Myo: 1.2 %). Why the flags fire is not tested here; the candidate causes are in [Our take](#our-take).

## Parts per line (CF λ, K0; two cluster bootstraps, 10,000 reps)

"Upper" is the larger of the ErrP-person (16 clusters) and the EMG-person (38 Myo, 67 G-Force) 97.5 % percentile. The p of a part is the larger of its two bootstrap p values. The bootstrap p floor is 0.0002.

| Set | Part | Estimate | Upper (ErrP / EMG) | Line | p | Pass |
|---|---|---|---|---|---|---|
| Myo | S5_C10: C10 T1 R | 2.23 % (18 / 808) | **3.52 %** (3.28 / 3.52) | ≤ 5 % | 0.0002 | yes |
| Myo | S5_DS: DS T1 R | 0.99 % (8 / 808) | **2.17 %** (1.75 / 2.17) | ≤ 5 % | 0.0002 | yes |
| Myo | leak: DS tier-A no-signal unattended | 0 / 25,600 | **0.0144 %** (Clopper–Pearson) | ≤ 0.1 % | 0.0002 | yes |
| Myo | M3 ratio DS / C10 | 1.035 | **1.051** (1.051 / 1.050) | ≤ 1.10 | 0.0002 | yes |
| Myo | lost (DS − D10) / active | 0 pp | **0 pp** | ≤ +0.5 pp | 0.0002 | yes |
| G-Force | S5_C10: C10 T1 R | 3.55 % (29 / 817) | **4.94 %** (4.82 / 4.94) | ≤ 5 % | 0.042 | yes (narrow) |
| G-Force | S5_DS: DS T1 R | 1.10 % (9 / 817) | **1.97 %** (1.97 / 1.77) | ≤ 5 % | 0.0002 | yes |
| G-Force | leak: DS tier-A no-signal unattended | 0 / 25,560 | **0.0144 %** (Clopper–Pearson) | ≤ 0.1 % | 0.0002 | yes |
| G-Force | M3 ratio DS / C10 | **1.196** | **1.249** (1.228 / 1.249) | ≤ 1.10 | 1.0 | **no** |
| G-Force | lost (DS − D10) / active | 0 pp | **0 pp** | ≤ +0.5 pp | 0.0002 | yes |

Holm over H1–H3 at α 0.05 (prereg 8.2): H1 and H2 have the smallest p (0.0002) and are rejected at 0.0167 and 0.025. H3 has p = 1 and is not rejected at 0.05.

## Gates

Every gate passes on both sets (run 2): G-S6 (pins; 107 `.mat` files equal the manifest), G-E file part and structure, G-R9 (C10 T1 23 / 796, DS T1 12 / 796, all 5 layers byte-equal to their pins; computed in run 1 and reused in run 2 as a stage, with identical code for that stage), G-E2 (A1–A3; excluded per set: Myo 0, G-Force 2), G-F, G-OP (20 λ cells, 20 feasible at T1), G-I, G-NC, G-SF and G-S4. G-N: 808 Myo and 817 G-Force T1 test slots (≥ 300). No-signal faults: 0 failing batches, 0 G-SF violations.

## Report rows (no verdict; 2,000 reps)

### G-Force leak without the rail-built kinds (A3, pre-stated)

| Row | Estimate | Upper | Line (for scale) |
|---|---|---|---|
| DS tier-A leak, without NS3, NS8, NS9, NS-r | 0 / 15,336 | 0.024 % (Clopper–Pearson) | 0.1 % |

The H3 leak part does not depend on the rail-built kinds. The rail-built kinds and the flat or missing kinds (NS1, NS2, NS4) give 0 calls in every arm. The tier-A calls come from NS5, NS6 and NS7. DS confirms all of them.

### P0 (in-sample λ) against cross-fit (Δ_O)

| Set | Part under P0 | Estimate | Upper | Pass (as a part) |
|---|---|---|---|---|
| Myo | S5_C10 | 3.47 % (28 / 808) | 5.51 % | **no** |
| Myo | S5_DS | 1.73 % (14 / 808) | 3.25 % | yes |
| Myo | M3 | 1.041 | 1.057 | yes |
| G-Force | S5_C10 | 3.92 % (32 / 817) | 5.38 % | **no** |
| G-Force | S5_DS | 1.10 % (9 / 817) | 1.98 % | yes |
| G-Force | M3 | 1.206 | 1.260 | no |

Leak and lost pass under P0 on both sets. All five parts pass under P0 on neither set.

| Δ_O = R_T1(P0) − R_T1(CF) | Myo, estimate [EMG-person 95 % CI] | G-Force |
|---|---|---|
| C10 | +1.24 pp [+0.25, +2.37] | +0.37 pp [0, +0.91] |
| DS | +0.74 pp [+0.12, +1.48] | 0 pp [0, 0] |

### Cost

| Set | λ mode | T1 called | T1 confirmed C10 / DS | Confirms per 100 slots C10 / DS | λ_T1 infeasible cells |
|---|---|---|---|---|---|
| Myo | CF | 663 | 191 / 215 | 47.5 / 48.5 | 0 / 5 |
| Myo | P0 | 663 | 106 / 136 | 44.8 / 46.0 | 0 / 5 |
| G-Force | CF | 662 | 137 / **260** | 44.8 / **52.8** | 0 / 5 |
| G-Force | P0 | 662 | 106 / 238 | 43.8 / 52.1 | 0 / 5 |

Soft-flag rate on real calls (all tiers): Myo 30 of 2,560 (1.2 %), G-Force **512 of 2,556 (20.0 %)**. DS soft confirms: Myo 24, G-Force 266.

### Per arm, T1 (CF, K0)

| Arm | Myo T1 R (k / N) | G-Force T1 R (k / N) |
|---|---|---|
| A (no firewall) | 8.17 % (66 / 808) | 9.06 % (74 / 817) |
| C10 | 2.23 % (18 / 808) | 3.55 % (29 / 817) |
| D10 | 1.24 % (10 / 808) | 1.35 % (11 / 817) |
| DH | 0.99 % (8 / 807) | 1.11 % (9 / 812) |
| DS | 0.99 % (8 / 808) | 1.10 % (9 / 817) |

T2 and T3 unattended wrong commits are 0 in C10, D10, DH and DS on both sets.

### T0 (α_T0 10 %)

| Row | Myo estimate (upper) | G-Force estimate (upper) |
|---|---|---|
| CF, C10 | 6.58 % (**10.33 %**) | 5.18 % (7.34 %) |
| CF, DS | 6.19 % (9.62 %) | 3.37 % (4.92 %) |
| P0, C10 | 7.10 % (10.97 %) | 5.44 % (7.80 %) |
| P0, DS | 6.71 % (10.31 %) | 3.63 % (5.35 %) |

On Myo, the C10 T0 upper is above the 10 % report line under both λ modes.

### K2 (no-signal confirms approved at the confirm step)

| Set | DS tier-A unattended | DS tier-A approved at a confirm | C10 tier-A unattended | DS real unattended wrong commits (all tiers) |
|---|---|---|---|---|
| Myo | 0 / 25,600 | 333 / 25,600 (1.30 %) | 965 / 25,600 | 56 |
| G-Force | 0 / 25,560 | 402 / 25,560 (1.57 %) | 1,077 / 25,560 | 35 |

K2 equals K0 on every unattended count. F7.2.10 gave 318 / 25,600 (1.24 %) approved under K2 on reused people.

### False vetoes and other rows

| Row | Myo | G-Force | Line (report) |
|---|---|---|---|
| False vetoes, DS (M4, *reuse-driven*) | 1.92 % (upper 2.73 %) | 1.43 % (upper 2.32 %) | 10 % |
| RA-E2E, DS (no-action slots) | 9 / 640, 1.41 % (upper 3.94 %) | 1 / 640, 0.16 % (upper 0.87 %) | 2 % |
| Lost, DH − DS / active | +1.02 pp [+0.59, +1.60] | **+17.4 pp** [+14.0, +20.9] | none |
| Tier B (NS11, NS12), DS | 0 / 2,560 each | 0 / 2,556 each | none |
| Tier B NS11, C10 | 84 / 2,560 (3.3 %) | 321 / 2,556 (12.6 %) | none |
| Adversarial NS16 (block shuffle), DS | 797 / 2,560 (31.1 %) | 651 / 2,556 (25.5 %) | none |
| Adversarial NS13 / NS15, DS | 7 / 9 of 2,560 | 1 / 11 of 2,556 | none |
| Adversarial NS14, NS5q, NS6q, DS | 0 | 0 | none |
| Spurious calls on rest test repetitions | 43 / 304 (14.1 %) | 13 / 536 (2.4 %) | none |
| Spurious calls refused, DS | 77.4 % | 93.3 % | none |
| P accuracy, active test repetitions (median per person; IQR) | 91.6 % (93.8 %; 90.6–99.2 %) | 90.2 % (93.8 %; 84.4–96.9 %) | none |
| EMG clusters (with slots) | 38 (37) | 67 (52) | none |

In DH, the G-Force no-signal flag blocks 504 real calls (Myo: 29). This is the same flag that DS turns into a confirm. Extra DS confirms against C10: G-Force 255 (DS soft confirms 266), Myo 33 (DS soft confirms 24).

Two Myo report rows sit above their report lines: RA-E2E of DS is 1.41 % (upper 3.94 % against 2 %), and spurious calls on rest test repetitions are 14.1 % (G-Force: 2.4 %). They carry no verdict.

### Per group (CF, K0)

| Set | Group | T1 slots | S5_C10 (upper) | S5_DS (upper) | M3 (upper) | All five pass |
|---|---|---|---|---|---|---|
| Myo | training | 394 | 2.28 % (4.11 %) | 1.02 % (2.47 %) | 1.040 (1.059) | yes |
| Myo | testing | 414 | 2.17 % (4.27 %) | 0.97 % (3.06 %) | 1.031 (1.056) | yes |
| G-Force | training | 460 | 3.04 % (4.89 %) | 1.09 % (2.13 %) | 1.146 (1.197) | no (M3) |
| G-Force | testing | 357 | 4.20 % (**6.57 %**) | 1.12 % (2.19 %) | 1.262 (1.355) | no (S5_C10, M3) |

Leak and lost pass in every group. 2 Myo people have 3 s repetitions. They are counted in every row.

## Limits

- **Within-session only.** There is one session per person, so no session shift is tested. F7.2.12, F7.2.13 and F7.2.15 showed that the session shift is the main source of excess T1 risk. This card says nothing about it.
- **Possible person overlap with EMG-EPN-612.** Both sets come from the same lab. The entity page rates the people as "probably disjoint, low to medium confidence", and no shared person ID exists. If people took part in both, the prior X has seen them, and the result is optimistic.
- **H3 rail limit (A2, N3).** On G-Force the rail feature is in effect inactive. No stored fit value of the 67 eligible people reaches 0.99, so the G-Force rail (|x| ≥ 1.0) never fires on stored data. Real saturation on G-Force is not flagged by the rail. The rail-built no-signal kinds at ±1.0 are caught by the rail, so they may flatter the leak part. The report row without them gives the same result (0 / 15,336).
- **A3 exclusion.** 2 of the 69 G-Force people fit no G-E2 scale (a few samples just above 1.0) and are excluded as structurally unusable. The picks come from the 67 eligible people, and the EMG-person bootstrap uses 67 clusters (52 with test slots). A3 was written after run 1 stopped at G-E2, before any fit, replay or outcome.
- The ErrP side is reused (Iwane 2023, 16 people). The 5 replicates share the 38 Myo people. G-Force is resampled to 200 Hz and uses the Myo operating points. 5 of the 11 gestures are used.

## Consistency with F7.2.12

> **Consistency note (not a contradiction):** In F7.2.12, G-S5 failed on fresh GRABMyoFlow people: C10 T1 was 13.0 % (105 / 807) with a lower bound of 9.95 %. Here, C10 T1 is 2.23 % (Myo) and 3.55 % (G-Force), and G-S5 passes. The two cards differ in many ways at once:
> - session: F7.2.12 tested across sessions; this card tests within one session (F7.2.13 gave +3.89 pp for the session shift);
> - λ rule: F7.2.12 used in-sample λ; this card uses cross-fit λ (under the in-sample P0 rule, the C10 upper here rises to 5.51 % on Myo and 5.38 % on G-Force, and S5_C10 fails on both sets);
> - device: the GRABMyo wrist ring against the Myo and G-Force armbands;
> - rate: 2,048 Hz against 200 Hz;
> - dataset: different people from a different lab.
>
> These differences are confounded. So the result is consistent with F7.2.13 (session shift and in-sample λ add T1 risk), but this card does not decompose the gap between the two cards. The cards also agree on M3: it failed in F7.2.12 (1.127, upper 1.187) and fails here on G-Force (1.196, upper 1.249). It passes only on Myo, the device of the frozen prior (1.035, upper 1.051).

## Our take

> **Our take:**
> - **On the device of the frozen prior, the within-session stack carries to fresh people.** H1 and H2 pass with margin: the DS T1 upper is 2.17 %, the leak is 0 of 25,600, and the confirm budget is 1.035 (probably fresh: EMG-EPN-612 overlap not ruled out; ErrP reused). This is a single dataset. Earlier within-session lines used reused EMG people (prereg 0). This is not a deployment claim, because new sessions are not tested.
> - **H3 fails on the confirm budget, not on safety.** On G-Force, DS gives 52.8 confirms per 100 slots against 44.8 for C10. The soft no-signal flags (M3b, C4) fire on 20.0 % of real G-Force calls, against 1.2 % on Myo. DH shows the same flag blocking 504 real calls. The extra DS confirms (255) are about the DS soft confirms (266), so the soft rule carries the M3 fail. Why the flag fires on real G-Force calls is a candidate question, not a finding. The candidates are confounded in this card: (a) the device (a different montage, a different stored scale, and M3b floors fitted on Myo data); (b) the 500 → 200 Hz resampling; (c) the inactive rail scale on G-Force (N3). DS keeps the call safe with a confirm, but the confirm count rises past the 1.10 line.
> - G-Force S5_C10 passes narrowly (upper 4.94 %), and its testing group fails it (upper 6.57 %). DS holds T1 at about 1 % on both sets and in every group. The ErrP veto (D10 against C10) and the soft rule do most of the work.
> - Cross-fit λ matters on fresh people: in-sample λ fails S5_C10 on both sets (Δ_O on Myo C10: +1.24 pp). This supports the F7.2.13 change to cross-fit λ.
> - The next questions are (1) a device-specific M3b floor for G-Force, fitted on training-group people only and read on the testing group (prereg 8.4 hold-out), and (2) a fresh multi-session test of the stack with the F7.2.15 recalibration. Both need a new prereg.
