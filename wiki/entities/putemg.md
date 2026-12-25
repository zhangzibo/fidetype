---
title: putEMG (24-channel forearm sEMG at 5120 Hz, 44 people, 2 sessions)
type: entity
tags: [dataset, emg, gestures, intent, multi-session, drift, cc-by-nc, non-commercial, research-only, firewall]
sources: []
updated: 2026-12-24
---

# putEMG

putEMG is a forearm sEMG gesture set from Poznan University of Technology (biolab-put). 44 people did 7 hand gestures plus an **idle** class. They used 24 electrodes (3 bands × 8) at 5120 Hz in **2 sessions at least 1 week apart** ([survey](../questions/fresh-emg-datasets-survey.md)). It has the best technical fit in the survey. But its licence is **non-commercial**.

**Status: downloaded 2026-12-24, not yet read.** We downloaded the **gesture HDF5 subset only. We did not download the video, depth or participant files.**

## Card

| Field | Value |
|---|---|
| Citation | Kaczmarek, P., Mańkowski, T., & Tomczyński, J. (2019). putEMG: A surface electromyography hand gesture recognition dataset. *Sensors*, 19(16), 3548. https://doi.org/10.3390/s19163548 |
| Link | Paper: https://www.mdpi.com/1424-8220/19/16/3548. Host page: https://biolab.put.poznan.pl/putemg-dataset/ (TLS error, not read). Downloader: https://github.com/biolab-put/putemg-downloader (MIT) |
| Licence | **CC BY-NC 4.0** (paper; `putemg_examples` README). **Research only.** Never use it in product work, shipped models, shipped fixtures or anything commercial |
| Access | Public Nextcloud share `45NY5snj0U4tgQz` on `chmura.put.poznan.pl`. No login |
| People | 44 (IDs in file names) |
| Sessions | 2 per person (file-name dates: 88 files per trajectory = 44 people × 2) |
| Trajectories | `repeats_long`, `repeats_short`, `sequential` (one file each per session) |
| Signal | sEMG 24 ch, 5120 Hz (paper, per the survey). Not checked in the files yet |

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

**Handling rule:** do not read person metadata. The HDF5 files have not been opened. Before the first read, check their structure with a `python -I` script kept outside the data folder. Print field names and shapes only.

## Upstream downloader is broken

The official scripts (`putemg_downloader.py`, `putemg_downloader.sh`) build URLs as `BASE_URL + "Data-HDF5&files=<name>"`. A commit on 2026-02-27 removed the `/download?path=/` part from `BASE_URL`, so the scripts now build invalid URLs. We did not use them. Instead we read the share over its public WebDAV (`https://chmura.put.poznan.pl/public.php/webdav/`, user = share token, empty password). We downloaded each file with `curl -C -`.

## Fit for the firewall re-test

| Need | putEMG | Note |
|---|---|---|
| Rest class | yes | "idle", 1 of 8 classes (survey) |
| ≥ 20 people | 44 | – |
| Several sessions | **yes** | 2, at least 1 week apart: a drift test is possible |
| Rate ≥ 1 kHz | **yes** | 5120 Hz |
| Licence | **CC BY-NC 4.0** | Research evidence only. Never in anything we ship |

## Related

[Fresh sEMG survey](../questions/fresh-emg-datasets-survey.md) · [GRABMyo](grabmyo.md) · [EMG-EPN-107](emg-epn-107.md) · [EMG-EPN-612](emg-epn-612.md) · [Ozdemir 4-ch sEMG](ozdemir-semg-2022.md)
