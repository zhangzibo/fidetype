---
title: Ghost C6 dataset options (deciding experiment)
type: question
tags: [ghost-layer, dataset, eeg, eye-tracking, errp, p300, relevance, deciding-experiment, licence]
sources: []
updated: 2026-12-19
---

# Ghost C6 dataset options

**Question.** Which public datasets can run the deciding experiment of card C6 ([P21-11](roadmap-standard.md#p21-11-deciding-experiment-on-public-data-ai-vs-ai--body-vs-ai--body--eeg), [work split](ghost-layer-work-split.md))? The experiment asks: does EEG (model C) add to AI or stimulus confidence (model A) plus eye and behaviour features (model B) when we detect an error or a surprise/relevance event?

**Why we ask.** [EEGEyeNet](../entities/eegeyenet-dataset.md) failed: its data links on OSF are dead. We need a substitute with EEG and eye data on one clock.

**Method.** Each candidate was checked on its primary page or its API on 2026-12-19 (OSF API, OpenNeuro S3 and GraphQL, PhysioNet S3 listing, Zenodo API, figshare API, Hugging Face API). For bigP3BCI we also read the EDF headers (first 40 kB of one file per study, by HTTP range request; nothing saved) to find which studies hold eye-tracker channels. No dataset was downloaded.

## Short answer

- **Yes, public data can answer C6, in part.** Three licence-clean sets have EEG and eye data on one clock with target/error labels: OpenNeuro **ds006593** (CC0), bigP3BCI **Study H** (CC BY 4.0) and the **Eye-BCI P300** sets on Zenodo (CC0).
- **No public set has all four:** eye tracking + observed machine errors + AI confidence + two or more sessions per person. bigP3BCI Study H comes closest (gaze + online speller errors + reconstructable classifier score) but has one session per person.
- **EEGEyeNet has no working full mirror.** OpenNeuro holds only one subject.

## Ranked table

Fit = fit for C6. "Owner decision" = needs a login, or more than 50 GB.

| # | Dataset | Licence (where seen) | Size | People / sessions | EEG | Eye / behaviour | Sync | Events | Login | Fit |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **bigP3BCI Study H** (Kalika et al. 2017, "Fusion of P300 and eye-tracker data") [PhysioNet](https://physionet.org/content/bigp3bci/1.0.0/) | CC BY 4.0 (PhysioNet page) | **1.54 GB** (372 EDF files, S3 listing) | 16 / 1 | 16 ch, 256 Hz, g.tec | Tobii Pro X2-30: gaze x/y, pupil, eye position, distance, validity, 14 channels (EDF header) | Same EDF file: BCI2000 EyeTrackerLogger, resampled to 256 Hz (README) | Flash target / non-target; online selection: `SelectedTarget` vs `CurrentTarget` gives machine errors; `DisplayResults` marks feedback | No | **High** |
| 2 | **cBCI Matrix Multimodal**, OpenNeuro [ds006593](https://openneuro.org/datasets/ds006593/versions/1.0.0) (Celik et al., BciPy) | CC0 (`dataset_description.json`) | **0.46 GB** (GraphQL) | 21 / 1 | DSI-24 dry, about 19 ch, 300 Hz | Tobii Pro Nano, 60 Hz, gaze x/y and pupil per eye (`eyetracking.tsv`) | Both streams carry LSL time stamps; photodiode-checked triggers (±10 ms, README) | Single-character matrix, 1 target in 10 letters per inquiry, 10 % target-absent inquiries (`events.tsv`: target / nontarget) | No | **High** (surprise/relevance arm only; no errors) |
| 3 | **Eye-BCI P300 Speller (4-letter)** (Guttmann-Flury et al., Sci Data 2025) [Zenodo 18980192](https://zenodo.org/records/18980192) | CC0 (Zenodo record; original on Synapse 10.7303/syn64005218) | **35.16 GB** (33 zip files) | 31 / 1–3 (63 sessions in all) | Neuroscan 62 ch + HEO, 1000 Hz | Tobii gaze CSV + high-speed eye video (about 500 fps) + E-Prime timing | `_sync.csv` sidecar with time stamps, cues, video sync, blinks | P300 target / non-target flashes | No (Zenodo re-host); Synapse original needs an account | **High** (only set with ≥ 2 sessions + eye data); no errors |
| 3b | Eye-BCI P300 Speller (5-letter) [Zenodo 18982867](https://zenodo.org/records/18982867) | CC0 (Zenodo) | 45.05 GB | same people | same | same | same | same | No | Medium (adds trials; 3 alone is enough) |
| 4 | **ZuCo 2.0** [OSF 2urht](https://osf.io/2urht/) (Hollenstein et al. 2020) | CC BY 4.0 (OSF licence field) | 128.9 GB all; task-specific reading (TSR): raw 9.9 GB, preprocessed 18.7 GB (OSF API) | 18 / 1 | EGI 128 ch, 500 Hz (paper) | EyeLink 1000 Plus, 500 Hz (paper); per-sentence yes/no answers | Synchronised after preprocessing for fixation-locked EEG (paper) | TSR: "does this sentence hold relation X?"; 17 % control sentences have no relation (paper); answers in `answers/` | No | **Medium**: relevance with eye + EEG, but natural reading, long trials; in raw data some blocks lack an ET file (YAC: 3 of 7) |
| 5 | **ZuCo 1.0** [OSF q3zws](https://osf.io/q3zws/) | CC BY 4.0 (OSF licence field) | 64.7 GB; TSR raw 4.9 GB | 12 / 2 days (tasks on different days, paper) | same as ZuCo 2 | same | same | TSR relation detection, sentiment task | No | Medium-low: same as 4, but the two sessions hold different tasks |
| 6 | **bigP3BCI Study C** (Mainsah et al. 2015, "Moving away from error-related potentials"); MOABB `Mainsah2025_C_ErrP` | CC BY 4.0 (PhysioNet; MOABB list) | 3.10 GB (S3 listing) | 19 / 1 | 32 ch, 256 Hz (EDF header) | No eye tracker; FP1/FP2 as an eye proxy; selections as behaviour | Same file | Online speller feedback: machine errors and ErrP; `FakeFeedback` channel present | No | Medium: A vs C (AI confidence vs EEG) only; B is weak |
| 7 | **DFKI IntEr-HRI orthosis errors** (Kueper et al. 2024) [Zenodo 8345429](https://zenodo.org/records/8345429) | CC BY 4.0 (Zenodo licence field) | 2.67 GB | 8 / 1 | 64 ch EEG + EMG | EMG, no eye | Same amplifier | Robot (orthosis) errors introduced on purpose | No | Medium-low: machine errors felt, not seen; no eye |
| 8 | **BNCI 2015-013** (Chavarriaga monitoring ErrP) | CC BY-NC-ND 4.0 (MOABB list) | already used in [C2](ghost-errp-results.md) | 6 / 2 | 64 ch, 512 Hz | none | — | Observed cursor errors | No | Low: internal benchmark only (NC); no eye |
| 9 | **EEG semantic text relevance** (Gryshchuk, Ruotsalo et al., SIGIR 2025) [HF](https://huggingface.co/datasets/Quoron/EEG-semantic-text-relevance), raw [OSF xh3g5](https://osf.io/xh3g5/) | Apache-2.0 (HF card and OSF licence field) | 11.9 GB cleaned (HF); OSF 42.8 GB with raw | 15 (search snippet; not verified) / 1 | 32 ch (HF card) | none listed | — | Word relevant / irrelevant to a self-chosen topic | No | Low-medium: good A arm (text relevance from an LLM) vs C; no B arm |
| 10 | **ERP CORE** ERN and P3 [OSF thsqg](https://osf.io/thsqg/) | CC BY 4.0 (OSF licence field) | not measured (OSF API rate limit) | 40 / 1 | 30 ch, 1024 Hz (MOABB) | EOG; reaction times; own response errors (flanker) | Same file | Own errors (ERN), oddball P3 | No | Low-medium: own errors, not observed AI errors |
| 11 | **EEGET-RSOD** (remote-sensing object search) [figshare 26943565](https://figshare.com/articles/dataset/EEGET-RSOD/26943565) | CC BY-NC-ND 4.0 (PMC article); figshare licence field empty | 5.94 GB (figshare API) | 38 / 1 | Enobio 32, 500 Hz | SMI RED250, 250 Hz | Key presses at block edges plus a per-person offset (paper) | Fixation inside / outside a target object | No | Low: NC-ND, coarse sync, no errors |
| 12 | **Eye-BCI motor / SSVEP**, ds007537 (smartphone), ds008302 (digit span + pupil) | CC0 | 26–28 GB each; ds007537, ds008302 not sized | 31; 23; 124 | various | Tobii / Tobii Glasses 2 / Pupil Labs | TTL or sync files | No error or surprise events | No | Low |

### EEGEyeNet mirror search (result: none for the full set)

| Host | What we found |
|---|---|
| OSF `ktv7m` | Only PDFs; data folders list 0 files ([entity page](../entities/eegeyenet-dataset.md)) |
| OpenNeuro [ds005872](https://openneuro.org/datasets/ds005872) and [ds007338](https://openneuro.org/datasets/ds007338) (NEMAR on005872 / on007338) | CC0, BIDS, but **one subject only** (EP10, "dots" task, 42 MB, GraphQL). A sample, not a mirror |
| `eoglearn` `fetch_eegeyenet()` | Fetches one sample file, not the full set |
| eegeye.net | Connection timed out (2026-12-19) |
| GitHub issues | #3 and #4 report broken or incomplete OSF data; no other host named |
| Kaggle, Hugging Face, ETH Research Collection, Zenodo | No copy found by search |

**Owner action stays open:** ask the Langer lab (University of Zürich) for a copy. Not needed for C6 if the plan below is used.

### bigP3BCI eye-tracker studies (local and full set)

- **Local copy:** Study A only (no eye channels).
- **Full set:** we read the EDF header of one file per study (B–S2) and every condition folder of H, K and M. **Only Study H has eye-tracker channels.** 14 `ET*` channels: `ETLeft/RightEyeValid`, `EyeGazeX/Y`, `PupilSize`, `EyePosX/Y`, `EyeDist`. Same 256 Hz rate and same EDF record as the 16 EEG channels.
- Study H: 16 people, 1 session. Train: `CB` (51 files). Test: `CBGaze01`, `CBGaze10`, `CBGazeNo`, `CBGazeReal` (78–82 files each; gaze-fusion variants of Kalika et al. 2017). 372 files, 1,544,415,224 bytes.
- Other studies have 16 or 32 EEG channels and no eye channels. The README sentence on Tobii applies to Study H.

## How each top option maps to the A / B / C arms

| Option | A (AI / stimulus) | B (A + eye / behaviour) | C (B + EEG) | Gaps |
|---|---|---|---|---|
| bigP3BCI H | Speller classifier score per flash or per selection, rebuilt from Train data; language prior | Gaze distance to the flashed or selected key, pupil, validity | ERP after flash (P300) and after feedback (ErrP) | 1 session: bootstrap over people, not sessions; 16 EEG channels |
| ds006593 | Position in inquiry, target-absent flag | Gaze on the target cell, pupil | Dry-EEG P300 | No errors; 60 Hz gaze; 1 session |
| Eye-BCI P300 | Flash order, row / column | Tobii gaze, blinks from video | 62-ch P300 | No errors; 1–3 sessions gives a session bootstrap for some people |

> **Our take:** the strongest C6 test is a two-part run. (1) **Error arm:** bigP3BCI Study H Test phase, with machine errors from `SelectedTarget ≠ CurrentTarget`. (2) **Surprise arm:** ds006593 and Eye-BCI P300 (4-letter), with the session bootstrap on the Eye-BCI people who have two or more sessions. This covers both event types with eye data on one clock. The gaze arm is strong in speller tasks, because the person looks at the target. So B may already explain most of the target signal. That is the honest test that C6 asks for.

> **Our take:** a C6 result on speller data is about overt attention. It does not prove that EEG helps in free desktop work. Say so in the pre-registration.

## Recommendation

| Step | Data | Size | Licence | Owner decision? |
|---|---|---|---|---|
| 1 | OpenNeuro ds006593 (all) | 0.46 GB | CC0 | No |
| 2 | bigP3BCI Study H (all) | 1.54 GB | CC BY 4.0 | No |
| 3 | bigP3BCI Study C (ErrP with AI confidence, no eye) | 3.10 GB | CC BY 4.0 | No (optional) |
| 4 | Eye-BCI P300 4-letter (Zenodo) | 35.16 GB | CC0 | No (under 50 GB, no login); large, mostly eye video |
| — | **Total** | **40.26 GB** (5.10 GB without step 4) | all commercial-friendly | — |

- Start with steps 1–2 (2.0 GB). They answer C6 with one session per person (bootstrap over people).
- Add step 4 for the "at least two sessions" rule of P21-11.
- **Owner decisions (not in the plan):** ZuCo 2 in full (128.9 GB, over 50 GB; its TSR raw part alone is 9.9 GB and needs no decision); ZuCo 1 in full (64.7 GB); Eye-BCI 5-letter + 4-letter together (80.2 GB); the Synapse originals of Eye-BCI (account needed); asking the EEGEyeNet authors for data.
- NC sets (BNCI 2015-013, EEGET-RSOD) stay internal benchmarks only.

## Open points

- Tobii model and rate in Eye-BCI: not on the Zenodo page. Check the paper (Sci Data 12:587) after download.
- ERP CORE ERN / P3 component sizes were not measured (OSF API returned HTTP 429); ERP CORE is not in the plan.
- Study H feedback timing: confirm that `DisplayResults` onset marks feedback before ErrP epochs are cut.

Related: [EEGEyeNet](../entities/eegeyenet-dataset.md) · [bigP3BCI](../entities/bigp3bci-dataset.md) · [ghost-layer work split](ghost-layer-work-split.md) · [ghost ErrP results](ghost-errp-results.md) · [ghost P300 results](ghost-p300-results.md) · [north star](north-star.md)
