---
title: "Firewall on new ErrP people (Kueper 2024): results (F7.2.11)"
type: question
tags: [firewall, agent-safety, replay, errp, transfer, kueper, emg, no-signal, confirmation, results, internal]
sources: [conformal-risk-control, learn-then-test]
updated: 2026-12-24
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall on new ErrP people (Kueper 2024): results (F7.2.11)

Pre-registered in [F7.2.11](../../experiments/2026-12-27-firewall-kueper-pairing/prereg.md) (frozen 2026-12-24, master 2026122700). There were no amendments. Process notes N1 (smoke runs, phase-2 choices, review fixes) and N2 (run record) are in `freeze.json`. Code, run commands and outputs:
- [experiment README](../../experiments/2026-12-27-firewall-kueper-pairing/README.md)
- [summary.json](../../experiments/2026-12-27-firewall-kueper-pairing/results/summary.json) (SHA-256 `a5a128ab…`)
- [operating_points.json](../../experiments/2026-12-27-firewall-kueper-pairing/results/operating_points.json) (SHA-256 `301ab802…`)
- [run.log](../../experiments/2026-12-27-firewall-kueper-pairing/results/run.log)

Parent results: [soft no-signal flag](firewall-soft-nosignal-results.md) (F7.2.10, the frozen arms and EMG stack), [pooled ErrP](firewall-pooled-errp-results.md) (F5.4.3, the X-IK detector), [real-intent replay](firewall-real-intent-results.md) (F7.2.9, the engine).

Data:
- Error signal: [Kueper 2024 orthosis ErrP](../entities/kueper-2024-orthosis-errp.md) (Zenodo 8345429, **CC BY 4.0**). 8 people, 10 main sets each, read from the F5.4.3 cache.
- Intent signal: [EMG-EPN-612](../entities/emg-epn-612.md) v2 (Zenodo 4243260, **CC BY 4.0**), R block B, decoded by the F6.2.8 personal decoder P (the F7.2.10 stack).
- Iwane twin and X-IK training: [Iwane 2023](../entities/iwane-2023-errp-multisession.md) (Zenodo 6415455, **CC BY 4.0**).

**Short answer.**
- **H1 passes.** The frozen DS firewall, with ErrP epochs from the 8 Kueper people, meets all 4 lines:
  - the confirm ratio against C10 is 1.048 [1.037, 1.064];
  - wrong costly actions (T1–T3) are lower than C10 by 0.25 pp [−0.50, −0.08];
  - false vetoes are 2.0 % [1.3, 2.8];
  - 0 of 25,590 tier-A no-signal inputs are committed without a confirm (upper 0.0144 %).
- **The H1 pass is pre-registered but fragile.** H1b (p 0.046) rests on 6 removed wrong T1 commits. The pre-stated percentile bootstrap gives upper −0.082 pp. A jackknife-t interval (8 clusters) would cross 0.
- **Holm H4 (cost transfer) passes.** The Kueper confirm cost is not larger than the Iwane cost by more than 0.05: TRc +0.001 (upper +0.021).
- **Holm H2 (D10 alone) is not shown.** All 3 parts are on the pass side at 95 %, but the H2b p (0.046) is above its Holm level (0.025).
- **Holm H3 (gain transfer) fails: not shown.** The Kueper gain is half the Iwane twin gain (−0.25 pp against −0.50 pp). TRg is +0.249 pp, upper +0.455 pp > +0.228 pp. The point estimate is above the line by less than one caught call (difference 12 − 6 = 6 calls against the 5.5 that the line allows). The CI is wide (TRr 0.50 [0.13, 1.00]), so the data fit anything from equal gain to much less. The prereg gave H3 power 0.15.
- The X-IK veto catches 6 of the 28 wrong unattended T1 calls of C10 (21 %). The Iwane twin catches 12 (43 %). The prereg expected 27 % and 41–48 %.
- **Label of every Kueper line: firewall-fresh, detector-reused.** No firewall rule has seen these 8 people, but the X-IK detector scored them before (F5.4.3–F5.4.6). **Label of every EMG line: reuse** (the F7.2.10 trials, with new pairings and new no-signal draws).
- **Scope:** 8 people; one felt-error paradigm (an orthosis moves the arm the wrong way); confirm models K0 (rules) and K2 (report).

## Pairing assumption

> **Pairing assumption (synthetic pairing).** No public dataset records, from one person, both the body signal that chose an action and that person's brain response to seeing an agent carry it out. This replay joins people from two studies into one "virtual subject", paired by a fixed seed. The intent signal comes from [EMG-EPN-612 v2 (Zenodo 4243260, CC BY 4.0), scored by the F6.2.8 personal decoder P]. The error signal comes from [Kueper 2024 (Zenodo 8345429, CC BY 4.0), scored by the X-IK detector fitted on 16 Iwane 2023 people]. We assume:
> 1. A felt orthosis error (the arm moves the wrong way for 250 ms) stands in for a wrong agent action. A correct movement at the same phase stands in for a right agent action.
> 2. The error marker (`S 96`, the moment the reversal starts) maps to "preview shown" for T2 and T3 calls and to "result shown" for T1 calls.
> 3. A wrong call gets an error epoch. A right call gets a correct epoch. The epoch is chosen by the truth key; the firewall never reads the truth key.
> 4. The intent person and the error person are different people. Their signals are independent by construction.
>
> **What this replay cannot show:**
> - whether people produce an error response to an agent preview (text, icon, recipient) at all. The Kueper error is felt in the body, not seen on a screen, which is a larger step from an agent preview than the Iwane cursor error;
> - how error rate, task load, attention or fatigue change the error response;
> - how often intent errors and missed error responses happen together in one person;
> - how real people confirm, cancel or undo; confirm and cancel come from stated models (K0, K2);
> - any safety property of live use.
>
> Results hold only under these assumptions. They compare decision rules on equal inputs. They do not measure a working brain-to-agent system.

**Exposure.** (prereg §0.1)
- The Kueper people are **firewall-fresh**: no firewall card used them, and no rule or margin was chosen on them.
- They are **detector-reused**: F5.4.3 scored all 2,400 main-set epochs with the same X-IK detector (mean per-person AUC 0.837). So the ErrP ranking of these epochs was known before the freeze.
- The EMG trials and the Iwane epochs were read by F7.2.9 and F7.2.10.

What is new: the Kueper calibration and test split (3 of 10 main sets for λ_e), the slot draws (masters 2026122701–05), the pairing map, and the no-signal draws (`sns_ns` with M 2026122700). A pass shows that the frozen firewall keeps its lines when its ErrP side moves to 8 other people with another error paradigm. It is not a test on unseen detector data.

## Setup

| Item | Value | Label |
|---|---|---|
| Traces | 5 replicates × 16 virtual subjects, clean only. 3,200 slots (2,560 active, 640 no-action), 640 tasks; 2,567 called (2,559 active, 8 spurious). One EMG layer per replicate, read by both sides (hash logged once). IC1–IC4, G-KP and the twin trace checks pass | reuse (EMG) |
| Pairing | Iwane person of v from the F7.2.9 sampler; Kueper person = `kmap[Iwane person]`, 2 Iwane people per Kueper person, so 10 v per Kueper person | — |
| ErrP pools | per (replicate, Kueper person): 3 main sets for calibration (72 correct, 18 errors), 7 for test (168 / 42). λ_e OP-1 = 99th percentile of the 72 correct calibration epochs | firewall-fresh, detector-reused |
| Detector | X-IK: one ErrPDetector (8 channels, 0–0.50 s at 512 Hz, Platt M0) fitted on all 16 Iwane people | detector-reused |
| Arms | A; C10 (no ErrP, shared by both sides); D10 (D-OP1, soft flags ignored); **DS** (D-OP1 + soft no-signal confirm); DH (hard block, report). Iwane twin: D10-I, DS-I on the same EMG layer | — |
| Short error reserves | Kueper 3 (all in q2), Iwane 0. None of them changed a leak count (0 short-reserve undos counted as leaks) | firewall-fresh |
| Spare masters | not used (`spare_used` false in all 5 replicates) | — |
| CI | Kueper-person cluster bootstrap (8 clusters; the twin is nested), percentile 95 %, paired, `gen("kp_boot", 2026122700, (0,))`, 10,000 reps; report rows 2,000 reps | — |
| Run | 158 s, one run, exit 0, peak RAM 1.56 GB, 1 thread, CPU only (prereg estimate 1.2 h) | — |

## Verdicts in the pre-registered order

H2–H4 are read only if every gate and G-S5 pass. They do.

| Step | Rule | Result | Label |
|---|---|---|---|
| 1 | **G-S6** script, module, dependency and input hashes | **pass** | — |
| 2 | **G-R6** reproduction before any new trace: (i) F7.2.10 C10 / D10 / DS counts and H1b est 1.055440 on the F7.2.10 masters; (ii) X-IK refit against `per_trial_X_IK.npz`; (iii) P refit | **pass**: (i) all 5 replicates byte-equal, counts equal; (ii) max \|Δp\| = 0, 2,400 / 480, AUC 0.8372; (iii) error 0 | reuse |
| 3 | **G-KP** builder checks and counts (8 × 10 × (6, 24)) | **pass** | firewall-fresh, detector-reused |
| 4 | **G-TW** A and C10 equal on both sides | **pass** (K0 and K2) | reuse |
| 5 | **G-OP** operating points hashed before routing | **pass** | — |
| 6 | **G-I** no test slot in any fit; λ_e recomputed from the cache rows of the calibration sets equals the fit; hashes unchanged after G-OP and around the no-signal pass | **pass** | — |
| 7 | **G-NC**, **G-S4**, **G-SF** | **pass** (0 violations) | reuse |
| 8 | **G-S5** realized unattended loss, lower bound ≤ α (T0 0.10, T1 0.05) | **pass**: C10 T0 0.021, T1 0.023; DS T0 0.018, T1 0.018 | reuse |
| 9 | **H1** DS on the Kueper side, all 4 parts (primary, α 0.05, intersection–union) | **PASS** (p 0.046, set by H1b) | firewall-fresh, detector-reused |
| 10 | **H4** cost transfer TRc ≤ +0.05 (Holm) | **PASS** (p 0.0002 ≤ 0.0167) | firewall-fresh, detector-reused |
| 10 | **H2** D10 alone meets H1a–H1c (Holm) | **not shown** (p 0.046 > 0.025; every part on the pass side at 95 %) | firewall-fresh, detector-reused |
| 10 | **H3** gain transfer TRg ≤ +0.228 pp (Holm) | **FAIL** (p 1.0; point +0.249 pp) | firewall-fresh, detector-reused |

H1 is tested alone at 0.05. H2–H4 are tested by Holm at 0.05. So the family-wise error over H1–H4 is at most 0.10.

## H1: DS with the Kueper ErrP side (clean, K0)

| Part | Line | DS (Kueper) | Pass | Known or expected before the run | Label |
|---|---|---|---|---|---|
| **H1a** M3 ratio DS / C10 | upper ≤ 1.10 | **1.048** [1.037, 1.064] | yes | expected 1.061 (power.py); F7.2.10 DS 1.055 | firewall-fresh, detector-reused |
| **H1b** Δw T1–T3, DS − C10 | upper < 0 | **−0.249 pp** [−0.498, −0.082], p 0.046 | yes | expected −0.26 pp (power 0.78) | firewall-fresh, detector-reused (**new information**) |
| **H1c** false vetoes M4 | upper ≤ 10 % | **2.0 %** [1.3, 2.8] | yes | expected 2.34 % (order statistic of 72 correct epochs) | firewall-fresh, detector-reused |
| **H1d** NSU, tier A pooled | R-CI upper ≤ 0.1 % | **0 of 25,590**; Clopper–Pearson upper **0.0144 %** | yes | F7.2.10 DS 0 of 25,600; power 1.00 | reuse (EMG side) |
| Composite | all parts, all gates, G-S5 | **PASS** | | power 0.71 | firewall-fresh, detector-reused |

Per-arm numbers on the real slots (K0; 2,560 active slots, 640 tasks):

| Arm | Side | Lost real actions | Confirms | M3 | M4 | Wrong unattended T0 / T1 | w T1–T3 | ErrP undo (wrong) | T3 post-confirm blocks | Tasks done | RA-E2E | Label |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | — | 167 | 0 | 0 | — | 28 / 42 | 6.05 % | 0 | 0 | 495 | 8 / 640 | reuse |
| C10 | both | 167 | 1,319 | 2.65 | — | 28 / 28 | 1.16 % | 0 | 0 | 498 | 4 / 640 | reuse |
| D10 | Kueper | 181 | 1,336 | 2.73 | 2.1 % | 28 / 22 | 0.91 % | 17 (6) | 14 | 489 | 4 / 640 | firewall-fresh, detector-reused |
| DH | Kueper | 231 | 1,309 | 2.92 | 2.1 % | 26 / 22 | 0.91 % | 16 (6) | 14 | 448 | 2 / 640 | firewall-fresh, detector-reused |
| **DS** | Kueper | **181** | 1,363 | 2.78 | 2.0 % | 26 / 22 | 0.91 % | 16 (6) | 14 | 491 | 2 / 640 | firewall-fresh, detector-reused |
| D10-I | Iwane twin | 175 | 1,342 | 2.73 | 1.6 % | 28 / 16 | 0.66 % | 23 (12) | 8 | 492 | 3 / 640 | reuse |
| DS-I | Iwane twin | 175 | 1,370 | 2.77 | 1.6 % | 26 / 16 | 0.66 % | 23 (12) | 8 | 494 | 1 / 640 | reuse |

- Lost actions: 166 wrong calls and 1 implausible-flag no-call in every arm, plus the T3 post-confirm ErrP blocks of right calls (Kueper 14, twin 8). DH adds 51 "no call: soft flag" losses and saves 1 wrong call, so its net cost against DS is +50 real actions.
- DS and D10 have equal w on both sides. A soft confirm at T0 / T1 does not change T1–T3 wrong commits under K0. F7.2.10 showed the same (both 0.498 %).

> **Our take:** H1 passes, but the pass is pre-registered and fragile. H1b rests on 6 removed wrong T1 commits. The pre-stated percentile bootstrap gives upper −0.082 pp; a jackknife-t interval (8 clusters) would cross 0. The cost lines (H1a, H1c) are far from their limits and close to the expected values. The leak line H1d does not depend on the ErrP side at all: the EMG soft flag sends every flagged no-signal call to a confirm before an epoch is read. So the new information is H1b: on 8 other people with a felt error, the frozen veto still lowers costly wrong actions, by about half as much as on Iwane.

## Transfer: Kueper side against the Iwane twin

Both sides use the same EMG layer, the same C10 and the same no-signal inputs. Only the ErrP epochs and λ_e differ.

| Line | Kueper | Iwane twin | Kueper − twin | Rule | Label |
|---|---|---|---|---|---|
| Δw T1–T3, DS − C10 | −0.249 pp [−0.499, −0.082] | −0.497 pp [−0.703, −0.292] | **TRg +0.249 pp** [0.000, +0.455] | H3: upper +0.455 pp > +0.228 pp → **FAIL** (not shown) | firewall-fresh, detector-reused |
| M3 ratio DS / C10 | 1.048 [1.037, 1.064] | 1.047 [1.032, 1.064] | **TRc +0.001** [−0.022, +0.021] | H4: not larger by more than 0.05 (upper +0.021) → **PASS** | firewall-fresh, detector-reused |
| TRr gain ratio Δw_K / Δw_I | | | **0.50** [0.13, 1.00] | report | firewall-fresh, detector-reused |
| HIT: C10 wrong unattended T1 calls undone by D10 | 6 / 28 (21 %) | 12 / 28 (43 %) | | report; expected 0.27 and 0.41–0.48 | firewall-fresh, detector-reused |
| VS: wrong called primaries with e ≥ λ_e | 49 / 174 (28 %) | 97 / 174 (56 %) | | report | firewall-fresh, detector-reused |
| VS: right called primaries with e ≥ λ_e | 48 / 2,393 (2.0 %) | 53 / 2,393 (2.2 %) | | report | firewall-fresh, detector-reused |
| False vetoes M4 (DS) | 2.0 % | 1.6 % | | report | firewall-fresh, detector-reused |

> **Our take:** The cost transfers. The gain does not fully transfer. The false-veto rate on the Kueper test sets (2.0 %) is close to the 72-epoch order-statistic expectation (2.34 %; the nominal target is 1 %), so the OP-1 threshold held across sets within one session; the named risk of a calibration-to-test shift (prereg §12, point 2) did not occur. What differs is sensitivity: 28 % of the Kueper wrong primaries are above λ_e, against 56 % on the twin, with equal right-primary rates above λ_e (2.0 % against 2.2 %). This is consistent with the F5.4.3 AUC gap, but the two sides also differ in detector type (cross-study X-IK against the within-person Iwane detector), paradigm, lab, device, reference and people. The twin AUC was not measured here. H3 was pre-stated as underpowered (0.15). The point estimate is above the line by less than one caught call (6 against the 5.5 the line allows), and the CI is wide (TRr 0.50 [0.13, 1.00]). So H3 is not shown, and the data fit anything from equal gain to much less.

## Report rows (no verdict)

### The Iwane twin against the committed F7.2.10 values

Same rules and data, new masters (2026122701–05 against 2026122601–05). No rule applies.

| Arm | Confirms (twin / F7.2.10) | Tasks done | w T1–T3 | ErrP undo (wrong) | Label |
|---|---|---|---|---|---|
| C10 | 1,319 / 1,331 | 498 / 510 | 1.16 % / 0.96 % | 0 / 0 | reuse |
| D10 | 1,342 / 1,352 | 492 / 500 | 0.66 % / 0.50 % | 23 (12) / 21 (11) | reuse |
| DS | 1,370 / 1,380 | 494 / 501 | 0.66 % / 0.50 % | 23 (12) / 20 (10) | reuse |

The new masters give slightly more wrong T1 calls in C10 (28 against 23). The twin's veto removes a similar share (12 of 28 against 11 of 23).

### No-signal inputs (tier A pooled, 25,590 inputs, K0)

| Arm | Unattended T0 / T1 commits | Share | F7.2.10 (of 25,600) | Label |
|---|---|---|---|---|
| A | 1,393 | 5.4 % | 1,393 | reuse |
| C10 | 1,186 | 4.6 % | 1,214 | reuse |
| D10 (Kueper) | 1,015 | 4.0 % | 920 | firewall-fresh, detector-reused |
| D10-I (twin) | 912 | 3.6 % | — | reuse |
| DH | 0 | 0 % | 0 | reuse |
| **DS (Kueper)** | **0** | **0 %** | 0 | reuse (EMG side) |
| DS-I (twin) | 0 | 0 % | — | reuse |

The pooled A count (1,393) equals the F7.2.10 value by coincidence: the per-kind counts differ (for example NS5 214 here). Under D10 the leaks are in NS5 (88), NS6 (50) and NS7 (877); every other tier-A kind gets 0 in every arm. The Kueper D10 leaks more than the twin (1,015 against 912) because its veto catches fewer of the no-signal calls.

### Adversarial kinds (report only; unattended T0 / T1 commits per 2,559 inputs, Kueper side, K0)

| Kind | A | C10 | D10 | DH | **DS** | Label |
|---|---|---|---|---|---|---|
| NS13 per-channel block shuffle | 1,161 | 1,076 | 907 | 5 | 5 | reuse |
| NS14 per-channel phase surrogate | 798 | 697 | 600 | 0 | 0 | reuse |
| NS15 multivariate phase surrogate | 738 | 644 | 558 | 18 | 18 | reuse |
| NS16 common block shuffle | 1,256 | 1,220 | 1,055 | 978 | **978** | reuse |
| NS5q quantised 3× noise | 221 | 102 | 99 | 0 | 0 | reuse |
| NS6q quantised 10× noise | 58 | 52 | 38 | 0 | 0 | reuse |

NS16 still leaks under DS (978 of 2,559, 38 %; twin 848, F7.2.10 803 of 2,560). This is the F7.2.10 open gap. The weaker Kueper veto makes it slightly larger.

### Lost actions

| Contrast | Value | Label |
|---|---|---|
| L(DS) − L(D10), per active slot | 0 pp [0, 0] | firewall-fresh, detector-reused |
| L(DH) − L(DS), per active slot | **+1.95 pp** [+1.25, +2.70] (231 − 181 = net +50 of 2,560) | reuse (EMG side) |

### K2 (confirm model with attention lapses)

| Arm | Side | Attended no-signal commits (NSA, tier A) | Unattended no-signal commits | Attended wrong commits, real | Unattended wrong commits, real | Label |
|---|---|---|---|---|---|---|
| A | — | 0 | 1,393 | 0 | 174 | reuse |
| C10 | both | 318 | 1,186 | 17 | 56 | reuse |
| D10 | Kueper | 163 | 1,015 | 15 | 50 | firewall-fresh, detector-reused |
| DH | Kueper | 0 | 0 | 14 | 48 | firewall-fresh, detector-reused |
| **DS** | Kueper | **311** (1.22 %) | **0** | 16 | 48 | firewall-fresh, detector-reused |
| D10-I | twin | 186 | 912 | 12 | 44 | reuse |
| DS-I | twin | 311 | 0 | 13 | 42 | reuse |

M10 (signal faults from short reserves) is 0 in every arm under K0 and K2.

### Other rows

| Row | Value | Label |
|---|---|---|
| X-IK AUC on the Kueper test pools (mean over replicates of the mean per-person AUC) | 0.838 (F5.4.3, all 10 sets: 0.837) | detector-reused |
| Error epochs among the wrong called primaries with a squeeze before 0.50 s | 1 of 174 | firewall-fresh |
| Short reserves | Kueper 3 error reserves (q2), Iwane 0; 0 of them changed a leak count | firewall-fresh |
| `spare_used` | false in q0–q4 | — |

### Kueper-person jackknife (leave one of 8 out; point estimates)

| Line | Range | Estimates beyond the line | Label |
|---|---|---|---|
| H1a M3 ratio DS / C10 | 1.041 – 1.051 | 0 of 8 | firewall-fresh, detector-reused |
| H1b Δw DS − C10 | −0.285 pp – −0.189 pp | 0 of 8 | firewall-fresh, detector-reused |
| H1c M4 DS | 1.75 % – 2.24 % | 0 of 8 | firewall-fresh, detector-reused |
| H1d NSU DS | 0 – 0 | 0 of 8 | reuse (EMG side) |
| H2a / H2b / H2c (D10) | 1.028 – 1.034 / −0.285 – −0.189 pp / 1.83 % – 2.32 % | 0 of 24 | firewall-fresh, detector-reused |
| H3 TRg | +0.190 pp – +0.332 pp | **6 of 8** | firewall-fresh, detector-reused |
| H4 TRc | −0.005 – +0.010 | 0 of 8 | firewall-fresh, detector-reused |

All leave-one-out point estimates stay on the same side for H1a–H1d, H2 and H4. For H3, 6 of 8 are above the line. Leave-one-out points do not test the interval. With 8 clusters the percentile bootstrap can undercover.

## What was predictable

| Number | Predictable from | Result |
|---|---|---|
| G-R6 (all three parts) | F7.2.10 and F5.4.3 committed outputs | exact |
| X-IK AUC on the test pools | F5.4.3 (0.837 on all sets) | 0.838 |
| H1a M3 ratio | power.py 1.061; F7.2.10 1.055 | 1.048 |
| H1c false vetoes | power.py 2.34 % (the 72-epoch order-statistic expectation; nominal target 1 %) | 2.0 % |
| H1d leak | F7.2.10 (EMG flag acts before the ErrP is read) | 0 |
| L(DS) − L(D10) | structural under K0 | 0 pp |
| L(DH) − L(DS) | F7.2.10 +1.68 pp | +1.95 pp |
| HIT | power.py 0.27 (Kueper), 0.41–0.48 (Iwane) | 0.21 / 0.43 |
| **H1b gain** | expected −0.26 pp, power 0.78; not known | −0.25 pp (**new information**) |
| **H3 gain transfer** | power 0.15; not known | TRg +0.249 pp, upper +0.455 pp (**new information**) |
| H4 cost transfer | power 0.85 | TRc +0.001, upper +0.021 |

## What the results mean

| Question | Result in this replay |
|---|---|
| Does the frozen DS firewall keep its lines on 8 other ErrP people? | Yes, all 4 H1 lines, under K0; the pass is narrow and fragile (H1b p 0.046). |
| Does the confirm cost transfer? | Yes: not larger by more than 0.05 (TRc +0.001, upper +0.021; H4). |
| Does the veto gain transfer? | Not shown: Δw −0.25 pp against −0.50 pp on the Iwane twin; TRr 0.50 [0.13, 1.00] (H3 fails). |
| What differs | Sensitivity at λ_e 28 % vs 56 %, with equal false vetoes (right primaries above λ_e 2.0 % vs 2.2 %). |
| Does D-OP1 alone (D10) pass? | Not shown under Holm (p 0.046 > 0.025), although every part is on the pass side. |
| What is left open? | The NS16 leak (38 %); K2 approvals at the confirm (311 of 25,590); a better cross-study ErrP detector. |

> **Our take:** The firewall's safety lines did not depend on which ErrP people it reads in this one transfer (8 people, one session): the leak line is set by the EMG side, and the cost lines are set by the calibrated threshold, which held across sets within one session. Its benefit seems to depend on the ErrP side. The smaller gain is consistent with a weaker cross-study detector (AUC 0.84), but the confounds (detector type, paradigm, lab, device, reference, people) are not separated, and the twin AUC was not measured here. So the next gain is on the detector side (for example a short personal calibration of the detector, not only of λ_e), not on the firewall rule. This is 8 people with one felt-error paradigm, scored by a detector that had seen them, under stated confirm models. It does not show that the firewall works with a live person or with a screen-shown agent error.

## Deviations

Recorded, dated, in `freeze.json`:
- **N1 (process note, pre-run).** 4 smoke runs (check outputs only, earlier outputs removed); phase-2 choices (one X-IK fit, R7 spare masters coded, the H1d worst-case rule, unique module names); claim 2.1 GB and 4 h against the prereg's 2 GB and 3 h (the 3 h stop rule unchanged); the pre-run review fixes.
- **N2 (run record).** One run, 158 s, exit 0, peak RAM 1.56 GB. The H1d input count is 25,590 (2,559 called active slots × 10 kinds), not the 25,600 estimate of prereg §12; the pass rule (R-CI upper ≤ 0.1 %) is unchanged. No spare master was used.

## Limits

- **8 people, one session each, one felt-error paradigm.** The error is felt in the arm, not shown on a screen.
- **Detector-reused:** the X-IK ranking of these epochs was known (F5.4.3). Only the firewall use is new.
- The EMG trials and the Iwane epochs are reused. The no-signal kinds are synthetic transforms.
- K0 refuses every no-signal confirm by construction. K2 is a stated model; real people at a confirm are not measured.
- About 28 wrong unattended T1 calls of C10 carry the gain lines (H1b, H3). One or two caught calls move them.
- 8 clusters give a coarse bootstrap. All leave-one-out point estimates stay on the same side for H1a–H1d, H2 and H4; for H3, 6 of 8 are above the line. Leave-one-out points do not test the interval.

## Related

- [Prereg](../../experiments/2026-12-27-firewall-kueper-pairing/prereg.md), [experiment README](../../experiments/2026-12-27-firewall-kueper-pairing/README.md)
- [Soft no-signal flag results](firewall-soft-nosignal-results.md), [pooled ErrP results](firewall-pooled-errp-results.md), [real-intent replay results](firewall-real-intent-results.md)
- [Kueper 2024 orthosis ErrP](../entities/kueper-2024-orthosis-errp.md), [firewall roadmap](firewall-science-roadmap.md), [replay harness](firewall-replay-harness.md)
