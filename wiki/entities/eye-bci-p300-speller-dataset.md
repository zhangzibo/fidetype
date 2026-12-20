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
- **Eye tracker:** Tobii TX300 at 300 Hz (paper, PMC11978869), gaze in `*_tobii.csv`. High-speed eye video `*_phantom.avi` (Zenodo: about 500 fps; the paper says 150 fps) with pupil-tracking annotations `*_phantom.xml`.
- **Sync:** `*_sync.csv` sidecar per recording: time stamps, cues, video sync, blinks (non-EEG columns of the original CSV). E-Prime timing in `*_eprime.txt` and `*_annotations.json`.
- **Paradigm:** P300 speller, about 10–11.5 min per recording (Zenodo record). The Zenodo page says "row / column flashing in a 4-letter grid". Our file check (2026-12-20) shows otherwise:
  - 6 × 6 matrix (`A`–`Z`, `1`–`9`, `_`, row-major); cell centres x = 22–81 %, y = 22–77 % of a 1920 × 1080 screen (from E-Prime `xWidth` / `yLength`).
  - **Each flash lights a group of 6 symbols**, not a row or column. 40 trials per recording (ten 4-letter words). A trial has 18 flashes in 3 blocks of 6, so each symbol flashes 3 times. Flash about 109 ms, onset-to-onset about 218 ms.
- **Events:** the `Trig` channel marks only trial starts (2 pulses per trial, codes 1–40). The flash groups and the trial target are text in the `_sync.csv` `Cues` column. The BDF annotations (`fixation`, `left_hand`, `rest`) do not match this task. No machine errors and no feedback errors.
- **Eye-tracker format:** Tobii Studio 3.4.8 export, about 300 Hz, gaze in screen pixels (`GazePointX (ADCSpx)`). `_sync.csv` has one Tobii time stamp per trial. Two sessions (`S03/Sess01`, `S06/Sess01`) have no Tobii time stamp column.
- **Known issue (2026-12-20):** the P300 is not at the `_sync.csv` cue times. A post-hoc, label-using check puts it about 3.9 s earlier. The `Blinks` markers, in contrast, line up with Fp1/Fp2 within 0.01 s of 0 in 58 of 61 sessions. So only the cue / `Trig` times seem shifted. The paper (PMC11978869) gives no offset. It says `Trig` and `Cues` are E-Prime data merged into the EEG file. We have not found a label-free way, from the public files, to measure the shift. HEO-versus-gaze alignment passed in only 9 of 61 sessions. So the public files do not support a valid flash-locked EEG + eye analysis. See [C6 results, Stage 3](../questions/ghost-deciding-results.md#stage-3-two-or-more-sessions-eye-bci-p300-4-letter).

## Used by
- [P21-11 deciding experiment](../questions/ghost-layer-work-split.md) (card C6), surprise / relevance arm, with a session bootstrap for the people who have two or more sessions. See [C6 dataset options](../questions/ghost-c6-dataset-options.md).

## Local copy
- **Path:** `<bci-data>/raw/eye-bci-p300-4letter/zips/` (the 31 zip files, kept packed). `<bci-data>/raw/eye-bci-p300-4letter/extracted/` holds S01 without the `.avi` video, for the smoke load. Outside the repo, never committed.
- **Checksums:** MD5 per zip from the Zenodo API, in `<bci-data>/raw/eye-bci-p300-4letter.manifest.tsv` (file, size, md5, URL). The script checks every zip after download and logs mismatches.
- **Download / resume:** `bash "${FIDETYPE_BCI_DATA:-$HOME/bci-data}/scripts/ghost-c6-download.sh"` (skips complete files; `curl -C -` resumes partial files). Log: `<bci-data>/raw/ghost-c6.download.log`. Measured speed 1.4–2.4 MB/s, so the full set takes about 4–7 h.
- **Status:** **local, verified** (download finished 2026-12-20 12:48). The MD5 of all 31 zips matches Zenodo (log line `eye-bci verify: 31 zips, 0 mismatches`). A SHA-256 per zip is in the [provenance file](../../experiments/2026-12-19-ghost-datasets/provenance.json). `S01.zip` is also extracted without the video. It loads in the [smoke script](../../experiments/2026-12-19-ghost-datasets/smoke_load.py): `Sess01/P3004L011.bdf`, 66 channels at 1000 Hz, 600 s; `_sync.csv` 600,080 rows (`Time, Cues, PhanFrame, PhanTime, RelTime, RecordingTimestamp, LocalTimeStamp, Blinks`); `_tobii.csv` 185,979 rows in Tobii Studio export format. Each session folder also holds an `.xlsx` sheet. In Git Bash, `unzip -x '*.avi'` did not exclude the video, so we deleted the extracted `.avi` by hand.

> **Our take:** most of the 35 GB is high-speed eye video. C6 needs only the BDF, the Tobii CSV and the sync sidecar, so after download we can extract those and keep the video packed. The video is still useful later: it gives blink and pupil labels that a webcam-class tracker could learn from.

Related: [EEG](../concepts/eeg.md) · [ds006593](ds006593-cbci-matrix-multimodal-dataset.md) · [bigP3BCI Study H](bigp3bci-study-h-dataset.md)
