---
title: Podcast ECoG dataset (OpenNeuro ds005574)
type: entity
tags: [dataset, ecog, ieeg, language, perceived-speech, word-timing, gpt-2, whisper, cc0, licence-clean, openneuro, bids, downloaded]
sources: [zada-2025-podcast-ecog, goldstein-2022-shared-computational-principles]
updated: 2026-12-13
---

# Podcast ECoG dataset

Nine epilepsy patients with intracranial electrodes listen to one 30-min podcast story. Released by the Hasson lab (Princeton, NYU) with [Zada et al. 2025](../sources/zada-2025-podcast-ecog.md); the data behind [Goldstein et al. 2022](../sources/goldstein-2022-shared-computational-principles.md).

- **Host:** OpenNeuro [ds005574](https://openneuro.org/datasets/ds005574), snapshot **1.0.3**, doi:10.18112/openneuro.ds005574.v1.0.3. [BIDS](bids.md) 1.10.0, `DatasetType` raw.
- **Licence:** **CC0** (`"License": "CC0"` in `dataset_description.json`). No login, no form. Commercial use allowed. Cite the paper.
- **Funding (host metadata):** NIH DP1HD091948, NIH R01NS109367.
- **Local copy:** `<bci-data>\raw\podcast-ecog-ds005574\` (download started 2026-12-13 with `<bci-data>\tools\fetch_niche.py`; resumable; `download.log`; `DONE` marker). Row in [`references/README.md`](../../references/README.md).

## Size and layout (S3 listing and the 1.0.3 file list, 2026-12-13)
| Part | Size | Content |
|---|---|---|
| All | **15,507,095,369 bytes (15.51 GB), 156 files** | the snapshot `size` field says 6,054,000,188 bytes; the per-file sum is larger |
| `sub-01` … `sub-09` | 3.48 GB | raw `*_task-podcast_ieeg.edf`, `channels.tsv`, `ieeg.json`, electrodes in MNI and native space, defaced `T1w` |
| `derivatives/ecogprep/` | 9.35 GB | MNE `.fif` per subject: cleaned signal and `desc-highgamma` |
| `derivatives/ecogqc/` | 0.10 GB | HTML quality-check pages |
| `stimuli/` | 2.57 GB | `podcast.wav`, `podcast_transcript.csv` (word onsets); feature folders `spectral`, `phonetic`, `syntactic`, `en_core_web_lg`, `gpt2-xl` (1.72 GB, all layers), `whisper-medium` (encoder + features) |
| `code/`, `Makefile`, `environment.yml` | small | curation code |

`whisper-medium` features are on the host but are not described in the paper.

## Facts (from the paper)
- 1,330 electrodes (grid, strip, depth); 80 not localised; 31 marked bad. Signals resampled to 512 Hz. Details: [source page](../sources/zada-2025-podcast-ecog.md).
- Stimulus: *This American Life*, "Monkey in the Middle", about 5,000 words, hand-checked word timing.

## Where it appears elsewhere
- Meta's UBM pretraining list names `Zada2025Podcast`; NeuralBench uses it in the Extended iEEG word, speech and sentence tasks ([UBM dataset briefing](../../references/briefings/2026-12-13-ubm-datasets-for-niche.md), Part A.3). See [UBM](../sources/banville2026-universal-brain-model.md), [NeuralBench](neuralbench.md).

## Use in Fidetype
> **Our take:** this is the first dataset for the [faithful-decoding niche](../questions/decision-queue.md) because it is small, CC0 and word-timed. Planned uses: (1) a single-trial **word-surprise detector** (LM surprisal per word vs post-onset high-gamma), the cheapest public proxy for the [error-signal idea](../concepts/error-related-potentials.md); (2) a **signal vs language-model share** audit on perceived speech, with the shipped GPT-2 XL features as the context-only model. Limits: perception, not intent; one story, so splits must be by time segment; UBM has seen these recordings in pretraining.

Related: [Error-related potentials](../concepts/error-related-potentials.md) · [MEG-MASC](meg-masc-dataset.md) · [Nieuwland 2018](nieuwland-2018-dataset.md) · [Penn RAM datasets](penn-ram-memory-datasets.md)
