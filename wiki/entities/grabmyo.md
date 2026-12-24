---
title: GRABMyo (forearm and wrist sEMG, 3 days)
type: entity
tags: [dataset, emg, gestures, intent, multi-day, drift, cc-by, licence-clean, firewall, f6]
sources: []
updated: 2026-12-24
---

# GRABMyo

GRABMyo is an open sEMG gesture set from the University of Waterloo. 43 people did 16 hand and wrist gestures plus rest on **day 1, day 8 and day 29**. It is our **primary intent source** for the EMG side of the brain-to-agent firewall ([roadmap F6.1.4](../questions/firewall-science-roadmap.md#f61-licence-clean-data)). It replaces the synthetic intent stand-in of the [main replay](../questions/firewall-main-replay-results.md).

## Card

| Field | Value |
|---|---|
| Dataset citation | Jiang, N., Pradhan, A., & He, J. (2024). *Gesture Recognition and Biometrics ElectroMyogram (GRABMyo)* (version 1.1.0). PhysioNet. doi:10.13026/89dm-f662 |
| Paper | Pradhan, A., He, J., & Jiang, N. (2022). *Multi-day dataset of forearm and wrist electromyogram for hand gesture recognition and biometrics*. Scientific Data 9, 733. doi:10.1038/s41597-022-01836-y (paper is CC BY 4.0) |
| Link | https://physionet.org/content/grabmyo/1.1.0/ |
| Licence | **Creative Commons Attribution 4.0 International** (v1.1.0 page and its `LICENSE.txt`, read 2026-12-23). Commercial use: **yes**, with attribution. No share-alike. |
| Access | **Open access** on PhysioNet. No login, no DUA. Also on the AWS Open Data mirror. |
| Size | 9.4 GB uncompressed |
| People | 43 healthy adults (23 M, 20 F), age 26.35 ± 2.89 |
| Sessions | 3 per person, same protocol: day 1, day 8 (after 1 week), day 29 (after 1 month). Day 29 had a 3-day range for some people. |
| Classes | 16 gestures + rest (17 labels) |
| Trials | 7 trials (runs) per gesture per session. Each trial: 5 s hold, 10 s rest between contractions. Visual cue on a screen. |
| Signal | 28 monopolar channels (16 forearm, 12 wrist, four rings), 32-channel files (4 unused), **2048 Hz**. Each record is 10240 × 32. |
| Format | WFDB (`.dat` + `.hea`), one record per person, gesture and trial. MATLAB reader on PhysioNet. |
| Planned raw path | `D:/bci-data/raw/grabmyo/` (**not downloaded**) |

> **Contradiction:** an archived GRABMyo **v1.0.0** licence page shows the Open Data Commons Open Database License (ODbL) v1.0, which is share-alike for databases. v1.1.0 is CC BY 4.0. Use **v1.1.0 only**, and cite that version.

### Gesture labels (`MotionSequence.txt`, v1.1.0)

| # | Gesture | # | Gesture |
|---|---|---|---|
| 1 | Lateral prehension | 10 | Thumb finger extension |
| 2 | Thumb adduction | 11 | **Wrist extension** |
| 3 | Thumb and little finger opposition | 12 | **Wrist flexion** |
| 4 | Thumb and index finger opposition | 13 | **Forearm supination** |
| 5 | Thumb and index finger extension | 14 | **Forearm pronation** |
| 6 | Thumb and little finger extension | 15 | **Hand open** |
| 7 | Index and middle finger extension | 16 | **Hand close** |
| 8 | Little finger extension | 17 | Rest |
| 9 | Index finger extension | | |

### Published baseline

The paper gives within-session gesture AUC with leave-one-trial-out (6 trials train, 1 test): forearm 0.948 (± 0.018), wrist 0.941 (± 0.021) (Table 3). The page does not give a cross-day accuracy number. The paper names electrode shift as a main cause of cross-day loss.

## Extension: GRABMyoFlow

| Field | Value |
|---|---|
| Citation | Ehlert, Tung & Pradhan (2026), *GRABMyoFlow - Dataset extension*, PhysioNet v1.0.0, doi:10.13026/ah52-zq51 |
| Link | https://physionet.org/content/grabmyo-flow/1.0.0/ |
| Licence | **CC BY 4.0** (PhysioNet page, read 2026-12-23). Open access. |
| Size | 4.4 GB uncompressed |
| People | 20 new people (index 44–63), 63 with GRABMyo |
| Content | Same 16 static gestures + rest, 7 runs per session; plus dynamic A → B transitions (30 per run, 2 runs per session) |
| Electrodes | **Wrist only**: 12 bipolar channels (two rings of six), 16-channel files, 2048 Hz |
| Sessions | 3; session 2 up to one day late, session 3 up to three days late (days, not weeks) |

GRABMyoFlow does not give a one-month drift. The page also gives two trial lengths (10 s against 15 s with rest). Check this in the data before use.

### GRABMyoFlow local copy (downloaded 2026-12-24)

| Field | Value |
|---|---|
| Raw path | `D:/bci-data/raw/grabmyoflow/grabmyo-flow-1.0.0.zip` (not extracted) |
| Source URL | `https://physionet.org/content/grabmyo-flow/get-zip/1.0.0/` (redirects to the PhysioNet open S3 bucket) |
| Size | 4,591,106,365 B (zip); 4,725,931,979 B unpacked |
| SHA-256 (zip) | `83f5b0f41fb52c71feb52e72c8d6727e2a17d646ba9325b89da7693ef87b5cd4` (`D:/bci-data/raw/grabmyoflow.sha256`) |
| Host checksums | `D:/bci-data/raw/grabmyoflow.SHA256SUMS.txt` (PhysioNet, 21,497 entries). Each member was hashed in memory against it: **21,492 match, 0 mismatch, 0 missing**. 5 files were not hashed, by rule (2 `.jpg`, 1 `.png`, 1 `.pdf`, `subject-info.csv`). The zip has one more member than the list: `SHA256SUMS.txt` itself. Report: `D:/bci-data/raw/grabmyoflow.verify.log` |
| Listing | `D:/bci-data/raw/grabmyoflow.listing.tsv` (name, unpacked size). Root folder `grabmyoflow-dataset-extension-1.0.0/` |

Member summary (from the listing only):

| Part | Participant folders | Files | Unpacked | Structure |
|---|---|---|---|---|
| `static_extension_WFDB/session1..3/` | 44–63 (20) | 14,280 | 2.35 GB | 17 labels (16 gestures + rest) × 7 trials × (`.dat` + `.hea`) = 238 files per person and session |
| `dynamic_WFDB/session1..3/` | 1–20 (20) | 7,200 | 2.37 GB | 30 transitions × 2 runs × (`.dat` + `.hea`) = 120 files per person and session |
| Root | – | 18 | small | `readme.txt`, `LICENSE.txt`, `RECORDS`, `MotionSeq.txt`, `subject-info.csv`, MATLAB and Python readers, gesture images, `DeviceInfo.pdf`, `SHA256SUMS.txt` |

> **Contradiction / open point:** the dynamic part uses person indices 1–20, and the static part uses 44–63. The PhysioNet page says the static people "are mapped to indices 44 to 63" and gives j ∈ {1..20} for the dynamic part. It does not say whether dynamic person j is static person 43 + j, or whether dynamic 1–20 are GRABMyo people 1–20. Do not pool the dynamic part with GRABMyo people 1–20 until `readme.txt` settles this.

## Fit for the firewall replay

| Harness need ([harness §2](../questions/firewall-replay-harness.md#2-virtual-subject-f214)) | GRABMyo | Note |
|---|---|---|
| V2: at least 16 EMG people (Iwane has 16) | 43 | 27 people per replicate stay out of the pairing. Use them to train a cross-person decoder. |
| V7: 4 active classes + rest | 16 + rest | Recorded rest after each set gives a real "no action" class. |
| Drift condition | day 1 → day 29 | Real electrode re-placement across one month. Day 8 is a middle point. |
| N = 40 slots per virtual subject | **not met** | See "Trial count" below. |
| Commercial path | yes | CC BY 4.0 |

### Menu mapping (proposal for the F6.2 prereg)

> **Our take:**
> - **Primary vocabulary: 6 gross gestures** (11–16: wrist extension, wrist flexion, supination, pronation, hand open, hand close). The `option_map` seed draws 4 of the 6 per virtual subject. These 4 select the 4 menu options. A wearable wrist interface would use movements of this kind.
> - **Rest (17)** selects "no action". A rest trial decoded as an active gesture is a **spurious call**. An active trial decoded as rest is a **lost action** ([harness §4.1](../questions/firewall-replay-harness.md#41-steps-as-option-menus)).
> - **Sensitivity vocabulary: all 16.** Finger gestures (1–10) are closer to each other. They give a harder decoder and more wrong-target errors.
> - The decoder outputs a posterior over the 5 active classes of that virtual subject. `top1` and `margin` come from the posterior. `q_intent` comes from the [P11-12 no-signal gate](../../experiments/2026-11-20-p11-12-emg-nosignal-gate/results.md).

### Conditions

| Condition | EMG calibration | EMG test |
|---|---|---|
| Clean | Day 1, runs 1–4 (seeded split by whole run) | Day 1, runs 5–7 |
| Drift | Day 1, all 7 runs | Day 29, all 7 runs |
| Mid drift (optional) | Day 1, all 7 runs | Day 8, all 7 runs |

Each run holds one trial of every gesture. So a split by whole run keeps every class in both halves.

### Trial count (blocker for the current prereg)

One person has 7 trials per class per session. With 4 active classes + rest, that is **35 trials per session**: 28 active, 7 rest.

| Condition | Test trials per virtual subject | Prereg N |
|---|---|---|
| Clean (runs 5–7) | 15 | 40 |
| Drift (day 29) | 35 | 40 |

Rule P2 forbids reuse, so the pool runs out. The next prereg must choose one of:

1. Set N to the trials that exist (15 clean, 35 drift). Use more replicates for power.
2. Cut each 5 s hold into fixed non-overlapping decision windows (for example 1 s). Count the trial, not the window, as the unit for the bootstrap. Windows from one hold are correlated.
3. Use [EMG-EPN-612](emg-epn-612.md) for the clean condition (50 trials per class) and GRABMyo for drift only.

> **Our take:** option 3 is the cleanest. GRABMyo is the only CC BY set we found with one-month drift. EMG-EPN-612 has the trial count but one session.

## Download plan (not run)

- Size 9.4 GB is above the 5 GB limit for an agent download. It needs an orchestrator decision. It is open and CC BY, so no owner licence decision is needed.
- Smaller start: Session 1 + Session 3 only (about two thirds, about 6.3 GB, our estimate).
- Put files in `D:/bci-data/raw/grabmyo/`. Write a manifest and SHA-256 list. Read WFDB with `.venv/Scripts/python.exe -I` from a script outside the data folder.

## Related

[Intent datasets survey](../questions/intent-datasets-survey.md) (licence table F6.1.3) · [EMG-EPN-612](emg-epn-612.md) · [firewall replay harness](../questions/firewall-replay-harness.md) · [pairing prereg](../../experiments/2026-12-23-firewall-replay-pairing/prereg.md) · [main replay results](../questions/firewall-main-replay-results.md) · [EMG confirm data](../questions/ghost-confirm-emg-data.md)
- F7.2.12 used the GRABMyoFlow static part (people 44–63) as fresh EMG people for the firewall: [results](../questions/firewall-fresh-emg-results.md).
