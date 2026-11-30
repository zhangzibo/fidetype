---
title: "Neuromotor Hierarchy Network (NHN): physiological inductive biases for sEMG decoding (Wang et al. 2026)"
type: source
tags: [emg, semg, typing, emg2qwerty, emg2pose, causal, convolution, small-model, ctc, f3, training-speed]
sources: [nhn-neuromotor-hierarchy, emg2qwerty]
updated: 2026-11-29
---

# Neuromotor Hierarchy Network (NHN, He Wang et al. 2026)

## Citation and links
- H. Wang, H. Qi, Z. Zhang, J. Luo, L. He, M. Motani, C. Wu. "Neuromotor Hierarchy Network: Physiological Inductive Biases for Robust Generalization in sEMG Decoding." arXiv:2610.07713 (v1 2026-10-06, v3 2026-10-08), preprint. https://arxiv.org/abs/2610.07713 . National University of Singapore.
- **Licence:** arXiv non-exclusive distribution licence 1.0 (arXiv abstract page, checked 2026-11-29). This gives us no reuse rights: summary and numbers only, no figures or text.
- **Code:** "We will release the complete codebase" (not released at v3).
- **Local raw path:** `references/papers/wang_2026_nhn_arxiv_2610.07713.pdf` (v3) + `.txt`. Downloaded 2026-11-29. Git-ignored.
- Not the same "Wang et al." as the EMNLP 2026 paper on the [Wang et al. + Typing Matters page](wang-semg-beam-llm.md).

## TL;DR
- A small, **causal** sEMG decoder (**0.88 M** parameters for typing): a causal measurement adapter, a causal spatiotemporal encoder (temporal convolutions + low-rank channel interactions + multi-timescale gating), non-negative "motor primitive" drives with causal temporal integration, then a TDS prediction head with CTC. The typing model has no RNN and no attention (the pose head is an LSTM).
- [emg2qwerty](../entities/emg2qwerty.md) test (TDT) CER: zero-shot (cross-user) **38.62 %** greedy, **28.75 %** beam + 6-gram LM; fine-tuned per user **9.41 %** greedy, **3.83 %** beam.
- Also evaluated on emg2pose (hand pose), with 48 % fewer parameters than the best task-specific baseline.

## Key facts (emg2qwerty)
| Item | Value | Where |
|---|---|---|
| Split | SplashNet's data splits and settings (Hadidi et al. 2025); ODV = separate validation users; TDV / TDT = validation / test sessions of held-out test users | §4 |
| Input | 16 sEMG channels per wrist at 2 kHz; one backbone shared by both wrists; 100 Hz latent state; D = 64, N = 32 primitives | §4 |
| Causality | "The NHN backbone and prediction heads use causal operations" | §4 |
| LM | beam search with a 6-gram LM trained on WikiText-103 | §4 |
| Zero-shot TDT CER | NHN **38.62 ± 7.01** greedy, **28.75 ± 8.29** beam; SplashNet-Upscale 44.78 / 35.67; TDS ConvNet 55.38 / 51.78 | Table 2(a) |
| Zero-shot, distilled Transformers (greedy TDT) | Transformer-tiny 31.90 (2.20 M params), Transformer-small 32.70 (5.40 M); lower greedy CER than NHN, with more parameters | Table 2(a) |
| Fine-tuned TDT CER | NHN **9.41 ± 3.51** greedy, **3.83 ± 1.51** beam; TDS ConvNet 11.28 / 6.95; best SplashNet 5.51 beam | Table 2(b) |
| Size / compute | 0.88 M params, 17.85 GFLOPs per 30 s; SplashNet-Upscale 2.58 M / 71.38; TDS 5.29 M / 61.61 | Table 2 |
| Stated gains | beam CER −19.40 % (zero-shot) and −30.42 % (fine-tuned), relative to SplashNet-Upscale (and its Shared variant) | Abstract, §5.1 |
| Statistics | 5 seeds; mean ± SD across participants after averaging over seeds | §4 |

> **Contradiction:** the cross-user (generic, zero-shot) emg2qwerty CER now has three "best" numbers from three protocols: **28.75 %** (NHN, causal, beam + WikiText 6-gram, SplashNet splits), **25.13 %** (Durgam et al. "Typing Matters", strictly causal Mamba + typing prior, CER pooled over keys, ± over seeds) and **19.94 %** (Wang, Shu & Koike, EMNLP 2026, CNN–Conformer with 100 ms future context, beam + 6-gram) ([Wang et al. + Typing Matters](wang-semg-beam-llm.md)). NHN lists neither of the other two. The test users seem to be the official 8 (the TDS ConvNet numbers equal the emg2qwerty paper), but the LMs, the causality and the averaging differ. Do not rank them without the protocol.

## Limitations (stated)
- The learned "primitives" are task representations, not real physiological sources.
- Wrist sEMG only; no physical-device test; no other sensor layouts.

## Why it matters for us
- **EMG Plan A / B and training speed.** A sub-1 M-parameter causal conv model reaches 9.41 % greedy fine-tuned CER. Our causal ring-TCN (8.75 M) gives 15.09 % personalised greedy, no LM ([emg2qwerty, P11-01](../entities/emg2qwerty.md#continuous-decoder-p11-01-done-2026-11-19)). Small conv models train fast on any GPU and also on CPU, and they avoid the MIOpen GRU problem on our AMD GPU.
- **Matched targets.** NHN is causal, so its numbers are a fair causal reference for our decoder: 38.62 % greedy generic, 9.41 % greedy personalised (no LM); with a 6-gram LM 28.75 / 3.83 %. See the [matched-target rule](../questions/frontier-decoder-quality.md#matched-emg-decoder-target-p11-25-2026-11-21).

> **Our take:** the result supports the cheap path of gap P15-79 (causal conv vs GRU). We cannot copy the method text or code (no licence, code not out), but the design ideas (causal per-channel normalisation, low-rank channel mixing, one backbone shared by both wrists) are general and can be re-implemented from scratch.

## Feeds
- [emg2qwerty (dataset)](../entities/emg2qwerty.md), [emg2qwerty (paper)](emg2qwerty.md)
- [Decoder quality](../questions/frontier-decoder-quality.md)
- [CTC](../concepts/ctc.md), [Synchronous vs asynchronous decoding](../concepts/synchronous-vs-asynchronous-decoding.md)
- Related: [Wang et al. + Typing Matters](wang-semg-beam-llm.md)
