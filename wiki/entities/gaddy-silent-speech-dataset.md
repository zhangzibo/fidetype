---
title: Gaddy silent-speech facial EMG dataset (Zenodo 4064409)
type: entity
tags: [dataset, emg, facial-emg, silent-speech, open-vocabulary, cc-by, licence-clean, non-invasive, f3, data-card]
sources: [gaddy-digital-voicing]
updated: 2026-12-11
---

# Gaddy silent-speech facial EMG dataset

**What:** facial EMG during silent and vocalised speech, one speaker, open and closed vocabulary. Recorded for [Gaddy & Klein 2020](../sources/gaddy-digital-voicing.md).

| Field | Value (Zenodo API and record page, read 2026-11-24, re-checked 2026-12-11) |
|---|---|
| Title | "Silent Speech EMG" |
| DOI | 10.5281/zenodo.4064409 (concept DOI 10.5281/zenodo.4064408); version 1.0, the only version |
| Published | 2020-10-02 |
| Creator | Gaddy, David (UC Berkeley) |
| Licence | **CC BY 4.0** ("Creative Commons Attribution 4.0 International"); access "open". Attribution needed; commercial use allowed |
| Files | one file `emg_data.tar.gz`, 3,919,507,637 bytes, md5 `7f97d2182b896652999b1b2d0c69fd7b` (verified), our SHA-256 `1a4b205195185d2972923ed4fdaa71bb51cc01462c6b1ab279ed4d00acbd0089` |
| Per sample | `{i}_emg.npy` ("a saved numpy array of size (T, 8) with the raw EMG signals"), `{i}_audio.flac`, `{i}_audio_clean.flac`, `{i}_info.json`, `{i}_button.npy` |
| Signal | 8 channels, 1000 Hz (paper §2.3); audio 16 kHz |
| Amount | 18.6 h in the open-vocabulary set (paper Table 2); the 2021 paper says "19 hours" |
| Code | `dgaddy/silent_speech` (MIT, (c) 2021 David Gaddy; licence checked with the GitHub API 2026-12-11) |

**Status (2026-12-11):** downloaded and extracted to `<bci-data>/raw/gaddy-silent-speech/extracted/emg_data/` (61,925 files, 6,772,198,682 bytes). Loader: `fidetype.data.gaddy_emg` (our own code, [P19-09](../questions/roadmap-standard.md#p19-09-real-end-to-end-path-on-silent-speech-emg)). Plan: [experiments/2026-12-11-gaddy-emg-path/plan.md](../../experiments/2026-12-11-gaddy-emg-path/plan.md).

## Data card (our inventory, 2026-12-11)

Numbers come from `experiments/2026-12-11-gaddy-emg-path/inventory.json` (counts only, no text). A "sentence recording" has `sentence_index >= 0` and text. The other recordings have `sentence_index = -1` and no text. The dataset does not describe them. We call them "non-speech recordings" and do not use them.

### Layout

```
emg_data/
  silent_parallel_data/<M-D>_silent/   7 sessions, silent, open vocabulary
  voiced_parallel_data/<M-D>/          7 sessions, the same sentences read aloud, same day
  nonparallel_data/<M-D>[_2]/          10 sessions, read aloud only
  closed_vocab/silent/5-19_silent/     dates and times, silent
  closed_vocab/voiced/5-19/            dates and times, aloud
```

Each `{i}_info.json` holds `book`, `sentence_index`, `text` and `chunks`. All 12,385 EMG files are float64 arrays of shape (T, 8).

### Counts

| Group | Mode | Vocabulary | Sessions | Recordings | Sentence recordings | Non-speech | Unique sentences | Hours (sentences) | Hours (all) |
|---|---|---|---|---|---|---|---|---|---|
| silent_parallel | silent | open | 7 (5-4 ... 5-11) | 2,188 | 1,588 | 600 | 1,588 | 3.464 | 3.555 |
| voiced_parallel | voiced | open | 7 | 2,068 | 1,588 | 480 | 1,588 | 3.832 | 3.905 |
| nonparallel | voiced | open | 10 (4-21 ... 5-2) | 6,833 | 5,477 | 1,356 | 5,477 | 10.944 | 11.148 |
| closed_silent | silent | closed | 1 (5-19) | 694 | 500 | 194 | 483 | 0.413 | 0.441 |
| closed_voiced | voiced | closed | 1 (5-19) | 602 | 500 | 102 | 483 | 0.477 | 0.492 |

- These counts agree with the paper: 1,588 parallel and 5,477 non-parallel utterances, 3.6 h silent / 3.9 h vocalised / 11.2 h non-parallel, 18.6 h total (paper Table 2).
- Every one of the 1,588 silent sentences has a voiced twin in the same-day session.
- Open-vocabulary text comes from two Project Gutenberg books: *War of the Worlds* (3,176 recordings) and *Sherlock Holmes* (5,477 recordings, all non-parallel).
- Open vocabulary: 150,496 word tokens, 9,291 word types (after our normalisation), 17.39 words per recording on average.
- Sentence durations (median, min-max): silent 6.86 s (0.98-43.93), voiced parallel 7.53 s (1.25-54.32), non-parallel 5.86 s (0.80-41.35).
- Raw value scale: large DC offsets (channel means about -8,000 to -39,000, standard deviations about 7,700-20,000 in a 20-file sample). The unit is not documented. The data are **not** pre-filtered: our loader removes drift (2 Hz high-pass) and 60 Hz mains (notches), as the paper describes for its own pipeline.

### The open-vocabulary split used in the literature

| Part | Rule | Recordings | Hours |
|---|---|---|---|
| test | silent recordings of the 100 test entries in `testset_largedev.json` (`dgaddy/silent_speech`, MIT) | **99** (the list has 100 entries but 99 distinct sentences: one entry is repeated) | 0.191 |
| dev | silent recordings of the 200 dev entries (the 2021 "larger validation set") | 200 | 0.431 |
| held-out voiced | voiced twins of dev and test sentences | 299 (not used) | — |
| train | all other open-vocabulary sentence recordings, silent and voiced | 8,055 | 16.932 |

- The test sentences come only from *War of the Worlds*. They spread over all 7 silent sessions (6 to 23 per session).
- The original EMNLP 2020 split (`testset_origdev.json`: 30 dev, 100 test entries) has the same test set. Two of its dev entries are also test entries.
- After our normalisation, 1 test sentence and 2 dev sentences have the same text as some training sentence (short sentences).
- [MONA LISA](../sources/mona-lisa.md) uses "the train / val / test split of Gaddy (2022)". PhonoBridge (arXiv 2610.27678, not ingested) uses "the official split" and reports 24.77 % WER.

### Pronunciations (CMUdict, our check)

- 1,563 of 8,055 train recordings, 56 of 200 dev and 32 of 99 test recordings have at least one word that is not in CMUdict. There are 821 such word types (2,237 tokens). Most are place and person names from the two books, British spellings and possessives.
- 102 open-vocabulary recordings contain digits.
- So a grapheme-to-phoneme (G2P) step is needed before all recordings can have phoneme targets. Without it, phoneme error rate (PER) is measured on the subset with full pronunciations.

### Leakage risk for language models

The test sentences are public text (*War of the Worlds*). Any text corpus for a language model must exclude this book and *Sherlock Holmes*, or block every test and dev sentence. MONA LISA removed these two books from LibriSpeech ("to avoid test label leakage").

## P19-09 step 2: first end-to-end result (2026-12-11, CPU only)

Pre-registered ([pre-registration](../../experiments/2026-12-11-gaddy-emg-path/preregistration.md)), scored once on the 99 test recordings. Details: [results](../../experiments/2026-12-11-gaddy-emg-path/results.md).

| Stage | What | Number |
|---|---|---|
| G2P (F0b) | `fidetype.lm.g2p`: rules + our own letter model on CMUdict (held-out word accuracy 0.6145, PER 0.0882) | recordings with a phoneme target: train 8,038 / 8,055, dev 199 / 200, test 98 / 99 (the rest have empty text) |
| LM corpus | Tatoeba English minus 1,665 sentences that equal or share an 8-word run with any Gaddy sentence | 0 dev / test sentences left in the LM training slice |
| Front end F1c | conv-only, 4.15 M parameters, 60 epochs, 2.31 h on 10 CPU threads | test greedy PER 0.711; time-shuffled 0.715; zeroed 0.937 |
| Back end B0 | phoneme -> word decoder, blocked 6-gram LM | test WER 1.110, CER 0.753 |
| Guard | pre-registered threshold fitted on dev (coverage floor 20 %) | tau = 1.0 (degenerate): 96 / 99 commits, 0 correct |
| No-brain audit | 7 conditions, 99 items | `warn`: lm_share 0.363; guard withholds 0.737 (zeroed), 0.909 (noise) |

> **Our take:** the CPU conv front end reads per-recording signal statistics (phase-randomised input keeps the full score) but almost not the phoneme time course. The path works end to end; the front end is too weak for text. A stronger front end (GPU, D-37) and a guard rule with a "no commit at maximal risk" clause come next.

## Fit for Fidetype
- Licence-clean non-invasive language data (CC BY 4.0). It can feed clean-track weights.
- One speaker only: good for a per-user decoder and for a self-recording demo; not for cross-person claims.
- Text labels exist (the sentence prompts), so a direct EMG → text CTC decoder is possible, as [MONA LISA](../sources/mona-lisa.md) does.

> **Our take:** this is the best candidate for a non-invasive F3 target with text output. A small phoneme CTC front end on CPU caches is the cheap first step; see the [P19-09 plan](../../experiments/2026-12-11-gaddy-emg-path/plan.md).

## Related
- [Public datasets](../questions/public-datasets.md), [KT-sEMG](kt-semg-dataset.md), [emg2qwerty](emg2qwerty.md)
- [North star F3](../questions/north-star.md#f3-cross-body-language-model-e1)
