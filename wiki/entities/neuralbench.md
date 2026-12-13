---
title: NeuralBench (Meta FAIR brain-model benchmark)
type: entity
tags: [benchmark, foundation-model, eeg, meg, ieeg, fmri, fnirs, meta]
sources: [banville2026-universal-brain-model]
updated: 2026-12-10
---

# NeuralBench

A benchmark for brain models from the [Meta FAIR Brain & AI team](meta-fair-brain-ai.md).

- **v1.0** (Banville et al., arXiv:2605.08495, 2026-05-08): EEG only. Abstract: foundation models "only marginally outperform task-specific models". Abstract read only, not ingested.
- **Extended version** (in the [Universal Brain Model](../sources/banville2026-universal-brain-model.md) paper, Dec 2026): five devices (EEG, MEG, iEEG, fMRI, fNIRS), 74 tasks, 132 task–device pairs, 7 categories (vision, audition & language, motor, executive, states, clinical, traits). 60 models compared (abstract, p. 1).
- **Code:** `neuralbench` 0.5.0 in https://github.com/facebookresearch/neuroai, MIT.

## Facts that matter for us
| Item | Value | Where |
|---|---|---|
| Splits for stimulus decoding | same participants in train and test, new stimuli, "since decoding new participants is often near chance" | [UBM](../sources/banville2026-universal-brain-model.md), A.1.4, p. 31 |
| Held-out-participant splits | used for states, traits, clinical, movement and few-class tasks | same section |
| MEG typing task | the [SpanishBCBL](spanishbcbl-dataset.md) MEG data (`Levy2026NoninvasiveMeg`): 29 keys, 23 participants, 26 test vs 84 training sentences | A.6, p. 44 |
| Adapter protocols | linear probe, attentive probe (frozen encoder), LoRA, full fine-tune | A.1.7 |
| Lite suites | one dataset per category for a quick score | p. 3 |
| Leakage | test data of NeuralBench datasets is held out of UBM pretraining | Table S6, p. 43 |

> **Contradiction:** NeuralBench counts **23 participants** in the MEG typing task. Our wiki finds **19 unique people** under 25 IDs ([repeated participants](../questions/spanishbcbl-repeated-participants.md)). Our inference: duplicate IDs are counted as separate people. Not checked in the NeuralBench code yet.

> **Our take:** its stimulus splits do not test new people, so a high NeuralBench score says nothing about cross-person use. Our [open benchmark](../concepts/open-benchmark.md) should keep a held-out-person track for text tasks.

## Related
- [Brain foundation model](../concepts/brain-foundation-model.md)
- [Open benchmark](../concepts/open-benchmark.md)
- [Meta FAIR Brain & AI](meta-fair-brain-ai.md)
- Language datasets used by NeuralBench and checked for our niche (2026-12-13): [Podcast ECoG](podcast-ecog-dataset.md), [MEG-MASC](meg-masc-dataset.md), [Nieuwland 2018](nieuwland-2018-dataset.md)
