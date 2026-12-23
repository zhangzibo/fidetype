---
title: Firewall ErrP false alarms per hour (F5.2.2 + F5.2.3)
type: question
tags: [firewall, agent-safety, errp, error-detection, eeg, false-alarms, always-on, public-data, cc-by]
sources: []
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall ErrP false alarms per hour (F5.2.2 + F5.2.3)

> **Public data.** All numbers on this page come from [Iwane 2023](../entities/iwane-2023-errp-multisession.md) (Zenodo 6415455, **CC BY 4.0**, commercial use allowed with attribution). No weights are saved. Per-window scores, per-person thresholds and per-person rates stay in `<bci-data>/derived/2026-12-23-firewall-errp-false-alarms/`. Prereg: [prereg.md](../../experiments/2026-12-23-firewall-errp-false-alarms/prereg.md) (SHA-256 `1b710898…4842b`, frozen 2026-12-23 before any EEG sample was read for this card). Aggregate numbers: [summary.json](../../experiments/2026-12-23-firewall-errp-false-alarms/results/summary.json), [run.log](../../experiments/2026-12-23-firewall-errp-false-alarms/results/run.log).

> **Lab trials, not agent previews.** The "no-error" stretches are a person moving a cursor with a joystick in a lab task. No agent action and no preview was shown. The detector is the [G1.1.10](ghost-iwane-fresh-results.md) cursor-rotation detector. A real firewall would see other events (text, icons, tool previews) and other no-error activity (reading, typing). The [pairing assumption](firewall-replay-harness.md#5-pairing-assumption-box-f221) applies.

## Question

The firewall uses an ErrP score as a veto after a preview (T2) or after a result (T1) ([risk tiers](firewall-risk-tiers.md)). How often does the detector say "that was wrong" when nothing was wrong? We ran it on every 62.5 ms over the S2 no-error time of 16 people (7.07 h), as if it were always on.

## Verdict

**Primary (S2, 5 % operating point, always on): FAIL.** 1,437 false vetoes per hour, person bootstrap 95 % CI [1,128, 1,757]. The pass limit was an upper bound below 0.95 per hour. The result is about 1,500 times that limit. All 16 people are above the limit (per-person median 1,310, range 585–2,940 per hour).

| Pre-stated line | Result |
|---|---|
| **Primary: S2, OP-5, sliding, upper bound < 0.95 per hour** | **FAIL** (1,437 per hour; lower bound 1,128) |
| S-S3: the same on S3 | **FAIL** (1,506 [1,189, 1,844]) |
| S-CAL: the same on the 48 eye-movement calibration files | **FAIL** (2,917 [2,758, 3,051]) |
| S-T5: marker-locked FPR at OP-5 transfers from S1 to S2 (upper bound ≤ 0.10) | **transfers** (5.3 % [2.6, 8.4]) |
| S-T1: the same at OP-1 (upper bound ≤ 0.03) | **does not transfer**, narrowly (1.7 % [0.6, 3.2]) |
| Pre-stated expectation | FAIL by a wide margin. It came true. |

So the detector works as a check at one moment (the threshold carries over to a new day). It does not work as an always-on trigger.

## Main table

Rates are false vetoes per hour on eligible no-error time (error trials from marker − 1 s to trial end + 1 s and online feedback to 1 s after it ends are excluded). One event per 1.05 s dead time, so the largest possible rate is about 3,430 per hour. CI = person bootstrap, 2,000 reps. "Marker-locked" = one 0–0.70 s epoch at the marker of each eligible correct trial (S2: 4,370 epochs) or error trial (≥ 20°, no feedback in the epoch: 1,881).

| Operating point (from S1 cal only) | S2 sliding, per h | S2 windows that fire | S3 sliding, per h | Eye-movement files, per h | Shuffled-label null N1, S2, per h | S2 marker-locked FPR (%) | S2 marker-locked hit rate (%) | At 60 previews per h | At the Iwane pace (658 per h) |
|---|---|---|---|---|---|---|---|---|---|
| **OP-5** (95th pct of correct epochs) | **1,437** [1,128, 1,757] | 13.7 % | 1,506 [1,189, 1,844] | 2,917 [2,758, 3,051] | 1,728 [1,382, 2,082] | 5.3 [2.6, 8.4] | 60.6 | 3.2 | 35 |
| OP-1 (99th pct) | 827 [580, 1,088] | 6.9 % | 892 [638, 1,154] | 2,570 [2,295, 2,803] | 1,031 [685, 1,393] | 1.7 [0.6, 3.2] | 43.2 | 1.0 | 11 |
| OP-τ (`decide`) | 2,236 [1,858, 2,598] | 30.3 % | 2,294 [1,960, 2,644] | 3,171 [3,062, 3,258] | 2,828 [2,259, 3,314] | 19.0 [10.1, 29.5] | 80.8 | 11.4 | 125 |
| OP-τδ (outside the abstain band) | 1,816 [1,393, 2,242] | 22.4 % | 1,866 [1,466, 2,273] | 3,073 [2,916, 3,199] | 2,664 [2,049, 3,195] | 11.9 [5.2, 20.6] | 71.4 | 7.1 | 78 |
| OP-5s (95th pct of S1 cal sliding windows) | 566 [391, 768] | 3.6 % | 675 [477, 917] | 2,359 [2,043, 2,637] | 1,498 [1,195, 1,804] | 0.6 [0.1, 1.2] | 32.2 | 0.4 | 4 |
| OP-1s (99th pct, sliding) | 133 [60, 221] | 0.7 % | 183 [103, 276] | 1,487 [1,059, 1,923] | 564 [385, 792] | 0.0 [0.0, 0.1] | 9.4 | 0.0 | 0 |
| OP-fix-0.25 (prototype `irreversible`) | 2,428 [2,053, 2,788] | 36.5 % | 2,487 [2,156, 2,823] | 3,226 [3,138, 3,297] | 3,494 [3,456, 3,528] | 24.3 [13.0, 37.3] | 84.9 | 14.6 | 160 |
| OP-fix-0.50 (prototype `undoable`) | 1,556 [1,223, 1,900] | 15.6 % | 1,610 [1,314, 1,944] | 2,969 [2,802, 3,109] | 213 [11, 577] | 6.0 [3.1, 9.2] | 63.6 | 3.6 | 39 |
| OP-fix-0.75 (prototype `safe`) | 788 [514, 1,087] | 7.2 % | 823 [558, 1,129] | 2,464 [2,023, 2,804] | 0 [0, 0] | 1.8 [0.5, 3.6] | 42.7 | 1.1 | 12 |
| OP-par (above every S1 cal window) | **5.5** [2.4, 9.0] | 0.04 % | 12.1 [4.3, 24.4] | 316 [92, 617] | 30 [7, 67] | 0.0 [0.0, 0.0] | **0.5** | 0.0 | 0 |

Exact Poisson 95 % intervals are in `summary.json`; for the real detector they are narrower than the bootstrap intervals (S2 OP-5: [1,410, 1,466]; S2 OP-par: [3.9, 7.5]). The verdicts use the wider bound.

## What the numbers say

1. **Off-marker windows look like errors to this detector.** At OP-5, 5 % of S1 cal correct epochs fire by construction, but 13.7 % of S2 no-error windows fire. The 95th percentile of p over S1 cal sliding windows (median 0.81 over people) is far above the 95th percentile over marker-locked correct epochs (median 0.48). The detector was fitted only on epochs that start at a marker.

   > **Our take:** this is consistent with off-marker windows being outside what the detector learned. A reviewer's post-hoc check (people a1–a3, not pre-registered) supports it: p of adjacent windows correlates 0.72–0.80, and the Spearman correlation between window amplitude and p is 0.40–0.49. So p follows slow, large signal changes, not only error responses.
2. **The null is about as bad.** At OP-5 the shuffled-label detector gives 1,728 per hour against 1,437 for the real one. It fires on fewer windows (9.8 % against 13.7 %) but in more separate events. This is consistent with false vetoes in always-on use that come mostly from thresholds applied to off-marker windows, not from error-like brain activity in no-error time.
3. **Strict thresholds do not save always-on use.** OP-par (above the highest S1 cal window of that person) still gives 5.5 per hour on S2 (10 of 16 people above 0.95 per hour), and it keeps only 0.5 % of the error hits.
4. **Event-locked use is a different scale.** At OP-5 the marker-locked false-positive rate is 5.3 %. At 60 previews per hour that is 3.2 false vetoes per hour, and the detector still catches 60.6 % of errors. Always-on is 41 times worse than one check per trial at the Iwane pace (ratio 41 [31, 69]). But even event-locked, OP-5 at 60 previews per hour gives 3.2 false vetoes per hour, about 3 times the 0.95 line. Only OP-1 (1.0 per hour, 43 % of errors caught) and OP-5s (0.4 per hour, 32 % caught) come near it. Each false veto is a confirm cost, not a wrong action.
5. **Where the false events fall** (S2, OP-5, 10,161 events): 26 % within −1 s … +1.05 s of a correct-trial marker, 25 % elsewhere inside a correct trial, 49 % between trials.
6. **Eye movements make it worse.** On the eye-movement calibration files, 62 % of windows fire at OP-5 (2,917 per hour).

   > **Our take:** this is consistent with eye activity that reaches the 8 fronto-central channels through the earlobe reference. We did not test this directly.

## Comparison line (F5.2.3)

Smart speakers misactivate at up to **0.95 per hour**: Dubois D. J., Kolcun R., Mandalari A. M., Paracha M. T., Choffnes D., Haddadi H. "When Speakers Are All Ears: Characterizing Misactivations of IoT Smart Speakers." *PoPETs* 2020(4):255–276, doi:[10.2478/popets-2020-0072](https://doi.org/10.2478/popets-2020-0072). The abstract says "we observed cases of 0.95 misactivations per hour". **This is the worst case, not an average:** a Google Home Mini while it played The West Wing, a show with dense dialogue. The authors' [study page](https://moniotrlab.khoury.northeastern.edu/publications/smart-speakers-study-pets20/) gives lower per-device rates, for example 0.40 per hour (Echo Dot 2nd generation, wake word "Echo") and 0.38 per hour (HomePod). The same page gives 4.26 activations per hour for The West Wing summed over all devices. The setting is TV audio near a speaker, not a person at a desk.

**One line:** run always on, the Iwane ErrP detector at its 5 % point raises about 1,437 false vetoes per hour on S2, about 1,500 times the worst published smart-speaker misactivation rate (0.95 per hour); even the strictest S1-calibrated threshold gives 5.5 per hour and catches 0.5 % of errors.

> **Our take:** this supports the firewall design as it is. The ErrP is read only in the post-preview event window after a preview or a result (the detector reads 0–0.70 s of t0 … t0 + 0.8 s, [event clock](firewall-replay-harness.md#11-event-clock)), never as a free-running trigger. It is never the only veto (rule D2), and T0 gives it no role. A false veto costs a confirm or an undo, never an action. At one check per preview and the 5 % point, the cost is about 3 extra confirms per hour of 60 previews. The detector must not be used to "listen" for errors between actions. A detector for that use would need training on off-marker windows as negatives, and it is a different card.

## Sensitivities (reported only)

| Arm | S2 OP-5 per h | S3 OP-5 per h |
|---|---|---|
| Primary (strict zones) | 1,437 [1,128, 1,757] | 1,506 [1,189, 1,844] |
| Loose zones (error marker ± 1 s only) | 1,450 [1,137, 1,765] | 1,516 [1,197, 1,854] |
| Online feedback not excluded | 1,443 [1,134, 1,761] | 1,516 [1,197, 1,852] |
| Without a4 (channel-order flag) | 1,473 [1,155, 1,833] | 1,545 [1,216, 1,899] |

No arm changes a verdict. S1 cal in-sample (the data the thresholds come from) gives 1,863 per hour at OP-5 and 840 per hour at OP-5s, so the problem is not a day shift.

## Checks

- I0: all freeze hashes match. I1: the MD5-verified extracted copy is used. I2: markers equal the `.txt` trials in all 480 runs. I3: every window and epoch count equals the frozen `stretch_counts.txt`.
- I4: the M0 p on the parent's R trials equals the parent output exactly (max \|Δp\| 0 on S2 and S3); the S2 detector AUC is 0.8978, equal to the parent.
- I5: the sliding code path at a marker gives the marker-locked p (max \|Δp\| 1.1e-16). No eligible window overlaps an excluded zone (asserted on every window).
- No amendment. Runtime 243 s for the full run. `run.py` was then changed in logging only (aggregate window counts, no per-person thresholds in the log) and re-run from the checkpoints (30 s); every value in `summary.json` except `run_py_sha256` and `runtime_s` is identical.

## Limits

- **Lab task, not agent previews** (box at the top). Off-marker windows here are joystick control, waiting and the S3 answer periods.
- **The detector was not built for always-on use.** It was fitted on marker-locked epochs only. This card measures the shipped recipe in a use it was not made for, because a deployment could make that mistake.
- **One dataset, 8 channels, earlobe reference.** Eye activity leaks into the channels.
- **No artefact rejection and no no-signal gate.** A gate would block some windows (for example eye movements), and it would also block actions.
- **The dead time (1.05 s) sets the event count.** A longer dead time lowers the counts. To reach 0.95 per hour while 13.7 % of windows fire, it would need a dead time of the order of an hour, which no event-based use allows.
- **The comparison line is a different product and setting.** It is a scale reference, not a safety limit.

## Next

- F5.3 quality sweep and F7 replay: use the marker-locked rates (about 3 false vetoes per 60 previews at OP-5), not the always-on rates.
- A possible later card: a detector trained with off-marker negatives, for an "attention between actions" use. It needs its own prereg.

Related: [firewall roadmap](firewall-science-roadmap.md#f52-false-alarms) · [risk tiers](firewall-risk-tiers.md) · [replay harness](firewall-replay-harness.md) · [Iwane fresh test](ghost-iwane-fresh-results.md) · [Iwane 2023](../entities/iwane-2023-errp-multisession.md) · [error-related potentials](../concepts/error-related-potentials.md)
