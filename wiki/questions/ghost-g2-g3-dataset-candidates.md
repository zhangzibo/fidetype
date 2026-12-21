---
title: Ghost G2 and G3 dataset candidates
type: question
tags: [datasets, eeg, memory, subsequent-memory, attention, mind-wandering, vigilance, covert-attention, eye-tracking, ghost]
sources: []
updated: 2026-12-20
---

# Ghost G2 and G3 dataset candidates

This page answers tasks G2.1.1, G2.1.2, G3.1.1 and G3.1.2 of the [ghost science roadmap](ghost-science-roadmap.md). It lists public datasets for the "mattered" signal (G2) and the "attention" signal (G3). It ranks the top candidates for our detector style.

**Method.** Web search on 2026-12-20 over OpenNeuro, NEMAR/EEGDash, PhysioNet, Zenodo, OSF, figshare, Dryad, BNCI Horizon, MOABB and papers. We fetched the primary page of each candidate (dataset record, `dataset_description.json`, README or data paper). We downloaded no data and logged in nowhere.

**Fit criteria.** Event-locked epochs, numpy/scipy models, CPU only, size under 50 GB preferred, and a licence that allows us to publish derived results (CC0, CC BY, ODbL).

**Markers in the tables.**
- **(P)** = we read it on the primary page.
- **(S)** = secondary only (search snippet, mirror, or a paper that is not the data record). Check it before use.
- **(E)** = our estimate, not a stated number.
- "n.s." = not stated on the pages we read.

---

## 1. Summary: top 2 per signal

| Signal | Rank | Dataset | Licence | Size | Access |
|---|---|---|---|---|---|
| G2a subsequent memory | 1 | OpenNeuro ds009147 (production effect, remember/know) | CC0 (P) | 5.73 GB (P) | Open |
| G2a subsequent memory | 2 | OpenNeuro ds004395 PEERS, experiment PEERS4 only | CC0 (P) | 8.7 TB whole dataset (P); a subset is necessary | Open |
| G2b naturalistic + recall | 1 | Zenodo 19241964 BBBD (educational videos + quiz) | CC BY 4.0 (P) | 27.0 GB (P) | Open |
| G2b naturalistic + recall | 2 | OpenNeuro ds006142 Essex EEG Movie Memory | CC0 (P) | 24.3 GB (P) | Open |
| G3 sustained attention / mind wandering | 1 | Zenodo 17314289 ATTLAPSE (SART + thought probes) | CC BY 4.0 (P) | 41.4 GB (P) | Open |
| G3 sustained attention / mind wandering | 2 | OpenNeuro ds001787 meditation with experience sampling | CC0 (P) | 5.7 GB (P) | Open |
| G3 vigilance with lapses | 1 | figshare 6427334 / 7666055 Cao et al. driving task | **Licence field empty** (P); see Section 4 | 19.6 GB raw, 16.6 GB pre-processed (P) | Open, no registration (P) |
| G3 vigilance with lapses | 2 | Zenodo 7413650 COG-BCI (contains PVT) | CC BY 4.0 (P) | 31.7 GB (P) | Open |
| G3 covert spatial attention | 1 | BNCI 2020-002 (Reichert et al.), MOABB `BNCI2020_002` | CC BY 4.0 (P, MOABB page) | about 0.8 GB (E) | Open |
| G3 covert spatial attention | 2 | Zenodo 11058711 AV-GC-AAD (KU Leuven, gaze-controlled) | CC BY-SA 4.0 (P) | 2.0 GB (P) | Open |

If only one dataset per signal is possible: **ds009147** for G2 and **ATTLAPSE** for G3. **BBBD** serves both signals, because it has a memory quiz, an attentive vs distracted contrast, EEG and eye tracking in the same people.

---

## 2. G2a: EEG with a later memory test (subsequent-memory paradigm)

The label we need: each encoding event is later "remembered" or "forgotten".

| Dataset | Licence / access | Size | People / sessions | EEG | Encoding events and labels | Eye tracking / EOG | Paper |
|---|---|---|---|---|---|---|---|
| **ds009147** Production effect, remember/know ([OpenNeuro](https://openneuro.org/datasets/ds009147), DOI 10.18112/openneuro.ds009147.v1.0.0) | CC0 (P), open | 5.73 GB; zip 4.8 GB (P, NEMAR) | 38 (28 in the ERP analysis; 10 excluded, reasons in `participants.tsv`); 1 session (P) | Brain Products actiCHamp, 31 channels, 500 Hz (P) | 240 study words (4 blocks × 60), read aloud or silently. Test: 360 words (240 old, 120 new), remember / know / new (P). Remembered vs forgotten counts per person: n.s. | No EOG, no eye tracking. Fp1/Fp2 used for ocular correction (P) | Kulin, Jahn, Canda, Herzmann, "Production modulates neural correlates of memory encoding but not retrieval" (submitted) (P) |
| **ds004395** PEERS ([OpenNeuro](https://openneuro.org/datasets/ds004395), DOI 10.18112/openneuro.ds004395.v2.0.0) | CC0 (P), open | 8.7 TB whole dataset, 6,483 recordings (P, EEGDash) | 364 subjects in the whole dataset (P, EEGDash). PEERS4: 98 recruited, 88 analysed, 24 sessions each (P, paper) | EGI 129-channel GSN (N = 53) or BioSemi 128-channel ActiveTwo (N = 35) (P, paper). Rates 250 to 2048 Hz across the dataset (P, EEGDash) | Delayed free recall: 24 lists × 24 words per session. "More than one million word encoding events" (P, paper). Each word is later recalled or not | Not stated in README (P) | Rudoler et al. / Kahana lab, "EEG decoders track memory dynamics", Nat Commun 2024, [PMC10998865](https://pmc.ncbi.nlm.nih.gov/articles/PMC10998865/) |
| **ds005189** Search Superiority Recollection Familiarity ([OpenNeuro](https://openneuro.org/datasets/ds005189), DOI 10.18112/openneuro.ds005189.v1.0.2) | CC0 (P), open | 17.0 GB; zip 15.0 GB (P, NEMAR) | 30, 1 recording each (P, EEGDash) | 61 or 62 channels (NEMAR says 61, EEGDash says 62), 1000 Hz (P, EEGDash) | Scene search vs intentional memorising, then a surprise recognition test with remember/know and ROC (P). Object counts: n.s. | EEG and eye movements recorded (P). Whether eye-tracking files are in the OpenNeuro copy is not confirmed; OSF osf.io/esr5q has extra material (P) | Helbing, Draschkow, Võ; paper not named on the page |
| **ds004706** NiCLS spatial memory, closed-loop timing ([OpenNeuro](https://openneuro.org/datasets/ds004706)) | CC0 (P, EEGDash), open | 1.3 TB (P, EEGDash) | 34 subjects, 298 recordings (P, EEGDash) | 137 channels, 2048 Hz (P, EEGDash) | Virtual-town courier task, later recall of deliveries. Read-only sessions and classifier-timed closed-loop sessions (P) | n.s. | Kahana lab; bioRxiv preprint on read-only sessions; closed-loop paper "link pending" (P) |
| OSF word-pair dataset, "An EEG dataset for multi-state memory processing in an associative word-pair task", Sci Data 2026 (s41597-026-08411-9) | n.s.; OSF | n.s. | 41 (S) | BrainVision format (S) | Encoding, retrieval, re-encoding, rest (S). Per-trial later-memory label: not confirmed | n.s. | Lead only. The article page redirected to a login handshake, so we did not read it |
| EEGMem, "Memories in the Making" (arXiv 2309.16704, CBMI 2023) | No data link on the arXiv page (P) | n.s. | n.s. | n.s. | Video encoding with later recognition test, 24 to 72 h delay (S) | n.s. | Lead only. No public data found |

> **Our take:** ds009147 is the best fit for a small, CPU-only, event-locked pipeline. It has one continuous recording per person with study and test inside, 240 encoding events per person and a CC0 licence. Its weak points are 31 channels, no EOG and only 28 clean people. PEERS4 is the scientific reference. It has the largest trial count and a published single-trial baseline (encoding classifier mean AUC 0.59 to 0.60, [PMC10998865](https://pmc.ncbi.nlm.nih.gov/articles/PMC10998865/)). But the full dataset is 8.7 TB. A useful PEERS4 subset will very probably be more than 50 GB, so it needs an owner decision. ds005189 is the reserve if we want eye tracking next to memory labels.

> **Contradiction:** A GitHub project (slindelow/neuroai-eeg-memory, not peer reviewed) reports that study-period EEG in ds004395 adds no detectable recall prediction beyond a behavioural baseline. The Nat Commun paper reports a positive single-trial result (AUC 0.59 to 0.60). We keep both claims. A replication on a small PEERS4 subset with a behavioural-only baseline would test this.

---

## 3. G2b: Naturalistic viewing or listening with a later recall test

The label we need: a stretch of a film, story or lecture that the person later recalls or does not recall.

| Dataset | Licence / access | Size | People / sessions | EEG | Stimuli and memory test | Eye tracking / EOG | Paper |
|---|---|---|---|---|---|---|---|
| **BBBD** Brain, Body, and Behavior Dataset ([Zenodo 19241964](https://zenodo.org/records/19241964), DOI 10.5281/zenodo.19241964) | CC BY 4.0 (P), open | 27.0 GB in 5 zips: 0.89, 5.6, 8.0, 5.5, 7.0 GB (P) | 178 across 5 experiments (P) | Signals listed: EEG, EOG, ECG, respiration, pupil, gaze, head movement (P). EEG hardware for the EEG experiments: BioSemi ActiveTwo, 64 channels, 2048 Hz, 6 EOG electrodes (P, PNAS Nexus 2022, [PMC9802497](https://pmc.ncbi.nlm.nih.gov/articles/PMC9802497/)) | Short educational videos (3 to 6.5 min). 11 to 12 four-choice questions per video. Attentive viewing, then a distracted re-watch (counting backward by 7) in some experiments. Incidental and intentional learning (P, PNAS 2021 [PMC7865179](https://pmc.ncbi.nlm.nih.gov/articles/PMC7865179/) and PNAS Nexus 2022) | EyeLink 1000, 500 Hz (P, papers) | Data paper: bioRxiv 10.1101/2025.04.29.651259 (we could not read it: rate limit); also cited as Sci Data s41597-026-07215-1 (P, project site) |
| **ds006142** Essex EEG Movie Memory ([OpenNeuro](https://openneuro.org/datasets/ds006142), DOI 10.18112/openneuro.ds006142.v1.0.2) | CC0 (P, NEMAR), open | 24.3 GB; zip 15.5 GB (P, NEMAR) | 27 (12 in 2019, 15 in 2024), 1 session (P, data note) | BioSemi ActiveTwo, 64 channels, 2048 Hz, EDF files (P) | 10-s clips from films that the person saw before (or not). Per clip: "not recognised", "recognised" or "remembered", plus click times of recognition and a 1 to 5 memory strength. About 153 to 154 clips per person; 109 to 179 clean epochs per person after cleaning (P, data note) | Not recorded. Eye ICA components removed in the authors' pipeline (P) | Matran-Fernandez & Halder, "An EEG dataset to study neural correlates of audiovisual long-term memory retrieval", Research Square 2025, DOI 10.21203/rs.3.rs-7066609/v1 (P) |
| ds008257 EEG Moments | Open on OpenNeuro (S) | n.s. | 6 (S) | 128 channels (S) | 1,102 3-s videos. Memorability scores come from other people, not from a memory test in these 6 people (S) | Eye tracking (S) | Lead only. Weak fit |
| ds007216 EEG-fMRI with experience sampling | CC0 (P) | 115 GB (P) | 24 × 2 sessions (P) | Listed in Section 4 | No memory test. Not a G2 candidate | — | — |

Searches found no open EEG dataset with story or audiobook listening and a later free-recall test. The "Naturalistic Free Recall" dataset (229 people, 4 stories) has recall transcripts but no EEG ([PMC11615391](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11615391/)). The FilmFestival and Sherlock recall datasets are fMRI.

> **Our take:** BBBD is the best G2b fit. It is CC BY 4.0, under 30 GB, has many people, and links EEG and gaze to question-level memory. Its quiz answers can label video segments as "learned" or "not learned". This is a coarser label than word-level recall, because one question covers a stretch of video. Madsen et al. 2021 show that eye-movement synchrony alone predicts test scores. So a gaze-only baseline is a known, strong competitor here, and our EEG detector must beat it. Essex ds006142 is CC0 and clean, but it measures **retrieval** of old memories, not **encoding**. It can train a "this feels familiar" detector, not a "this will be remembered" detector.

> **Contradiction:** The BBBD project site says "contact Dr Madsen about commercial licences", but the Zenodo record and the same site state CC BY 4.0, which allows commercial use with credit. The experiment numbering also differs between the PNAS 2021 paper and the PNAS Nexus 2022 paper. Check `README` files inside each zip before mapping experiments to EEG.

---

## 4. G3.1.1: Attention datasets

### 4.1 Sustained attention and mind wandering (thought probes)

| Dataset | Licence / access | Size | People / sessions | EEG | Task and labels | Eye tracking / EOG | Paper |
|---|---|---|---|---|---|---|---|
| **ATTLAPSE** ([Zenodo 17314289](https://zenodo.org/records/17314289)) | CC BY 4.0 (P), open | 41.4 GB, one zip (P) | 56: 28 medication-naïve ADHD, 28 controls (P) | 64 channels; BioSemi ActiveTwo in the protocol, "Brain Products" in another section (P, the page conflicts). 2048 Hz acquired, shared at 512 Hz (P) | SART: digits 1 to 9, withhold on 3. 810 trials (720 Go, 90 No-Go) in 15 blocks, about 40 min. One probe per block: on-task / spontaneous MW / deliberate MW, plus 0 to 100 ratings (P). So 15 probes per person (inferred by the page) | **4 EOG** (outer canthi, above and below right eye), 2 EMG. No eye tracker (P) | Horáková et al. 2025, bioRxiv 10.1101/2025.09.19.677328 (P) |
| **ds001787** EEG meditation study ([OpenNeuro](https://openneuro.org/datasets/ds001787)) | CC0 (P, EEGDash), open | 5.7 GB (P, EEGDash) | 24 subjects, 40 recordings, up to 3 sessions (P, EEGDash). Expert and non-expert meditators (P, paper) | BioSemi 64 channels, 2048 Hz, shared at 256 Hz (P, paper and README) | About 1 h seated meditation. Probe series at random intervals of 30 to 90 s: Q1 meditation depth, Q2 mind-wandering depth, Q3 tiredness, each 0 to 3 (P, paper) | No EOG or eye tracker reported. ECG, respiration, GSR also recorded (P, paper) | Brandmeyer & Delorme, Exp Brain Res 236:2519–2528 (2018), DOI 10.1007/s00221-016-4811-5 |
| ds007216 multi-session EEG-fMRI with online experience sampling ([OpenNeuro](https://openneuro.org/datasets/ds007216), DOI 10.18112/openneuro.ds007216.v1.2.0) | CC0 (P), open | 115 GB (P, NEMAR) | 24 × 2 days (P) | Brain Products MR system, 31 channels + ECG + 4 carbon-wire loops, 5 kHz, **inside the MRI scanner** (P) | GradCPT and rest with experience sampling: 13 thought dimensions, 36 probe trials, 468 ratings per person (P) | Not stated (P) | Kucyi et al. (dataset descriptor, citation not on the page) |
| Jin, Borst & van Vugt 2019 (SART + visual search with probes) | Not found | — | — | — | — | — | Lead only. Cogn Affect Behav Neurosci, DOI 10.3758/s13415-019-00707-1. No public data record found |

> **Contradiction:** For ds001787, the paper says probes came at random intervals of 30 to 90 s. The OpenNeuro README says "about every 2 minutes". We keep both. Read the event files to get the real intervals.

### 4.2 Vigilance with lapses (slow or missed responses)

| Dataset | Licence / access | Size | People / sessions | EEG | Task and labels | Eye tracking / EOG | Paper |
|---|---|---|---|---|---|---|---|
| **Cao et al. sustained-attention driving** (raw [figshare 6427334](https://figshare.com/articles/dataset/6427334) v5; pre-processed figshare 7666055 v3) | **Figshare API licence field is empty** for both records (P). Article: CC BY 4.0; metadata files: CC0 (P, article). Open, no registration (P) | Raw 19.6 GB (62 `.set` files); pre-processed 16.6 GB (P, figshare API) | 27 people, 62 sessions of 90 min (P) | Compumedics Neuroscan (the article names both SynAmps2 Express and NuAmps Express), 30 EEG + 2 mastoid, 500 Hz (P) | Lane-departure events in a VR driving simulator. RT = deviation onset to response onset. 81,576 event markers (onset, response, offset) across 62 sessions (P) | **No EOG, no eye tracker.** Video only; blinks removed in the pre-processed set (P) | Cao, Chuang, King, Lin, Sci Data 6:19 (2019), DOI 10.1038/s41597-019-0027-4 |
| **COG-BCI** ([Zenodo 7413650](https://zenodo.org/records/7413650) v4) | CC BY 4.0 (P), open | 31.7 GB, one zip per person of about 1.0 to 1.1 GB (P) | 29 people × 3 sessions, one week apart (P, paper) | Brain Products actiCHamp, 64 channels (TP9 used for ECG), 500 Hz (P, paper) | PVT: about 10 min, 90 trials per session, ISI 2 to 10 s, RT per trial. Lapse threshold not reported (P, paper). Also MATB, N-back, Flanker | ECG. No EOG, no eye tracker (P, paper) | Hinss et al., Sci Data 10:85 (2023), DOI 10.1038/s41597-022-01898-y |
| SEED-VIG ([SJTU BCMI](https://bcmi.sjtu.edu.cn/~seed/seed-vig.html)) | Licence not stated. Access by request to the administrator (S, SEED site) | n.s. | n.s. on the page (P) | 17 channels (temporal + posterior), Neuroscan (P) | Simulated driving, about 2 h. Labels are continuous PERCLOS values (0 to 1), 885 samples per file (P) | **4 forehead EOG + SMI eye-tracking glasses** (P) | Zheng & Lu, J Neural Eng 14(2):026017 (2017) |
| ds004902 sleep deprivation (Xiang et al., Sci Data 2024) | n.s. (S) | n.s. | 71 × 2 sessions (S) | Resting EEG only (S) | PVT run separately from EEG (S). Not event-locked to lapses | n.s. | Lead only. Weak fit |
| Snipes et al. (Huber lab), Lateralized Attention Task under extended wake (bioRxiv 10.1101/2023.10.02.560530) | Data availability not found | — | 18 (S) | High-density EEG (S) | Lapses vs slow responses (S) | n.s. | Lead only. The bioRxiv page was rate-limited |

> **Our take:** Cao et al. is the best lapse dataset. It has thousands of event-locked deviation events with a continuous RT label, in long monotonous sessions where lapses really happen. It is under 20 GB. But the figshare licence field is empty, so we must confirm the licence before we publish derived results. COG-BCI is CC BY 4.0 and clean, but 90 PVT trials per session in rested students will give few true lapses (RT > 500 ms). Use it as a secondary test set. SEED-VIG labels come from eye closure (PERCLOS), so an eye-based baseline is circular there.

### 4.3 Covert spatial attention (left / right without eye movement)

| Dataset | Licence / access | Size | People / sessions | EEG | Task and trial counts | Eye tracking / EOG | Paper |
|---|---|---|---|---|---|---|---|
| **BNCI 2020-002** Attention shift ([MOABB](https://moabb.neurotechx.com/docs/generated/moabb.datasets.BNCI2020_002.html); primary repository DOI 10.24352/UB.OVGU-2020-155; NEMAR nm000219) | CC BY 4.0 (P, MOABB). The OVGU repository page states no licence (P) | Per-person `.mat` files of about 32 to 49 MB (P, OVGU). About 0.8 GB in all (E) | 18, 1 session (P) | BrainAmp DC, 30 EEG (MOABB also says 29) + 2 EOG, 250 Hz (P) | Covert shift to a left or right symbol ("yes" / "no"), central fixation. 168 trials per person (48 calibration + 120 online), 10 stimuli per trial (P). N2pc-based | **2 EOG** (horizontal, vertical) + an EOG gaze-angle calibration run (P) | Reichert et al., Front Neurosci 14:591777 (2020) |
| **AV-GC-AAD** KU Leuven gaze-controlled ([Zenodo 11058711](https://zenodo.org/records/11058711)) | CC BY-SA 4.0 (P), open | 2.0 GB (P) | 16 recorded, 13 public (subjects 2, 5, 6 withheld) (P) | BioSemi ActiveTwo, 64 channels; shared at 128 Hz, 1 to 40 Hz band-pass (P) | Auditory spatial attention to a left or right talker. 6 or 8 trials of 10 min per person, side switch at 5 min, 4 gaze conditions (P) | **4 EOG**, no eye tracker (P) | Rotaru et al., J Neural Eng 2024, DOI 10.1088/1741-2552/ad2214 |
| KU Leuven AAD ([Zenodo 4004271](https://zenodo.org/records/4004271) v2.0) | **CC BY-NC-SA 4.0** (non-commercial) (P), open | 5.2 GB (P) | 16 (P) | BioSemi 64 channels, shared at 128 Hz (P) | 20 trials of about 6 min per person, attended ear L/R (P) | None (P). **Authors warn of gaze bias** for spatial methods (P) | Biesmans et al., IEEE TNSRE 25(5):402–412 |
| Radboud gaze-independent two-class c-VEP | Radboud repository page returned HTTP 403 (not read) | n.s. | 29 (S) | 64 channels, 512 Hz in the pilot (S, arXiv 2404.00031) | Covert attention to a left or right c-VEP stimulus (S) | EEG + eye tracking (S) | Lead only. Verify on the repository before use |
| EEGEyeNet ([OSF ktv7m](https://osf.io/ktv7m/)) | Paper: CC BY 4.0 (P). OSF licence field: "Other, see license.txt" (P) | n.s. | 356 (P) | EGI 128 channels, 500 Hz (P) | **Overt** pro- and antisaccades, large grid, visual symbol search. Left-right benchmark: 30,842 samples (14,827 left, 16,015 right) (P) | EyeLink 1000 Plus, 500 Hz (P) | Kastrati et al. 2021 (EEGEyeNet). Not covert. Use as an eye-artefact control set |

> **Our take:** BNCI 2020-002 is the best covert fit. It is small, CC BY 4.0, already in MOABB, event-locked, and built to be gaze-independent. AV-GC-AAD is the best auditory option, because the authors designed it to remove the gaze shortcut. It has few long trials, so we must cut windows and split by trial. Avoid the older KU Leuven AAD set for spatial decoding: it is non-commercial, and its authors say it has gaze bias.

---

## 5. G3.1.2: Can gaze-only data serve as a baseline?

The question for each dataset: can we build a detector from eye signals only, to show what EEG adds?

| Dataset | Eye data available | Gaze-only baseline? | Note |
|---|---|---|---|
| ATTLAPSE | 4 EOG | **Yes, EOG-only** | Blink rate, saccade rate and slow eye movements from EOG. No pupil |
| ds001787 | None reported | **No** | Frontal EEG channels are a weak proxy only. Meditation posture may include eyes closed (n.s.) |
| ds007216 | None stated | **No** | MRI artefacts also corrupt frontal proxies |
| Cao et al. driving | None (video not shared) | **No**, weak proxy only | Raw files keep Fp1/Fp2. Blinks are removed in the pre-processed set, so use raw for a proxy |
| COG-BCI | None | **No**, weak proxy only | Fp channels only |
| SEED-VIG | Forehead EOG + eye-tracking glasses | Yes, but **circular** | The PERCLOS labels come from eye closure. An eye baseline will be near-perfect by construction |
| BNCI 2020-002 | 2 EOG + calibration | **Yes, as a control** | An EOG-only model must stay near chance. If it does not, eye movements leak into the EEG result |
| AV-GC-AAD | 4 EOG | **Yes, required** | The authors say two conditions still hold gaze shortcuts. Report each condition separately |
| KU Leuven AAD | None | **No** | Known gaze bias cannot be measured. Reason to avoid it |
| Radboud c-VEP | Eye tracker (S) | Yes, if confirmed | Verify on the repository |
| EEGEyeNet | Full eye tracking | Yes, trivially | Overt task. Use it to train or test an eye-artefact regressor for the other sets |
| BBBD (also G2b) | Eye tracker + 6 EOG | **Yes, strong** | Madsen et al. 2021 show gaze synchrony predicts test scores. EEG must beat this |
| ds005189 (G2a) | Eye tracking recorded; files location not confirmed | Possibly | Check OSF osf.io/esr5q |

> **Our take:** Only four G3 sets give a fair gaze-only baseline: ATTLAPSE (EOG), BNCI 2020-002 (EOG), AV-GC-AAD (EOG) and BBBD (full eye tracking). The two best vigilance sets (Cao, COG-BCI) have no eye channels. For those, a gaze baseline is not possible, and we must say so in any result. This matters for the ghost: a cheap camera can measure gaze, so an EEG attention signal is only worth its cost where it beats gaze.

---

## 6. Ranking reasons (fit to our detector style)

| Signal | Pick | Why |
|---|---|---|
| G2a | 1. ds009147 | CC0, 5.73 GB, clean event-locked study words with later remember/know labels, 500 Hz, numpy-friendly BIDS |
| G2a | 2. ds004395 PEERS4 | CC0, largest trial count, published AUC baseline to beat. Needs a subset and an owner decision on size |
| G2b | 1. BBBD | CC BY 4.0, 27 GB, EEG + eye tracking + quiz in the same people, also serves G3 |
| G2b | 2. ds006142 | CC0, 64 channels, clip-locked epochs. Retrieval, not encoding |
| G3 sustained | 1. ATTLAPSE | CC BY 4.0, under 50 GB, 810 SART trials per person (event-locked errors and RT) + 15 probes, EOG |
| G3 sustained | 2. ds001787 | CC0, 5.7 GB, many probes per hour. No task RT and no EOG |
| G3 vigilance | 1. Cao et al. | Real lapses, continuous RT label, under 20 GB. Licence must be confirmed |
| G3 vigilance | 2. COG-BCI | CC BY 4.0, PVT with RT per trial, 3 sessions (good for G1 "learns each person"). Few lapses expected |
| G3 covert | 1. BNCI 2020-002 | CC BY 4.0, under 1 GB (E), event-locked, EOG control, in MOABB |
| G3 covert | 2. AV-GC-AAD | CC BY-SA 4.0, 2 GB, gaze-controlled design, EOG. Few long trials |

---

## 7. Items for an owner decision

| Item | Why | Options |
|---|---|---|
| PEERS4 subset of ds004395 | The whole dataset is 8.7 TB. 24 sessions × 98 people will be far above 50 GB. ds004706 (1.3 TB) is similar | Approve a small subset (for example 5 to 10 people), or skip PEERS and use ds009147 only |
| ds007216 | 115 GB, EEG inside MRI | Skip, or approve for a later GradCPT study |
| Cao et al. licence | The figshare licence field is empty for raw and pre-processed records. Only the article (CC BY 4.0) and metadata (CC0) have stated licences | Ask the authors, or treat as "no stated licence": use for internal research only and do not redistribute data |
| SEED-VIG | Access needs a request to the SJTU administrator. The terms are not public | Do not request now. Its labels are eye-based, so the value is low |
| KU Leuven AAD 4004271 | CC BY-NC-SA 4.0 (non-commercial) | Avoid. AV-GC-AAD covers the same need under CC BY-SA |
| AV-GC-AAD share-alike | CC BY-SA 4.0. Derived data must keep the same licence | Accept for derived results. Do not mix its data into a CC BY bundle |
| BBBD commercial note | The project site asks for contact about commercial licences, against its CC BY 4.0 | Use under CC BY 4.0. Optional email to the authors (owner's call) |

No candidate needs a login for download, except SEED-VIG (request).

---

## 8. Not verified (leads)

These came up in search, but we could not read a primary data page: OSF associative word-pair dataset (Sci Data 2026), EEGMem, ds008257 EEG Moments, Jin et al. 2019 SART data, Radboud covert c-VEP + eye tracking, ds004902 sleep deprivation, Snipes et al. lateralized attention task. Do not use them until a primary page confirms licence and access.

## Related pages

- [Ghost science roadmap](ghost-science-roadmap.md): tasks G2.1 and G3.1.
