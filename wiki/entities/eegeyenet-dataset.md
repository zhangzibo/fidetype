---
title: EEGEyeNet (EEG + eye-tracking dataset)
type: entity
tags: [dataset, eeg, eye-tracking, gaze, public, cc-by, licence-clean, not-downloaded, ghost-layer]
sources: []
updated: 2026-12-19
---

# EEGEyeNet

- **Citation:** Kastrati A., Płomecka M. B., Pascual D., Wolf L., Gillioz V., Wattenhofer R., Langer N. "EEGEyeNet: a Simultaneous Electroencephalography and Eye-tracking Dataset and Benchmark for Eye Movement Prediction." NeurIPS 2021 Datasets and Benchmarks. arXiv [2111.05100](https://arxiv.org/abs/2111.05100).
- **Link:** https://doi.org/10.17605/OSF.IO/KTV7M (OSF project `ktv7m`). Code: https://github.com/ardkastrati/EEGEyeNet.
- **Licence:** **CC BY 4.0** ("Public data are distributed under the Creative Commons Attribution 4.0 International Public License", arXiv 2111.05100; the OSF project also holds a `license.pdf`). Checked 2026-12-19.
- **Commercial use:** yes, with attribution.
- **Size:** not stated on the OSF page or in the paper. The OSF API gives no sizes for the data folders (see below).
- **Subjects:** 356 healthy adults, age 18–80 (arXiv 2111.05100).
- **Channels:** 128-channel EEG (Geodesic Hydrocel system), synchronised with an infrared video-based eye tracker (EyeLink 1000 Plus) (paper, Methods).
- **Sampling rate:** 500 Hz for EEG and for eye tracking (paper, Methods).
- **Paradigms:** pro- and antisaccade, "Large Grid" dots, visual symbol search. Benchmark tasks: left-right, direction (angle, amplitude), position (x, y).
- **Versions:** raw data, plus "minimally" and "maximally" preprocessed data (`synchronised_min`, `synchronised_max`).

## Used by
- [P21-11 deciding experiment](../questions/ghost-layer-work-split.md) (card C6): arm B (eye / behaviour) against arm C (B + EEG).

## Download status (2026-12-19): **not downloaded, blocked**
- The OSF `osfstorage` holds only the manuscript, `license.pdf` and two data-description PDFs (3.2 MB in all).
- The data sits in a linked Google Drive folder `EEGEyeNet-Data/antisaccade_task_data/{synchronised_min,synchronised_max}`. Through the OSF API and the WaterButler file API these folders list **0 files**. The linked Dropbox of the root project returns 404. The "Segmentation" component (`dr6zb`) shows folders `vss`, `zuco`, `dots`, also with 0 files.
- GitHub issue [ardkastrati/EEGEyeNet#4](https://github.com/ardkastrati/EEGEyeNet/issues/4) (2026): "The link no longer allows data download." A second user replies that the data is not theirs to share.
- **Owner action:** ask the authors (ETH Zürich / University of Zürich, N. Langer lab) for a working copy, or choose a substitute gaze + EEG set. Nothing was downloaded.

> **Our take:** without EEGEyeNet, C6 has no public set with synchronised high-density EEG and eye tracking. [bigP3BCI](bigp3bci-dataset.md) studies with a Tobii eye tracker are a partial substitute: its README says eye-gaze position and pupil diameter were recorded for hybrid BCI use in some studies.

Related: [EEG](../concepts/eeg.md) · [ghost-layer work split](../questions/ghost-layer-work-split.md) · [north star](../questions/north-star.md)
