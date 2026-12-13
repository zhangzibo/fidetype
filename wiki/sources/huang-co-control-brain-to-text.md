---
title: "Co-control through brain-to-text (Huang et al. 2025)"
type: source
tags: [brain-to-text, calibration, language-model]
sources: [huang-co-control-brain-to-text]
updated: 2026-12-12
---

# Co-control through brain-to-text (Huang et al. 2025)

J. Huang, S. M. Narasimha, A. N. Patel, G. Mishne and V. Gilja. *Prototyping Co-Control Brain–Computer Interfaces Through Brain-to-Text*. Data on the Brain and Mind workshop, NeurIPS 2025. [Workshop record](https://neurips.cc/virtual/2025/131375)

**Licence.** Workshop manuscript licence unverified. The linked OpenReview forum returned a browser challenge. **Local raw path.** None used. Reviewed online.

## TL;DR

Changing the probabilities assigned to alternative phonemes can change the text selected by a language model even when the neural decoder's most likely path stays fixed.

Table 1 compares the best word error rate (WER) available in candidate lists for T12 and T15. For T12 it falls from 0.204 for the first candidate to 0.122 for the best of ten. Figure 2 separately tests oracle changes to the neural probabilities before fusion. Finding a better candidate with the reference in hand gives an upper bound for reranking. [Workshop manuscript, Table 1 and Fig. 2](https://openreview.net/pdf/36f8370e3ad21894a41cc29a79e843b7e20cf14b.pdf)

> **Our take:** This motivates retaining alternatives in a [CTC stream](../concepts/ctc.md). Paper 1 asks which output the system can commit using evidence available at decision time. The [2026 follow-up](probabilistic-co-control.md) is a separate source.
