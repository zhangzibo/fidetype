---
title: "Conformal prediction sets for ASR (Ernez et al. 2023)"
type: source
tags: [asr, conformal-prediction, risk-control]
sources: [ernez-conformal-asr]
updated: 2026-12-12
---

# Conformal prediction sets for ASR (Ernez et al. 2023)

F. Ernez, A. Arnold, A. Galametz, C. Kobus and N. Ould-Amer. *Applying the conformal prediction paradigm for the uncertainty quantification of an end-to-end automatic speech recognition model (wav2vec 2.0)*. COPA 2023, PMLR 204, pp. 16–35. [Proceedings](https://proceedings.mlr.press/v204/ernez23a.html)

**Licence.** CC BY 4.0 under the [PMLR publication agreement](https://proceedings.mlr.press/pmlr-license-agreement.html). **Local raw path.** None used. Reviewed online.

## TL;DR

The sentence-set method counts a failure if every candidate misses the WER target. A separate word-level method flags uncertain words.

On LibriSpeech clean speech, the authors report an operating point with a candidate below 2% WER at 80% confidence and an average of 29 sentences per set. Section 6 defines the loss using the best candidate in the returned set. Selecting one sentence to deliver would require another decision. [Paper, §6](https://proceedings.mlr.press/v204/ernez23a/ernez23a.pdf)

> **Our take:** This is a direct precedent for [conformal risk control](conformal-risk-control.md) in transcription. Paper 1 evaluates the text actually committed.
