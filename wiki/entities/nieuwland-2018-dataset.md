---
title: Nieuwland et al. 2018 N400 replication dataset (OSF eyzaq)
type: entity
tags: [dataset, eeg, language, reading, n400, prediction, surprise, cc-by, licence-clean, osf, not-downloaded]
sources: []
updated: 2026-12-13
---

# Nieuwland et al. 2018 (large-scale N400 replication)

EEG from a multi-lab replication of the classic "a / an" prediction study. People read single sentences word by word (RSVP). Each sentence has an expected or an unexpected article and noun, with cloze probabilities from norming.

- **Citation:** M. S. Nieuwland, S. Politzer-Ahles, E. Heyselaar, et al., "Large-scale replication study reveals a limit on probabilistic prediction in language comprehension", *eLife* 7:e33468 (2018), doi:10.7554/eLife.33468. Paper not ingested.
- **Host:** OSF project [eyzaq](https://osf.io/eyzaq) (title on OSF: "Replication Recipe Analysis plan"; created 2016-06-22, modified 2021-07-20).
- **Licence:** **CC BY 4.0** (OSF licence id `563c1cf88c5e4a3877f9e96a`, OSF API 2026-12-13). **Attribution required**: cite the paper and the OSF project.
- **Local copy:** **not downloaded.** `<bci-data>\raw\nieuwland-2018\README.txt` holds the licence, the attribution text and the size check.

## Size and layout (OSF API walk, 2026-12-13)
- **3,001 files, 127,173,940,603 bytes (127.17 GB).**
- Top level: `Raw and Processed data/`, `Stimuli/`, `experiment log files/`, `lmem analysis/`, `correlation analysis/`, the accepted paper PDF, the response letter, merged supplementary figures.

## Facts from secondary sources (not checked in the paper)
- 295 people in the `neuralfetch` study class; 222 in NeuralBench; 213.7 h ([UBM dataset briefing](../../references/briefings/2026-12-13-ubm-datasets-for-niche.md), Part A.3).
- NeuralBench core default for `eeg/word`; split by sequence item, 10 % test; no new people in the test set (same briefing, Part A.2).

## Why it was not downloaded
The 2026-12-13 approval set a 50 GB limit per dataset; this set is 127.17 GB. A subset (for example the processed data only, or a few labs) may fit; the folder sizes were not read yet. That needs a new owner decision.

> **Our take:** for the [error / surprise idea](../concepts/error-related-potentials.md), this is the cleanest public **surprise label**: expected vs unexpected words with measured cloze values, in hundreds of people. It is reading, not speech, and the surprise is a comprehension effect, not a "the BCI wrote the wrong word" effect. Its size also makes it the best many-person test for a held-out-person surprise detector.

Related: [Podcast ECoG](podcast-ecog-dataset.md) · [MEG-MASC](meg-masc-dataset.md) · [EEG](../concepts/eeg.md) · [NeuralBench](neuralbench.md)
