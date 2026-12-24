---
title: MEG-MASC dataset (OSF ag3kj)
type: entity
tags: [dataset, meg, language, perceived-speech, word-timing, phoneme-timing, cc0, licence-clean, osf, bids, transfer-in-progress]
sources: []
updated: 2026-12-23
---

# MEG-MASC

MEG of healthy volunteers who listen to short English stories. From the Poeppel / Marantz labs with J.-R. King ([Meta FAIR Brain & AI](meta-fair-brain-ai.md)).

- **Citation:** L. Gwilliams, G. Flick, A. Marantz, L. Pylkkänen, D. Poeppel, J.-R. King, "Introducing MEG-MASC: a high-quality magneto-encephalography dataset for evaluating natural speech processing", *Scientific Data* 10, 862 (2023). NeuralBench cites Gwilliams et al., *Nat. Commun.* 2022, doi:10.1038/s41467-022-34326-1. Paper not ingested.
- **Host:** OSF project [ag3kj](https://osf.io/ag3kj) ("MASC-MEG", created 2022-07-13) with three child parts: h2tzn ("Part 2", "frozen at storage limit"), u5327 ("Part 3"), dr4wy ("Part 4"). [BIDS](bids.md) layout.
- **Licence:** **CC0 1.0** (OSF licence id `563c1cf88c5e4a3877f9e96c`, OSF API 2026-12-13). No login.
- **Local copy:** transfer in progress under `<bci-data>\raw\meg-masc\ag3kj`. Verify each file against its OSF SHA-256 before use.

## Size and layout (OSF API walk, 2026-12-13)
| Node | Top level | Files | Bytes |
|---|---|---|---|
| ag3kj | `stimuli/`, `sub-01` … `sub-11`, `dataset_description.json`, `participants.tsv`, `README.txt` | 573 | 45,616,869,402 |
| h2tzn | `sub-12` … `sub-23` | 500 | 44,286,719,896 |
| u5327 | `sub-24` … `sub-27` | 192 | 17,333,335,868 |
| dr4wy | extra files for 12 subjects (for example defaced `anat` T1 images) | 59 | 69,726,614 |
| **Total** | 27 subjects | **1,324** | **107,306,651,780 (107.31 GB)** |

Files are KIT/Yokogawa `.con` MEG (for example `sub-24_ses-1_task-0_meg.con`, 199,235,820 bytes) with BIDS `events.tsv`, `channels.tsv` and `coordsystem.json`. Sessions `ses-0` and `ses-1` per subject.

## Facts from secondary sources (not checked in the paper)
- 27 people, 21.6 h; word and phoneme events; each story heard twice ([UBM dataset briefing](../../references/briefings/2026-12-13-ubm-datasets-for-niche.md), Part A.3, NeuralBench table).
- In the UBM pretraining list (`Gwilliams2022Neural`); NeuralBench uses it in the Extended MEG word, speech and sentence tasks; the split is not public (same briefing).

## Approved subset
The 50 GB limit excludes the full dataset. On 2026-12-23 the owner approved only the root node ([D-65](../questions/decision-queue.md#decided)). The OSF inventory confirms 573 files and 45,616,869,402 bytes. The other three nodes are excluded.

> **Our take:** MEG-MASC is the best non-invasive set for the [faithful-decoding niche](../questions/decision-queue.md) audit. The same person hears the same story twice, so we get two brain responses to identical text. The difference between them is "signal"; what both share with a text-only language model is "prior". With 27 people it also allows held-out-person tests. Its CC0 licence makes it a clean pretraining set. Note that UBM has seen it in pretraining.

Related: [Podcast ECoG](podcast-ecog-dataset.md) · [Nieuwland 2018](nieuwland-2018-dataset.md) · [MEG](../concepts/meg.md) · [NeuralBench](neuralbench.md)
