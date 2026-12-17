# P4-43 · Paired effect of the robust EEG clamp

2026-12-16. Register and independently review before measuring paired
outcomes, per the [existing diagnostic](clamp-effect.md). Known inputs
are the [previous single-file aggregates](README.md), file digests,
sampling rates, dimensions and sample-index continuity. No new paired
outcomes enter this plan.

Use the two consumer files in the order of [P4-31](../2026-12-01-p4-31-preset-validation/validate.py)
and its GUI loader, microvolt scale, first 180 seconds at most, complete
seconds only, same mains detection and fallback. Reject any gap, unchecked
index or file digest mismatch. Never concatenate. Keep all channels.

| File | SHA-256 | Hz | Channels | Seconds | Notch Hz | Prior contacts |
|---|---|---:|---:|---:|---:|---:|
| GUI sample | cc5f303bba1270a9a236b42497dfec531c8a1e91d8540eab1e097848940395d3 | 250 | 8 | 89 | 60 | 1,844 |
| Mendeley | fbace3efd34b9d342480c59651eea26994ceea79e3df3e635aaeec1b25e87453 | 125 | 16 | 180 | 50 | 5,513 |

Use [measure](clamp_effect.py) unchanged, robust z-score off-clamp
versus ±5. Exclude the first 65 seconds. Require exact prior contact counts
and the 48,000 and 230,000 channel-sample denominators. Stop on mismatch.
Report separately per file all four cells of all six paired tables, changed
samples, changes without a preset input flag and changes missed by the
downstream repeated-extreme observer. No decoder, tuning, pooling or
population inference.

Keep ±5 if the paired state and output checks pass and all three upstream
flag types have no discordant channel-seconds. This preserves existing
behavior in the absence of evidence about decoder harm. If an upstream
flag changes, withhold the decision and investigate. If any changed
sample lacks either indicator, report clamp changes separately from
artifact flags in the diagnostic. Do not interpret a repeated output
extreme as proof of a recording fault. No SDK or preset edits.

Run from the repository root with both GPU masks −1 and OMP, MKL and
OpenBLAS threads set to 1. Use
`.venv\Scripts\python.exe -I -B experiments/2026-12-15-preset-limits/clamp_replay.py`.
Only aggregate JSON goes to stdout.
