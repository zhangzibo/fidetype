---
title: Ghost layer multi-session data inventory (G1.1.1)
type: question
tags: [ghost-layer, datasets, multi-session, session-shift, calibration, inventory, internal]
sources: []
updated: 2026-12-20
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Ghost layer multi-session data inventory

This page answers task G1.1.1 of the [ghost science roadmap](ghost-science-roadmap.md#g11-session-top-up-design). The question: which public datasets on this machine have **2 or more sessions per person**? Session top-up (G1.1), the update gate (G1.2) and drift (G1.4) all need such data.

## Method

- Data root: `<bci-data>` = `$FIDETYPE_BCI_DATA`, else `~/bci-data` (here a junction to `D:/bci-data`). Nothing on this page comes from the repo.
- We counted from **file names, folder names, label files and event logs only**. We fitted no model and read no signal samples.
- "Session" = what the dataset calls a session (a separate recording visit). "Trial" = the labelled unit that a ghost detector scores. The unit differs per dataset, so the table names it.
- Counts were made on 2026-12-20. The Eye-BCI counts are in `<bci-data>/derived/2026-12-21-ghost-topup-curve/inventory_eyebci_counts.json` (outside the repo).

## Inventory: ghost-signal datasets on disk

| Dataset | Licence | Ghost signal | People | People with ≥ 2 sessions | Sessions per person | Trials per session (unit) | Use for G1 |
|---|---|---|---|---|---|---|---|
| [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md) | CC BY-NC-ND 4.0 (internal benchmark only) | error (ErrP) | 6 | **6** | 2 (50–643 days apart) | 489–574 cursor moves, 10 runs; errors 89–129 per session (table below) | **yes: G1.1.2–G1.1.4, G1.1.6** |
| [Eye-BCI P300 4-letter](../entities/eye-bci-p300-speller-dataset.md) | CC0 1.0 | surprise / relevance (P300) + eye | 31 | **17** (15 with 3, 2 with 2) | 1–3; 63 sessions in all | 40 character trials × 18 flashes = 720 flash cues (2 sessions: 39 trials, 702 flashes) | **blocked**: cue times are off by about 3.9 s ([C6 Stage 3](ghost-deciding-results.md#stage-3-two-or-more-sessions-eye-bci-p300-4-letter)) |
| [Toronto sEMG typing](../entities/toronto-semg-typing-dataset.md) | CC BY 4.0 | confirm / yes (key-press EMG), candidate | 19 | **19** | 2 (T1, T2 on different days) | 490–520 key presses (A–Z, 20 each), plus 250–324 space presses | yes, for an EMG confirm top-up (not ErrP) |
| [KT-sEMG (Nokia)](../entities/kt-semg-dataset.md) | CC BY 4.0 | confirm / yes (C4) | 1 | **1** | 29 runs on 21 days, 2019-10-16 to 2020-11-04 | 106–13,334 keystroke log lines per run | yes for G1.4 (long drift); one person only |
| [bigP3BCI Study A](../entities/bigp3bci-dataset.md) (local subset) | CC BY 4.0 | surprise (P300) | 13 | 0 | 1 (`SE001` only) | — | no |
| [bigP3BCI Study C](../entities/bigp3bci-study-c-dataset.md) | CC BY 4.0 | error (ErrP) | 19 | 0 | 1 | — | no |
| [bigP3BCI Study H](../entities/bigp3bci-study-h-dataset.md) | CC BY 4.0 | error + eye | 16 | 0 | 1 | — | no |
| [ds006593](../entities/ds006593-cbci-matrix-multimodal-dataset.md) | CC0 | surprise (P300) + eye | 21 | 0 | 1 (`ses-01` only) | — | no |
| [EEGMMI](../entities/eegmmidb-dataset.md) | ODC-By 1.0 | intent / rest | 109 | 0 | 1 (14 runs in one visit) | — | no |
| [STEW](../entities/stew-dataset.md) | CC BY (version not confirmed) | workload | 48 | 0 | 1 (rest + task) | — | no |
| [EEGEyeNet](../entities/eegeyenet-dataset.md) | CC BY 4.0 | (C6 candidate) | — | — | not downloaded | — | no |

### BNCI 013-2015 per person (from the C2 epoch cache labels)

| Person | Session 1 trials (errors) | Session 2 trials (errors) |
|---|---|---|
| 1 | 489 (118) | 555 (117) |
| 2 | 506 (113) | 574 (129) |
| 3 | 498 (99) | 538 (89) |
| 4 | 493 (103) | 559 (108) |
| 5 | 565 (119) | 558 (122) |
| 6 | 556 (113) | 546 (92) |
| All | 3,107 (665) | 3,330 (657) |

Source: `subject`, `session`, `run` and `y` arrays of `<bci-data>/derived/2026-12-19-ghost-errp/epochs_cache.npz`. These are the C2 epochs (C2 prereg §2), so they match the C2 and C2b splits.

### Eye-BCI sessions per person (from the zip file lists)

| Sessions | People |
|---|---|
| 3 | S02, S03, S04, S05, S07, S08, S09, S12, S13, S14, S15, S16, S17, S18, S23 (15) |
| 2 | S10, S25 (2) |
| 1 | S01, S06, S11, S19, S20, S21, S22, S24, S26–S31 (14) |

Trials: the run-length count of `"SeqNN: X"` flash cues in each `_sync.csv` `Cues` column is 720 in 61 sessions and 702 in 2 sessions (S08/Sess02, S16/Sess01). With 18 flashes per trial ([entity page](../entities/eye-bci-p300-speller-dataset.md)), that is 40 and 39 trials.

## Off disk: bigP3BCI studies with ≥ 2 sessions

The full bigP3BCI checksum list (`<bci-data>/raw/bigp3bci/SHA256SUMS.txt`) has these session folders. None of these studies is on disk. G1.1.5 ("repeat on P300, bigP3BCI multi-session") needs a download first.

| Study | People with ≥ 2 sessions | Sessions per person (people) |
|---|---|---|
| B | 13 of 19 | 1 (6), 2 (3), 3 (3), 4 (3), 6 (2), 7 (1), 8 (1) |
| F | 10 of 10 | 3 (10) |
| K | 3 of 5 | 1 (2), 2 (3) |
| N | 8 of 8 | 2 (8) |
| O | 18 of 18 | 2 (18) |
| P | 19 of 19 | 2 (19) |
| Q | 36 of 36 | 2 (1), 3 (35) |
| R | 20 of 20 | 2 (20) |

Licence: CC BY 4.0, the same as the local studies. Trials per session are not counted, because the files are not here.

> **Contradiction:** the [bigP3BCI entity page](../entities/bigp3bci-dataset.md) says "14 studies (A–N)". The checksum list has 18 study folders (A–R). We did not change the entity page here. A later lint must check the PhysioNet page.

## Other multi-session data on disk (not a ghost signal yet)

These sets have ≥ 2 sessions per person. They serve the text decoder, not a ghost detector. They can still test a top-up or drift rule on a decoder output.

| Dataset | Licence | Signal | People with ≥ 2 sessions | Sessions per person | Trials per session (unit) |
|---|---|---|---|---|---|
| [emg2qwerty](../entities/emg2qwerty.md) | CC BY-NC-SA 4.0 (research only) | wrist sEMG typing | 105 of 108 | 1–18 (median 12); 1,135 sessions | 3,904–6,053 keystrokes (median 4,599), from `metadata.csv` |
| [Gaddy silent speech](../entities/gaddy-silent-speech-dataset.md) | CC BY 4.0 | facial sEMG | 1 of 1 | 7 silent + 7 voiced + 10 voiced-only session folders | not counted |
| [Penn RAM FR1 (ds004789 subset)](../entities/penn-ram-memory-datasets.md) | CC0 | iEEG, free recall | 30 of 30 on disk | 3 (22), 4 (7), 5 (1) | not counted |
| Brain-to-Text '24 (T12) | CC0 1.0 | intracortical speech | 1 of 1 | 24 dated session files (2022-04-28 to 2022-08-25) | not counted |
| [Willett handwriting](../entities/willett-handwriting-2021.md) (T5) | CC0 | intracortical handwriting | 1 of 1 | 11 dated session folders | not counted |
| FALCON H2 (T5) | data CC BY 4.0 (DANDI) | intracortical handwriting | 1 of 1 | 47 dated NWB files over 3 splits | not counted |
| [THINGS-EEG2](../entities/things-eeg2-dataset.md) (sub-01, sub-02 only) | CC BY 4.0 (images: research only) | visual EEG | 2 | not counted (zips hold preprocessed files) | not counted |

## What this means for G1

- **BNCI 013-2015 is the only local ErrP set with 2 sessions per person.** It has 6 people. Its licence is NC-ND, so every G1.1 ErrP number is an internal benchmark. It cannot back a shipped default by itself.
- **No local P300 set with ≥ 2 sessions is usable now.** Eye-BCI has the sessions but not valid cue times. G1.1.5 needs a bigP3BCI multi-session download (studies F, N, O, P, Q or R) and an owner download decision.
- **The sEMG sets are the licence-clean multi-session option.** Toronto (19 people × 2 days) fits a confirm-detector top-up test. KT-sEMG (1 person, 21 days over 13 months) fits G1.4 drift.

> **Our take:** a licence-clean ErrP set with ≥ 2 sessions is the main data gap for G1. bigP3BCI Study C (ErrP, CC BY 4.0) has one session only. A search for a second-session ErrP set fits under G2.1 or G3.1 data search.

Related: [ghost science roadmap](ghost-science-roadmap.md) · [C2b ErrP recalibration results](ghost-errp-recal-results.md) · [top-up curve prereg](../../experiments/2026-12-21-ghost-topup-curve/prereg.md)
