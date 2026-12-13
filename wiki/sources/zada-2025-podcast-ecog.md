---
title: "The \"Podcast\" ECoG dataset (Zada et al. 2025)"
type: source
tags: [dataset, ecog, ieeg, language, perceived-speech, podcast, gpt-2, cc0, openneuro, bids]
sources: [zada-2025-podcast-ecog]
updated: 2026-12-13
---

# Zada et al. 2025: the "Podcast" ECoG dataset

## Citation and links
- Z. Zada, S. A. Nastase, B. Aubrey, I. Jalon, S. Michelmann, H. Wang, L. Hasenfratz, W. Doyle, D. Friedman, P. Dugan, L. Melloni, S. Devore, A. Flinker, O. Devinsky, A. Goldstein, U. Hasson. "The 'Podcast' ECoG dataset for modeling neural activity during natural language comprehension." *Scientific Data* 12, 1135 (2025). https://doi.org/10.1038/s41597-025-05462-2
- **Licence:** paper CC BY-NC-ND 4.0 (summary only); **data CC0** (OpenNeuro `dataset_description.json`).
- **Local raw path:** `references/papers/zada_2025_scidata_s41597-025-05462-2.pdf` + `.txt` (git-ignored). Data: see the [dataset page](../entities/podcast-ecog-dataset.md).
- Data: https://openneuro.org/datasets/ds005574 (doi:10.18112/openneuro.ds005574.v1.0.3). Tutorials: https://hassonlab.github.io/podcast-ecog-tutorials. Code: https://github.com/hassonlab/podcast-ecog-paper.

## TL;DR
This is the public release of the ECoG data behind [Goldstein et al. 2022](goldstein-2022-shared-computational-principles.md). Nine participants with 1,330 electrodes listened to the same 30-min podcast. The release has raw EDF data, a high-gamma derivative, the audio, a word-timed transcript and five ready-made feature sets, from mel spectra to GPT-2 XL embeddings. Encoding models with GPT-2 XL embeddings explain the most variance in almost all electrodes.

## Key facts
| Item | Value | Where |
|---|---|---|
| Participants | 9, NYU Comprehensive Epilepsy Center (IRB s14-02101) | Methods, Table 1 |
| Electrodes | 1,330: grid, strip and depth; hybrid grids (64 + 64 contacts) in sub-03, sub-06, sub-09 | Abstract; Methods |
| Non-localised electrodes | 80 | Methods |
| Bad electrodes (PSD check) | 31 | Methods |
| Amplifiers | NicoletOne C64 (0.16–250 Hz, 512 Hz) or NeuroWorks Quantum (2,048 Hz); all resampled to 512 Hz | Methods |
| Stimulus | "So a Monkey and a Horse Walk Into a Bar: Act One, Monkey in the Middle", 30 min, over 5,000 words; word onsets from the Penn forced aligner, then checked by hand | Methods |
| Preprocessing | bad-channel removal, resample, despike (pchip), common average reference, notch 60/120/180/240 Hz | Methods |
| High-gamma | Butterworth IIR band-pass 70–200 Hz, Hilbert envelope | Methods |
| Feature sets | (1) 80 mel bins; (2) phonemes (paper: 44-dim in the intro, 40-dim in the validation); (3) 50 PoS + 45 dependencies; (4) static spaCy embeddings; (5) GPT-2 XL middle layer (1,600-dim) | Introduction; Technical validation |
| Validation | audio-envelope cross-correlation peaks near early auditory cortex; word-onset ERPs in superior temporal cortex | Fig. 2 |
| Encoding | ridge (himalaya), 2-fold CV, epochs −2 to +2 s around word onset, 200-ms bins; GPT-2 XL best for most electrodes; acoustic beats LLM only in early auditory cortex at and after onset | Fig. 3 |
| Format | BIDS-iEEG; raw EDF in `sub-*/ieeg/`; derivatives `ecogprep` (MNE `.fif`, raw and high-gamma) and `ecogqc` (HTML) | Data records |

> **Contradiction (internal, minor):** the introduction describes a 44-dimensional phoneme vector; the technical-validation section uses a 40-dimensional one. We quote both.

## Limitations
- Perception only, one story, nine people. No speech production, no decoded output, no error events.
- Clinical coverage differs per person, so cross-person tests need care.
- The paper does not say that the high-gamma filter is causal. Treat the derivative as offline-only; recompute causally for online claims.
- Authors suggest bins, lags and word anchoring as choices to revisit (Discussion).

## Why it matters for us
It is the only **CC0** ECoG language dataset with word timing and LLM features that we know of. It is small (15.51 GB as hosted, see the [dataset page](../entities/podcast-ecog-dataset.md)); its download to a local folder outside the repo started on 2026-12-13.

> **Our take:** it serves two uses of the [faithful-decoding niche](../questions/decision-queue.md). (1) **Surprise test:** can a per-word, single-trial classifier on post-onset high-gamma separate high- from low-surprisal words? That is the cheapest public test of the [error-signal idea](../concepts/error-related-potentials.md). (2) **Signal vs language-model share on perceived speech:** the GPT-2 XL features let us ask how much of a decoded word can be explained by context alone. Note that the UBM pretraining list names `Zada2025Podcast`, so frozen [UBM](banville2026-universal-brain-model.md) features have seen this data (self-supervised). Report that next to any result.

## Feeds
- [Podcast ECoG dataset](../entities/podcast-ecog-dataset.md)
- [Goldstein et al. 2022](goldstein-2022-shared-computational-principles.md), [Goldstein et al. 2025](goldstein-2025-conversation-embedding.md)
- [Error-related potentials](../concepts/error-related-potentials.md)
