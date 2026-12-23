---
title: EMG shift margin holdout eligibility
type: experiment
task: P11-24
updated: 2026-12-22
---

# No unused session in the local emg2qwerty release

**Blocked on independent data.** At `8bb91409`, all 108 users and all
1,135 acquisition sessions have a prior role. Neither holdout mode in the
[paired scorer](../2026-12-17-emg-heldout-shift/README.md) has an eligible
pair. This is a provenance check only. No registration or evaluation took place.

## Evidence

I compared the user and session fields of the [2021-08 release](../../references/README.md)
(`metadata.csv`) with the local HDF5 file stems and
`derived/p11-01-emg-decoder/splits.json`. The file stems and metadata sessions
matched one to one. I reconstructed the [original split](../2026-11-16-p11-01-emg-decoder/prep.py#L257-L285)
from the metadata, including the eligibility cutoff, salted user ranking and
session order. Every list matched. The disjoint roles below cover the full
inventory once. No signal, prompt, label, weight or decision file was opened.

| Prior role | Sessions | Evidence |
|---|---:|---|
| Generic training, all sessions of 100 users | 1,036 | [Normalisation](../2026-11-16-p11-01-emg-decoder/prep.py#L396-L408) and [training](../2026-11-16-p11-01-emg-decoder/train.py#L336-L345) |
| Personal training of the other eight users | 67 | [Fine-tuning](../2026-11-16-p11-01-emg-decoder/train.py#L342-L345) |
| Checkpoint selection and margin sessions a and b | 16 | [Session mapping](../2026-11-21-p11-20-emg-shift-robust/run.py#L197-L205) and [both directions](../2026-11-21-p11-23-shift-margin-steps/plan.md) |
| Track calibration | 8 | [First personal test session](../2026-11-19-p11-09-emg-trust/run.py#L122-L132) |
| Track evaluation | 8 | [Second personal test session](../2026-11-19-p11-09-emg-trust/run.py#L122-L132) |

`generic_val` aliases the margin sessions. `generic_test` aliases the two
track sessions per user. A different partition or leave-one-user-out summary
cannot create independent acquisitions. The other local EMG sources lack
the paired wrist typing inputs for the [fixed L-FL procedure](../2026-11-21-p11-20-emg-shift-robust/plan.md).

## What would unblock the comparison

For the existing personal decoders, obtain two unused compatible sessions
per included returning user, with calibration before test. A held-out-user
design would also need users absent from all historical roles and a compatible
decoder under the original rules. Verify provenance and pin a disjoint roster
before registration and independent review. Keep [gap 173](../../wiki/questions/open-gaps.md)
open. This inventory gives no new evidence about either margin.

Research only. `data.licence = "CC-BY-NC-SA-4.0"`, `data.research_only = true`.
