---
title: Meta FAIR Brain & AI team
type: entity
tags: [lab, meta]
sources: [brain2qwerty-v1, brain2qwerty-v2, brain2qwerty-code, emg2qwerty, banville2026-universal-brain-model, careil2026-brain-perception-decoder]
updated: 2026-12-10
---

# Meta FAIR Brain & AI (Paris)

The Brain & AI team at Meta AI (FAIR) in Paris. It is led by **Jean-Rémi King**, with core members including **Stéphane d'Ascoli**, **Jarod Lévy**, **Jérémy Rapin** and **Hubert Banville**. Mingfang (Lucy) Zhang (ENS/PSL) is co-first author on v2.

## Output relevant to us
- [Brain2Qwerty v1](../sources/brain2qwerty-v1.md) and [v2](../sources/brain2qwerty-v2.md), with [code](../sources/brain2qwerty-code.md).
- Défossez et al. 2023: decoding speech perception from MEG. This is the origin of the [BrainModule](../concepts/brainmodule.md). *Not yet ingested.*
- d'Ascoli et al. 2025: decoding individual words from non-invasive recordings (Nat. Commun.). *Not yet ingested.*
- Zhang et al. 2025: the companion neuroscience paper on typing (arXiv 2502.07429). *Not yet ingested.*
- **MEG-MASC** (Gwilliams, ..., King, Sci. Data 2023): CC0 MEG of 27 people listening to stories, 107.31 GB on OSF ([dataset page](meg-masc-dataset.md)). Paper not yet ingested.
- **Universal Brain Model** (Banville, d'Ascoli, Dahan et al., Dec 2026): one foundation model for EEG, MEG, iEEG, fMRI and fNIRS, 113.1k h of pretraining. First team release with **MIT code**; weights CC BY-NC 4.0 ([source](../sources/banville2026-universal-brain-model.md), [concept](../concepts/brain-foundation-model.md)). It extends their benchmark [NeuralBench](neuralbench.md) to five devices.
- **Brain Perception Decoder** (Careil, Raugel et al., Dec 2026, manuscript): video, sound and dialogue of movies from fMRI, on the UBM encoder. No code yet ([source](../sources/careil2026-brain-perception-decoder.md)).
- Libraries: `neuralset` (King et al. 2026, arXiv 2605.03169), `neuraltrain`, `exca`. Since Dec 2026 they ship in https://github.com/facebookresearch/neuroai with `neuralfetch` and `neuralbench` (MIT).

> **Our take (2026-12-10):** the team's licence changed between releases: Brain2Qwerty code is CC BY-NC 4.0, UBM and `neuroai` code are MIT. Their weights stay non-commercial. Check the licence of each release; do not assume one rule for the lab.

## Collaborators
- Data collection: [BCBL](bcbl.md), with Svetlana Pinet (Univ. Lille / BCBL).
- [emg2qwerty](emg2qwerty.md) comes from a different Meta group: the CTRL-labs team at Reality Labs, wrist EMG ([paper](../sources/emg2qwerty.md); A. Gramfort is a co-author).

Related: [BCBL](bcbl.md) · [NeuralBench](neuralbench.md) · [Brain foundation model](../concepts/brain-foundation-model.md)
