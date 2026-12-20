---
title: bigP3BCI Study H (P300 speller + Tobii eye tracker)
type: entity
tags: [dataset, eeg, eye-tracking, p300, speller, errp, public, cc-by, licence-clean, ghost-layer]
sources: []
updated: 2026-12-20
---

# bigP3BCI Study H: P300 speller with eye tracking

Study H is one of the 14 studies in [bigP3BCI](bigp3bci-dataset.md). It is the only bigP3BCI study with eye-tracker channels ([C6 options](../questions/ghost-c6-dataset-options.md), EDF headers of all studies).

- **Citation (dataset):** Mainsah B., Fleeting C., Balmat T., Sellers E., Collins L. "bigP3BCI: an open, diverse and machine learning ready P300-based brain-computer interface dataset." Version 1.0.0. PhysioNet, 2025. https://doi.org/10.13026/0byy-ry86
- **Citation (study):** Kalika et al. 2017, "Fusion of P300 and eye-tracker data" (name from the options page; full reference not checked yet).
- **Link:** https://physionet.org/content/bigp3bci/1.0.0/ (folder `bigP3BCI-data/StudyH/`). Files from the public S3 bucket `physionet-open` (no login).
- **Licence:** **CC BY 4.0** (PhysioNet page, checked 2026-12-19).
- **Commercial use:** **yes**, with attribution.
- **Size:** 372 EDF files, 1,544,415,224 bytes (1.54 GB, S3 listing).
- **Subjects:** 16 (`H_01` … `H_16`).
- **Sessions:** 1 per person (`SE001`). Train: `CB` (checkerboard, 51 files). Test: `CBGaze01`, `CBGaze10`, `CBGazeNo`, `CBGazeReal` (81, 78, 82, 80 files; gaze-fusion variants).
- **EEG:** 16 channels (F3, Fz, F4, T7, C3, Cz, C4, T8, CP3, CP4, P3, Pz, P4, PO7, PO8, Oz), 256 Hz, g.tec amplifiers, BCI2000 recordings converted to EDF+ (README, our smoke load).
- **Eye tracker:** Tobii Pro X2-30 (README). 14 channels in the same EDF record at 256 Hz: `ETLeft/RightEyeValid`, `ETLeft/RightEyeGazeX/Y`, `ETLeft/RightPupilSize`, `ETLeft/RightEyePosX/Y`, `ETLeft/RightEyeDist`. In the file we checked, pupil size has only the values 0, 4, 5, 6 (coarse).
- **Sync:** same EDF file and clock. The BCI2000 EyeTrackerLogger filter recorded the eye data during BCI use (README).
- **Speller:** 9 × 8 matrix of 72 keys (one state channel per key, for example `A_1_1`, `Sp_4_3`, `Bs_5_8`).
- **Events:** `StimulusType` (target / non-target flash), `StimulusBegin`, `StimulusCode`, `PhaseInSequence`. Online selection: `SelectedTarget`, `SelectedRow`, `SelectedColumn`, `CurrentTarget`; `DisplayResults` marks feedback; `FakeFeedback` is present but stays 0 in the files we checked. Timing (our trace of two `H_01` Test files): `CurrentTarget` holds the target key until the `DisplayResults` onset; `SelectedTarget` is set 176 samples (0.69 s) after that onset. So a machine error = `SelectedTarget` ≠ the `CurrentTarget` value just before the onset. Example: `H_01_SE001_CBGazeNo_Test01`, first selection key 1, target key 19 (error); the next three selections match their targets.

## Used by
- [P21-11 deciding experiment](../questions/ghost-layer-work-split.md) (card C6), error arm: online speller errors with gaze and EEG on one clock. Arm A = speller classifier score rebuilt from the Train files.

## Local copy (2026-12-20)
- **Path:** `<bci-data>/raw/bigp3bci/bigP3BCI-data/StudyH/` (next to the Study A subset; outside the repo, never committed).
- **Checksums:** SHA-256 list `<bci-data>/raw/bigp3bci/studyH.sha256` (the 372 Study H lines of PhysioNet `SHA256SUMS.txt`). `sha256sum -c` passes for all 372 files (`studyH.verify.log`, `exit=0`). Details in the [provenance file](../../experiments/2026-12-19-ghost-datasets/provenance.json).
- **Download / resume:** `bash "${FIDETYPE_BCI_DATA:-$HOME/bci-data}/scripts/ghost-c6-download.sh"`. Log: `<bci-data>/raw/ghost-c6.download.log`.
- **Status:** **done**. Loads in the [smoke script](../../experiments/2026-12-19-ghost-datasets/smoke_load.py).

> **Our take:** the best public match for "a person watches a machine choose, and the machine is sometimes wrong", with gaze on the same clock. Two limits: one session per person (bootstrap over people only), and only 16 EEG channels. In the gaze-fusion Test conditions the speller itself uses gaze, so the gaze arm B and the machine decision are not independent. The C6 pre-registration must say which conditions it uses.

Related: [bigP3BCI](bigp3bci-dataset.md) · [bigP3BCI Study C](bigp3bci-study-c-dataset.md) · [error-related potentials](../concepts/error-related-potentials.md) · [EEG](../concepts/eeg.md)
