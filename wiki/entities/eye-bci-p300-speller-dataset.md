---
title: Eye-BCI P300 Speller, 4-letter (EEG + Tobii + high-speed eye video)
type: entity
tags: [dataset, eeg, eye-tracking, eye-video, p300, speller, multi-session, public, cc0, licence-clean, ghost-layer]
sources: []
updated: 2026-12-20
---

# Eye-BCI P300 Speller (4-letter)

- **Citation:** Guttmann-Flury E., Sheng X., Zhu X. "Dataset combining EEG, eye-tracking, and high-speed video for ocular activity analysis across BCI paradigms." *Scientific Data* 12, 587, 2025. doi:[10.1038/s41597-025-04861-9](https://doi.org/10.1038/s41597-025-04861-9).
- **Link:** Zenodo re-host https://zenodo.org/records/18980192 (doi:10.5281/zenodo.18980192, published 2026-03-12, no login). Original on Synapse, doi:10.7303/syn64005218 (account needed).
- **Licence:** **CC0 1.0** (Zenodo record, licence field `cc-zero`, and record text "as stated in the original paper (Section Data Records)"; checked 2026-12-20 through the Zenodo API).
- **Commercial use:** **yes** (public domain dedication).
- **Size:** 31 zip files (`S01.zip` … `S31.zip`), 35,161,219,321 bytes in all files of the record (35.16 GB). The record also holds two Python scripts (conversion and Synapse download); we do not download or run them.
- **Subjects:** 31 healthy (20 male, 11 female), age 20–57, mean 28.3 (Zenodo record).
- **Sessions:** 1–3 per person, 63 sessions in all. This is the only C6 candidate with two or more sessions per person and eye data.
- **EEG:** Neuroscan, 62 EEG + HEO; in the re-host, BDF with 66 channels at 1000 Hz. The re-host converted Neuroscan CSV to 24-bit BDF; maximum round-trip error 0.006 µV (Zenodo record).
- **Eye tracker:** Tobii gaze in `*_tobii.csv` (model and rate not on the Zenodo page; to check in the paper). High-speed eye video `*_phantom.avi` (about 500 fps) with pupil-tracking annotations `*_phantom.xml`.
- **Sync:** `*_sync.csv` sidecar per recording: time stamps, cues, video sync, blinks (non-EEG columns of the original CSV). E-Prime timing in `*_eprime.txt` and `*_annotations.json`.
- **Paradigm:** P300 speller, row / column flashing in a 4-letter grid, about 10–11.5 min per recording (Zenodo record).
- **Events:** trigger codes for target / non-target flashes. No machine errors and no feedback errors.

## Used by
- [P21-11 deciding experiment](../questions/ghost-layer-work-split.md) (card C6), surprise / relevance arm, with a session bootstrap for the people who have two or more sessions. See [C6 dataset options](../questions/ghost-c6-dataset-options.md).

## Local copy
- **Path:** `<bci-data>/raw/eye-bci-p300-4letter/zips/` (the 31 zip files, kept packed). `<bci-data>/raw/eye-bci-p300-4letter/extracted/` holds S01 without the `.avi` video, for the smoke load. Outside the repo, never committed.
- **Checksums:** MD5 per zip from the Zenodo API, in `<bci-data>/raw/eye-bci-p300-4letter.manifest.tsv` (file, size, md5, URL). The script checks every zip after download and logs mismatches.
- **Download / resume:** `bash "${FIDETYPE_BCI_DATA:-$HOME/bci-data}/scripts/ghost-c6-download.sh"` (skips complete files; `curl -C -` resumes partial files). Log: `<bci-data>/raw/ghost-c6.download.log`. Measured speed 1.4–2.4 MB/s, so the full set takes about 4–7 h.
- **Status:** **downloading** (started 2026-12-20 00:28; restarted 08:19 after a stalled connection; after ds006593 and bigP3BCI Studies H and C). Details in the [provenance file](../../experiments/2026-12-19-ghost-datasets/provenance.json). `S01.zip` is complete: its MD5 matches Zenodo, and it is extracted without the video. It loads in the [smoke script](../../experiments/2026-12-19-ghost-datasets/smoke_load.py): `Sess01/P3004L011.bdf`, 66 channels at 1000 Hz, 600 s; `_sync.csv` 600,080 rows (`Time, Cues, PhanFrame, PhanTime, RelTime, RecordingTimestamp, LocalTimeStamp, Blinks`); `_tobii.csv` 185,979 rows in Tobii Studio export format. Each session folder also holds an `.xlsx` sheet. In Git Bash, `unzip -x '*.avi'` did not exclude the video, so we deleted the extracted `.avi` by hand.

> **Our take:** most of the 35 GB is high-speed eye video. C6 needs only the BDF, the Tobii CSV and the sync sidecar, so after download we can extract those and keep the video packed. The video is still useful later: it gives blink and pupil labels that a webcam-class tracker could learn from.

Related: [EEG](../concepts/eeg.md) · [ds006593](ds006593-cbci-matrix-multimodal-dataset.md) · [bigP3BCI Study H](bigp3bci-study-h-dataset.md)
