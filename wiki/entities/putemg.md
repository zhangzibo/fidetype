---
title: putEMG (24-channel forearm sEMG at 5120 Hz, 44 people, 2 sessions)
type: entity
tags: [dataset, emg, gestures, intent, multi-session, drift, cc-by-nc, non-commercial, research-only, firewall]
sources: []
updated: 2026-12-25
---

# putEMG

putEMG is a forearm sEMG gesture set from Poznan University of Technology (biolab-put). 44 people did 7 hand gestures plus an **idle** class. They used 24 electrodes (3 bands × 8) at 5120 Hz in **2 sessions at least 1 week apart** ([survey](../questions/fresh-emg-datasets-survey.md)). It has the best technical fit in the survey. But its licence is **non-commercial**.

**Status: downloaded 2026-12-24; structure surveyed 2026-12-24 (names, shapes, dtypes, label columns; no EMG value kept, printed, summarised or used; the shared field was read in chunks).** We downloaded the **gesture HDF5 subset only. We did not download the video, depth or participant files.** Used by the [F7.2.17 prereg](../../experiments/2027-01-02-firewall-putemg/prereg.md) and its [results](../questions/firewall-putemg-results.md) (2026-12-25).

## Card

| Field | Value |
|---|---|
| Citation | Kaczmarek, P., Mańkowski, T., & Tomczyński, J. (2019). putEMG: A surface electromyography hand gesture recognition dataset. *Sensors*, 19(16), 3548. https://doi.org/10.3390/s19163548 |
| Link | Paper: https://www.mdpi.com/1424-8220/19/16/3548. Host page: https://biolab.put.poznan.pl/putemg-dataset/ (TLS error, not read). Downloader: https://github.com/biolab-put/putemg-downloader (MIT) |
| Licence | **CC BY-NC 4.0** (paper; `putemg_examples` README). **Research only.** Never use it in product work, shipped models, shipped fixtures or anything commercial |
| Access | Public Nextcloud share `45NY5snj0U4tgQz` on `chmura.put.poznan.pl`. No login |
| People | 44 (IDs in file names) |
| Sessions | 2 per person, marked only by the file-name date (session 1 = the earlier date). Gap 7–82 days, median 14 (structure survey) |
| Trajectories | `repeats_long`, `sequential`, `repeats_short` (one file each per session), recorded in that order in all 88 sessions (file-name times) |
| Signal | sEMG 24 monopolar channels, nominal 5120 Hz (paper); 12-bit ADC, gain 200, band-pass 3–900 Hz, raw ADC values stored (paper). Files: 24 EMG columns, float64; time-stamp rate 5124.1 Hz in 247 of 264 files |

## Host contents (WebDAV listing, 2026-12-24)

| Item | Size (bytes) | Downloaded |
|---|---|---|
| `Data-HDF5/emg_gestures-*.hdf5` (264 files) | 10,542,608,647 | **yes** |
| `Data-HDF5/emg_force-*.hdf5` (448 files) | 20,356,464,909 | no |
| `Data-CSV/` | 37,613,154,454 | no |
| `Depth/` | 63,255,267,432 | no (images of the people) |
| `Video-1080p/` | 349,603,733,358 | no (video of the people) |
| `Video-576p/` | 48,100,290,642 | no (video of the people) |
| `putEMG-participants.csv`, `putEMG-participants.xlsx` | 3,726 + 9,884 | **no: participant metadata, never download or open** |
| `gesture_pics.zip` | 886,971 | no (content not known; do not open) |
| `records.txt` | 34,660 | no |
| Total share | 529,472,454,683 | – |

## Local copy

| Field | Value |
|---|---|
| Raw path | `<bci-data>/raw/putemg/` (264 `emg_gestures-NN-<trajectory>-<date>-<time>.hdf5` files) |
| Size | 10,542,608,647 B (264 files) |
| Server checksums | Per-file SHA1 and MD5 from the WebDAV `oc:checksums` field, in `<bci-data>/raw/putemg.manifest.tsv` (raw listing: `putemg.webdav-Data-HDF5.xml`) |
| Check result | **264 / 264 match** the server SHA1 and MD5 (size too); 0 mismatches, 0 curl errors. Result per file in `<bci-data>/raw/putemg.verify.tsv`. Downloaded 2026-12-24 19:11–19:51 local time |
| SHA-256 | `<bci-data>/raw/putemg/SHA256SUMS.local` (264 lines; file SHA-256 `3cb5e6181a69870b…`) |
| Script and log | `<bci-data>/scripts/putemg-download.sh` (resumable; skips verified files); log `<bci-data>/raw/putemg.download.log`; per-file result `<bci-data>/raw/putemg.verify.tsv` |

**Handling rule:** do not read person metadata. Never read the `subject`, `date_time` or `VIDEO_STAMP` columns. Never download or open the participant files. Read the files read-only, with `python -I` scripts kept outside the data folder.

## Structure (read 2026-12-24; names, shapes, dtypes and label columns only)

Script: [`structure/survey.py`](../../experiments/2027-01-02-firewall-putemg/structure/survey.py) (read-only h5py, `python -I`, run from the repo root). Aggregates: [`results/structure.json`](../../experiments/2027-01-02-firewall-putemg/results/structure.json) (no person number, no date, no per-file row). The label columns share one HDF5 array field with the 24 EMG columns, so the survey read that field in chunks and kept only `TRAJ_1` and `TRAJ_GT`. No EMG value was kept, printed, summarised or used.

| Item | Fact |
|---|---|
| Files | 264 = 44 people × 2 sessions × 3 trajectories; 1 table per file (pandas `frame_table` in PyTables format) under `/data/table` |
| Columns (29 + 3) | EMG_1 … EMG_24, TRAJ_1, subject, TRAJ_GT_NO_FILTER, VIDEO_STAMP, TRAJ_GT (float64, one array field); `type`, `trajectory` (categories); `date_time`. One column set in all files |
| Channel layout | paper: 3 bands × 8, "elbow band {1–8}, middle band {9–16}, wrist band {17–24}"; the first electrode of each band over the ulna, numbered clockwise; reference near the wrist. The files name the columns only |
| Rate | nominal 5120 Hz (paper); time stamps: step 195.16 µs, 5124.1 Hz in 247 files, all within 5123.8–5137.5 Hz |
| Duration | repeats_long 341 s, repeats_short 271 s, sequential 263 s |
| Label fields | `TRAJ_1` = the cue shown; `TRAJ_GT` = ground truth from the video stream (median-filtered), `TRAJ_GT_NO_FILTER` = the unfiltered video output (paper). Codes −1, 0, 1, 2, 3, 6, 7, 8, 9 |
| Label meaning | from **Fig. 3** of the paper (its caption: the bracketed numbers are the dataset markers): idle (0), fist (1), flexion (2), extension (3), pinch index (6), pinch middle (7), pinch ring (8), pinch small (9); −1 = relax between action blocks, and rejected periods in TRAJ_GT (paper text) |
| Repetitions per gesture (TRAJ_1, every file) | repeats_long 8, repeats_short 6, sequential 6, for each active code; cue runs 1.0 s or 3.0 s, half each (F7.2.17 amendment A1); code 0 runs 3.0 s; −1 runs 5.0 s (8 per repeats file, 7 per sequential file) |
| TRAJ_GT | irregular: 2 to 11 runs per active code per file (video-based; −1 for unclear periods) |
| Sessions | marked only by the file-name date and time; no session field in the table |
| Timing: paper text against files | the paper text gives 10 s relax periods and 1 or 3 s holds; the files have 5.0 s relax (−1) runs and cue runs of 1.0 s or 3.0 s, half each (F7.2.17 amendment A1, 2026-12-24). The holds agree with the paper; the relax runs follow the files. F7.2.17 uses the file timing |

## Upstream downloader is broken

The official scripts (`putemg_downloader.py`, `putemg_downloader.sh`) build URLs as `BASE_URL + "Data-HDF5&files=<name>"`. A commit on 2026-02-27 removed the `/download?path=/` part from `BASE_URL`, so the scripts now build invalid URLs. We did not use them. Instead we read the share over its public WebDAV (`https://chmura.put.poznan.pl/public.php/webdav/`, user = share token, empty password). We downloaded each file with `curl -C -`.

## Fit for the firewall re-test

| Need | putEMG | Note |
|---|---|---|
| Rest class | yes | "idle", 1 of 8 classes (survey) |
| ≥ 20 people | 44 | – |
| Several sessions | **yes** | 2, 7–82 days apart (median 14): a drift test is possible ([F7.2.17](../../experiments/2027-01-02-firewall-putemg/prereg.md)) |
| Rate ≥ 1 kHz | **yes** | 5120 Hz nominal |
| Licence | **CC BY-NC 4.0** | Research evidence only. Never in anything we ship |

## Related

[Fresh sEMG survey](../questions/fresh-emg-datasets-survey.md) · [F7.2.17 prereg](../../experiments/2027-01-02-firewall-putemg/prereg.md) · [GRABMyo](grabmyo.md) · [EMG-EPN-107](emg-epn-107.md) · [EMG-EPN-612](emg-epn-612.md) · [Ozdemir 4-ch sEMG](ozdemir-semg-2022.md)
