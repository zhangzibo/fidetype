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
| Trials | 30 repetitions per class, 5 s each (360 samples per person), split into 180 training and 180 testing repetitions. Plus 5 synchronisation gestures of 10 s |
| Hidden labels | Labels of the testing repetitions of the testing group are hidden (benchmark). Usable labelled data: all of the training group, and the training repetitions of the testing group |
| Signal | G-Force Pro: EMG 500 Hz, IMU 50 Hz. Myo: EMG 200 Hz, IMU 50 Hz. The per-person device is in `userData` (not checked) |
| Sessions | One per person (no multi-day data stated) |
| Format | One MATLAB file `userData.mat` per person, struct `userData` (signals, labels, acquisition and person metadata) |

## Local copy (downloaded 2026-12-24)

| Field | Value |
|---|---|
| Raw path | `D:/bci-data/raw/emg-epn-107/Dataset_EMG-EPN-107.rar` (**not extracted**) |
| Size | 998,699,553 B (RAR5); 1,011,982,448 B unpacked |
| MD5 | `90da8bb6d94e72d8821ae1859b4b878f`, **matches** the Zenodo checksum (`D:/bci-data/raw/emg-epn-107.verify.log`) |
| SHA-256 | `d49b0b40a5f5adc15272f23993452bc24671b6fc0ef6f858e21d318a9c115392` (`D:/bci-data/raw/emg-epn-107.sha256`) |
| Listing | `D:/bci-data/raw/emg-epn-107.listing.tsv` (name, unpacked size). Read from the RAR5 headers with a stdlib-only script, no member data read |

Member summary (listing only):

| Folder | Person folders | Files per person | Size |
|---|---|---|---|
| `training/user_001 … user_054/` | 54 | `userData.mat` (4.2–8.1 MB), `photo.png` | – |
| `testing/user_001 … user_053/` | 53 | `userData.mat` (4.3–8.8 MB), `photo.png` | – |
| All | 107 | 107 `.mat` (722.6 MB), 107 `.png` (289.4 MB) | 1.01 GB |

**Handling rule:** `photo.png` is a photo of the person's forearm with the armband (the record says the face is not shown). Never open or extract the photos. `userData` also holds person metadata (age, gender, handedness, occupation, forearm measures). Read only the signal and label fields, and never copy person metadata into outputs.

## Overlap with EMG-EPN-612

| Evidence (metadata and Zenodo text only) | Points to |
|---|---|
| Same lab, same first three authors, same city | possible overlap |
| No related identifier links the two records. The EMG-EPN-107 text does not name EMG-EPN-612 | no stated link |
| Different protocol: 12 classes × 30 repetitions with 2 armbands, against 6 classes × 50 repetitions with Myo only; split 54 / 53 against 306 / 306 | separate recording campaign |
| Person IDs are local (`user_001` …). There is no shared ID to match people | cannot check |

> **Our take:** EMG-EPN-107 is a separate recording campaign, so it is not a copy of EMG-EPN-612 data. But we **cannot rule out** that some people took part in both. The metadata gives no person link. Our confidence that the person sets are disjoint is **low to medium**. Its 12-class, 30-repetition, Myo + G-Force design matches EMG-IMU-EPN-100 (85 users; LibEMG docs), so it may extend that set. That is our inference, not a statement on the record. For the re-test, treat EMG-EPN-107 as **probably fresh** and not as proven new people. Say so in any prereg. A later check of the recording dates in `userData` (no person data) can narrow this down.

## Fit for the firewall re-test

| Need | EMG-EPN-107 | Note |
|---|---|---|
| Rest class | yes | "relax or no gesture", 30 repetitions per person |
| ≥ 20 people | 107 | 54 fully labelled + 53 with half the labels |
| Several sessions | **no** | One session; no drift test |
| Rate ≥ 1 kHz | **no** (500 Hz G-Force; 200 Hz Myo) | Useful as a middle rate step |
| Licence | CC BY 4.0 | Commercial-safe |

## Related

[EMG-EPN-612](emg-epn-612.md) · [GRABMyo](grabmyo.md) · [Ozdemir 4-ch sEMG](ozdemir-semg-2022.md) · [Fresh sEMG survey](../questions/fresh-emg-datasets-survey.md) · [Firewall EMG input checks results](../questions/firewall-emg-gates-results.md)
