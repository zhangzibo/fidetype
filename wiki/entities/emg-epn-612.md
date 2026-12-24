---
title: EMG-EPN-612 (Myo armband, 612 people)
type: entity
tags: [dataset, emg, gestures, intent, myo, cc-by, licence-clean, cross-person, firewall, f6]
sources: []
updated: 2026-12-23
---

# EMG-EPN-612

EMG-EPN-612 is a large open Myo-armband gesture set from the Escuela Politécnica Nacional, Quito. 612 people did 5 hand gestures plus a relaxed hand. It is our **backup intent source** for the firewall replay ([roadmap F6.1.4](../questions/firewall-science-roadmap.md#f61-licence-clean-data)). It covers the clean and cross-person conditions. It has **no cross-day drift**. The primary source is [GRABMyo](grabmyo.md).

## Card

| Field | Value |
|---|---|
| Citation | Benalcázar et al., *EMG-EPN-612 Dataset*, Artificial Intelligence and Computer Vision Research Lab, Escuela Politécnica Nacional. Zenodo record 4243260 (v2) |
| Link | https://zenodo.org/records/4243260 |
| Licence | **CC BY 4.0** (Zenodo API field `license` = `cc-by-4.0`, read 2026-12-23). Commercial use: **yes**, with attribution. |
| Access | Open on Zenodo. No login. The lab page (laboratorio-ia.epn.edu.ec) refused our request (HTTP 403). |
| Size | One ZIP, 5.7 GB |
| People | 612, in two groups of 306: a training group and a testing group |
| Classes | 5 gestures (wave-in, wave-out, pinch, open, fist) + relaxed hand |
| Trials | Zenodo text: 50 EMGs per gesture and 50 relaxed per person, in each group |
| Signal | Myo armband, 8 channels, forearm, 200 Hz (from a later paper, not from the record) |
| Sessions | One per person (no multi-day data stated) |
| Format | Not checked |
| Planned raw path | `D:/bci-data/raw/emg-epn-612/` (**not downloaded**) |

> **Contradiction:** the Zenodo v2 text gives 50 trials per gesture for both groups. A 2026 paper (arXiv 2610.37374) says the second group has labelled data for only 25 repetitions. Check the files before the prereg fixes N.

## Fit for the firewall replay

| Harness need | EMG-EPN-612 | Note |
|---|---|---|
| V2: at least 16 EMG people | 612 | Many replicates with no person reused |
| V7: 4 active classes + rest | 5 + relaxed | The seed draws 4 of the 5 gestures per virtual subject. Relaxed = "no action". |
| N = 40 slots per virtual subject | met | 200 active + 50 relaxed trials per person (if the 50 count holds) |
| Drift condition | **no** | One session. Use [GRABMyo](grabmyo.md) day 1 → day 29. |
| Commercial path | yes | CC BY 4.0 |

> **Our take:**
> - Use EMG-EPN-612 for the **clean** condition and for a **cross-person** decoder (train on the 306-person training group, test on held-out people). It has enough trials per person for N = 40 with no reuse.
> - Myo at 200 Hz is a low-cost band. We expect its decoder to be weaker than the 2048 Hz GRABMyo decoder. If so, it shows the firewall with a weaker intent side.
> - Wave-in and wave-out are wrist flexion and extension. So both sources share two gesture kinds, but not the electrodes. Do not pool them in one decoder.

## Download plan (not run)

- 5.7 GB is above the 5 GB agent limit. It needs an orchestrator decision. No owner licence decision is needed.
- Put files in `D:/bci-data/raw/emg-epn-612/`. Write a manifest and SHA-256 list. Before any scoring, check the gesture start and end labels and the per-group trial counts.

## Related

[GRABMyo](grabmyo.md) · [Intent datasets survey](../questions/intent-datasets-survey.md) · [EMG confirm data](../questions/ghost-confirm-emg-data.md) (EMG-EPN-612 v2 named there as a pinch option) · [firewall replay harness](../questions/firewall-replay-harness.md)
