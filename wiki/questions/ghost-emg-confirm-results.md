---
title: Ghost EMG "confirm" detector results (C4)
type: question
tags: [ghost-layer, emg, semg, confirm, false-confirm, calibration, nulls, toronto-semg]
sources: [toronto-semg-typing]
updated: 2026-12-19
---

# Ghost EMG "confirm" detector: results (card C4, P21-09)

**Result: FAIL (6 of 10 pre-registered checks pass).** On people it has never seen (Toronto sEMG typing set, 19 people), the detector finds 79 % of the confirm gestures. But at that threshold it also fires on **59 %** of other key presses and **53 %** of rest windows. A confirm channel for the trust guard needs a false-confirm rate near zero. So this detector **must not be used as a confirm channel**. The signal is real but weak: the shuffled-label, timing-shifted and flat-input nulls behave as expected, and the timing-shifted null is 0.15 AUC below the real result. The synthetic no-signal null (P6d) **fails**: pure noise passes the threshold in 68 % of windows (see "Our take" below).

| Item | Where |
|---|---|
| Pre-registration (frozen before any window was cut) | [prereg.md](../../experiments/2026-12-19-ghost-emg-confirm/prereg.md), SHA-256 `bfe58ca5...75b5` in [freeze.json](../../experiments/2026-12-19-ghost-emg-confirm/freeze.json). No amendments. |
| Detector | `src/fidetype/ghost/detectors/emg_confirm.py`, class `EmgConfirmDetector` (state `"confirm"`, sources `("emg",)`, window -0.2 to +0.3 s). Build it with `needs_baseline=True` when it is fitted on baseline-normalised features, as here: it then refuses `predict()` until `set_baseline()` has run. The flag is part of `to_bytes()` and `calibration_id`. |
| Tests | `tests/test_ghost_detectors_emg_confirm.py` (14, synthetic data only) |
| Scripts | [prep.py](../../experiments/2026-12-19-ghost-emg-confirm/prep.py) (59 s on CPU; feature cache outside the repo), [run.py](../../experiments/2026-12-19-ghost-emg-confirm/run.py) (2 s), [explore_posthoc.py](../../experiments/2026-12-19-ghost-emg-confirm/explore_posthoc.py) (not pre-registered) |
| Numbers | [results/aggregate.json](../../experiments/2026-12-19-ghost-emg-confirm/results/aggregate.json), [results/run.log](../../experiments/2026-12-19-ghost-emg-confirm/results/run.log), [results/explore_posthoc.txt](../../experiments/2026-12-19-ghost-emg-confirm/results/explore_posthoc.txt) |
| Data | [Toronto sEMG typing set](../entities/toronto-semg-typing-dataset.md), CC BY 4.0, 16 bipolar forearm channels, 2 kHz (local, not in git) |
| Contract | [ghost layer work split](ghost-layer-work-split.md), contract v1 |

## Why this data set
| Option | Licence | People | Used? |
|---|---|---|---|
| Toronto sEMG typing | CC BY 4.0 | 19, 2 days each | **Yes.** Held-out-person test is possible. |
| [KT-sEMG](../entities/kt-semg-dataset.md) | CC BY 4.0 | 1 | No: one typist, so no held-out-person result. |
| [emg2qwerty](../entities/emg2qwerty.md) | CC BY-NC 4.0 | 108 | No: non-commercial licence. |

So the card's done check ("false-confirm rate at a fixed detection rate on held-out people") is **fully measurable** with this set.

## Method (short)
- **Confirm** = one space-bar press (a thumb press). Every person makes it in every recording (10,093 presses). **Negatives**: letter presses (19,731; the other 26 finger gestures of the same hands) and rest windows (10,737; at least 0.3 s from every key press).
- Window -0.2 to +0.3 s around the keylogger time (oracle timing). Per window: band-pass 20-450 Hz, 60 Hz notch, divide by a label-free per-session channel baseline (median RMS of plain 0.5 s blocks). Features: log RMS, log MAV, log waveform length per channel in 4 sub-windows (192 features). Shrinkage LDA; Platt scaling, abstain band and the 80 % / 90 % detection thresholds from a separate calibration split.
- Held-out people: 5 folds of people. Per fold, 11 fit people, 4 calibration people, 3-4 test people. Values are means over the 19 test people; 95 % CI = percentile bootstrap over people (10,000 resamples).

## Pass checks (held-out people, detection rate 0.80)
| Check | Rule | Value [95 % CI] | Pass |
|---|---|---|---|
| P1 AUC (confirm vs all negatives) | CI low > 0.85 | 0.692 [0.659, 0.726] | **FAIL** |
| P2 false-confirm rate, letter presses | mean <= 0.10, CI high <= 0.15 | 0.593 [0.516, 0.667] | **FAIL** |
| P3 false-confirm rate, rest | mean <= 0.02 | 0.527 [0.432, 0.621] | **FAIL** |
| P4 detection rate (threshold transfer) | mean in [0.70, 0.90] | 0.793 [0.725, 0.853] | PASS |
| P5 calibration error (ECE) | mean <= 0.10 | 0.057 [0.046, 0.070] | PASS |
| P6a shuffled-label null AUC | CI high < 0.60 | 0.500 [0.479, 0.520] | PASS |
| P6b timing-shifted null AUC (space vs letter) | mean < 0.60 | 0.525 [0.519, 0.531] | PASS |
| P6c real minus timing-shifted AUC (space vs letter) | CI low > 0 | +0.152 [+0.120, +0.184] | PASS |
| P6d false-confirm rate, synthetic no-signal noise | <= 0.01 | 0.684 [0.510, 0.836] | **FAIL** |
| P6e flat (all-zero) windows abstain | all | 50 / 50 | PASS (the same all-zero window 50 times, last fold's detector; it passes through the flat-input guard) |

## Other numbers (held-out people)
| Metric | d = 0.80 | d = 0.90 |
|---|---|---|
| Detection rate | 0.793 | 0.886 |
| False-confirm rate, letter presses | 0.593 | 0.740 |
| False-confirm rate, rest | 0.527 | 0.699 |
| False-confirm rate, all negatives | 0.569 | 0.725 |
| False-confirm rate, no-signal noise | 0.684 | 0.853 |

- AUC confirm vs letter presses only: 0.677 [0.643, 0.711]. Per-person AUC range 0.564 to 0.841. Per-person false-confirm rate on letters: 0.22 to 0.94.
- **Abstain rate 0.974**. The abstain band (95 % target accuracy on calibration) keeps only 2.6 % of windows. In fold 0 no threshold reached 95 %, so it abstains always. With "act only when not abstaining", detection falls to 0.0002 and false confirms to 0.0001: **safe but useless**.
- Selective accuracy of the kept 2.6 %: 0.931. This is below the 0.95 calibration target, so the abstain band does not transfer to new people either.

## Exploratory, not pre-registered (written after the FAIL)
These checks explain the failure. They do not change the verdict.

| Variant | AUC | Detection | False-confirm, letters | False-confirm, rest |
|---|---|---|---|---|
| Pre-registered (held-out people) | 0.692 | 0.793 | 0.593 | 0.527 |
| Energy gate + LDA space vs letter (held-out people) | 0.660 | 0.770 | 0.514 | 0.677 |
| Person-specific (fit own day 1, calibrate and test own day 2) | 0.776 | 0.794 | 0.390 | 0.415 |

- Median log RMS (baseline units): space 0.032, letter 0.042, **rest -0.087**, noise -0.464. Rest windows carry almost the same EMG energy as key presses. Energy alone separates presses from rest with AUC 0.710 only.

> **Our take:** A key press on a keyboard is a low-force movement. With the hands resting on the keys, the "rest" windows hold tonic muscle activity of nearly the same size. So a single 0.5 s window of forearm sEMG does not tell a thumb press apart from other finger presses or from rest well enough. The separation also falls as the test moves further from the fit data. Post-hoc diagnostics (not pre-registered) give three levels: **same session** (LDA fitted and tested on odd / even files of one session; reviewer diagnostic) AUC 0.868 (range 0.61-0.97); **same person, other day** (person-specific row above) AUC 0.776, false-confirm rate on letters 0.390; **held-out people** (pre-registered) AUC 0.692. Even the same-session ceiling would very likely miss the 0.85 / FCR <= 0.10 bar. So two things cause the FAIL: the press burst is weak (the peak of the event-locked envelope is only 1.3-1.8x its minimum), and the model transfers poorly across days and people. A **designed gesture** and the owner's own recordings stay the recommended next step.

> **Our take (P6d):** The no-signal null fails for a specific reason, not because quiet EMG looks like a confirm. P6d is implemented as pre-registered: white noise with band-passed RMS = the session's 10 % quantile, then the same baseline shift. But white noise is spectrally out of distribution. Its median (log WL - log RMS) is -0.51, against -1.04 / -1.05 / -1.02 for space / letter / rest. So its LDA score lands near the class midpoint, and p is about 0.22. The 80 % detection thresholds (0.186-0.194 over the folds) lie **below** the base rate of about 0.25. So any uninformative input passes. The fix is an out-of-distribution guard and a threshold above the prior, not a different energy floor.

> **Our take (next step):** A usable confirm channel needs a **designed gesture**: a stronger or distinctive movement (for example a firm pinch or a double tap), probably several windows in a row, and a person-specific calibration. No public CC BY data set records such a gesture (to our knowledge); the owner's own recordings with a wristband could.

> **Our take:** For the trust guard this is a useful negative result. The guard must not accept a confirm from this detector. The contract already lets it abstain; the abstain band here does that for 97 % of windows.

## What this data can and cannot show
| Can show | Cannot show |
|---|---|
| Held-out-person false-confirm rate at a fixed detection rate (19 people) | Free-air or wristband micro-gestures (here a real space bar is pressed) |
| That the effect is not timing or label leakage (nulls) | False confirms per minute of continuous use (windows are cut at keylogger times, not slid over the stream) |
| Calibration (ECE 0.057) at a window mix of about 1 confirm in 4 | p at a realistic, much lower confirm base rate (FCR at a fixed threshold does not depend on it; p does) |
| | Other labs, other sleeve layouts (one lab, one layout) |

Known data limits:

| Limit | Effect on this result |
|---|---|
| Keylog alignment error: 222 of 1,968 files have a residual (`Error` column) >= 0.4 s | AUC falls with the error (0.690 at < 0.1 s, 0.592 at >= 0.4 s). But a post-hoc refit on clean files only (Error < 0.1 s) is no better: AUC 0.682, FCR-letter 0.587 (reviewer diagnostic, not pre-registered). So alignment noise does not cause the FAIL. |
| Abstain band does not transfer | Selective accuracy of kept windows is 0.931, below the 0.95 calibration target. |
| "Used = No" exclusion was a no-op | The pre-registered exclusion matched 0 files: the files marked Used = No are already absent from `CleanData`. `prep.py` now logs this match count. |
| P6e is a single repeated window | 50 calls on one all-zero window with one detector. It tests the input guard, not 50 distinct inputs. |

## Done check of card C4
"False-confirm rate at a fixed detection rate on held-out people": **measured** (above), and the result is a FAIL against the pre-registered bar. Card C4 is done as a negative result. The detector class stays importable for pipeline tests, but it is not fit for a confirm channel.

Related: [ghost P300 results](ghost-p300-results.md) · [ghost ErrP results](ghost-errp-results.md) · [EMG Toronto trust result](emg-toronto-trust-result.md) · [ghost layer work split](ghost-layer-work-split.md)
