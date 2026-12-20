---
title: Ghost deciding experiment results (C6)
type: question
tags: [ghost-layer, deciding-experiment, eeg, eye-tracking, errp, p300, nulls, bigp3bci, ds006593, eye-bci]
sources: []
updated: 2026-12-20
---

# Ghost deciding experiment: results (card C6, P21-11)

**Question.** Does EEG add information beyond (A) the machine's own confidence and (B) eye features, when we detect (i) machine errors and (ii) target events? Design and rules: [pre-registration](../../experiments/2026-12-20-ghost-deciding/prereg.md) (frozen, SHA-256 `5b58a4e8…`, [freeze.json](../../experiments/2026-12-20-ghost-deciding/freeze.json)). Numbers: [aggregate.json](../../experiments/2026-12-20-ghost-deciding/results/aggregate.json), post-hoc checks: [diagnostics.json](../../experiments/2026-12-20-ghost-deciding/results/diagnostics.json).

## Short answer

| Stage | Data | H1 verdict | AUC A | AUC B | AUC C | C − B (95 % CI) |
|---|---|---|---|---|---|---|
| 1. Machine errors | [bigP3BCI Study H](../entities/bigp3bci-study-h-dataset.md), 16 people, 1,926 online selections, 232 errors (12.0 %) | **FAIL** | 0.665 | 0.896 | 0.895 | −0.0011 (−0.0020 to −0.0001) |
| 2. Target events | [ds006593](../entities/ds006593-cbci-matrix-multimodal-dataset.md), 6 of 21 people pass the sync check, 6,000 flashes, 540 targets | **FAIL** | 0.583 | 0.994 | 0.994 | −0.0002 (−0.0008 to +0.0004) |
| 3. Two or more sessions | [Eye-BCI P300 4-letter](../entities/eye-bci-p300-speller-dataset.md), run 1: 30 people, 61 sessions, 43,290 flashes, 7,215 targets | **Not a valid test** (run 1: FAIL with event times off by about 4 s; run 2: the time-base rule's group guard tripped, models not fitted) | run 1: 0.499 | run 1: 0.605 | run 1: 0.603 | run 1: −0.0028 (−0.0061 to +0.0006) |

**On these public overt-attention tasks, EEG showed no measurable gain beyond eyes + machine. Neither Stage 1 nor Stage 2 could show one.** The stages fail for different reasons:
- **Stage 1 FAIL = error signal not detectable in this set.** It does not mean "an error signal adds nothing to eyes". Eyes + machine already reach AUC 0.896, and the EEG has almost no error signal. EEG adds nothing even over the machine alone (A + EEG − A = −0.0024). Post-hoc checks find no ErrP at any time anchor (EEG-only AUC 0.48 to 0.58).
- **Stage 2 FAIL = ceiling result.** The dry EEG has a real target signal. It adds +0.172 AUC over the stimulus features alone (A + EEG vs A, CI 0.068 to 0.238). But gaze alone is almost perfect (AUC 0.994), so the EEG has at most 0.006 AUC of room.
- **Stage 3 FAIL = not a valid test.** In this data set, the flash times in the sidecar file are about 3.9 s off from the EEG (post-hoc check: P300 pooled t = 31.4 at −3.925 s, 1.15 at 0 s). So in run 1 the EEG block could not show the target signal. A label-free time-base rule (amendment 2) could not fix it: the blink markers are already on the EEG timeline (median lag 0.00 s), so its guard stopped the rerun. The multi-session question stays open.
- **"Ship eye-first"** is the engineering default for screen tasks where the person looks at the item that matters. Whether EEG adds value stays open for the own recording, with feedback that matters to the user.

**Review.** Independent review on 2026-12-20: no blockers. Stage 1 was reproduced byte-identical from the raw files. Model B uses only positions the system knows (the selected key in Stage 1, the flashed symbol in Stage 2), never the intended target. `run.py` was saved after the freeze (the prereg allows this) and is committed with this page. In `aggregate.json`, `runtime_s_last` comes from the last run (Stage 3 only). Stage 3 was not part of that review.

## Stage 1: machine errors (bigP3BCI Study H)

Leave-one-person-out (LOPO) design. The pre-registered rule selected LOPO because some people have fewer than 8 errors (errors per person: 28, 22, 13, 21, 9, 15, 19, 4, 35, 1, 3, 8, 16, 6, 14, 18). One pooled AUC over all test rows. Intervals: 10,000 bootstrap draws over people.

| Model | AUC (95 % CI) | ECE | Abstain rate | Balanced acc. of kept |
|---|---|---|---|---|
| A machine (rebuilt speller posterior, condition) | 0.665 (0.618–0.724) | 0.029 | 0.197 | 0.664 |
| B = A + eyes | 0.896 (0.850–0.940) | 0.024 | 0.208 | 0.889 |
| **C = B + ErrP EEG** | **0.895 (0.848–0.939)** | **0.023** | 0.206 | 0.889 |
| A + EEG (secondary) | 0.663 (0.616–0.722) | 0.029 | 0.203 | 0.656 |
| N1 B + artefact-only (T7/T8, EMG power) | 0.897 | 0.028 | 0.214 | 0.894 |
| N2 B + shuffled-label EEG | 0.895 | 0.027 | 0.208 | 0.891 |
| N3 B + pre-feedback EEG | 0.895 | 0.026 | 0.214 | 0.889 |

| Contrast | Difference | 95 % CI |
|---|---|---|
| **C − B (H1)** | **−0.0011** | **−0.0020 to −0.0001** |
| C − N1 | −0.0015 | −0.0031 to 0.0000 |
| C − N2 | +0.0002 | −0.0018 to +0.0023 |
| C − N3 | +0.0003 | −0.0016 to +0.0031 |
| B − A | +0.231 | +0.169 to +0.287 |
| A + EEG − A | −0.0024 | −0.0063 to +0.0010 |

- Secondary, `CBGazeNo` rows only (the online speller used EEG only; 492 selections, 75 errors): A 0.643, B 0.967, C 0.965; C − B −0.0022 (−0.0076 to +0.0002). Also FAIL.
- Calibration of C is good (ECE 0.023), but the gain over B is zero.

**Post-hoc diagnostics (not pre-registered; the verdict stays the same).**

| Check | Result |
|---|---|
| ErrP block alone, LOPO | pooled AUC 0.527; mean per-person AUC 0.536 |
| ErrP block alone, within person (12 people with ≥ 8 errors) | mean AUC 0.520 |
| Window start relative to the `DisplayResults` edge: −0.5, 0, +0.35, +0.69 (pre-registered), +1.0, +1.5, +2.0 s | LOPO AUC 0.49 to 0.55; within-person 0.52 to 0.58. No anchor shows an ErrP |
| Error-minus-correct t-values over people (7 ch × 8 bins) | max |t| = 3.58. Weak; no clear Ne / Pe shape |
| Same EEG files, flash-locked P300 (inside model A) | present: A reaches 0.665 from it |

| Grand average, error minus correct (1–10 Hz, 15 people with ≥ 3 errors); independent reviewer diagnostic, post-hoc | Fz −2.7 µV (t −2.3) and Cz −2.5 µV (t −2.1) at 300–400 ms; second dip at 1.0–1.1 s; no positive Pe |
| A-priori Fz/Cz 250–450 ms amplitude alone; independent reviewer diagnostic, post-hoc | mean per-person AUC 0.56 |

So the EEG data are valid (the P300 is there), but this set shows no usable feedback-locked ErrP. Possible causes, most likely first:
1. **Errors had no consequence in Study H.** After an error, the next target is Backspace 0 % of the time and the same letter 0.9 % of the time. The speller moves on. So participants had little reason to watch the feedback.
2. The feedback is a small character on the text line.
3. Pooled LOPO training.
4. No FCz electrode. This is a weak cause: Fz and Cz are present.

Study H cannot show whether an ErrP would add to eyes, because the ErrP itself is not detectable here.

The C − B interval lies wholly below 0. The extra EEG block slightly hurts: 56 features against about 170 training errors per fold. The verdict is still FAIL under the rule.

## Stage 2: target events (ds006593)

Within-person design, 5 folds by inquiry. Mean of per-person AUCs. Bootstrap over people.

**Sync check (pre-specified).** Eye data were aligned by recording start and then checked by cross-correlating F7 − F8 with horizontal gaze. **6 of 21 people pass** (S001, S002, S005, S008, S010, S021). For them the eye stream starts 0.567–0.617 s after the EEG (median 0.575 s, median |r| 0.25). So pure start alignment is off by about 0.58 s. In the 15 people who fail, one half of the run often shows the same ~0.58 s lag, but the other half has no clear peak (weak signal in the dry EEG).

| Model | Mean AUC (95 % CI) | ECE | Abstain rate | Balanced acc. of kept |
|---|---|---|---|---|
| A stimulus (position in inquiry, time) | 0.583 (0.571–0.594) | 0.008 | 0.201 | 0.567 |
| B = A + gaze on the flashed symbol, pupil | 0.994 (0.985–0.999) | 0.008 | 0.202 | 0.991 |
| **C = B + P300 EEG** | **0.994 (0.985–0.999)** | **0.007** | 0.202 | 0.993 |
| A + EEG (secondary) | 0.755 (0.660–0.818) | 0.015 | 0.201 | 0.736 |
| N1 artefact-only (Fp1, Fp2, F7, F8) | 0.994 | 0.008 | 0.203 | 0.991 |
| N2 shuffled | 0.994 | 0.008 | 0.203 | 0.991 |
| N3 pre-event | 0.994 | 0.009 | 0.200 | 0.991 |

| Contrast | Difference | 95 % CI | People with C better |
|---|---|---|---|
| **C − B (H1)** | **−0.0002** | **−0.0008 to +0.0004** | 1 of 6 |
| C − N1 | −0.0002 | −0.0007 to +0.0003 | 3 of 6 |
| C − N2 | −0.0002 | −0.0008 to +0.0003 | 3 of 6 |
| C − N3 | +0.0002 | −0.0005 to +0.0008 | 4 of 6 |
| B − A | +0.411 | +0.398 to +0.426 | 6 of 6 |
| A + EEG − A | +0.172 | +0.068 to +0.238 | 5 of 6 |
| log-loss C − B | +0.0004 | −0.0031 to +0.0049 | — |

**Post-hoc sensitivity (not pre-registered):** all 21 people with one fixed lag of 0.575 s. B 0.992, C 0.992; C − B +0.0003 (−0.0004 to +0.0013); A + EEG − A +0.113 (+0.066 to +0.158). Same verdict.

The sync exclusions do not bias the verdict. Gaze stays on the target for the whole inquiry, so B hardly depends on the lag. The EEG block uses EEG-file events only. The fixed-lag run on all 21 people agrees. The exclusions cost power only, so a better sync method is not expected to change the answer.

A is above 0.5 (0.583) because the target position in an inquiry is not uniform. The machine score that knows the target is excluded by design.

## Stage 3: two or more sessions (Eye-BCI P300 4-letter)

**Status after two runs: not a valid test.** Run 2 (below) applied a label-free time-base rule. Its group guard tripped, so no model was fitted. Run 1 follows below as history.

### Run 2: label-free time base (amendment 2), 2026-12-20

[Amendment 2](../../experiments/2026-12-20-ghost-deciding/amendment-2026-12-20-stage3-timebase.md) (SHA-256 `070424b0…`, recorded in `aggregate.json`) was committed before this run. The paper and the Zenodo files give no time offset. The paper says that `Trig` and `Cues` are E-Prime data merged into the EEG file. The rule:
- **EEG time base:** per session, the lag L\* that best lines up the `_sync.csv` `Blinks` markers with Fp1/Fp2 (search −10 to +10 s). A session is accepted only if it has ≥ 20 markers, z ≥ 10, no second peak above half, and the two halves agree within 0.05 s. The label-based −3.9 s value was not used.
- **Eye stream:** anchors + L\*, then the Stage 2 HEO-versus-gaze check (residual lag ±1 s; halves agree within 0.1 s; |r| ≥ 0.10).
- **Group guard:** stop if the median L\* is within ±0.05 s of 0, or if fewer than 10 people keep ≥ 2 included sessions.
- **Reading of amendment 2 §4.7 (settle before any future rerun):** the `Blinks` feature window of model B stays on the `_sync.csv` grid, because `Blinks` and `Cues` share that timeline. "Included" in the guard means passing both the time-base rule and the eye check.

| Step | Sessions (of 63) |
|---|---|
| Time-base rule accepted | 61 (2 have no Tobii time stamps) |
| L\* within ±0.01 s of 0 | 58 (3 others: 1.04, 3.03, 4.32 s) |
| Eye check passed | 9 (median eye–HEO \|r\| 0.09) |
| Included (both checks) | 9 sessions, 8 people; 1 person with ≥ 2 sessions |

**Guard result: tripped on both conditions** (median L\* = 0.00 s; 1 person with ≥ 2 included sessions). So the models were not fitted. Stage 3 is **not a valid test**. Per-session lags, z values and exclusions: [stage3_timebase.json](../../experiments/2026-12-20-ghost-deciding/results/stage3_timebase.json).

What this tells us:
- The blink markers line up with the EEG at lag 0 (median z 46.6). So the `Blinks` column is on the EEG timeline. It may even be computed from the EEG. Either way, it cannot measure the offset of the `Cues` times.
- The P300 offset of about 3.9 s (run 1 check) is then an offset of the cue / trigger times only, not of the whole merged file. We could not find a label-free signal that measures it.
- The eye check failed in most sessions (18 of 61 best lags at the ±1 s search edge). The cause is not established. Weak HEO–gaze coupling is one candidate.
- The 3 sessions with a large L\* (S17/Sess01 1.04 s, S08/Sess02 3.03 s, S16/Sess01 4.32 s) are the sessions where the cue times and the `Trig` pulses differ: L\* equals that gap (1.032, 3.024, 4.319 s). In S08/Sess02 the gap equals the 3,024 camera-only rows before the EEG start.

> **Our take:** Stage 3 cannot be run validly from the public files as they are. A fix needs the stimulus times from the original data (Synapse, login needed) or an answer from the authors. Until then, the "≥ 2 sessions" question of P21-11 stays open. Stages 1 and 2 are not affected.

### Run 1: amendment 1 only (history)

**Verdict under the rules: FAIL. But this run does not test the question.** A post-hoc check shows that the flash times we read from the files are about 3.9 s off from the EEG. So the EEG block had no target signal to add. Do not read this FAIL as "EEG adds nothing over eyes in multi-session data".

**Parser.** Prereg section 8 left the parser open. It is fixed in a dated, parse-only [amendment](../../experiments/2026-12-20-ghost-deciding/amendment-2026-12-20-stage3-parser.md) (SHA-256 `5832ac7d…`, recorded in `aggregate.json`). Written before any Stage 3 model was fitted. Main points:
- The task is not row / column. Each flash lights a group of 6 of 36 symbols. A trial has 18 flashes (3 blocks of 6) and 3 target flashes.
- The `Trig` channel marks trial starts only. Flash times and groups come from the `_sync.csv` `Cues` text. The target comes from the cue `Letter <symbol> in <word>`.
- Model A has no row / column code to use. A = position in the trial (2–18) + time.
- Gaze distance = distance to the nearest of the 6 flashed symbols. Blinks come from `_sync.csv` `Blinks`.
- Eye-to-EEG time: one Tobii time stamp per trial in `_sync.csv`, linear interpolation between them.

**Data.** 63 sessions in the zips. 2 skipped (`S03/Sess01`, `S06/Sess01`: no Tobii time stamps). 61 sessions from 30 people remain; 17 people have 2 or more sessions. Parse checks: the symbol layout matches the E-Prime target position in 2,402 of 2,518 trials (95.4 %). The median gaze-valid fraction is 0.77.

Within-session design, 5 folds by trial. Session value → mean per person → mean over people. Bootstrap: people, then sessions inside each person (10,000 draws).

| Model | Mean AUC (95 % CI) | ECE | Abstain rate | Balanced acc. of kept |
|---|---|---|---|---|
| A stimulus (position in trial, time) | 0.499 (0.488–0.509) | 0.018 | 0.203 | 0.497 |
| B = A + gaze on the flashed group, pupil, blinks | 0.605 (0.568–0.645) | 0.023 | 0.203 | 0.597 |
| **C = B + P300 EEG (62 ch)** | **0.603 (0.565–0.643)** | **0.024** | 0.205 | 0.595 |
| A + EEG (secondary) | 0.500 (0.489–0.512) | 0.017 | 0.203 | 0.499 |
| N1 artefact-only (Fp1, Fp2, F7, F8, HEO) | 0.603 | 0.024 | 0.206 | 0.596 |
| N2 shuffled | 0.604 | 0.024 | 0.203 | 0.596 |
| N3 pre-event | 0.603 | 0.025 | 0.203 | 0.592 |

| Contrast | Difference | 95 % CI | People with C better (of 30) |
|---|---|---|---|
| **C − B (H1)** | **−0.0028** | **−0.0061 to +0.0006** | 10 |
| C − N1 | −0.0007 | −0.0044 to +0.0029 | 12 |
| C − N2 | −0.0016 | −0.0047 to +0.0015 | 10 |
| C − N3 | −0.0006 | −0.0057 to +0.0045 | 15 |
| B − A | +0.107 | +0.068 to +0.149 | 25 |
| A + EEG − A | +0.0014 | −0.0035 to +0.0064 | 18 |
| log-loss C − B | +0.0001 | −0.0006 to +0.0007 | — |

- Section 7 rule: the C − B interval includes 0, so **FAIL**.
- Extra session rule (section 8): 1 of the 17 people with 2 or more sessions has C > B and C > N1 in at least 2 sessions. The rule does not hold. (It only matters for a PASS.)

**Post-hoc alignment check (not pre-registered; the verdict stays the same).** [diagnostics_stage3.py](../../experiments/2026-12-20-ghost-deciding/diagnostics_stage3.py) → [diagnostics_stage3.json](../../experiments/2026-12-20-ghost-deciding/results/diagnostics_stage3.json). It shifts all flash times by one common lag (−8 to +8 s) and measures the target-minus-non-target parietal response at 250–550 ms. It uses labels, so it is a check, not a fix.

| Lag applied to the parser's flash times | Pooled t (63 sessions) | Sessions with t > 3 |
|---|---|---|
| 0 s (as parsed) | 1.15 | 0 |
| −3.925 s (best) | 31.4 | 39 |

The best lag of 45 of 63 sessions is within 0.25 s of −3.95 s. So the P300 is there, but about 3.9 s **before** the cue times in `_sync.csv`. The cue times agree with the `Trig` channel, so both seem to be on a timeline that is shifted against the EEG samples of the BDF. We did not find the cause. The [Zenodo record](../entities/eye-bci-p300-speller-dataset.md) converted the original Neuroscan CSV, so the conversion is one candidate. It is not clear whether the Tobii stream is also shifted. Model B is well below Stage 2 (0.605 vs 0.994), which hints that it is.

**Next step after run 1** (done as run 2 above): a second amendment with a label-free alignment rule, written before a rerun. Picking the −3.925 s lag from this check is not allowed: it was found with the labels.

## What it means for the ghost layer

> **Our take:** neither stage could show an EEG gain. Stage 1 had no detectable error signal to add. Stage 2 had at most 0.006 AUC of room above B (B = 0.994, a ceiling). This does not show that EEG is useless: in Stage 2, EEG alone added +0.172 AUC over A. As an engineering default for screen tasks where the person looks at the item that matters, the layer should ship **webcam/eye-first, with EEG as an optional plug-in**, as P21-18 already plans for a FAIL. Whether EEG adds value stays open for the own recording, with feedback that matters to the user. That fits the main research finding of [P21](roadmap-standard.md#p21-11-deciding-experiment-on-public-data-ai-vs-ai--body-vs-ai--body--eeg): eye features alone can equal EEG + eye.

> **Our take:** two open doors remain. (1) EEG does carry target information on its own (dry EEG: +0.17 AUC over stimulus features). It may help where gaze is not informative: covert attention, items outside the fixation, or no eye tracker. These public tasks cannot test that. (2) For errors, Study H has no detectable ErrP. So "ErrP adds to eyes" is untested, not refuted. The [C2 ErrP result](ghost-errp-results.md) (BNCI, non-commercial licence, no eye data) shows that a clean ErrP exists in a better-suited set. An own recording (P21-18) with FCz, clear feedback and an eye tracker is the real test.

## Limits

- Overt-attention speller tasks only. In both tasks the person looks at the target, so B is close to the ceiling. The result does not cover free desktop work.
- One session per person in Stages 1 and 2. Intervals are over people (16 and 6), not sessions. Stage 3 (the "≥ 2 sessions" rule of P21-11) is not a valid test: run 1 had event times off by about 4 s, and run 2's label-free time-base rule could not measure that offset. So the multi-session question is still open.
- Stage 2 primary analysis has only 6 people (sync check). The fixed-lag sensitivity run on 21 people agrees.
- Study H: 16 EEG channels, no FCz or EOG; the artefact-only null uses T7/T8 and EMG-band power as a proxy. In the gaze-fusion conditions, the online speller itself uses gaze, so B and the machine overlap. The `CBGazeNo`-only analysis (EEG-only speller) gives the same answer.
- Model A for Stage 1 is a rebuilt speller classifier, not the original online classifier score.
- Pre-freeze exploration (listed in prereg section 10) looked at Study H error counts and at two ds006593 sync traces. The thresholds of the sync check were set after those two people.

Related: [C6 dataset options](ghost-c6-dataset-options.md) · [ghost ErrP results](ghost-errp-results.md) · [ghost P300 results](ghost-p300-results.md) · [work split](ghost-layer-work-split.md)
