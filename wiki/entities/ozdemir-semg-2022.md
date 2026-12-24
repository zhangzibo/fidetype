---
title: Ozdemir 4-channel sEMG hand gestures (40 people, 2 kHz)
type: entity
tags: [dataset, emg, gestures, intent, rest, biopac, cc-by, licence-clean, firewall, f6]
sources: []
updated: 2026-12-24
---

# Ozdemir 4-channel sEMG hand gestures

This is an open forearm sEMG set from Ozdemir et al. (2022). 40 people did 9 hand and wrist gestures plus a rest state, recorded with 4 bipolar channels at 2 kHz. We downloaded the raw MATLAB part on 2026-12-24 as a fresh-people, high-rate set for the firewall shuffle and noise re-test ([survey](../questions/fresh-emg-datasets-survey.md)).

## Card

| Field | Value |
|---|---|
| Paper | Ozdemir, M. A., Kisa, D. H., Guren, O., & Akan, A. (2022). *Dataset for multi-channel surface electromyography (sEMG) signals of hand gestures*. Data in Brief 41, 107921 |
| Dataset | Mendeley Data, version 2, doi:10.17632/ckwc76xr2z.2 |
| Link | https://data.mendeley.com/datasets/ckwc76xr2z/2 |
| Licence | **CC BY 4.0** (Mendeley public API licence field, read 2026-12-24). Commercial use: **yes**, with attribution |
| Access | Open. Direct public file links. No login |
| People | 40 (equal gender split, age 18–29, per the paper) |
| Classes | 10: **rest or neutral state**, wrist extension, wrist flexion, ulnar deviation, radial deviation, grip, finger abduction, finger adduction, supination, pronation |
| Protocol | 5 cycles of the 10 gestures, 640 s per person. 30 s rest between cycles. The 5th cycle has no rest period (paper) |
| Signal | BIOPAC MP36, 4 forearm channels, Ag/AgCl electrodes, **2000 Hz** |
| Sessions | **One** per person |
| Full set | 9.5 GB in all: raw and filtered, each in CSV and MAT. We took **raw MAT only** |

## Local copy (downloaded 2026-12-24)

| Field | Value |
|---|---|
| Raw path | `D:/bci-data/raw/ozdemir2022/` (40 files `1_raw.mat` … `40_raw.mat`) |
| Size | 416,988,017 B in all; 9.6–10.7 MB per file |
| Host checksums | Mendeley API gives a SHA-256 for each file. Manifest (name, size, SHA-256, URL): `D:/bci-data/raw/ozdemir2022.manifest.tsv` |
| Verification | **40 / 40 match** in SHA-256 and size (`D:/bci-data/raw/ozdemir2022.verify.log`). Our hashes: `D:/bci-data/raw/ozdemir2022.sha256` |
| Format | MAT header "MATLAB 5.0 MAT-file" (v5 / v7, not HDF5-based v7.3). We read the 20-byte header only |
| Not downloaded | raw CSV (3.4 GB), filtered CSV (4.1 GB), filtered MAT (1.6 GB), `procedure.pptx`, `survey_responses.xlsx` (participant survey: do not download) |

## Fit for the firewall re-test

| Need | Ozdemir | Note |
|---|---|---|
| Rest class | yes | Rest as a labelled gesture, plus 30 s rest blocks between cycles |
| ≥ 20 people | 40 | |
| Several sessions | **no** | One session; no drift test |
| Rate ≥ 1 kHz | yes (2000 Hz) | Tests the shuffle and 3× noise leak at a high rate |
| Licence | CC BY 4.0 | Commercial-safe |

> **Our take:** use this set for the label-free plausibility gate at 2 kHz on fresh people. With only 4 channels, the channel-correlation feature has 6 pairs, so expect it to be weak. Spectrum and envelope features should carry the gate. Before the prereg, check how the labels and the cycle-rest blocks are stored in the MAT struct. The dataset's MATLAB script `EMG_gesture_segmentation.m` ("automatic segmentation of gesture moments", Mendeley file note) suggests that the labels come from automatic segmentation, not from stored markers.

## Related

[EMG-EPN-107](emg-epn-107.md) · [GRABMyo](grabmyo.md) · [Fresh sEMG survey](../questions/fresh-emg-datasets-survey.md) · [Firewall EMG input checks results](../questions/firewall-emg-gates-results.md)
