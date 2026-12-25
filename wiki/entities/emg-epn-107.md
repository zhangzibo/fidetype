---
title: EMG-EPN-107 (gForce 500 Hz and Myo 200 Hz, 107 people)
type: entity
tags: [dataset, emg, gestures, intent, gforce, myo, cc-by, licence-clean, cross-person, firewall, f6]
sources: []
updated: 2026-12-24
---

# EMG-EPN-107

EMG-EPN-107 is an open forearm sEMG gesture set from the same lab as [EMG-EPN-612](emg-epn-612.md) (Escuela Politécnica Nacional, Quito). 107 people did 11 gestures plus a relax class. Two armbands were used: G-Force Pro at 500 Hz and Myo at 200 Hz. We downloaded it on 2026-12-24 as a fresh-people set for the firewall EMG re-test ([survey](../questions/fresh-emg-datasets-survey.md)). Its 500 Hz rate lies between EMG-EPN-612 (200 Hz) and [GRABMyo](grabmyo.md) (2048 Hz).

## Card

| Field | Value |
|---|---|
| Citation | Benalcázar, M. E., Barona López, L. I., Valdivieso Caraguay, Á. L., & Artificial Intelligence and Computer Vision Research Laboratory "Alan Turing" (2026). *EMG-EPN-107*. Zenodo record 19829636, published 2026-05-06 |
| Link | https://zenodo.org/records/19829636 |
| Licence | **CC BY 4.0** (Zenodo API field `license` = `cc-by-4.0`, read 2026-12-24). Commercial use: **yes**, with attribution |
| Access | Open on Zenodo. No login |
| People | 107: training group 54, testing group 53 (Zenodo text; the listing agrees) |
| Classes | 12: wave-in, wave-out, fist, open, pinch; up, down, left, right, forward, backward; **relax or no gesture** |
| Trials | 30 repetitions per class, 5 s each (360 per person), split into 180 training and 180 testing repetitions (15 per class each; structure below). Plus 5 synchronisation gestures of 10 s |
| Hidden labels | Labels of the testing repetitions of the testing group are hidden (benchmark). Usable labelled data: all of the training group, and the training repetitions of the testing group |
| Signal | G-Force Pro: EMG 500 Hz, IMU 50 Hz. Myo: EMG 200 Hz, IMU 50 Hz. One device per person (`deviceInfo`, structure listing below): **38 Myo** (19 training group, 19 testing group) and **69 G-Force** (35 training, 34 testing) |
| Sessions | One per person (no multi-day data stated) |
| Format | One MATLAB file `userData.mat` per person, struct `userData` (signals, labels, acquisition and person metadata) |

## Local copy (downloaded 2026-12-24)

| Field | Value |
|---|---|
| Raw path | `<bci-data>/raw/emg-epn-107/Dataset_EMG-EPN-107.rar`. The 107 `.mat` files only are extracted (2026-12-24, 7-Zip, `-x!*.png`) to `<bci-data>/raw/emg-epn-107/extracted/{training,testing}/user_NNN/userData.mat`. **No `photo.png` was extracted** (0 `.png` files after extraction) |
| Size | 998,699,553 B (RAR5); 1,011,982,448 B unpacked |
| MD5 | `90da8bb6d94e72d8821ae1859b4b878f`, **matches** the Zenodo checksum (`D:/bci-data/raw/emg-epn-107.verify.log`) |
| SHA-256 | `d49b0b40a5f5adc15272f23993452bc24671b6fc0ef6f858e21d318a9c115392` (`D:/bci-data/raw/emg-epn-107.sha256`) |
| Extracted SHA-256 | one line per `.mat` in `<bci-data>/raw/emg-epn-107/extracted.sha256` (107 lines; file SHA-256 `f89bfa67…`) |
| Listing | `D:/bci-data/raw/emg-epn-107.listing.tsv` (name, unpacked size). Read from the RAR5 headers with a stdlib-only script, no member data read |

Member summary (listing only):

| Folder | Person folders | Files per person | Size |
|---|---|---|---|
| `training/user_001 … user_054/` | 54 | `userData.mat` (4.2–8.1 MB), `photo.png` | – |
| `testing/user_001 … user_053/` | 53 | `userData.mat` (4.3–8.8 MB), `photo.png` | – |
| All | 107 | 107 `.mat` (722.6 MB), 107 `.png` (289.4 MB) | 1.01 GB |

**Handling rule:** `photo.png` is a photo of the person's forearm with the armband (the record says the face is not shown). Never open or extract the photos. `userData` also holds person metadata (age, gender, handedness, occupation, forearm measures). Read only the signal and label fields, and never copy person metadata into outputs.

## Structure (read 2026-12-24; field names, shapes, dtypes and counts only)

Read with `python -I` scripts kept outside the data folders. They printed field names, types, shapes and counts only. They never read the values of `userInfo`, `deviceInfo.deviceName`, `extraInfo.date` or `extraInfo.softwareVersion`, and they never touched a photo. Script hashes and the counts are in the [F7.2.16 prereg](../../experiments/2027-01-01-firewall-epn107/prereg.md) folder (`structure/`, `results/structure.json`).

| Field of `userData` | Content (structure only) |
|---|---|
| `userInfo` | person metadata: username, age, gender, handedness, ethnic group, arm-damage flag, occupation, forearm measures. **Never read or copied** |
| `extraInfo` | `timePerRepetition` (5 s for 105 people, **3 s for 2 Myo people**), `repetitions` 30, `repetitionsRelax` 30, `timePerSyncRepetition` 10, `syncRepetitions` 5; `date`, `softwareVersion` (not read) |
| `deviceInfo` | `DeviceType` (`myo` or `gForce`), `emgSamplingRate` (200 or 500), `deviceName` (not read) |
| `userGroup` | `training` or `testing` (equals the folder) |
| `sync` | 5 synchronisation repetitions (label `sync`) |
| `training`, `testing` | 180 repetitions each. Per repetition: `emg` float64, **8 channels** (samples × 8); `quaternions` (n × 4), `gyro` and `accel` (n × 3) at 50 Hz; `gestureDevicePredicted` uint8 (the armband's own prediction, not a label); `pointGestureBegins`; `groundTruth` (uint8 per sample) and `groundTruthIndex` (uint16, 2) on gesture repetitions; `gestureName` (MATLAB `categorical`) |

| Count | Value |
|---|---|
| Files | 107 (54 training group, 53 testing group); 8 EMG channels in every repetition |
| Repetition length | Myo 592–1,052 samples (3.0–5.3 s at 200 Hz); G-Force 2,256–5,120 samples (4.5–10.2 s at 500 Hz) |
| Labels (`gestureName`, decoded from the MATLAB class workspace) | 13 categories: relax, waveIn, waveOut, fist, open, pinch, up, down, left, right, forward, backward, sync |
| `training` part, all 107 people | 15 per class × 12 classes, in blocks of 15 in the order relax, waveIn, waveOut, fist, open, pinch, up, down, left, right, forward, backward; `groundTruth` on the 165 gesture repetitions |
| `testing` part, training group (54) | as the `training` part (15 × 12, all labelled, `groundTruth` on 165) |
| `testing` part, testing group (53) | 15 `relax` labelled; **165 hidden** (no `gestureName`, no `groundTruth`; order mixed) |

So every person has 15 labelled repetitions of each class in the `training` part. Note the 15 (not 30) per part: the Zenodo text's 30 repetitions per class are split 15 / 15 between `training` and `testing`.

## Overlap with EMG-EPN-612

| Evidence (metadata and Zenodo text only) | Points to |
|---|---|
| Same lab, same first three authors, same city | possible overlap |
| No related identifier links the two records. The EMG-EPN-107 text does not name EMG-EPN-612 | no stated link |
| Different protocol: 12 classes × 30 repetitions with 2 armbands, against 6 classes × 50 repetitions with Myo only; split 54 / 53 against 306 / 306 | separate recording campaign |
| Person IDs are local (`user_001` …). There is no shared ID to match people | cannot check |

> **Our take:** EMG-EPN-107 is a separate recording campaign, so it is not a copy of EMG-EPN-612 data. But we **cannot rule out** that some people took part in both. The metadata gives no person link. Our confidence that the person sets are disjoint is **low to medium**. Its 12-class, 30-repetition, Myo + G-Force design matches EMG-IMU-EPN-100 (85 users; LibEMG docs), so it may extend that set. That is our inference, not a statement on the record. For the re-test, treat EMG-EPN-107 as **probably fresh** and not as proven new people. Say so in any prereg. A later check of the recording dates in `userData` (no person data) can narrow this down; the 2026-12-24 structure read did not read `extraInfo.date`.

## Fit for the firewall re-test

| Need | EMG-EPN-107 | Note |
|---|---|---|
| Rest class | yes | "relax or no gesture", 30 repetitions per person |
| ≥ 20 people | 107 | 54 fully labelled + 53 with half the labels |
| Several sessions | **no** | One session; no drift test |
| Rate ≥ 1 kHz | **no** (500 Hz G-Force; 200 Hz Myo) | Useful as a middle rate step |
| Licence | CC BY 4.0 | Commercial-safe |

## Post-run note (2026-12-24, F7.2.16)

- The F7.2.16 run read the `training` part of all 107 people (EMG and gesture labels only). It never read the `testing` part, a photo or any person metadata.
- 2 of the 69 G-Force people fit no rail scale (a few samples just above 1.0). Amendment A3 excludes them as structurally unusable, so 67 G-Force people are eligible.
- On the 67 eligible G-Force people, no stored fit value reaches 0.99, so the G-Force rail never fires on stored data (freeze.json N3).
- The person overlap with EMG-EPN-612 is still not ruled out. The results label the EMG side as probably fresh. See the [F7.2.16 results](../questions/firewall-epn107-results.md).

## Related

[EMG-EPN-612](emg-epn-612.md) · [GRABMyo](grabmyo.md) · [Ozdemir 4-ch sEMG](ozdemir-semg-2022.md) · [Fresh sEMG survey](../questions/fresh-emg-datasets-survey.md) · [Firewall EMG input checks results](../questions/firewall-emg-gates-results.md) · [F7.2.16 prereg](../../experiments/2027-01-01-firewall-epn107/prereg.md) · [F7.2.16 results](../questions/firewall-epn107-results.md)
