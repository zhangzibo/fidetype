---
title: bigP3BCI (P300 speller dataset)
type: entity
tags: [dataset, eeg, p300, speller, als, public, cc-by, licence-clean, local-subset, ghost-layer]
sources: [gorenshtein-agents-bci]
updated: 2026-12-19
---

# bigP3BCI

- **Citation:** Mainsah B., Fleeting C., Balmat T., Sellers E., Collins L. "bigP3BCI: an open, diverse and machine learning ready P300-based brain-computer interface dataset." Version 1.0.0. PhysioNet, 2025. https://doi.org/10.13026/0byy-ry86
- **Link:** https://physionet.org/content/bigp3bci/1.0.0/
- **Licence:** **CC BY 4.0** (PhysioNet page, checked 2026-11-29 and 2026-12-19). No login needed.
- **Commercial use:** yes, with attribution.
- **Size:** 44.6 GB uncompressed, 10.3 GB zip (PhysioNet page). 14 studies (A–N).
- **Signal:** EEG at 256 Hz, EDF+ files converted from BCI2000 `.dat`. Some studies add Tobii Pro X2-30 eye-tracker channels (dataset README).
- **Content (from [Gorenshtein et al. 2026](../sources/gorenshtein-agents-bci.md)):** several P300 speller studies. Four studies (B, F, L, N) recorded people with ALS: 3,395 online selections from 47 participants over 9 sessions, online accuracy 0.816 (some participants below 0.50). The other studies are able-bodied. The corpus stores binary stimulus-flash indicators, **not** an online decoder posterior.
- **Status:** local subset (Study A, RC paradigm). See below.

## Fit for Fidetype
| Use | Fit | Why |
|---|---|---|
| Trust-guard evaluation on non-invasive EEG text entry | ✔ | real speller selections with known targets, CC BY, people with ALS |
| Decoder confidence | ~ | must be reconstructed from calibration EEG (no posterior stored) |
| Continuous typing / sentence decoding | ✘ | discrete letter selections, copy-spelling |

> **Our take:** a licence-clean EEG set where the target users (ALS) are present. It is a candidate for a matched-coverage guard test against the deterministic gate of Gorenshtein et al. Not planned yet.

## Local copy (Study A subset)
- **What:** Study A, row-column (RC) paradigm, Train and Test, 13 participants, one session each: 130 EDF files, 1,068,674,412 bytes. It was downloaded before 2026-12-19 for the P300 experiments (for example `experiments/2026-12-07-p300-unseen-prompts/`). P21-04 did not download it again.
- **Why a subset:** the full set is 44.6 GB. Study A is enough for a first single-trial P300 detector. Other studies (ALS, eye tracker) can come later when a card needs them.
- **File facts (smoke load):** 114 channels per file: 32 `EEG_*` channels (F3, Fz, F4, T7, C3, Cz, C4, T8, CP3, CP4, P3, Pz, P4, PO7, PO8, Oz, FP1, FP2, F7, F8, FC5, FC1, FC2, FC6, CPz, P7, P5, PO3, POz, PO4, O1, O2) plus 82 stimulus and state channels (one per speller key, `StimulusType`, `StimulusBegin`, `StimulusCode`, `CurrentTarget`, …). Study A has no eye-tracker channels. Sampling rate 256 Hz.
- **Path:** `<bci-data>/raw/bigp3bci/bigP3BCI-data/StudyA/` (outside the repo).
- **Checksums:** `<bci-data>/raw/bigp3bci/studyA-rc.sha256`. On 2026-12-19 `sha256sum -c` passes, and all 130 hashes appear in the PhysioNet `SHA256SUMS.txt` (saved next to it). Details in the [provenance file](../../experiments/2026-12-19-ghost-datasets/provenance.json).

## Used by
- [P21-08 surprise detector](../questions/ghost-layer-work-split.md) (card C3): P300 with the full montage and a 4-channel consumer subset.
- Loads in the [ghost dataset smoke script](../../experiments/2026-12-19-ghost-datasets/smoke_load.py).

Related: [public datasets survey](../questions/public-datasets.md) (lists BigP3BCI studies A–F via MOABB / NEMAR) · [EEG](../concepts/eeg.md)
