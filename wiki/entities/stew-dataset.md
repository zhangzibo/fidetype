---
title: STEW (Simultaneous Task EEG Workload dataset)
type: entity
tags: [dataset, eeg, workload, consumer-eeg, emotiv, cc-by, not-downloaded, login-required, ghost-layer]
sources: []
updated: 2026-12-19
---

# STEW

- **Citation:** Lim W. L., Sourina O., Wang L. "STEW: Simultaneous Task EEG Workload Data Set." *IEEE Transactions on Neural Systems and Rehabilitation Engineering* 26(11), 2018. Dataset DOI: [10.21227/44r8-ya50](https://doi.org/10.21227/44r8-ya50).
- **Link:** https://ieee-dataport.org/open-access/stew-simultaneous-task-eeg-workload-dataset
- **Licence:** **Creative Commons Attribution** (IEEE DataPort metadata, checked 2026-12-19). The version number is not shown without login. Confirm it on the download page.
- **Commercial use:** yes, with attribution (if the licence is confirmed as CC BY).
- **Access:** "open access", but the download needs a **free IEEE account login** (IEEE DataPort page). No mirror on Mendeley Data, Kaggle or figshare was found.
- **Size:** not shown without login. 96 text files (48 people × 2 conditions) at 128 Hz × 14 channels × about 2.5 min each is about 19,200 rows per file, so a few tens of MB in all (our estimate).
- **Subjects:** 48. Workload ratings 1–9 in `ratings.txt`; ratings for subjects 5, 24 and 42 are missing.
- **Channels:** 14 (Emotiv EPOC: AF3, F7, F3, FC5, T7, P7, O1, O2, P8, T8, FC6, F4, F8, AF4).
- **Sampling rate:** 128 Hz.
- **Paradigm:** SIMKAP multitasking test (`subNN_hi.txt`) against rest (`subNN_lo.txt`), about 2.5 min each.

## Used by
- [P21-10 workload baseline](../questions/ghost-layer-work-split.md) (card C5): band power + logistic regression against blink / EOG / forehead-EMG features alone.

## Download status (2026-12-19): **not downloaded, needs the owner**
- The brief rule says: no download when a set needs an account or login. STEW needs an IEEE account.
- **Owner action:** log in to IEEE DataPort (free account), download the zip, and put it in `<bci-data>/raw/stew/` (new folder). Then a later run records SHA-256 sums in the [provenance file](../../experiments/2026-12-19-ghost-datasets/provenance.json) and adds STEW to the smoke script.

> **Our take:** STEW is small and uses a consumer headset (Emotiv, 14 channels), which fits the ghost layer's consumer-hardware goal. Frontal channels (AF3, AF4, F7, F8) carry much blink and EMG power, so the artefact-only control in C5 is essential.

Related: [EEG](../concepts/eeg.md) · [ghost-layer work split](../questions/ghost-layer-work-split.md)
