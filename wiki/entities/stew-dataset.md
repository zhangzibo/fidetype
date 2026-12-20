---
title: STEW (Simultaneous Task EEG Workload dataset)
type: entity
tags: [dataset, eeg, workload, consumer-eeg, emotiv, cc-by, login-required, ghost-layer]
sources: []
updated: 2026-12-20
---

# STEW

- **Citation:** Lim W. L., Sourina O., Wang L. "STEW: Simultaneous Task EEG Workload Data Set." *IEEE Transactions on Neural Systems and Rehabilitation Engineering* 26(11), 2018. Dataset DOI: [10.21227/44r8-ya50](https://doi.org/10.21227/44r8-ya50).
- **Link:** https://ieee-dataport.org/open-access/stew-simultaneous-task-eeg-workload-dataset
- **Licence:** **Creative Commons Attribution** (IEEE DataPort metadata, checked 2026-12-19). The version number is not shown without login. Confirm it on the download page.
- **Commercial use:** yes, with attribution (if the licence is confirmed as CC BY).
- **Access:** "open access", but the download needs a **free IEEE account login** (IEEE DataPort page). No mirror on Mendeley Data, Kaggle or figshare was found.
- **Size:** zip 54,811,358 bytes (52 MB). 96 signal files of 19,200 rows × 14 channels, plus `ratings.txt`.
- **Subjects:** 48. Workload ratings 1–9 in `ratings.txt`; ratings for subjects 5, 24 and 42 are missing.
- **Channels:** 14 (Emotiv EPOC: AF3, F7, F3, FC5, T7, P7, O1, O2, P8, T8, FC6, F4, F8, AF4).
- **Sampling rate:** 128 Hz.
- **Paradigm:** SIMKAP multitasking test (`subNN_hi.txt`) against rest (`subNN_lo.txt`), about 2.5 min each.

## Used by
- [P21-10 workload baseline](../questions/ghost-layer-work-split.md) (card C5): band power + logistic regression against blink / EOG / forehead-EMG features alone. Result: [ghost workload results](../questions/ghost-workload-results.md), FAIL by the pre-registered rule (EEG gain +0.046 AUC, permutation p 0.20; internal benchmark).

## Download status (2026-12-20): **downloaded**
- The owner downloaded the zip from IEEE DataPort (free account login). It is in `<bci-data>/raw/stew/STEW Dataset.zip`. Not in git.
- **SHA-256:** `539aeb2c307b267548278638b2fcba16b205ce107775b7dd5b88f639367bee1d` (54,811,358 bytes).
- Content: 97 files: `ratings.txt` (45 rows) + `subNN_hi.txt` and `subNN_lo.txt` for 48 people. Each signal file is 19,200 rows × 14 columns (150 s at 128 Hz), values with the Emotiv DC offset (near 4,000).
- The licence version is still not confirmed, so results stay "internal benchmark".

> **Our take:** STEW is small and uses a consumer headset (Emotiv, 14 channels), which fits the ghost layer's consumer-hardware goal. Frontal channels (AF3, AF4, F7, F8) carry much blink and EMG power, so the artefact-only control in C5 is essential.

Related: [EEG](../concepts/eeg.md) · [ghost-layer work split](../questions/ghost-layer-work-split.md)
