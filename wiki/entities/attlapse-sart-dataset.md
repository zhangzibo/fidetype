---
title: ATTLAPSE, SART with thought probes and EOG (ADHD and controls)
type: entity
tags: [dataset, eeg, eog, attention, mind-wandering, sart, thought-probes, adhd, public, cc-by, licence-clean, ghost-layer]
sources: []
updated: 2026-12-20
---

# ATTLAPSE: SART with thought probes (Zenodo 17314289)

- **Citation:** Horáková G., Weibel S., Tissot U., Pham B.-T., Costache M. E., Bonnefond A. "ATTLAPSE: Behavioral and EEG data of ADHD patients and neurotypical controls during a Go/No-Go task with embedded thought-probes." Zenodo, 2025-11-20, doi:[10.5281/zenodo.17314289](https://doi.org/10.5281/zenodo.17314289). Paper: "Effects of mind-wandering on cognitive and neural processes: identifying specific impairments in adults with attention-deficit/hyperactivity disorder." bioRxiv 2025, doi:[10.1101/2025.09.19.677328](https://doi.org/10.1101/2025.09.19.677328).
- **Link:** https://zenodo.org/records/17314289 (no login).
- **Licence:** **CC BY 4.0** (Zenodo licence field `cc-by-4.0`, checked 2026-12-20 through the Zenodo API; `dataset_description.json` says "CC BY"). Give attribution to the authors and the DOI.
- **Commercial use:** **yes**, with attribution.
- **Ethics:** University Hospitals of Strasbourg research department; OUEST Committee for the Protection of Persons (04/26/2019) (`dataset_description.json`).
- **Size:** one zip, `ATTLAPSE_SART_EEG.zip`, 41,396,488,502 bytes, MD5 `a2e71685634d283bbb737e81aab91653` (Zenodo). Inside: 566 entries, BIDS 1.7.0 (MNE-BIDS 0.17.0). The 56 BDF files are 63,743,500,544 bytes unpacked.
- **People:** 56, one session each. 28 medication-naïve adults with ADHD and 28 controls (README). 27 male, 29 female, all right-handed, age 18–59 (mean 32.66) (README). IDs are `sub-P01`… (28) and `sub-T07`… (28). `participants.tsv` has no group column. We infer P = patient and T = control (French *témoin*); the files do not say this.
- **Recording:** BioSemi ActiveTwo, **2048 Hz** in the shared BDF files (`eeg.json`, `channels.tsv`), power line 50 Hz. 2,266–2,961 s per person (mean 2,508.55 s, README). `scans.tsv` keeps the recording date and time.
- **Channels (73 in each BDF):** 64 EEG (extended 10-20), 2 ear electrodes (`left_ear`, `right_ear`, type MISC, likely for a re-reference), **4 EOG** (`eog_up`, `eog_down`, `eog_left`, `eog_right`), 2 EMG (`hand_up`, `hand_down`) and `Status` (trigger).
- **Channel names:** the BDF headers keep the raw BioSemi names (`A1`…`B32`, `EXG1`…`EXG8`, `Status`). `channels.tsv` gives the 10-20 and EOG / EMG names in the same order. So a loader must rename the channels by position from `channels.tsv`.
- **Eye data:** EOG only. No eye tracker. So an EOG-only baseline (blinks, saccades, slow eye movements) is possible, but no pupil.

> **Contradiction:** the [candidates page](../questions/ghost-g2-g3-dataset-candidates.md) took "2048 Hz acquired, shared at 512 Hz" and "BioSemi in the protocol, Brain Products in another section" from the Zenodo page. The files we read say 2048 Hz (`eeg.json` `SamplingFrequency`, every row of `channels.tsv`) and `Manufacturer: Biosemi`. The BDF sizes (about 1.1–1.3 GB per person for about 2,500 s × 73 channels × 3 bytes) also fit 2048 Hz. We trust the files.

## Task and trial counts

- **SART:** digits 1–9; press for every digit except 3 (No-Go). 810 trials per person: **720 Go + 90 No-Go**, in 15 blocks, about 40 min (Zenodo page). Our count of `events.tsv` (2026-12-20, all 56 people): 90 No-Go for everyone; 720 Go for 53 people and 719 for 3 (sub-P26, sub-P56, sub-T27). Responses per person: 698–755 events.
- **Thought probes:** **15 per person** (840 in all, our count). Each probe asks about the attentional state (on-task / deliberate mind-wandering / spontaneous mind-wandering) plus 0–100 ratings of motivation, boredom, fatigue and difficulty (`beh.json`).

## Event coding

- `events.tsv` (BIDS): `onset`, `duration`, `trial_type`, `value`, `sample`. `trial_type` levels: `stimulus_go` (value 1), `stimulus_no_go`, `response` (value 4 for sub-P01), `start_probe`, `end_probe`.
- `beh.tsv`: one row per SART trial with `trial_number`, `trial_type` (1 Go, 2 No-Go), `stimulus`, `reaction_time` (s), `is_response`, `isi_duration` (s), `response_validity` (0 correct, 1 omission or commission error), then `att_state_score`, `motivation_score`, `boredom_score`, `fatigue_score`, `difficulty_score`. Probe scores are non-zero only on the trial before a probe.
- **Format issue:** `beh.tsv` is not tab-separated. The header is comma-separated and the rows are semicolon-separated with trailing commas. The smoke script parses this.
- **Open coding question:** `beh.json` codes `att_state_score` as on-task 25–30, deliberate MW 33–37, spontaneous MW 40–44. The values in the files are 39–59 and form three clusters: 39–43 (446 probes), 48–51 (120) and 56–59 (274) (our count over all 840 probes). The clusters do not fit the documented ranges. They probably are the three states with a different code, but the files do not say which cluster is which. We must solve this mapping (paper, or ask the authors) before we use the probe labels.

## Used by
- Ghost G3 "attention" signal (sustained attention / mind wandering, with an EOG baseline): [science roadmap](../questions/ghost-science-roadmap.md) G3.1.3, picked in [G2 / G3 dataset candidates](../questions/ghost-g2-g3-dataset-candidates.md).

## Local copy
- **Path:** `<bci-data>/raw/attlapse/ATTLAPSE_SART_EEG.zip`, unpacked to `<bci-data>/raw/attlapse/extracted/BIDS/` after the MD5 check. Outside the repo, never committed.
- **Early copy:** `<bci-data>/raw/attlapse-peek/BIDS/` holds all small files (README, participants, events, beh, channels, json for all 56 people) and the sub-P01 BDF. We read them from the remote zip by HTTP range requests, before the full download ended. The zip CRC check of each member passed on extraction.
- **Download / resume:** `bash "${FIDETYPE_BCI_DATA:-$HOME/bci-data}/scripts/ghost-g2g3-download.sh"` (`curl -C -` resumes; ds009147 files are skipped). Log: `<bci-data>/raw/ghost-g2g3.download.log`. Measured speed about 1.1–1.6 MB/s, so the zip takes about 7–10 h.
- **Status:** **downloading** (started 2026-12-20 23:54). Done when the log shows `attlapse md5 OK` and `DONE`. The [smoke script](../../experiments/2026-12-19-ghost-datasets/smoke_load.py) already loads sub-P01 from the early copy: BDF 73 channels at 2048 Hz, 5,888,000 samples (2,875.0 s); events 720 Go, 90 No-Go, 698 responses, 15 probes; 810 trial rows in `beh.tsv`. When `extracted/` exists, the script reads from it.

> **Our take:** ATTLAPSE fits G3 well. It has event-locked errors and reaction times on 810 trials per person, 15 self-reports per person and four EOG channels. So we can test whether EEG predicts lapses better than EOG alone. The weak points: only 15 probes per person (840 in all), so probe-label decoders will be noisy; the probe code mapping is not clear yet; and half the people have ADHD. A group effect can hide inside a "mind-wandering" effect, so analyses must stratify by group.

Related: [EEG](../concepts/eeg.md) · [ds009147](ds009147-production-effect-memory.md) · [G2 / G3 dataset candidates](../questions/ghost-g2-g3-dataset-candidates.md)
