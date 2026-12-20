---
title: OpenNeuro ds006593 (cBCI Matrix Multimodal, EEG + eye tracking)
type: entity
tags: [dataset, eeg, eye-tracking, p300, speller, dry-eeg, public, cc0, licence-clean, ghost-layer]
sources: []
updated: 2026-12-20
---

# OpenNeuro ds006593: cBCI Matrix Multimodal

- **Citation:** Celik B., Memmott T., Lawhead M., Ananthoju S., Erdogmus D. "Multimodal Sensor Fusion for EEG-Based BCI Typing Systems." *Proc. 11th International Brain-Computer Interface Meeting*. doi:[10.3217/978-3-99161-050-2-196](https://doi.org/10.3217/978-3-99161-050-2-196). Dataset doi:10.18112/openneuro.ds006593.v1.0.0. The dataset also asks users to cite BciPy (Memmott et al., *Brain-Computer Interfaces* 8(4), 2021).
- **Link:** https://openneuro.org/datasets/ds006593/versions/1.0.0. Files from the public S3 bucket `s3://openneuro.org/ds006593/` (no account).
- **Licence:** **CC0** (`dataset_description.json`, field `License`, read 2026-12-20).
- **Commercial use:** **yes** (public domain dedication).
- **Size:** 243 files, 646,369,679 bytes (0.65 GB, S3 listing 2026-12-20). The earlier [options page](../questions/ghost-c6-dataset-options.md) gave 0.46 GB from GraphQL; the S3 listing is the measured value.
- **Subjects:** 21 (mean age 23.6 ± 3.1, control participants, README). Northeastern University, 2023.
- **Sessions:** 1 per person, 1 run (`ses-01`, `task-MatrixCalibration`, `run-01`). The study description names copy-spelling data too, but the release holds only the calibration task.
- **EEG:** DSI-24 dry cap (Wearable Sensing), 19 channels (P3, C3, F3, Fz, F4, C4, P4, Cz, Pz, Fp1, Fp2, T3, T5, O1, O2, F7, F8, T6, T4), 300 Hz, linked-ear reference. BrainVision `.vhdr/.vmrk/.eeg` (BIDS 1.7.0). About 920 s per run (our smoke load).
- **Eye tracker:** Tobii Pro Nano, 60 Hz (README). `et/*_eyetracking.tsv`: `left_x/y`, `left_pupil`, `right_x/y`, `right_pupil`, `device_ts`, `system_ts`, `lsl_timestamp`.
- **Sync:** the eye file carries LSL time stamps. The BIDS EEG file has no LSL column; events are in EEG samples. Trigger offsets were checked with a photodiode, violations over ±10 ms were not allowed (README). Our check on sub-S001: eye 55,200 rows at 60.0 Hz = 920.0 s; EEG 920.3 s.
- **Paradigm:** single-character presentation from a 6 × 6 matrix (26 letters, `_`, `<`) at 4 Hz. 100 inquiries of 10 letters: 1 target and 9 non-targets; in 10 % of inquiries no target is shown (README).
- **Events:** `events.tsv`, two rows per flash: `target` / `nontarget` plus the symbol. sub-S001: 90 target, 910 non-target flashes.
- **Format notes:** `sourcedata/bcipy_metadata/` holds BciPy parameters and `matrix.png` (screen layout for gaze mapping).

## Used by
- [P21-11 deciding experiment](../questions/ghost-layer-work-split.md) (card C6), surprise / relevance arm: target flash vs non-target flash, with gaze on the target cell as arm B. No machine errors. See [C6 dataset options](../questions/ghost-c6-dataset-options.md).

## Local copy (2026-12-20)
- **Path:** `<bci-data>/raw/ds006593/` (outside the repo, never committed).
- **Checksums:** MD5 of every file matches the S3 ETag (single-part objects; 243 of 243). Manifest `<bci-data>/raw/ds006593.manifest.tsv` (path, size, md5); local SHA-256 list `<bci-data>/raw/ds006593.sha256`. Details in the [provenance file](../../experiments/2026-12-19-ghost-datasets/provenance.json).
- **Download / resume:** `bash "${FIDETYPE_BCI_DATA:-$HOME/bci-data}/scripts/ghost-c6-download.sh"` (skips complete files). Log: `<bci-data>/raw/ghost-c6.download.log`.
- **Status:** **done**. Loads in the [smoke script](../../experiments/2026-12-19-ghost-datasets/smoke_load.py).

> **Our take:** a small, clean CC0 set with consumer-grade dry EEG and a low-cost eye tracker. That is close to the hardware a Fidetype user could own. The weak point is sync: EEG and eye must be aligned by recording start, since the BIDS EEG file lost its LSL time stamps. Check the alignment on blinks or saccades before C6 uses gaze features.

Related: [EEG](../concepts/eeg.md) · [bigP3BCI Study H](bigp3bci-study-h-dataset.md) · [Eye-BCI P300 4-letter](eye-bci-p300-speller-dataset.md)
