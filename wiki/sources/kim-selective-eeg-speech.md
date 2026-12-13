---
title: "Selective decoding of overt speech from EEG (Kim et al. 2025)"
type: source
tags: [eeg, calibration, selective-prediction]
sources: [kim-selective-eeg-speech]
updated: 2026-12-12
---

# Selective decoding of overt speech from EEG (Kim et al. 2025)

S. Kim, B.-K. Ko and S.-H. Lee. *Confidence-Aware Neural Decoding of Overt Speech from EEG: Toward Robust Brain–Computer Interfaces*. arXiv:2511.07890v1, 2025. [Primary paper](https://arxiv.org/html/2511.07890v1)

**Licence.** CC BY 4.0 (arXiv v1). **Local raw path.** None used. Reviewed online.

## TL;DR

An EEG classifier can abstain on spoken commands. The authors fit temperature scaling and vary the fraction of trials the ensemble accepts.

Table II reports error on accepted trials. At the 50% coverage operating point, the 32-model ensemble has mean error 0.13 (SD 0.04). These are empirical operating points on block-stratified data for overt speech commands. [Methods II.C–G and Table II](https://arxiv.org/html/2511.07890v1)

> **Our take:** Compare the unit and denominator before comparing risks. Paper 1 also tracks what happens when an offer or abstention sends text entry back to the user. [Error metrics](../concepts/error-metrics.md)
