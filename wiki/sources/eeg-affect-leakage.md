---
title: Participant overlap in EEG affect recognition
type: source
tags: [bci, affect, evidence]
sources: []
updated: 2026-12-16
---

# Participant overlap in EEG affect recognition

**Reference** — Pandilova E et al. (2026). Participant identity and evaluation leakage in EEG-based emotion recognition. *Frontiers in Neuroinformatics* 20, 1953177. DOI 10.3389/fninf.2026.1953177. [Article](https://pmc.ncbi.nlm.nih.gov/articles/PMC13844712/)

**Licence** — CC BY. No material redistributed.

**Local raw path** — None. Web review only.

## TL;DR

Performance depended on who and what crossed the evaluation split.

## Evidence

The authors classified video-linked self-ratings of valence and arousal in DEAP (32 people), DREAMER (23) and FACED (123). They compared pooled windows, intact trials and held-out participants. A no-EEG baseline tested participant priors. DEAP valence AUC fell from 0.769 to 0.657 to 0.558 across those splits. DEAP arousal reached 0.462 with participants held out. See Table 1, P1–P3.

## Limits

> **Our take:** Three datasets extend the comparison within one analysis. The results apply to this frontal EEG pipeline and binary labels. AUC does not measure calibrated errors among accepted labels.

See [write-side evidence](../questions/write-side-evidence.md) and [EEG](../concepts/eeg.md).
