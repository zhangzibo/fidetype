---
title: Ghost layer science roadmap (Claude lane, after Phase 0)
type: question
tags: [ghost-layer, roadmap, planning, internal]
sources: []
updated: 2026-12-22
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.**

# Ghost layer science roadmap

Phase 0 (cards C1–C8, C2b, C5b, C5c) answered the first questions on public data. See the [work split](ghost-layer-work-split.md). This page plans the next science work for the Claude lane. It does not change the [north star](north-star.md).

## How this page works

- **Three levels.**
  - **Big items (G1, G2, ...)** are open goals. They have no fixed end. We expect them to grow as we learn.
  - **Sub-items (G1.1, G1.2, ...)** are parts of a goal. Each has a question or a capability.
  - **Tasks (G1.1.1, ...)** are small. Each has one action and a done check. One agent run can finish most tasks.
- **Rules for every task.** Each experiment task follows the usual steps: pre-registration and freeze, committed before any result. Then the run, an independent review and a results page. A negative result counts as done.
- **Growth.** When a task finds something new, add tasks under the same sub-item. When a sub-item opens a new question, add a sub-item. Do not delete finished or failed tasks. Mark them.
- **Status values:** `todo`, `doing`, `done`, `failed` (done, negative), `blocked` (names what it waits for).
- **Kit tasks.** Tasks that need own recordings are marked **[kit]**. They wait on the kit decision (D-62: wait).

## Overview

| Big item | Open goal | First sub-item to start |
|---|---|---|
| **G1** Learns each person | The layer gets better for each person over time and never gets worse without notice | G1.1 Session top-up design |
| **G2** "Mattered" signal | Detect the moments a person's brain marks as worth remembering | G2.1 Find and check data |
| **G3** "Attention" signal | Detect where attention is and when it drops, with honest confidence | G3.1 Find and check data |
| **G4** "Confirm" signal | A deliberate, low-effort "yes" that almost never fires by accident | G4.1 Gaze and blink confirm |
| **G5** Cheap and real hardware | Know which signals work on which affordable device and sensor layout | G5.1 Sensor-layout search |
| **G6** Honest confidence everywhere | Every signal's confidence stays honest across people, days and devices | G6.1 Shift diagnosis |
| **G7** Signals together | Signals combine into a better picture of the person, and that picture helps a real task | G7.1 Combining signals |

Suggested order: G1.1, then G2.1 and G3.1 (data search can run beside G1), then G4, G5, G6 and G7. G6 tasks attach to every other item as they come up.

---

## G1. Learns each person

**Open goal.** The layer adapts to each person and each day. Adaptation is safe: an update that makes things worse is caught and undone.

### G1.1 Session top-up design
Question: how much new-session data fixes calibration drift, and how do we avoid the overshoot seen in C2b (M4)?
- **G1.1.1** List every public dataset on disk with 2 or more sessions per person (BNCI 013-2015, bigP3BCI, ds006593, Eye-BCI, Toronto sEMG). Done: table of people, sessions and trials per dataset. `done` ([inventory](ghost-multisession-inventory.md)): BNCI 013-2015 is the only multi-session ErrP set on disk, and it is NC-ND.
- **G1.1.2** Prereg: top-up size curve (5, 10, 20, 40 % of session 2) for the ErrP Platt map. Done: prereg committed. `done` ([prereg](../../experiments/2026-12-21-ghost-topup-curve/prereg.md))
- **G1.1.3** Run G1.1.2 and report calibration error by top-up size. Done: results page. `done` ([results](ghost-topup-curve-results.md)): PASS; 20 % top-up fixes most high-p overconfidence; every fitted top-up overshoots into underconfidence, so G1.1.4 is next.
- **G1.1.4** Prereg and run: shrinkage between the old map and the top-up map (fixed weights) to stop overshoot. Done: results page. `done` ([results](ghost-topup-shrink-results.md)): FAIL; the half-way blend stays slightly overconfident; w = 0.75 and a 100-trial pooling prior are clean (not primary); a weight picked from the top-up alone is never clean.
- **G1.1.5** Repeat the best G1.1 rule on P300 (bigP3BCI multi-session). Done: results page. `done` [Evidence](../../experiments/2026-12-22-ghost-p300-adaptation/README.md) `4e495fd3`. The labelled P300 blend reduced Brier loss. The high-confidence verdict is withheld for privacy.
- **G1.1.6** Top-up without labels: does a label-free shift fix (score mean and spread matching) help? Done: results page. `done` [Evidence](../../experiments/2026-12-22-ghost-p300-adaptation/README.md) `4e495fd3`. Mean and spread matching reduced P300 Brier loss. No clear change in calibration error. The cached ErrP comparison was inconclusive.
- **G1.1.7** Find a licence-clean (CC0 / CC BY) public ErrP dataset with 2 or more sessions per person (found by G1.1.1 as the main data gap). Done: candidate table. `done` ([candidates](ghost-errp-multisession-candidates.md)): pick Iwane et al. 2023 (Zenodo 6415455, CC BY, 8 GB, 16 people, 3 sessions weeks apart).
- **G1.1.9** Download Iwane 2023, check the file format and event coding, write an entity page. Done: provenance entry. `done` 2026-12-21: [entity page](../entities/iwane-2023-errp-multisession.md); raw GDF, 16 EEG (all 8 C2 channels present) + 3 EOG at 512 Hz, marker = `trigger:1` bit 2; for G1.1.10 the P9/P10 reference and Fp/AF eye proxies are missing (use earlobe/common-average reference and EOG ch 17–19), and S2/S3 feedback starts about 0.76 s after the marker.
- **G1.1.10** Prereg amendment or new prereg: refit the C2 ErrP recipe on the Iwane 16-channel layout. Done: prereg committed. `done` 2026-12-21: [prereg](../../experiments/2026-12-21-ghost-iwane-fresh/prereg.md) (8 C2 channels, earlobe reference, 0–0.70 s window, EOG null); detector gate PASS, S1→S2 AUC 0.898 [0.888, 0.907].
- **G1.1.11** Fresh test of the G1.1.3 top-up and the G1.1.4 candidates (w = 0.75, pooling n0 = 100, inner-CV) on Iwane sessions 2 and 3. Done: results page. `done` 2026-12-21: [results](ghost-iwane-fresh-results.md): not replicated. S2 M0 already calibrated (Q1 N/A); S3 top-up removes overconfidence (G_0.3 +0.088 → −0.011) but fails P1; no overshoot; W 0.75 and P 100 not clean.
- **G1.1.8** Download one bigP3BCI study with 2 or more sessions per person (B, F, K, N, O, P, Q or R) for G1.1.5. Done: provenance entry. `done` [Evidence](ghost-p300-adaptation.md) `f20169ed`. Reused the verified multi-visit Study N inventory.

### G1.2 Update gate
Question: how does the layer know an update made things worse?
- **G1.2.1** Read the existing update gate work (P19-08, open gaps) and write how it maps to ghost detectors. Done: short page section. `done` [Evidence](ghost-update-check.md) `f6161a75`. Mapped the earlier update gate to detector probabilities.
- **G1.2.2** Define a held-out check for each update (a small reserved slice of new data). Done: written rule. `done` [Evidence](../../experiments/2026-12-22-ghost-update-check/prereg.md) `f6161a75`. Reserved new observations separate from the update and final test.
- **G1.2.3** Simulate harmful updates (wrong labels, shuffled labels) on public data. Measure how often the gate catches them. Done: results page. `done` [Evidence](../../experiments/2026-12-22-ghost-update-check/README.md) `5b75ee28`. Caught 85 of 94 harmful updates. The repair control is withheld, leaving insufficient evidence to adopt the gate.
- **G1.2.4** Measure how often the gate wrongly rejects good updates. Done: table. `done` [Evidence](../../experiments/2026-12-22-ghost-update-check/README.md) `5b75ee28`. Rejected 5 of 28 useful updates.

### G1.3 Learning the detector itself, not only calibration
- **G1.3.1** Prereg: fine-tune the ErrP spatial filter with session-2 data vs calibration-only top-up. Done: prereg. `done` [Evidence](../../experiments/2026-12-22-ghost-spatial-adaptation/prereg.md) `ca93adc1`. Locked the budget and comparison before scoring.
- **G1.3.2** Run and compare at equal data budgets. Done: results page. `failed` [Evidence](../../experiments/2026-12-22-ghost-spatial-adaptation/README.md) `0acac874`. Spatial update versus calibration only gained 0.0030 AUROC with an interval spanning zero.
- **G1.3.3** Cross-person start: generic model plus a small personal top-up vs personal model only. Done: results page. `done` [Evidence](../../experiments/2026-12-22-ghost-spatial-adaptation/README.md) `0acac874`. Shared start plus a personal update gained 0.0536 AUROC [0.0267, 0.0808]. No proof of a person-matching effect.

### G1.4 Long-term drift
- **G1.4.1** Find public data with 3 or more sessions over weeks. Done: list with licences. `done` [Evidence](ghost-drift-data.md) `2b2722af`. Compared multi-visit sources and reuse conditions.
- **G1.4.2** Measure how calibration error grows with days between sessions. Done: curve. `failed` [Evidence](../../experiments/2026-12-22-ghost-visit-drift/README.md) `d1f5b84f`. No clear day effect across three visits. The estimated slope per 30 days was −0.0251 [−0.0974, 0.0525].
- **G1.4.3** [kit] Own-data drift over 4 sessions. `blocked` (kit)

---

## G2. "Mattered" signal

**Open goal.** Mark moments the brain treats as important, for example the moments later remembered. The memory app depends on this.

### G2.1 Find and check data
- **G2.1.1** Search for public EEG datasets with a later memory test (subsequent-memory paradigm). Record the licence, size, channels and trial counts. Done: candidate table. `done` ([candidates](ghost-g2-g3-dataset-candidates.md)): pick OpenNeuro ds009147 (CC0, 5.7 GB).
- **G2.1.2** Search for datasets with naturalistic viewing and a later recall test. Done: candidate table. `done` ([candidates](ghost-g2-g3-dataset-candidates.md)): BBBD (CC BY, 27 GB, EEG + eye tracking); no EEG story-recall set found.
- **G2.1.3** Pick 1–2 datasets. Write entity pages. Done: entity pages. `done` ([ds009147](../entities/ds009147-production-effect-memory.md)).
- **G2.1.4** Download (owner approval if > 50 GB or a login is needed) and smoke-load. Done: provenance entry. `done` (ds009147 6.15 GB, MD5-verified; [provenance](../../experiments/2026-12-19-ghost-datasets/provenance.json)).

### G2.2 Baseline detector
- **G2.2.1** Read the literature summary of the subsequent-memory effect (timing, sites, effect size). Done: concept page. `done` ([subsequent-memory effect](../concepts/subsequent-memory-effect.md))
- **G2.2.2** Prereg: detector for later-remembered vs forgotten, with eye and muscle artefact-only controls (as in C5). Done: prereg. `done` ([prereg](../../experiments/2026-12-21-ghost-mattered/prereg.md), frozen 2026-12-21)
- **G2.2.3** Implement `detectors/mattered.py` and run. Done: results page, calibrated or a clear FAIL. `done` ([results](ghost-mattered-results.md): FAIL, EEG gain +0.017 < 0.02; A+E detector AUC 0.58, ECE 0.054)
- **G2.2.4** Conditional test of the EEG gain over artefacts and over simple behaviour (dwell time, reaction time). Done: results page. `failed` [Evidence](../../experiments/2026-12-22-ghost-search-memory/README.md) `b7e7f483`. Measured dwell and response time included. EEG gain −0.0269 AUROC [−0.1145, +0.0573]. The [word comparison](../../experiments/2026-12-22-ghost-memory-ranking/README.md) also missed its registered threshold.
- **G2.2.5** Online baseline. `failed` (completed with a negative result, 2026-12-21). [Results](../../experiments/2026-12-21-ghost-mattered-online/README.md) at `c38cb899`. With 60 earlier silent trials the mean AUC was 0.5118 [0.4738, 0.5528], ECE 0.0943. No tested history establishes a warm-up rule for live use. Independent replay reproduced the results. The Codex handoff ends here.

### G2.3 Usefulness for memory
- **G2.3.1** Simulate the recall test (C8 protocol) with the detector's scores on public data: does ranking by "mattered" find remembered items better than chance and better than dwell time? Done: results page. `failed` [Evidence](../../experiments/2026-12-22-ghost-search-memory/README.md) `b7e7f483`. Three objects of 50 covered 5.75% of later Remember responses versus 6.00% chance and 5.27% dwell. Neither paired gain was clear. The [word ranking](../../experiments/2026-12-22-ghost-memory-ranking/README.md) beat chance but failed the stronger robustness check.
- **G2.3.2** [kit] Own-data recall test (C8 protocol). `blocked` (kit)

---

## G3. "Attention" signal

**Open goal.** Know when attention is on the task, when it drifts, and where it goes. Confidence must be honest.

### G3.1 Find and check data
- **G3.1.1** Search for public datasets: sustained attention / mind wandering, covert spatial attention, vigilance with lapses. Done: candidate table. `done` ([candidates](ghost-g2-g3-dataset-candidates.md)): pick ATTLAPSE (CC BY, 41 GB, SART + probes + EOG).
- **G3.1.2** Check whether gaze-only data can serve as a baseline for each. Done: notes per dataset. `done` ([candidates](ghost-g2-g3-dataset-candidates.md)).
- **G3.1.3** Pick datasets, write entity pages, download and smoke-load. Done: provenance entries. `done` ([ATTLAPSE](../entities/attlapse-sart-dataset.md); provenance row added; 41.4 GB zip still downloading, events and sub-P01 smoke-loaded from a range-read copy).
- **G3.1.4** Optional: owner email to the EEGEyeNet authors (outreach is the owner's call). `blocked` (owner)

### G3.2 Lapse detector
- **G3.2.1** Predict slow or missed Go responses from four preceding seconds. `done` 2026-12-21. [Pre-registration](../../experiments/2026-12-21-ghost-attention-lapse/prereg.md) and [freeze](../../experiments/2026-12-21-ghost-attention-lapse/freeze.json) at `aa7fb7b4`. The full download is complete. All 224 required inputs matched the archive. Seven recordings have extra auxiliary channels. Compare EOG alone with EOG plus scalp EEG on the same held-out people. The next card implements and scores the models.
- **G3.2.2** [Offline detector](../../src/fidetype/ghost/detectors/attention.py) and replay at `3b21689f`. `failed` (completed with negative results, 2026-12-21). [Results](../../experiments/2026-12-21-ghost-attention-lapse/README.md) at `be93576b`. On 39,533 held-out opportunities, mean within-person AUC was 0.5039 for eyes and 0.4976 with scalp EEG. Paired gain −0.0063 [−0.0203, +0.0073]. Both registered screens failed. Independent replay matched exactly. Keep this forecast offline.
- **G3.2.3** [Conditional EEG gain over eyes](../../experiments/2026-12-21-ghost-attention-conditional/README.md) (C5c method). `failed` (completed with a negative result, 2026-12-21). Results at `a7806860`. On the same recordings as G3.2.2, the observed gain was −0.00628 versus a conditional mean of −0.00126. One-sided tail fraction 0.953. All validity checks passed. Independent review confirmed the result.

### G3.3 Where attention goes
- **G3.3.1** Covert attention direction (left or right) from EEG alpha, with an eye-movement control. Done: results page. `failed` [Evidence](../../experiments/2026-12-22-ghost-covert-alpha/README.md) `8883eab9`. All 13 listeners retained under amendment 2. Adding alpha to eye signals changed AUC by +0.0014 [−0.0125, +0.0123].
- **G3.3.2** Decide whether this belongs in the state set or stays a research note. Done: short decision note. `done` [Evidence](../../experiments/2026-12-22-ghost-covert-alpha/README.md) `8883eab9`. Keep listening direction as a research note. No new state.

---

## G4. "Confirm" signal

**Open goal.** A deliberate, low-effort "yes" with few accidental triggers. All current designs stay offline. A future test needs both deliberate choices and ordinary activity, including reliable bilateral eyelid measurements. No gesture can authorize a tool call.

### G4.1 Gaze and blink confirm
- **G4.1.1** [Candidate gestures and accidental triggers](ghost-confirm-gestures.md). `done` (2026-12-21, `fb66e263`). The design covers dwell, deliberate double blink and looking away and back. Independent review checked 24 synthetic cases. The timings are proposals.
- **G4.1.2** [Natural viewing dataset](ghost-confirm-eye-data.md). `done` (2026-12-21, `48d54283`). Selected the news, shopping and video tasks in MCFW-Gaze v1. Eye openness has a separate validity signal.
- **G4.1.3** [Accidental eye gestures](../../experiments/2026-12-21-ghost-confirm-eye/README.md). `failed` (completed with a measurement limit, 2026-12-21, `5ac20f1d`). The full replay was invalid. The amended run covered 13 people over 6.5 scheduled hours. Dwell matched eight times (1.23/hour) and return zero times. The closure check failed, so the double-blink rate remains unknown.

### G4.2 EMG designed gestures (not typing)
- **G4.2.1** [Public EMG candidates](ghost-confirm-emg-data.md). `done` (2026-12-21, `48d54283`). Selected UCI wrist extension and Physical Action v2 for a separate rest and typing test.
- **G4.2.2** [Wrist extension replay](../../experiments/2026-12-21-ghost-confirm-emg/README.md). `failed` (completed with a negative result, 2026-12-21, `720197fd`). The amended analysis detected 42/48 extensions but fired nine times during UCI rest and four times in 237.4 usable seconds of typing by one person.

### G4.3 Brain-confirm
- **G4.3.1** [P300 selection agreement](../../experiments/2026-12-21-ghost-confirm-p300/README.md). `failed` (completed with a negative result, 2026-12-21, `f38f303a`). Of 468 trials, 49 resolved correctly, one incorrectly and 418 were withheld. Copy-spelling has no yes/no labels. No live approval.
- **G4.3.2** [Fixed-effort firewall replay](../../experiments/2026-12-21-ghost-confirm-firewall/README.md). `failed` (completed with a negative result, 2026-12-21, `e60d789e`). The independent model recovered 9.16% of eligible correct holds against a 50% goal. Expected wrong actions were 11.11% of wrong proposals. Two wrong automatic actions bypassed confirmation. The studies used different people.

---

## G5. Cheap and real hardware

**Open goal.** For each signal, know the cheapest device and sensor layout that still works, and say plainly where it does not.

### G5.1 Sensor-layout search
- **G5.1.1** [Exhaustive ranking](../../experiments/2026-12-21-ghost-layouts/README.md). `done` (2026-12-21, `bc7b7127`). 4,447,912,272 scores over nine searches. The primary four-site layouts reached 0.8116 AUC for error (internal benchmark) and 0.6832 for P300 on held-out recordings.
- **G5.1.2** [Device mapping](ghost-device-layouts.md). `done` (2026-12-21, `bc7b7127`). Configurable boards can place the selected sites within their channel limits. The two fixed layouts lack Cz or C4. Physical performance is unknown.
- **G5.1.3** [Rate and noise replay](../../experiments/2026-12-21-ghost-layouts/README.md). `done` (2026-12-21, `bc7b7127`). At 200 Hz plus 5 µV RMS noise the primary four-site scores were 0.8078 for error (internal benchmark) and 0.6805 for P300.

### G5.2 Dry versus wet sensors
- **G5.2.1** [Dry EEG sources](ghost-dry-wet-data.md). `done` (2026-12-21, `d4c5a641`). Selected Study N with one dry and one wet visit for each of eight people.
- **G5.2.2** [Dry and wet comparison](../../experiments/2026-12-21-ghost-dry-wet/README.md). `done` (2026-12-21, `f27042b3`). Flash AUC was 0.608 dry and 0.778 wet. Waveform flags affected 65.30% and 3.88%. Setup and visit changed together.

### G5.3 Real device path
- **G5.3.1** [kit] Timing check with the photodiode (P21-16). `blocked` (D-62, physical kit). The [session tool](../../docs/ghost-photodiode.md#check-a-session) recovered 40 ms over 100 synthetic flashes (`db6eaa16`). Measure offset and jitter on the real path.
- **G5.3.2** [kit] Repeat the best G5.1 layout on own recordings. `blocked` (D-62, kit and own recordings). See [placements and prerequisites](ghost-device-layouts.md#what-still-needs-the-kit).

---

## G6. Honest confidence everywhere

**Open goal.** A "70 %" means 70 % for every signal, person, day and device. When it cannot, the layer abstains and says so.

### G6.1 Shift diagnosis
- **G6.1.1** [Calibration decomposition](../../experiments/2026-12-21-ghost-shifts/README.md#decomposition). `done` (2026-12-21, `10f5c3e5`). Six signals and one sensitivity analysis. Single visits cannot separate person from session effects. Sparse effects stay withheld.
- **G6.1.2** [Known shifts by signal](../../experiments/2026-12-21-ghost-shifts/README.md#known-shifts-and-limits). `done` (2026-12-21, `10f5c3e5`). The report separates measured differences from untested transfer risks.

### G6.2 Guarantees
- **G6.2.1** [Applying the conformal guard to ghost events](ghost-conformal-application.md). `done` (2026-12-21, `f5f62734`). Measure raw coverage before the native veto and errors among kept answers separately.
- **G6.2.2** [ErrP across visits](../../experiments/2026-12-21-ghost-conformal/README.md). `done` (2026-12-21, `9f07f41e`). Mean coverage reached 91.71% with 74.82% kept. Only 11/16 people reached 90%.
- **G6.2.3** [P300 and workload across visits](../../experiments/2026-12-21-ghost-visit-coverage/README.md). `failed` (completed with a negative result, 2026-12-21, `92c827cc`). Coverage was 84.65% with a P300 electrode change and 77.94% for task difficulty. Neither reached 90%. The [other splits](../../experiments/2026-12-21-ghost-conformal/README.md) test later runs and different people (STEW, internal benchmark).

### G6.3 Reporting
- **G6.3.1** [Regenerated calibration report](ghost-calibration-report.md). `done` (2026-12-21, `e6fca031`). Three top-up comparisons and five coverage checks, including positive-class coverage and retained error.
- **G6.3.2** [Confidence wording](../../docs/ghost-confidence.md). `done` (2026-12-21, `c703dc23`). Signal-specific wording and conditions for use.

---

## G7. Signals together

**Open goal.** The signals combine into one picture of the person, and that picture makes a real task better.

### G7.1 Combining signals
- **G7.1.1** [Three scores on target flashes](../../experiments/2026-12-22-ghost-fusion/README.md). `failed` (completed with a negative result, 2026-12-22, `8b14dfaf`). Mean AUC was 0.994426 versus 0.994302 with gaze alone. The paired 95% interval for the gain included zero. The transferred error score cannot verify error detection on this task. The [separate selection-error replay](../../experiments/2026-12-22-ghost-feedback-fusion/README.md) (`10f734b4`) beat gaze alone but showed no clear gain from feedback EEG over machine plus gaze. The amended run retained all 1,926 choices.
- **G7.1.2** [Target confidence and reliability bins](../../experiments/2026-12-22-ghost-fusion/README.md#target-calibration). `done` (2026-12-22, `8b14dfaf`). Combined mean ECE was 0.008186. Both calibration gates passed on the six aligned recordings. The combined table includes all ten bins.

### G7.2 Person model across sensors (P21-23)
- **G7.2.1** [Person model design](ghost-person-model.md). `done` (2026-12-22, `9bca9ef7`). Local sensor and device settings, drift history, rollback, opt-in and revocation. No raw data in the profile.
- **G7.2.2** [Personal settings across sensors](../../experiments/2026-12-22-ghost-personal-transfer/README.md). `failed` (completed with a negative result, 2026-12-22, `0dbab134`). In 56 people the eye-electrode setting improved scalp baseline estimation. Later attention forecasts were worse than scalp alone (Brier 0.170807 versus 0.154340). P21-23 stays open.

### G7.3 End-task benefit (P21-25)
- **G7.3.1** [Two-slot symbol search](ghost-task-benefit.md). `done` (2026-12-22, `4cb02e6d`). Count successes per 100 assigned searches, including target absences.
- **G7.3.2** [Public-data search simulation](../../experiments/2026-12-22-ghost-task-benefit/README.md). `done` (replay completed, 2026-12-22, `95417a4e`). In 600 searches, EEG alone included the target 290 times versus 108 in presentation order. Privacy rules withhold the combined verdict and gaze comparison. No evidence of a live benefit from this simulation.
- **G7.3.3** [kit] [Own-data benefit test](ghost-task-benefit.md). `blocked` (D-62). The [software rehearsal](../../tools/ghost/search_rehearsal.py) uses generated decisions only (`e8ff52c6`). It needs an approved kit, measured timing, a locked protocol and explicit choices in later sessions. P21-25 remains open.

---

## Related
- [Work split (Phase 0 cards)](ghost-layer-work-split.md)
- [Calibration report](ghost-calibration-report.md)
- [Self-recording protocol](ghost-self-recording-protocol.md), [recall test protocol](ghost-recall-test-protocol.md)
- [Kit buying guide](ghost-kit-buying-guide.md)
- [Brain-to-agent firewall roadmap](firewall-science-roadmap.md) (ladder rung 2, big items F1-F9)
