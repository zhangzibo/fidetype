# Timing controls · read-only admission and proposed amendment

2026-12-17, source base `9ad24b81`. [Original plan](plan.md) ·
[EMG plan](emg-plan.md) · [read-only checks](live_bindings.py).
No signal fit or new timing score. Commit and independently review the
changes before running. A CPU slot and approval for any private scratch
outputs are still needed.

## What the local inputs support

Run `.venv\Scripts\python.exe -I -B experiments/2026-12-07-p6-15-timing-only/live_bindings.py`
with both GPU masks at −1 and OMP, MKL and OpenBLAS thread counts at 1.
This checks the local split fingerprints, labels and groups, submission
bindings and control coverage. It reads Toronto cache labels and file
indices only. It does not verify all raw signal bytes or reproduce scores.

| Input | Verified locally | Remaining work |
|---|---|---|
| KT-sEMG | 29 CSVs, 20,979,463,203 bytes total, largest 1,519,236,203 below the adapter limit. All 290 run and burst units match. 172 test bursts, 28,863 recognized keys in six runs. | Both cross-session LDA submissions bind. Refit both arms, including the exact recording lengths, UTC offsets and clipped windows. Check real accuracy against [the baseline](../2026-11-16-p6-02-scorer/results/kt.json). |
| Toronto | 3,089 units match, including the cached sentence composition. 551 test sentences, 17,087 key placements across 19 participants. All nine CNN submissions bind. | Rebuild from RHD before filtering. Check the two arm alignments, corpus and recording order. Keep the three regimes separate. |
| Synchronous SpanishBCBL | 20 of 80 blocks match the [original roster](original-meg-index.md). All per-ID trial counts and training key counts match. Train, validation and test have 38,204, 4,855 and 8,423 eligible keys. | Refit both input arms. No historical signal digest exists. Report identity limits and real reproduction separately. |

For Toronto, use the [historical trainer](../2026-11-11-emg-toronto/train.py)
and the [test prediction mapping](../2026-11-11-emg-toronto/trust.py).
Use xsession, calib_a and four xsubject folds per arm. The calibrated
fit-side calib_b model does not produce the later T2 test predictions.
These key diagnostics do not test the beam or guard. The existing producer
writes window caches and checkpoints. Do not run it with read-only approval.
For each EMG regime one paired fit could support all policies only after
review of a shared-fit implementation that verifies identical decoder,
reference and split inputs and computes each submission binding separately.
The existing CLI repeats the fit per submission.

## Synchronous MEG correction and extension

The original index guide counts 11 subject IDs. The local sidecars map
them to **10 distinct people**. Keep one regression per recording ID.
Sum each person's eligible keys and hits across their IDs before paired
resampling. The runner now does this when participant metadata is present.
Use the validated original subset only. Do not pass the expanded cache
index to the generic runner. The new in-memory selection returns the same
rows as the historical index builder without writing any private index.

For the pending shared MLP extension, follow the [decoder stage](../2026-11-08-m2-real-keystroke/run.py)
and [configuration](../2026-11-08-m2-real-keystroke/config.json).
Assign noise ordinals in original sidecar order before grouping, then
process IDs in numeric order. Each arm uses the same eligible trials and
labels, 10 bins from −0.2 to +0.3 seconds, and seed 0. Fit LR by grouped
three-fold CV and the shared subject-embedding MLP on CPU. Keep the
training-trial holdout and best loss across 40 epochs. Select separately
in each arm by validation key accuracy, then lower NLL, then LR on a tie.
Report both fixed models and the selected key decoder with the original
paired accuracy rule. Compare real totals to the [historical report](../2026-11-08-m2-real-keystroke/results/decoder.json).
Flag any mismatch. Do not select on test. This extension still needs code
and review. It cannot establish the downstream LM or policy effect.

## Planning estimates, one CPU thread

- KT first. Allow 0.5–1.5 hours per invocation. The earlier streamed
  [scorer](../2026-11-16-p6-02-scorer/run.py) took 2,144 s including
  guard work. The current whole-CSV reader holds several arrays at once.
  Check RAM before admission or validate a bounded reader against it.
- MEG LR pair roughly 15–60 minutes. The original per-ID fit timers
  sum to 348.3 s. Allow another 0.5–2 hours for both CPU MLP fits,
  subject to a generated timing pilot. The old MLP ran on GPU.
- Toronto has the largest uncertainty. [Original work](../2026-11-11-emg-toronto/results.md)
  used 46 s for prep and 48 GPU minutes for nine training runs.
  Twelve fits across two arms and three regimes would take roughly
  11–53 CPU hours **if** CPU runs 10–50 times slower per average fit.
  Repeating for all three policies would triple that budget. Measure a
  generated batch first. These are scheduling scenarios, not CPU timings.

[Earlier observations](observations-2026-12-12.md) cover both emg2qwerty
oracle submissions and the standalone bigP3BCI diagnostic. The
[metrics page](../../wiki/concepts/error-metrics.md) describes the control.
Historical cards remain unchanged. The async MEG leaderboard entries
cannot stand in for synchronous key decoding. P6-15 remains open.
