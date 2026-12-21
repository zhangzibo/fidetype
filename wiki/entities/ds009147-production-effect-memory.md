---
title: OpenNeuro ds009147, production effect with remember/know (EEG subsequent memory)
type: entity
tags: [dataset, eeg, memory, subsequent-memory, remember-know, public, cc0, licence-clean, ghost-layer]
sources: []
updated: 2026-12-20
---

# OpenNeuro ds009147: production effect, remember/know

- **Citation:** Kulin A., Jahn K.-A., Canda A., Herzmann G. "Production modulates neural correlates of memory encoding but not retrieval: ERP subsequent-memory and remember/know evidence for the production effect." Submitted (dataset README and `dataset_description.json`). Dataset doi:[10.18112/openneuro.ds009147.v1.0.0](https://doi.org/10.18112/openneuro.ds009147.v1.0.0).
- **Link:** https://openneuro.org/datasets/ds009147 (no login). Public S3 copy: `https://s3.amazonaws.com/openneuro.org/ds009147/`.
- **Licence:** **CC0** (`dataset_description.json` field `License`, and README section "Ethics and licence"; checked 2026-12-20 on the S3 copy of the dataset).
- **Commercial use:** **yes** (public domain dedication).
- **Ethics:** The College of Wooster Human Subjects Research Committee, protocol 2025/06/1. Written consent to share de-identified data (README).
- **Size:** 361 files, 6,154,090,261 bytes (5.73 GiB). BIDS 1.9.0, written with MNE-BIDS 0.20.0.
- **People:** 38 undergraduates, 1 session each. The paper ERP sample is 28. `participants.tsv` keeps the 10 excluded people with a reason: 9 "trial counts < 14 in at least one cell", 1 "outlier, too few correct rejections".
- **EEG:** Brain Products actiCHamp, active electrodes, EasyCap. **31 channels** in the file (Fp1 is the online reference and is not stored; ground AFz). **500 Hz** for all people. sub-01 to sub-25: PyCorder (June/July 2025). sub-26 to sub-38: BrainVision Recorder 1.27 (Jan/Feb 2026). Some later files were rebuilt from an ASCII export (`code/conversion_log.tsv`). Electrode positions are not digitised.
- **Eye / EOG channels:** **none**. No EOG and no eye tracker. The paper uses Fp1/Fp2 for ocular correction (README). So a gaze-only or EOG-only baseline is not possible. Only a frontal-channel proxy (Fp2) is possible.
- **Format:** BrainVision (`.vhdr` / `.vmrk` / `.eeg`) per person, one continuous recording with the study and test phases (about 45 min; sub-02: 2,724.9 s).

## Task and trial counts

| Phase | Trials per person | Details |
|---|---|---|
| Study | 240 (4 blocks × 60) | Word on screen 2,000 ms. Ink colour (yellow / blue, counterbalanced) says "read aloud" or "read silently": 120 aloud, 120 silent |
| Test | 360 (6 blocks × 60) | 240 old + 120 new words. Judgement remember / know / new by key press, self-paced after 2,000 ms |

- **Later-memory label per study word** (`subsequent_memory` column): `remember`, `know` or `forgotten`. Over all 38 people (our count, 2026-12-20): 2,556 remember, 3,261 know, 3,182 forgotten (8,999 labelled study words). The ratio changes a lot between people: for example, sub-27 has 18 remember / 140 know / 82 forgotten; sub-16 has 131 / 43 / 66.
- **Known gaps:** sub-38 has an incomplete test phase (240 study, 182 test trials), so only 119 of its study words have a label. sub-35 has no E-Prime log; its events come from EEG markers only and have no block numbers (README).

## Event coding

- `events.tsv` resolves the markers into plain columns: `trial_type` (`study_aloud`, `study_silent`, `test_aloud`, `test_silent`, `test_new`, `response`), `phase`, `block`, `trial`, `condition`, `word`, `ink_color`, `response`, `response_time`, `subsequent_memory`, `memory_outcome` (hit_remember, hit_know, miss, false_alarm_*, correct rejection).
- Raw `.vmrk` markers: word onset S101–S220 (100 + word index in its list), then a condition marker about 50 ms later (S5 aloud, S6 silent, S7 new) and a phase marker about 100 ms later (S11 study, S12 test). Keys: S3, S4, S9, S10 for keys 2, 3, 8, 9. The key mapping is counterbalanced (`participants.tsv`, `response_key_mapping`). Three sessions used other response values; `events.tsv` corrects them (README, "Known issues").
- `derivatives/analysis-manuscript/` holds the paper's behaviour table and ERP mean amplitudes. `sourcedata/` holds de-identified E-Prime exports. `code/pe_bids_convert.py` is the authors' conversion script. We do not run it.

## Used by
- Ghost G2a "mattered" signal (subsequent memory): [science roadmap](../questions/ghost-science-roadmap.md) G2.1.3 / G2.1.4, picked in [G2 / G3 dataset candidates](../questions/ghost-g2-g3-dataset-candidates.md).

## Local copy
- **Path:** `<bci-data>/raw/ds009147/` (outside the repo, never committed).
- **Checksums:** S3 ETag per file (all single-part uploads, so ETag = MD5) in `<bci-data>/raw/ds009147.manifest.tsv` (path, size, md5). A local SHA-256 per file is in `<bci-data>/derived/ghost-datasets/ds009147.sha256`. Both are listed in the [provenance file](../../experiments/2026-12-19-ghost-datasets/provenance.json).
- **Download / resume:** `bash "${FIDETYPE_BCI_DATA:-$HOME/bci-data}/scripts/ghost-g2g3-download.sh"` (skips complete files). Log: `<bci-data>/raw/ghost-g2g3.download.log`.
- **Status:** **local, verified** (2026-12-20 23:54). All 361 sizes match. `md5sum -c` of all 361 files passes (`<bci-data>/raw/ds009147.verify.log`, `exit=0`). The [smoke script](../../experiments/2026-12-19-ghost-datasets/smoke_load.py) loads sub-02: 31 channels, 500 Hz, 1,362,475 samples; 120 aloud + 120 silent study words; later memory 81 remember, 45 know, 114 forgotten.

> **Our take:** this is a clean, small, event-locked set for a first "mattered" detector. Each person gives 240 encoding events with a later label, and study and test are in one recording. The weak points are 31 channels, no EOG and a strong person-to-person change in the remember / know ratio. A first detector should use remembered (remember + know) vs forgotten, which gives about 160 vs 80 events per person. The aloud condition adds speech-muscle artefacts in the study window. So any detector must report results for silent words alone, or control for condition, as in the C5 artefact controls.

Related: [EEG](../concepts/eeg.md) · [ATTLAPSE](attlapse-sart-dataset.md) · [G2 / G3 dataset candidates](../questions/ghost-g2-g3-dataset-candidates.md)
