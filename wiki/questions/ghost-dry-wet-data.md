---
title: Paired dry and wet EEG for flash detection
type: question
tags: [ghost-layer, eeg, p300, datasets]
sources: []
updated: 2026-12-21
---

# Paired dry and wet EEG for flash detection

> **Our take** for [G5.2](ghost-science-roadmap.md). Use [bigP3BCI v1.0.0](https://physionet.org/content/bigp3bci/1.0.0/) Study N. The same eight people have explicitly labelled dry and wet sessions with the same task. Use calibration runs only. The [study methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC6378883/) describe fixed calibration and dynamic stopping during online testing. Different stopping times would complicate a comparison.

| Public release | Evidence for matching | Data licence and decision |
|---|---|---|
| [Study N](https://doi.org/10.13026/0byy-ry86), checkerboard P300 | The [official inventory](https://physionet.org/files/bigp3bci/1.0.0/SHA256SUMS.txt) gives each person five Train EDFs under Dry and five under Wet in separate sessions. Both orders occur. | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Select all 80 Train files. |
| [Study M](https://physionet.org/content/bigp3bci/1.0.0/), P300 | One session per person. The actual directories are ADdiff and CB. These are stimulus conditions. The inventory gives no paired electrode labels. | Same release and licence. Exclude. |
| [Brain Invaders bi2014a](https://zenodo.org/records/3266223), visual oddball | The record describes 16 active dry electrodes and 71 people. No paired wet session is specified. | [CC BY 4.0](https://api.datacite.org/dois/10.5281/zenodo.3266223). Dry-only alternative. |
| [Within-person P300 electrode sets](https://zenodo.org/records/13870023) | Four layouts from 4 to 16 electrodes. The record distinguishes site sets, with no dry versus wet assignment. | [CC BY 4.0](https://zenodo.org/api/records/13870023). Exclude. |

The [licence](https://creativecommons.org/licenses/by/4.0/) permits reuse and adaptation, including commercial use, with appropriate credit, a licence link and a statement of changes. Retain the dataset citation via the DOI and credit the source group as listed there. This comparison will transform EEG into quality summaries and flash scores. Keep the EDFs private and publish aggregates only.

## What the files establish

All 80 private copies matched the official SHA-256 list. Header checks found continuous EDF+, 16 EEG sites in µV at 256 Hz, and aligned PhaseInSequence, StimulusBegin and StimulusType channels. The [release tables](https://physionet.org/content/bigp3bci/1.0.0/) define the flash and target labels. The [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC6378883/) describes eight classification sites. All eight are in the headers. Use those sites by name. Do not infer the grid, target count, contact quality or presence of usable signals from the headers.

The [plan](../../experiments/2026-12-21-ghost-dry-wet/prereg.md) compares the two recorded setups. Each person wore the caps at different visits. Session order is imbalanced. Visit, preparation, hardware and electrode type can all contribute to a difference. A comparison across studies would introduce still more differences.
