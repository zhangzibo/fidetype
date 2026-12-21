---
title: Ghost G1.1.7 - public multi-session ErrP dataset candidates
type: question
tags: [ghost-layer, errp, error-detection, datasets, multi-session, session-shift, calibration, licence, search]
sources: []
updated: 2026-12-20
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Public multi-session ErrP datasets (G1.1.7)

This page answers task G1.1.7 of the [ghost science roadmap](ghost-science-roadmap.md). The question: which public EEG error-related potential (ErrP) datasets have **2 or more sessions per person**, preferably on different days, with a clean licence?

Why: our ErrP detector (C2) is trained and tested on [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md) only (6 people, CC BY-NC-ND). The top-up results ([curve](ghost-topup-curve-results.md), [shrinkage](ghost-topup-shrink-results.md)) chose sizes and blends on that same data. A fresh multi-session ErrP set lets us test those choices on data we have not seen.

## Method

- Web search on 2026-12-20: Zenodo (also its records API), BNCI Horizon 2020 list, MOABB / NEMAR, OpenNeuro, OSF, figshare, PhysioNet, Kaggle, IEEE DataPort, Mendeley Data, GitHub, and the papers behind each set.
- We read each candidate's **primary page** (repository record or dataset paper). A fact marked **(secondary)** comes only from a search snippet, a news item or a third-party list.
- We downloaded no data and logged in nowhere. Two small description files were read (Ehrlich documentation PDF on GitHub, gaze-typing description PDF on Zenodo).
- "Session" = a separate recording visit. "Day gap" = days between visits.

## Ranked top 3

| Rank | Dataset | Licence | Access | Size | People | Sessions per person (day gap) | Trials and errors per session | EEG |
|---|---|---|---|---|---|---|---|---|
| **1** | Iwane et al. 2023, cursor rotation ErrP ([Zenodo 6415455](https://zenodo.org/records/6415455)) | **CC BY 4.0** | open, no login | 8.0 GB (one `data.zip`) | 16 | **3, all on different days** (S1→S2 mean 46 d, range 24–63; S2→S3 mean 30 d, range 10–52) | 400 (10 runs × 40); about 30 % rotated (error) | 16 ch (fronto-central) + 3 EOG, 512 Hz, 2 × g.USBamp |
| **2** | Liu et al. 2026, 5-day ErrP-BCI training ([Zenodo 20739858](https://zenodo.org/records/20739858)) | **CC BY 4.0** | open, no login | 16.7 GB (2 epoch `.mat` files: 6.0 + 10.7 GB) | 32 (16 BCI + 16 behavioural) **(secondary)** | **5, consecutive days** | not stated on the record; rotations 3°, 6°, 9°, 12° **(secondary)** | not stated on the record |
| **3** | Exoskeleton gait-stop ErrP ([Zenodo 14190392](https://zenodo.org/records/14190392)) | **CC BY 4.0** | open, no login | 19.0 GB (20 per-session files) | 7 | **3** (R06: 2); gaps 1–20 d from file-name dates | 20 trials; the page says 12 ErrP + 28 no-ErrP signals per session; 30 % error by design | 28 ch + 4 EOG + 3 inertial, 250 Hz |

### 1. Iwane et al. 2023 (best fit)

- **Paper:** Iwane F., Sobolewski A., Chavarriaga R., Millán J. d. R. "EEG error-related potentials encode magnitude of errors and individual perceptual thresholds." *iScience* 26(9):107524, 2023 ([PMC10448161](https://pmc.ncbi.nlm.nih.gov/articles/PMC10448161/)). The data statement points to Zenodo 6415455.
- **Task:** the person moves a cursor to a target with a joystick. On about 30 % of trials the joystick-to-cursor map rotates. So this is an **interaction / execution ErrP** in a cursor task.
- **Sessions:** S1 offline (20°, 40°, 60° rotations). S2 online: cursor colour feedback from an ErrP decoder that was recalibrated after each run. S3 online with a fixed decoder from S1 + S2; rotations 3° to 60° in 3° steps.
- **EOG:** 3 electrodes, plus a 90 s eye-movement calibration in each session.
- **Event coding:** not on the Zenodo page. The page gives only "EEG and Behavioral data" in one zip. We do not know if the zip holds raw continuous data or epochs.
- **Licence:** the Zenodo record is CC BY 4.0. The *article* is CC BY-NC-ND 4.0. The data licence is the one that applies to the data.

> **Our take:** This is the closest public match to BNCI 013-2015: same lab line (Chavarriaga, Millán), same "cursor goes wrong" idea, but new people, 3 visits weeks apart and a clean licence. S1 → S2 gives a cross-day top-up test with the same error sizes. S3 is harder: small rotations (3–15°) may not give an ErrP, so score S3 on rotations ≥ 20° only, or report it apart. Only 16 channels, so C2 must be refit on a channel subset; that is a change to the frozen C2 recipe and needs a pre-registration note. The S2 feedback depends on a decoder, so S2 is not a pure "observe" session.

### 2. Liu et al. 2026 (most sessions)

- **Paper:** Liu D. H., Iwane F., Zhang M., Cohen L. G., Millán J. d. R. "Brain-computer interface training fosters perceptual skills to detect errors." *Advanced Science* 2026, doi:10.1002/advs.76153; preprint bioRxiv 10.1101/2025.04.26.650792 (CC BY).
- **Task (from the news release and abstract):** the same joystick cursor-rotation task. The BCI group saw whether their EEG showed an ErrP after each trial; the behavioural group reported if they saw a rotation and got accuracy feedback. Five consecutive days.
- **Files:** `eegEpochs_bci_group.mat`, `eegEpochs_behav_group.mat`, and two small behaviour-score files. So the release holds **epochs, not continuous EEG**.
- **Not verified:** group size (16 per group comes from a search snippet of a pre-print-style document), channels, rate, trials per day, error rate, EOG. bioRxiv refused our fetches (HTTP 429), and Wiley gave 403.

> **Our take:** Five daily sessions for 32 people is the best public design we found for session-to-session drift (G1.4) and for repeated top-ups. Two limits: the gap is one day only (BNCI 013-2015 has weeks to years), and the Pe grows with training by design, so the ErrP itself shifts. That is a real shift, which is what a top-up must handle, but it mixes learning with drift. Epoch-only files mean the C2 epoch window must fit inside the released window. Read the paper methods before any download.

### 3. Exoskeleton gait-stop ErrP (open, but few trials)

- **Record:** "Error Related Potential in motion to stop the gait with a lower limb exoskeleton", DOI 10.5281/zenodo.14190392. No paper is cited. Grant PID2021-124111OB-C31 on the sibling record.
- **Task:** the person walks in an exoskeleton and does Relax or stop motor imagery. Open-loop feedback: about 70 % correct, 30 % wrong. A **tactile** stimulus marks the feedback, so this is a tactile ErrP, not a visual one.
- **Events:** `event_EEG` (1 = feedback on, −1 = off), `task_index_EEG`, `task_order_EEG`, `task_list` (3-number code).
- **Conflict on the page:** "20 trials, 4 mental tasks per trial" (80 tasks) against "12 ErrP and 28 NoErrP signals" per session. The page does not explain the difference.

> **Our take:** Licence and day gaps are good, but 12 error epochs per session is too few for a 20 % top-up (about 2 error epochs). Walking also adds motion artefact. Use it as a stress test, not as the main replication. The two sibling records (below) add people but not trials.

## Other candidates (not in the top 3)

| Dataset | Licence | Access | Size | People | Sessions (day gap) | Task / ErrP type | Eye / EOG | Why not top 3 |
|---|---|---|---|---|---|---|---|---|
| BCI-Double-ErrP, Cruz, Pires, Nunes ([IEEE DataPort 10.21227/6wpz-g759](https://ieee-dataport.org/node/2116)) | CC BY 4.0 | **IEEE DataPort login** | 854 MB | 8 usable (9 able-bodied + 1 tetraplegic recorded; S7, S8 only session 1) | 2 (calibration, then test); gap not stated; page says "sessions in different days" (secondary, search snippet of the page) | P300 speller, primary + secondary ErrP (interaction) | not stated | login needed; trials, channels and gap not on the page. **Best runner-up** if the owner allows a free IEEE login |
| Exoskeleton gait-start ErrP ([Zenodo 10828803](https://zenodo.org/records/10828803)) | CC BY 4.0 | open | 16.5 GB | 6 | 3 (Tactile, Visual, VisuoTactile stimulus); dates not stated | standing exoskeleton, open-loop | 4 EOG | sessions differ in stimulus type, so they are conditions, not repeats; 12 trials × 10 tasks |
| Exoskeleton static + motion ErrP ([Zenodo 18032057](https://zenodo.org/records/18032057)) | CC BY 4.0 | **restricted files (login + request)** | 895 MB | 11 (2 healthy, 9 spinal cord injury) | 5 planned (4 for R21, R24, R34, R41); dates not stated | exoskeleton, tactile; tSCS arm in SCI | 4 EOG | restricted; trial count varies by person |
| BCI Challenge @ NER 2015 ([Kaggle](https://www.kaggle.com/c/inria-bci-challenge)), Perrin / Margaux et al. | **not verified**: Kaggle competition rules (page did not render) | **Kaggle login + rules acceptance** | not verified | 26 | 5 sessions; same day or not: **not verified** | P300 speller feedback ErrP; 56 ch, 600 → 200 Hz; about 29 % errors ([PMC5411431](https://pmc.ncbi.nlm.nih.gov/articles/PMC5411431/)) | not stated | licence and day gap unknown; competition data terms may block reuse |
| Ehrlich & Cheng HRI ErrP ([GitHub](https://github.com/stefan-ehrlich/dataset-ErrP-HRI)) | **no licence file** (all rights reserved by default) | open (GitHub) | about 1.1 GB repo | 12 | 2, one per scenario (cursor, NAO robot), one after the other on the same day | interaction ErrP, 500 trials per session, about 175 errors, pErr 20 % / 50 % | 3 EOG; 27 EEG, 1000 → 256 Hz | same-day; no licence. Good for cross-**scenario** shift (cursor → robot) if the owner gets permission |
| Atari maze observation ErrP, Xu et al. 2021 ([IEEE DataPort 10.21227/7rwy-9q83](https://ieee-dataport.org/documents/eeg-error-related-potential-signal-using-atari-based-maze-game-bci-errp-dataset)) | CC BY 4.0 | **IEEE DataPort login** | 379 MB | 12 | folders per subject-date; count not stated | **observation ErrP**: watch an AI agent; 20 % wrong moves | not stated; OpenBCI Cyton | sessions per person unknown; low-cost amplifier |
| ErrP-Dataset, Bartolomé et al. ([IEEE DataPort 10.21227/6emh-wb46](https://ieee-dataport.org/documents/errp-dataset)) | CC BY 4.0 | **IEEE DataPort login** | about 54 MB | 8 | "brainwave sessions"; count not stated | observation ErrP, agent on a 5 × 5 grid | not stated; g.Nautilus, 250 Hz | session count unknown; small |
| COG-BCI, Hinss et al. 2023 ([Zenodo 7413650](https://zenodo.org/records/7413650), [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC9918545/)) | CC BY 4.0 | open | 31.7 GB | 29 | **3, one week apart** | Flanker (own-response ERN + correct / incorrect feedback), 120 trials per session; plus MATB, N-back, PVT | ECG; no EOG | not an interaction ErrP; few error trials per session (rate only in figures) |
| IntEr-HRI orthosis, Kueper et al. 2024 ([Zenodo 7951044](https://zenodo.org/records/7951044), [paper](https://www.frontiersin.org/journals/human-neuroscience/articles/10.3389/fnhum.2024.1304311/full)) | CC BY 4.0 | open | 1.8 GB (v1 EEG) | 8 | **1 day** (10 sets × 30 trials, 6 errors per set) | orthosis moves the wrong way (tactile / proprioceptive) | 8 EMG; no EOG; 64 ch, 500 Hz | single day |
| Gaze-based typesetting, Kalaganis et al. ([Zenodo 1296002](https://zenodo.org/records/1296002), data figshare 10.6084/m9.figshare.5938714) | CC BY 4.0 | open | about 60 MB | 10 | **1 day** (20 sentences called "sessions") | own typing errors with a gaze keyboard | **eye tracker** (SMI myGaze, 30 Hz); 64 ch EBNeuro, 256 Hz; epochs, 1–20 Hz filtered | single day; the only ErrP + eye-tracking set found |
| Teleoperation ErrP protocol, Alati et al. 2025 ([Zenodo 17629896](https://zenodo.org/records/17629896)) | CC BY 4.0 | open | 18.3 MB listed (PDF + video) | 5 (preliminary) | not stated | virtual teleoperation, induced errors, cognitive-load levels | not stated | preliminary; record files seem to be a protocol, not EEG |
| Self-correcting BCI, multi-class ErrP (JNE 2025, [OSF ekj98](https://osf.io/ekj98/)) | article CC BY 4.0; data licence not checked | OSF view-only link | not checked | 22 | **1** | virtual hands, execution ErrP | not stated; 64 ch, 500 Hz | single session |
| Continuous-feedback ErrP, Spüler & Niethammer 2015 (Tübingen server, via [EEG-Datasets list](https://github.com/meagmohit/EEG-Datasets)) | not verified | server did not resolve | not verified | 10 **(secondary)** | not verified | video game, execution vs outcome error; 28 ch **(secondary)** | not verified | host unreachable; nothing verified |
| bigP3BCI Study C / Study H ([entity](../entities/bigp3bci-study-c-dataset.md)) | CC BY 4.0 | on disk | 3.1 GB (C) | 19 (C), 16 (H) | **1** | speller feedback ErrP (H: + eye) | H: eye | single session ([inventory](ghost-multisession-inventory.md)) |
| Educational BCI handbook ErrP + MI ([Zenodo 17240374](https://zenodo.org/records/17240374)) | CC BY 4.0 | open | 106 MB | not stated | not stated | not stated | not stated | no design facts on the page |

### For comparison: the set we have

| Dataset | Licence | People | Sessions (day gap) | Trials and errors per session | EEG |
|---|---|---|---|---|---|
| [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md) (excluded: on disk) | CC BY-NC-ND 4.0 | 6 | 2 (50–643 d) | 489–574 cursor moves; 89–129 errors ([inventory](ghost-multisession-inventory.md)) | 64 ch, 512 Hz |

## What we did not find

- **Multi-session ErrP with eye tracking:** none. The only ErrP + eye-tracking set (gaze typesetting) has one day. bigP3BCI Study H has one session.
- **Multi-session observation ErrP** (watching an agent, robot or AI act): none verified. The two IEEE DataPort observation sets do not state session counts.
- **ErrP sets on OpenNeuro, PhysioNet or Mendeley Data with 2+ sessions:** none found. MOABB lists only BNCI 013-2015 (under the "p300" paradigm on NEMAR) and bigP3BCI Study C.

> **Our take:** Download Iwane 2023 first (8 GB, open, CC BY). It reproduces the BNCI 013-2015 setting with new people and longer gaps, so a top-up rule that holds there is a real replication. Then read the Liu 2026 methods; if the epochs fit the C2 window, it gives 5 repeats per person for the drift work. Keep the exoskeleton sets as a small tactile stress test.

## Owner decisions

| Item | Why it needs the owner |
|---|---|
| IEEE DataPort login (free account) | needed for BCI-Double-ErrP (best runner-up), Atari maze and ErrP-Dataset. All three are CC BY 4.0. |
| Kaggle login + competition rules | needed for BCI Challenge @ NER 2015; data terms not verified. |
| Zenodo 18032057 access request | files are restricted; the owner must log in and ask the depositors. |
| Ehrlich HRI data use | no licence file; reuse needs written permission from the author. |
| Size | no candidate is over 50 GB. The top 3 total 43.7 GB (8.0 + 16.7 + 19.0). |
| Data-use agreements | none found for the top 3. |
| C2 recipe change | Iwane 2023 has 16 channels, so C2 must run on a channel subset. That changes a frozen recipe and needs a pre-registration amendment. |

Related: [error-related potentials](../concepts/error-related-potentials.md) · [ghost multi-session inventory](ghost-multisession-inventory.md) · [top-up curve results](ghost-topup-curve-results.md) · [top-up shrinkage results](ghost-topup-shrink-results.md) · [ghost science roadmap](ghost-science-roadmap.md)
