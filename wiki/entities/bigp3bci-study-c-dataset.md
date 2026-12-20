---
title: bigP3BCI Study C (P300 speller with online feedback, ErrP)
type: entity
tags: [dataset, eeg, p300, speller, errp, error-detection, public, cc-by, licence-clean, ghost-layer]
sources: []
updated: 2026-12-20
---

# bigP3BCI Study C: speller feedback and error-related potentials

Study C is one of the 14 studies in [bigP3BCI](bigp3bci-dataset.md). It has online speller feedback, so the person sees the machine's choice after each selection. It has no eye tracker.

- **Citation (dataset):** Mainsah B., Fleeting C., Balmat T., Sellers E., Collins L. "bigP3BCI: an open, diverse and machine learning ready P300-based brain-computer interface dataset." Version 1.0.0. PhysioNet, 2025. https://doi.org/10.13026/0byy-ry86
- **Citation (study):** Mainsah et al. 2015, "Moving away from error-related potentials" (name from the [options page](../questions/ghost-c6-dataset-options.md) and the MOABB entry `Mainsah2025_C_ErrP`; full reference not checked yet).
- **Link:** https://physionet.org/content/bigp3bci/1.0.0/ (folder `bigP3BCI-data/StudyC/`). Files from the public S3 bucket `physionet-open` (no login).
- **Licence:** **CC BY 4.0** (PhysioNet page, checked 2026-12-19; MOABB list).
- **Commercial use:** **yes**, with attribution.
- **Size:** 341 EDF files, 3,095,212,782 bytes (3.10 GB, S3 listing).
- **Subjects:** 19 (`C_01` … `C_19`).
- **Sessions:** 1 per person (`SE001`). Train: `CB` (checkerboard, 57 files). Test: `CBERN` (284 files).
- **EEG:** 32 channels (F3, Fz, F4, T7, C3, Cz, C4, T8, CP3, CP4, P3, Pz, P4, PO7, PO8, Oz, FP1, FP2, F7, F8, FC5, FC1, FC2, FC6, CPz, P7, P5, PO3, POz, PO4, O1, O2), 256 Hz, g.tec, EDF+ (our smoke load). 114 channels per file in all.
- **Eye tracker:** none. FP1 / FP2 can serve as an eye-movement proxy.
- **Sync:** one EDF file and clock for EEG and all state channels.
- **Events:** `StimulusType`, `StimulusBegin`, `StimulusCode`, `PhaseInSequence`; online selection `SelectedTarget`, `SelectedRow`, `SelectedColumn`, `CurrentTarget`; feedback `DisplayResults`; `FakeFeedback`.
- **Open point (feedback meaning):** in `C_01_SE001_CBERN_Test05` (our trace), `FakeFeedback` is set at each `DisplayResults` onset and equals the `CurrentTarget` value; `SelectedTarget` is set 176 samples later and differs from the target in the first four selections (55 vs 4, 21 vs 18, 33 vs 9, 57 vs 22). So the shown feedback and the classifier choice may differ by design. Read the Study C paper before C6 labels errors from this study.

## Used by
- [P21-11 deciding experiment](../questions/ghost-layer-work-split.md) (card C6), optional error arm A vs C only: AI (speller) confidence vs EEG ErrP. Arm B is weak (no eye tracker).

## Local copy
- **Path:** `<bci-data>/raw/bigp3bci/bigP3BCI-data/StudyC/` (next to Study A and H; outside the repo, never committed).
- **Checksums:** SHA-256 list `<bci-data>/raw/bigp3bci/studyC.sha256` (the 341 Study C lines of PhysioNet `SHA256SUMS.txt`); `sha256sum -c` result in `<bci-data>/raw/bigp3bci/studyC.verify.log`. Details in the [provenance file](../../experiments/2026-12-19-ghost-datasets/provenance.json).
- **Download / resume:** `bash "${FIDETYPE_BCI_DATA:-$HOME/bci-data}/scripts/ghost-c6-download.sh"`. Log: `<bci-data>/raw/ghost-c6.download.log`.
- **Status:** **done** (2026-12-20). `sha256sum -c` passes for all 341 files (`studyC.verify.log`, `exit=0`). Loads in the [smoke script](../../experiments/2026-12-19-ghost-datasets/smoke_load.py).

> **Our take:** Study C gives a licence-clean ErrP set with 32 channels, which [BNCI 013-2015](bnci-013-2015-errp-dataset.md) (NC-ND) cannot give for shipped work. Its value for C6 depends on how the feedback was set; the open point above decides that.

Related: [bigP3BCI](bigp3bci-dataset.md) · [bigP3BCI Study H](bigp3bci-study-h-dataset.md) · [error-related potentials](../concepts/error-related-potentials.md) · [EEG](../concepts/eeg.md)
