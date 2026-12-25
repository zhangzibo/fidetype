---
title: Fresh public sEMG gesture data for the firewall re-test (survey 2026-12-24)
type: question
tags: [dataset, licence, emg, gestures, rest, sample-rate, firewall, f6, survey]
sources: []
updated: 2026-12-24
---

# Fresh public sEMG gesture data for the firewall re-test

**Question:** All [EMG-EPN-612](../entities/emg-epn-612.md) (Myo, 200 Hz) and [GRABMyo](../entities/grabmyo.md) (2048 Hz) sessions are now used. Which other public forearm or wrist sEMG sets can re-test the firewall EMG pipeline on fresh people?

**Why:** the [input-check results](firewall-emg-gates-results.md) show that 3× noise and time-shuffled EMG leak through the plausibility gate at 200 Hz, but not at 2 kHz. A re-test needs fresh people at a high sample rate, with recorded rest.

**Scope:** desk research on 2026-12-24. We downloaded nothing. We read the licence on the host page, host API (Zenodo, figshare, Mendeley Data, Kaggle, Hugging Face) or the GitHub `LICENSE` file. The column "Check" says where each value comes from. This page adds to the [intent datasets survey](intent-datasets-survey.md#emg-forearm-and-wrist) and does not repeat its rows, except where we have new facts.

## What we need
| Need | Why | Weight |
|---|---|---|
| Rest or no-gesture trials | The rest gate and the no-signal rules need a real `null` intent | must |
| 20 or more people | Person-level CIs; fresh people for calibration and test splits | must |
| Several sessions (days apart) | Drift test like GRABMyo day 1 → day 29 | strong |
| Sample rate ≥ 1 kHz | At 200 Hz the gate cannot tell shuffled EMG from real EMG | strong |
| Licence CC0 / CC BY / ODC-By | We must own all commercial work. NC is research-only | must for product work |
| Size under 50 GB, no login | Owner approval rule | approval if not |

Fit: **high** = all "must" rows and both "strong" rows; **med** = all "must" rows, one "strong" row missing or a small gap; **low** = a "must" row fails. Flags: **[NC]** non-commercial, **[SA]** share-alike, **[NO LICENCE]**, **[LOGIN]**, **[DUA]** data use agreement.

## Candidates
| Dataset | Citation, year | Ch | Rate | People | Sessions | Rest | Licence (exact) | Size | Access | Check | Fit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| [Long-term 3DC](https://ieee-dataport.org/open-access/long-term-3dc-dataset) | Côté-Allard et al., IEEE TNSRE 29:546 (2021), [arXiv:1912.09380](https://arxiv.org/abs/1912.09380), DOI 10.21227/f5ne-ya31 | 10 (3DC dry armband) | 1000 Hz | 20 | 3 over 14 days (6 people: 4 over 21 days); each = training + 2 evaluation parts | yes ("neutral", 1 of 11 gestures) | CC BY 4.0 (DataPort licence field) | 777 MB | free IEEE account **[LOGIN]** | host page + paper PDF | **high** |
| [Ozdemir 4-ch sEMG gestures](https://data.mendeley.com/datasets/ckwc76xr2z/2) ([entity](../entities/ozdemir-semg-2022.md)) | Ozdemir, Kisa, Guren & Akan, *Data in Brief* 41:107921 (2022), DOI 10.17632/ckwc76xr2z.2 | 4 (BIOPAC MP36, Ag/AgCl) | 2000 Hz | 40 | 1 (5 cycles, 30 s rest between cycles) | yes ("rest or neutral state", 1 of 10) | CC BY 4.0 (Mendeley API) | 9.5 GB all formats; raw `.mat` 0.42 GB | open, direct file links | Mendeley API + paper | **med** (1 session, 4 ch) |
| putEMG ([paper](https://www.mdpi.com/1424-8220/19/16/3548), [downloader](https://github.com/biolab-put/putemg-downloader), [entity](../entities/putemg.md)) | Kaczmarek et al., *Sensors* 19(16):3548 (2019) | 24 (3 bands × 8) | 5120 Hz | 44 | 2, at least 1 week apart | yes ("idle", 1 of 8) | CC BY-NC 4.0 **[NC]** (paper; `putemg_examples` README) | not stated (HDF5 + CSV + video; take HDF5 only) | open script; host page TLS error | paper + README | **high** technical, **[NC]** |
| [EMG-EPN-107](https://zenodo.org/records/19829636) ([entity](../entities/emg-epn-107.md)) | Benalcázar et al., Zenodo (2026-05-06) | 8 (gForce Pro; Myo also) | 500 Hz (gForce), 200 Hz (Myo) | 107 (54 train, 53 test) | 1 | yes ("relax or no gesture", 1 of 12) | CC BY 4.0 (Zenodo API) | 1.0 GB (`.rar`) | open | Zenodo API | **med** (500 Hz, 1 session; test-group labels hidden) |
| [3DC dataset](https://github.com/UlysseCoteAllard/3DC-Armband) | Côté-Allard et al., *Sensors* 19(12):2811 (2019) | 10 (3DC) + 8 (Myo), worn together | 1000 Hz + 200 Hz | 22 | 2, same day | yes ("neutral", 1 of 11) | AGPL-3.0 (repo `LICENSE`, covers code and `Dataset/` folder) | repo 176 MB | open (GitHub) | GitHub API + papers | **med** (same day only; copyleft) |
| [Ninapro DB2](https://ninapro.hevs.ch/instructions/DB2.html) | Atzori et al., *Sci Data* 1:140053 (2014) | 12 (Delsys Trigno) | 2000 Hz | 40 | 1 | yes ("rest position"; label coding not on page) | none on host ("cite the article") **[NO LICENCE]** | not stated | open zip per person | host page | **low** (licence) |
| [Ninapro DB7](https://ninapro.hevs.ch/instructions/DB7.html) | Krasoulis et al. (2017) | 12 (Delsys Trigno IM) | 2000 Hz | 20 intact + 2 amputees | 1 | yes (Ninapro protocol) | **[NO LICENCE]** | not stated | open | host page (rest: secondary) | **low** |
| [Ninapro DB8](https://ninapro.hevs.ch/instructions/DB8.html) | Krasoulis et al. (2019) | 16 (Delsys Trigno) | 1111 Hz, upsampled to 2 kHz | 10 intact + 2 amputees | 3 acquisitions | finger regression task, not classes | **[NO LICENCE]** | not stated | open | host page + LibEMG docs | **low** |
| [Hyser PR](https://physionet.org/content/hd-semg/2.0.0/) | Jiang et al., IEEE TBME (2021) | 256 (HD) | 2048 Hz | 20 | 2 days | not documented (trials start relaxed) | ODC-By 1.0 | PR 37.1 GB; all 142.8 GB | open | host page | **med** (no rest label) |
| CapgMyo ([DB-a](https://figshare.com/articles/Data_from_Gesture_Recognition_by_Instantaneous_Surface_EMG_Images_CapgMyo-DBa/7210397)) | Geng et al., *Sci Rep* 6:36571 (2016) | 128 (8×16 HD) | 1000 Hz (secondary) | 23 (DB-a 18) | DB-b: 2 days (secondary) | not documented | figshare `license` empty **[NO LICENCE]** | DB-a 1.41 GB | open | figshare API | **low** |
| CSL-HDEMG ([page](https://www.uni-bremen.de/en/csl/research/motion-recognition)) | Amma et al., CHI 2015 | 192 (HD) | 2048 Hz (secondary) | 5 (secondary) | 5 (secondary) | idle class (secondary) | **[NO LICENCE]** ("cite this paper") | over 2 GB | open | prior survey; rest secondary | **low** (5 people) |
| [FORS-EMG](https://www.kaggle.com/datasets/ummerummanchaity/fors-emg-a-novel-semg-dataset) | Rumman et al., [arXiv:2409.07484](https://arxiv.org/abs/2409.07484) (2024) | 8 (secondary) | 985 Hz (LibEMG docs) | 19 | 1; 3 forearm orientations × 2 electrode positions | no gesture rest found ("rest" is an orientation) | Kaggle: "Database: Open Database, Contents: © Original Authors" (unclear for signals) | 325 MB | Kaggle **[LOGIN]** | Kaggle API | **low** |
| [sEMG-pFMG co-located](https://www.kaggle.com/datasets/uowmultimodalhgr/semg-pfmg-multimodal-gesture-data) | Zhang, Zhou, Tchantchane & Alici, *Sensors* 26(14):4626 (2026) | 8 sEMG + 8 pFMG | 1000 / 2000 Hz | 17 | 2 rounds 5 min apart; arm postures | yes ("relax") | Apache-2.0 (paper) | 777 MB | Kaggle **[LOGIN]** | publisher page | **low** (17 people) |
| [ContinuousTransitions](https://ieeexplore.ieee.org/document/10254242) | Raghu et al., IEEE (2023) | not stated | 2000 Hz (Delsys) | 43 | not stated | 7 classes (rest not confirmed) | not stated **[NO LICENCE]** | not stated | UNB SharePoint link in LibEMG code | LibEMG docs + code | **low** (licence unknown) |
| [PhysioMio](https://huggingface.co/datasets/formove-ai/physiomio) | Ilg et al., *Sci Data* 13:19 (2026), DOI 10.57967/hf/6783 | 64 (dry HD band) | 2048 Hz | 48 stroke patients (92 healthy-arm assessments) | median 6 (range 3–14) | yes (1 of 16) | custom DUA: research use only, **IRB approval required**, German law **[DUA][NC]** | 4.42 GB | gated form on Hugging Face **[LOGIN]** | HF API + `LICENSE` + paper | **low** (IRB) |
| CEMHSEY multi-day HD-sEMG ([paper](https://www.nature.com/articles/s41597-025-05733-y)) | *Sci Data* 12:1420 (2025) | 320 (HD) | 2048 Hz | 6 | 11 days | not checked | CC BY-NC-ND 4.0 (secondary: ResearchGate) **[NC]** | not checked | not checked | secondary only | **low** (6 people) |

UCI EMG Data for Gestures (481) is already on disk (CC BY 4.0, 36 people, rest, 2 series), but it is Myo data at 200 Hz. It cannot help with the shuffle problem. See the [prior licence table](intent-datasets-survey.md#f613-licence-table-for-the-firewall-intent-side-2026-12-23).

### Meta wrist-EMG sets (licence only)
| Dataset | Licence (repo `LICENSE` file, read 2026-12-24) | README says | Note |
|---|---|---|---|
| [emg2qwerty](https://github.com/facebookresearch/emg2qwerty) | CC BY-NC-SA 4.0 **[NC][SA]** | "CC-BY-NC-4.0" | Typing, not gestures |
| [emg2pose](https://github.com/facebookresearch/emg2pose) | CC BY-NC-SA 4.0 **[NC][SA]** | "CC-BY-NC-SA-4.0"; 431 GiB | Pose regression |
| [generic-neuromotor-interface](https://github.com/facebookresearch/generic-neuromotor-interface) | CC BY-NC 4.0 **[NC]** | "dataset and the code are CC-BY-NC-4.0"; 100 people per task, 2 kHz | Discrete gestures fit the task; size not stated |

> **Contradiction:** the emg2qwerty README says CC-BY-NC-4.0, but its `LICENSE` file is CC BY-NC-SA 4.0. The [intent survey](intent-datasets-survey.md#emg-forearm-and-wrist) already notes this. Treat it as the stricter licence.

## Top 3 for the re-test
| Rank | Dataset | Why | Weak points | Owner approval |
|---|---|---|---|---|
| 1 | **Long-term 3DC** | CC BY 4.0. 20 fresh people, 1 kHz, 3–4 sessions over 14–21 days, a neutral class, and self-placed armband (real electrode shift). Small (777 MB). It is the only new set with all "must" and both "strong" rows | 1 kHz, not 2 kHz (Nyquist 500 Hz still covers most sEMG power). Dry electrodes. VR evaluation parts have moving arms | **yes: login** (free IEEE DataPort account) |
| 2 | **Ozdemir 4-ch (Mendeley)** | CC BY 4.0, open, no login. 40 fresh people at 2 kHz with a labelled rest state and 30 s rest blocks: good for the rest gate and the shuffle test at a high rate | 1 session (no drift). Only 4 channels, so channel-correlation features are weak | no (raw `.mat` 0.42 GB) |
| 3 | **putEMG** | Best technical fit: 44 people, 24 ch at 5120 Hz, 2 sessions at least 1 week apart, an idle class | CC BY-NC 4.0: research-only, never in product work or shipped fixtures | **yes: NC terms** |

Runners-up: **EMG-EPN-107** (CC BY 4.0, open, 1.0 GB, 107 fresh people, relax class) adds a 500 Hz point between 200 Hz and 2 kHz. **3DC dataset** records the same 22 people at 200 Hz (Myo) and 1000 Hz (3DC) at the same time, so it can test the sample-rate effect directly, but it is AGPL-3.0 (copyleft; ask the owner). **Hyser PR** is licence-clean and has 2 days at 2048 Hz, but it has no rest label and is 37.1 GB.

> **Our take:** rank 1 and rank 2 together cover both questions. Long-term 3DC tests drift and the gate at 1 kHz. Ozdemir tests the shuffle and noise leak at 2 kHz on 40 people with few channels. If both pass, the 200 Hz leak is a rate problem, not a pipeline problem. EMG-EPN-107 at 500 Hz would then show where the leak stops.

> **Our take:** the unused [GRABMyoFlow](../entities/grabmyo.md#extension-grabmyoflow) block (CC BY 4.0, open, 4.4 GB, 20 new people at 2048 Hz) is still the lowest-effort fresh check of the label-free gates. It is not new to this survey. The F6.2.10 run skipped it because decoder X_G does not apply to its wrist-only layout.

## Owner approval summary
| Dataset | Over 50 GB | Login / form | NC or other terms |
|---|---|---|---|
| Long-term 3DC | no | **yes** (IEEE account) | no |
| Ozdemir 4-ch | no | no | no |
| putEMG | no | no | **yes** (CC BY-NC 4.0) |
| EMG-EPN-107 | no | no | no |
| 3DC dataset | no | no | **AGPL-3.0** (copyleft) |
| Hyser (all) | **yes** (142.8 GB; PR only 37.1 GB) | no | no |
| PhysioMio | no | **yes** (gated) | **yes** (DUA, IRB) |
| FORS-EMG, sEMG-pFMG | no | **yes** (Kaggle) | FORS-EMG unclear |
| Meta sets | emg2pose yes | no | **yes** (NC) |

## Downloads (2026-12-24)
The coordinator approved the three open, no-login CC BY 4.0 sets. They are on disk, not extracted, with checksums verified: [EMG-EPN-107](../entities/emg-epn-107.md), [Ozdemir raw MAT](../entities/ozdemir-semg-2022.md) and [GRABMyoFlow](../entities/grabmyo.md#grabmyoflow-local-copy-downloaded-2026-12-24).

## Open points
- Long-term 3DC: the DataPort page shows CC BY 4.0, but the [LongTermEMG repo](https://github.com/UlysseCoteAllard/LongTermEMG) has no licence file. The data are on DataPort, so the DataPort licence applies. Check the zip for a licence file after download.
- Ozdemir: check that the per-person files keep the rest blocks between cycles, not only segmented gestures.
- putEMG size and the host terms page are not verified (TLS error on `biolab.put.poznan.pl`).
- EMG-EPN-107: person overlap with EMG-EPN-612 (same lab) is not stated and cannot be ruled out from the metadata ([entity](../entities/emg-epn-107.md#overlap-with-emg-epn-612)).
- CapgMyo rate and sessions, CSL-HDEMG counts, FORS-EMG channels and CEMHSEY licence are from secondary sources only.
- Ninapro DB2 repetitions: the host page says both 10 and 6.
