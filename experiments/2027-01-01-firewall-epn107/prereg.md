> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.16: the frozen within-session firewall stack on 107 fresh EMG-EPN-107 people (pre-registration)

**FROZEN 2026-12-24.** `freeze.json` holds the SHA-256 of this file, of `power.py`, `results/power.json`, `results/structure.json` and the `structure/` scripts, of every reused file (preregs, freeze files, results files, operating points, entity pages), of the RAR and of the manifest of the 107 extracted `.mat` files. No phase-2 code exists. **No EMG value, label value or ground-truth value of EMG-EPN-107 was read.** The only read was the structure listing of §0.3. Roadmap: [F7.2.16](../../wiki/questions/firewall-science-roadmap.md#f72-main-replay).

## 0. Scope and exposure

| Item | Statement |
|---|---|
| Why this card | Every within-session firewall line so far used reused EMG people. The clean condition of F7.2.10 used EMG-EPN-612 people that F6.2.8 had already scored. F7.2.12 tested fresh people, but on the same wrist device as GRABMyo and across sessions. EMG-EPN-107 gives 107 people that no card has scored, on the Myo (the F6.2.8 clean device) and on a new armband (G-Force Pro). |
| Goal | Test the **frozen within-session stack** on fresh people. The stack is: the frozen EMG-EPN-612 decoder branch of F6.2.8 (prior X, personal recipe P, T_P, τ_R,P, z_hi,P, λ_p), the F6.2.10 rail rule and plausibility gate, and the F6.2.12 M3b and C4 soft flags with τ_off. Calls are routed by the F7.2.10 arms in the F7.2.9 / F7.2.10 replay frame. The personal decoder recipe is the one F7.2.12 used for P_w (F6.2.8 §4.4). Here it sits on the frozen Myo prior X, so no channel or rate mapping is needed for Myo people. |
| What it cannot test | **The session shift.** EMG-EPN-107 has one session per person. So this card tests within-session generalisation to new people only. F7.2.12, F7.2.13 and F7.2.15 showed that the session shift is the main source of excess T1 risk. Nothing here speaks to that. |
| Calibration rule | F7.2.13 showed in-sample optimism of λ. So the **primary** λ is a cross-fit (R1-style, §4.2): the calibration items are decoded by a personal model that did not see them. The F7.2.12 in-sample rule (P0) is a report row. |
| Not in this card | Any change to the decoder recipe, the flags, the soft rule or the arms. No refit of X, of the floors, of τ_off or of the gate. No agent arms. No ErrP change: the error side is Iwane 2023, reused. |
| Where the code goes | All phase-2 code goes into this folder (`e7_*.py`, `run.py`, synthetic tests). The F6.2.8 (`ei_*`), F6.2.10 (`eg_*`), F6.2.12 (`ns_*`), F7.2.9 (`rt_*`) and F7.2.10 (`sn_*`) modules are imported by path, read only, hash-pinned. Phase 2 adds only an EMG-EPN-107 `.mat` reader (`userData.training`, the label decoder of `structure/meta.py`) and the G-Force resampler of §3. |

### 0.1 Fresh or reused

| Set | Read before? | Status here | Lines |
|---|---|---|---|
| **EMG-EPN-107 Myo** people (38: 19 training group, 19 testing group), 200 Hz, 8 channels | structure listing only (§0.3) | **fresh** EMG people, same device type as the frozen prior | **H1, H2** |
| **EMG-EPN-107 G-Force** people (69: 35 + 34), 500 Hz, 8 channels | structure listing only | **fresh** EMG people, **new device** | **H3** |
| EMG-EPN-612 (T, K people) | yes (F6.2.8–F7.2.10) | reused, **frozen operating points only** (prior X, T_P, τ_R,P, z_hi,P, λ_p, gate, floors, τ_off). No refit, no new read | none |
| Iwane 2023 ErrP epochs (16 people) | yes | reused | all lines |

**Person overlap.** EMG-EPN-107 and EMG-EPN-612 come from the same lab. The [entity page](../../wiki/entities/emg-epn-107.md) rates the people as "probably disjoint, low to medium confidence". If some people took part in both, the prior X has seen them. That would make the test optimistic. It is a stated limit (§13); it cannot be checked (no shared person ID).

**Label.** H1–H3 use fresh EMG signal from fresh people and reused ErrP epochs. They are labelled **fresh**. Parts that depend mostly on the ErrP side (false vetoes) are labelled *reuse-driven* and are report rows.

### 0.2 Seen before this prereg

- All results pages and committed `summary.json` files of F6.2.7–F6.2.12 and F7.2.1–F7.2.15. In particular:
  - F7.2.10 clean (EMG-EPN-612, P, in-sample λ, within session): C10 T1 2.89 % [2.03, 3.85] % (23 / 796); DS T1 1.51 % (12 / 796); M3 ratio DS / C10 1.055 (upper 1.074); NSU 0 of 25,600; lost DS − D10 0 pp.
  - F7.2.13 W (GRABMyoFlow, cross-fit λ, held-out run of the same session): 1.96 % [0.76, 3.41] % (10 / 511).
  - F7.2.15: P0 and R1 fail G-S5 across sessions; R2(k=1) passes only by confirming every T1 call.
- The output of `power.py` (§10).

### 0.3 What was read before the freeze (structure only)

| Item | Read | Not read |
|---|---|---|
| RAR | `7z t` pass; `7z x … -x!*.png -r` to `<bci-data>/raw/emg-epn-107/extracted/` (107 `.mat`, **0 `.png`** after extraction); SHA-256 of each `.mat` (local manifest, pinned) | no `photo.png` extracted, opened or copied |
| `userData.mat` (all 107) | field names, types, shapes, dtypes; `deviceInfo.DeviceType`, `deviceInfo.emgSamplingRate`; `userGroup`; `extraInfo` repetition counts and times; per-repetition presence of `groundTruth`; `gestureName` category per repetition (decoded from the MATLAB class workspace) to count labels per class; EMG array shapes | **no EMG value** in any computation; no `groundTruth` or `groundTruthIndex` value; no IMU value; **never `userInfo`**, `deviceInfo.deviceName`, `extraInfo.date` or `extraInfo.softwareVersion` |

Scripts: `structure/*.py` (run with `python -I` from outside the data folders); hashes in `freeze.json`. One probe script (`cats.py`, a word count over the class workspace) is retired and not kept; `results/structure.json` does not use it. Counts: `results/structure.json` (aggregates only, no per-person row). Facts:
- 107 files: 54 training group, 53 testing group. 38 Myo (200 Hz), 69 G-Force (500 Hz). 8 EMG channels, float64, in every repetition.
- `training` part, all 107 people: 15 repetitions of each of 12 classes, in blocks of 15, order relax, waveIn, waveOut, fist, open, pinch, up, down, left, right, forward, backward. `groundTruth` on the 165 gesture repetitions.
- `testing` part: all labelled for the training group; for the testing group only the 15 relax repetitions are labelled (165 hidden).
- Repetition time 5 s, except 2 Myo people with 3 s. Lengths: Myo 592–1,052 samples, G-Force 2,256–5,120 samples.

## 1. Decisions in one table

| Decision | Choice |
|---|---|
| Ruled sets | Myo people (38; H1, H2) and G-Force people (69; H3), each on its own |
| Part read | the run reads the `training` part only (labelled for all 107). The run does not read the `testing` part: its labels are hidden for half the people. The structure survey (§0.3) read of the `testing` part only its shapes, its label counts and whether `groundTruth` is present |
| Vocabulary | rest (relax = the EMG-EPN-612 `noGesture`, class 0) + the 5 EMG-EPN-612 gestures, mapped by name to the prior's classes 1–5 (fist, waveIn, waveOut, open, pinch). up, down, left, right, forward and backward are not used |
| Menus | `gen("e7_menu", M, (d, j)).choice(5, 4, replace=False)` on the gesture order fist, waveIn, waveOut, open, pinch (the F6.2.8 order); d = 0 Myo, 1 G-Force; j = the person's index in sorted (group, folder) order |
| Decoder | **P** on the frozen EMG-EPN-612 prior X (F6.2.8 §4.4), fit on the person's own calibration repetitions (§4.1) |
| G-Force signal | resampled 500 → 200 Hz (§3), then the same frozen 200 Hz stack |
| λ (primary) | **cross-fit (CF)**, 5 folds, R1-style (§4.2). P0 (in-sample) is a report row |
| Input stack | F6.2.10 rail rule (rail by G-E2) and plausibility gate; F6.2.12 M3b and C4 soft flags; τ_off; all frozen EMG-EPN-612 values |
| Firewall | arms A, C10, D10, DH, DS (F7.2.10 §4). K0 primary, K2 report |
| ErrP | Iwane 2023, reused; F7.2.9 sampler, traces and reserve rule unchanged |
| Lines | H1 (Myo, all five parts), H2 (Myo, safety parts), H3 (G-Force, all five parts); Holm at 0.05 |

## 2. Inputs, masters and seeds

| Item | Value |
|---|---|
| Masters | card master **M = 2027010100**; replicates **q0 … q4 = 2027010101 … 2027010105**; spares 2027010106 … 2027010109 (in order, only by a dated amendment). `git grep` on 2026-12-24 finds no use of any 20270101xx value and no `e7_` purpose |
| New purposes | `e7_menu`, `e7_pick` (16 people of a set per replicate, key (d, r)), `e7_ns` (no-signal inputs, key (d, kind_index, r, v)), `e7_boot` (ErrP-person bootstrap, key (d,)), `e7_boot_emg` (EMG-person bootstrap, key (d,)), `e7_boot_report` (report rows, key (d, row_index)), `e7_pow` (power) |
| Reused purposes | the F7.2.9 builder purposes, unchanged, with these masters |
| Seed rule | `gen(purpose, master, key)` of the [pairing prereg §4.2](../2026-12-23-firewall-replay-pairing/prereg.md#42-seeds) |
| Frozen constants | q 0.5 % (M3b), the M3b feature set, the C4 rule, α_R 0.01, λ_p, T_P, τ_R,P, z_hi,P, τ_off, the F7.2.9 λ rules (CRC α_T0 0.10, α_T1 0.05; λ_e OP-1), c = 3.0, K0 / K2 |

## 3. Signal and the frozen recipe

| Step | Myo people | G-Force people |
|---|---|---|
| Channels | 8, as stored | 8, as stored (the montage differs from Myo; channel order as stored) |
| Rate | 200 Hz, native | **500 → 200 Hz**: `scipy.signal.resample_poly(x, 2, 5, axis=0)` on the whole repetition, before the filter |
| Filter, window, features | F6.2.8 EMG-EPN-612 branch: 4th-order Butterworth high-pass 10 Hz, notch 60 Hz (Q 30), causal; 300 ms = 60 samples, step 10; log RMS, log MAV, log WL per channel (24 features) | same, after resampling |
| Baseline | relax repetitions 1–2 of the `training` part, b_c = median window RMS | same |
| Rail (saturation flag, NS3, NS8, NS9, NS-r) | **G-E2**: if every sample of the person's baseline and calibration repetitions has \|x\| ≤ 1, rail = 1.0 (the stored Myo scale); if all are integers in [−128, 127], rail = 127 (as EMG-EPN-612); otherwise stop for an amendment. NS5q / NS6q round to the integer grid of that scale (x · 128 rounded, clipped at ±127, divided by 128 when rail = 1.0) | same rule, on the resampled signal |
| Trial decision, flags | F6.2.8 §4.3 and §5 under P (T_P, τ_R,P, z_hi,P), unchanged | same |

On G-Force, every frozen value comes from Myo people. So H3 tests the stack on a new device without any refit. A fail of H3 then reads "the frozen Myo operating points do not carry to G-Force", not "the firewall rule fails".

## 4. Repetitions, calibration and folds

### 4.1 Repetitions per person (`training` part, stored order; fixed before any read)

| Use | relax | each of the 5 gestures |
|---|---|---|
| Baseline | repetitions 1–2 | — |
| Calibration (P fit and λ calibration slots) | repetitions 3–7 | repetitions 1–5 |
| Gap (not scored) | — | repetitions 6–7 |
| **Test** | repetitions 8–15 (8) | repetitions 8–15 (8 per menu gesture: 32 active) |

- The fifth (non-menu) gesture enters the P fit only. Its test repetitions are not scored.
- The test is later in time than the calibration, inside the same session. It is a within-session split, a few minutes apart.

### 4.2 λ calibration: cross-fit (primary, CF) and in-sample (report, P0)

- **Folds.** Fold f = 1 … 5 holds gesture repetition f of each of the 5 gestures and relax repetition f + 2.
- **CF.** For each fold f, P_−f is the P recipe fit on the other 4 folds (same baseline, same prior X, same λ_p). The fold-f repetitions are decoded by P_−f. The 5 decoded folds form the calibration set. λ is fit on it by the F7.2.9 rule. The test is decoded by the full P (all 5 folds), and that λ is applied.
- **P0 (report).** The calibration set is decoded by the full P (in-sample), as F7.2.12. Same slots, same λ rule.
- **Calibration slots.** Per v, shape (5, 20): 5 tasks × (4 active + 1 no-action), from the calibration repetitions of the 4 menu gestures and relax. Key (v,), suffix `_cal`. CF and P0 use the same draws; only the scores differ.
- **Rule G-F.** No test repetition, gap repetition or no-signal input informs any fit, flag, floor or λ. Each P_−f excludes fold f (checked by code).

## 5. Virtual subjects, slots, traces

- As F7.2.9 §3–§4 and F7.2.10 §3, with the clean slot plan: 8 tasks × (4 active + 1 no-action) = **40 slots per v** (shape (8, 32)), 16 v per replicate, 5 replicates, per set.
- Each replicate picks 16 people of the set: `gen("e7_pick", M, (d, r)).choice(n_d, 16, replace=False)`. They are paired with the 16 Iwane people by the F7.2.9 pairing rule.
- Test pool per person: 32 active (8 per menu gesture) and 8 rest. A v draws all of them, without replacement.
- **Replicate caveat.** The 5 replicates share the people: each Myo person appears in about 2.1 replicates, and each G-Force person in about 1.2.

## 6. No-signal inputs

As F7.2.10 §5. Every called active test slot (D10 call set) gets one input per kind:
- **tier A (ruled):** NS1–NS9 and NS-r (F6.2.11 §7.4);
- tier B (report): NS11, NS12;
- adversarial (report): NS13–NS16, NS5q, NS6q (F6.2.11 §7.5).

The draw is `gen("e7_ns", M, (d, kind_index, r, v))`, one per slot in k order. The inputs are built at 200 Hz (G-Force: after resampling), with the rail of G-E2 and a block length of 250 ms (50 samples). Every call on an input is wrong; under K0 every confirm is refused.

## 7. Gates (all must pass before a line is read)

| Gate | Rule |
|---|---|
| G-S6 | script and module hashes at run start; every pin equals `freeze.json`; the RAR SHA-256 and the 107 `.mat` SHA-256 equal the pinned manifest |
| G-E | the structure counts of §0.3 hold (107 files; device and rate per set; 15 labelled repetitions per class in the `training` part; 8 channels). No `photo.png` exists under `extracted/`. The reader opens only `userData.training`, `userData.deviceInfo.DeviceType`, `userData.deviceInfo.emgSamplingRate`, `userData.userGroup` and the class workspace for `gestureName` (code check) |
| G-E2 | the rail rule of §3 decides for every person, or the run stops |
| **G-R9** | reproduction before any EMG-EPN-107 value is read: the frozen F7.2.10 clean layers are rebuilt from the cached F6.2.8 scored sets with the F7.2.10 masters, and C10 T1 = 23 / 796 and DS T1 = 12 / 796 are reproduced exactly. A miss stops the run |
| G-F | §4.2 |
| G-OP | P, every P_−f, the CF and P0 λ per cell, and the flag inputs are written to `results/operating_points.json` and hashed before any test repetition is decoded |
| G-I | a refit with all test slots removed is byte-equal; the flag and λ hashes at G-OP are equal after the no-signal pass |
| G-NC, G-S4, G-SF | as F7.2.10 (arms A, C10, D10, DH, DS) |
| G-N | per set, T1 test slots ≥ 300; otherwise the set's S5 parts do not pass |

## 8. Lines

Estimand: R_t = unattended wrong commits at tier t / all test slots at tier t (the G-S5 estimand of F7.2.10, as F7.2.13 A1). "Upper" is the larger of the ErrP-person (16) and the EMG-person (38 or 69) cluster bootstrap 97.5 % percentiles, 10,000 reps. A part passes when its upper is at or below its line. The p of a part is the larger of its two bootstrap p values (F7.2.15 form).

### 8.1 Parts (per set, CF, K0)

| Part | Rule |
|---|---|
| S5_C10 | C10, T1: R_T1 upper ≤ **5 %** |
| S5_DS | DS, T1: R_T1 upper ≤ **5 %** |
| H·a (leak) | NSU of DS, pooled tier-A kinds: upper ≤ **0.1 %** (R-CI: also the Clopper–Pearson upper on all inputs; p = max(bootstrap p, 2 · binom.cdf(k, n, 0.001))) |
| H·b (M3) | M3 ratio DS / C10: upper ≤ **1.10** |
| H·c (lost) | (L(DS) − L(D10)) / active: upper ≤ **+0.5 pp** |

### 8.2 Hypotheses and Holm

| Id | Set | Rule (intersection–union) | Label |
|---|---|---|---|
| **H1** | Myo (38) | all five parts pass | fresh |
| **H2** | Myo (38) | S5_C10, S5_DS and the leak part pass | fresh |
| **H3** | G-Force (69) | all five parts pass | fresh, new device |

Holm over H1–H3 at α 0.05: the smallest p at 0.0167, then 0.025, then 0.05. A non-rejection is "not shown", never "absent".

### 8.3 Report rows (no verdict)

1. **P0 (in-sample λ)** on both sets, all five parts, and the contrast Δ_O = R_T1(P0) − R_T1(CF) for C10 and DS (the within-session optimism on fresh people).
2. T0 rows (α_T0 10 %) for C10 and DS.
3. Cost row: T1 called / confirmed (C10, DS), confirms per 100 slots, λ_T1 feasibility per cell (CF and P0).
4. Per group (training group, testing group) rows of the five parts; the 2 people with 3 s repetitions counted.
5. False vetoes (M4, reuse-driven), RA-E2E, tier-B and adversarial kinds per arm, K2, DH vs DS, per-person accuracy of P (M-ACC) and the spurious-call rate on rest test repetitions.

### 8.4 Hold-out

No choice in this card is made on EMG-EPN-107 data: every value is frozen or pre-stated. If a change needs a data-based choice, it must be a dated amendment written before the change. The choice may then use only the **training-group** people of that set, and the affected line is then read only on the **testing-group** people (Myo 19, G-Force 34).

## 9. Confidence intervals

- Percentile, two-sided 95 %, paired over arms. Ratios and rates are ratios of sums inside each rep.
- Ruled lines: 10,000 reps, `gen("e7_boot", M, (d,))` (ErrP person, 16) and `gen("e7_boot_emg", M, (d,))` (EMG person). A rep brings every slot and no-signal input of the persons drawn, in all 5 replicates.
- Report rows: 2,000 reps, `gen("e7_boot_report", M, (d, row_index))`.

## 10. Power (before the freeze; `power.py`, `results/power.json`)

From committed aggregates only (F7.2.10, F7.2.12 and F7.2.13 `summary.json`) and `results/structure.json`. SE model for R_T1: the F7.2.13 W row (cross-fit, within session, EMG-person bootstrap, 20 clusters, 511 slots), scaled by √(r / 0.0196), √(20 / c) and √(511 / 768). Expected T1 test slots per set: 768. Expected called T1 calibration items per CF cell: 72 (feasible; the CRC needs about 19).

| Part | Model | Myo (c = 38), level 0.05 / 0.0167 | G-Force (c = 69) |
|---|---|---|---|
| S5 (one arm) | true R_T1 1.96 % (F7.2.13 W) | 1.00 / 1.00 | 1.00 / 1.00 |
| | 2.89 % (F7.2.10 clean, in-sample) | 0.99 / 0.98 | 1.00 / 1.00 |
| | 3.5 % | 0.80 / 0.66 | 0.97 / 0.92 |
| | 4.0 % | 0.42 / 0.26 | 0.66 / 0.49 |
| M3 ratio (SE: F7.2.12 EMG-person bootstrap, scaled) | 1.031 | 0.95 / 0.89 | 1.00 / 0.99 |
| | 1.055 (F7.2.10 clean) | **0.66 / 0.49** | 0.89 / 0.78 |
| | 1.072 | 0.31 / 0.18 | 0.51 / 0.34 |
| | 1.090 | 0.08 / 0.03 | 0.11 / 0.05 |
| Leak (25,600 tier-A inputs; pass iff k ≤ 17) | no tier-A leak (F7.2.10 clean: 0) | 1.00 | 1.00 |
| H2 composite (S5_C10, S5_DS; DS rate = 0.52 × C10) | R_T1 1.96 % / 2.89 % | 1.00 / 0.99 | 1.00 / 1.00 |
| H1 composite | R_T1 1.96 %, ratio 1.031 / 1.055 / 1.090 | 0.95 / 0.66 / 0.08 | 1.00 / 0.89 / 0.11 |

Pre-stated consequences:
1. **H2 is well powered** if the within-session cross-fit behaves as F7.2.13 W or F7.2.10 clean. A fail of H2 on Myo would mean that the within-session result does not carry to fresh people on the same device.
2. **H1 and H3 are limited by the M3 ratio.** The EMG-person spread of the ratio (from F7.2.12) is large. At the F7.2.10 clean ratio (1.055), Myo H1 power is 0.66 at 0.05 and 0.49 at Holm's first step. A fail of the M3 part reads "the confirm budget is not shown", not "the safety fails".
3. The leak and lost-action parts are close to structural under K0.
4. The independence of the parts in the composite is an approximation. The power is a guide, not a promise.

## 11. Runtime and stop rule (CPU only, one thread)

| Step | Estimate |
|---|---|
| G-S6, G-E, G-R9 | about 10 min |
| Read and features: 107 people × 80 repetitions (G-Force resampled) | about 10 min |
| P and 5 P_−f per person, λ, operating points | about 10 min |
| Traces, arms, no-signal inputs (16 kinds × about 2,600 called slots × 2 sets) | about 30 min |
| Scoring (two bootstraps, 10,000 reps) and report rows | about 20 min |
| **Total** | **about 1.5 h** |

- Environment: `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `.venv/Scripts/python.exe -I`, never uv.
- Claim: a CPU claim via `tools/session/claims.py`, chained `claim && run` (owner claude, 1 thread, 4 h, RAM max(2 GB, smoke peak + 0.5 GB)).
- The stop rule is 3 h: nothing partial is scored. Per-stage pickles are the checkpoints.

## 12. Outputs, logging and privacy

- Write-once: `results/summary.json`, `results/operating_points.json`, `results/run.log` (a rerun writes `_<n>`).
- Aggregates only: counts, rates, bounds and booleans. No person, folder number, repetition reference or per-person row in any committed file. A privacy key check (the F7.2.15 rule, with a synthetic full-summary test) stops the run otherwise.
- Never extract, open or copy a `photo.png`. Never read `userInfo`, `deviceInfo.deviceName`, `extraInfo.date` or `extraInfo.softwareVersion`. The run never reads the `testing` part (the structure survey read only its shapes, its label counts and whether `groundTruth` is present). Never copy person metadata.
- Local derived files: `<bci-data>/derived/2027-01-01-firewall-epn107/` only.

## 13. Limits stated before the run

- **One session per person: no session shift is tested.** The test is later in the same session (a few minutes).
- The ErrP side is reused (Iwane 2023, 16 people).
- Possible person overlap with EMG-EPN-612, where the frozen prior was trained (low to medium confidence that the people are disjoint).
- 38 Myo people; the 5 replicates share them.
- G-Force is resampled to 200 Hz and uses Myo operating points; its montage differs.
- 5 of the 11 gestures are used.
- The rail scale is decided by G-E2 from the stored value range, not from a stated ADC range.

## 14. Not changed after the freeze

Sets and roles, repetitions and folds, the resampling, the rail rule, fits and their data, arms, soft rule, no-signal kinds and draws, masters and purposes, gates, H-lines and pass lines, the Holm family, CI rules and the hold-out rule. A change needs a dated amendment in `freeze.json` before the change takes effect.
