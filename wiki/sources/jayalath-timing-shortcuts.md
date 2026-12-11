---
title: "Removing timing shortcuts improves non-invasive brain-to-text (Jayalath & Parker Jones 2026)"
type: source
tags: [meg, perceived-speech, word-decoding, shortcut, null-control, llm, aggregation, libribrain, f2, benchmark]
sources: [jayalath-timing-shortcuts, brain2qwerty-v1]
updated: 2026-12-10
---

# Removing timing shortcuts (Jayalath & Parker Jones 2026)

## Citation and links
- D. Jayalath, O. Parker Jones. "Removing Timing Shortcuts Improves Non-Invasive Brain-to-Text." arXiv:2609.40359 (v1, 2026-09-30, cs.LG), preprint. https://arxiv.org/abs/2609.40359 . Oxford Neural Processing Lab (PNPL).
- Code and notebooks: github.com/neural-processing-lab/SimpleB2T. Benchmark: github.com/neural-processing-lab/pnpl.
- **Licence:** CC BY 4.0 (arXiv licence link).
- **Local raw path:** `references/papers/jayalath_parker_jones_2026_timing_shortcuts_arxiv_2609.40359.pdf` + `.txt`. Downloaded 2026-11-28. Git-ignored.

## TL;DR
A popular word-decoding setup (d'Ascoli et al. 2025) cuts a 3-s window at each word onset and decodes all windows of a sentence **jointly**. Adjacent windows overlap, so the model can read the interval between word onsets, which tracks word duration. A synthetic signal with **no brain information** and the same overlap reaches almost the same accuracy as real MEG. Decoding each window **independently** removes the shortcut. Then averaging several observations of a word and an LLM prior both help a lot. The recipe (SimpleB2T) reaches 36.6 % WER on a 92-word clinical sentence set with 5 observations per word.

## Key facts
| Item | Value | Where |
|---|---|---|
| Data | LibriBrain100 subject 0 (about 80 h perceived speech, MEG); session-disjoint splits; balanced top-1 accuracy over the 50 most frequent words | §2.3 |
| Window overlap | 99.9996 % of adjacent word pairs overlap; shared samples 90.6 % on average; onset interval vs word duration r = 0.90 (122,120 pairs) | §2.2; App. A.1 |
| **Joint, real MEG** | **22.3 %** balanced accuracy | Fig. 1b; §2.3 |
| **Joint, synthetic (no brain data, same overlap)** | **22.0 %** | Fig. 1b; §2.3 |
| Timing only (log onset interval as the only input) | 22.9 % | Fig. 1b |
| Isolated, real MEG / isolated, synthetic | 9.5 % / 5.8 % | Fig. 1b |
| Replication | 32 more LibriBrain100 subjects (Fig. 6: MEG-trained 20.7 %, shared synthetic 23.5 %, chance 2 %); Armeni et al. and Le Petit Prince MEG also show synthetic ≈ MEG | App. A.3–A.4 |
| **Brain2Qwerty control** | synthetic inputs with the same aligned windows: 6.5 % (val) / 6.8 % (test) balanced character accuracy vs 37.0 % / 34.9 % on real MEG; chance 3.45 %. "timing explains little of its performance" | App. A.7, Fig. 10 |
| SimpleB2T model | small CNN + residual MLP per window (about 20 M parameters vs about 200 M for d'Ascoli et al.); contrastive to T5-large word embeddings; mean of k embeddings with an agreement weight; beam search with Qwen3-8B base as prior (λ = 0.5) | §3.1–3.2; Table 2 |
| Benchmark | 200 clinically motivated sentences (Core 100 + Expanded 100), 92-word vocabulary, each position built from a separate test recording (no overlap); word positions known | §3.3 |
| **SimpleB2T, Core** | WER **65.6 %** (k = 1), **36.6 %** (k = 5); sentence match 6.4 % / 26.0 % | Table 1 |
| SimpleB2T, Full (200) | WER 71.3 % (k = 1), 41.0 % (k = 5) | Table 1 |
| d'Ascoli + LM, Core | 77.3 % (k = 1), 79.4 % (k = 5); d'Ascoli alone 98.9 % | Table 1 |
| Controls (Core, k = 5) | LM only 73.8 %; brain only 74.3 %; **noise + LM 97.1 %**; **shuffled brain + LM 88.3 %**; brain + LM 36.6 % | Table 2b |
| Prompt effect | generic prompt 55.2 % vs task-oriented prompt 36.6 % | Table 2c |

## Limitations (stated)
- Perceived speech, not attempted or imagined speech. Healthy listeners, not patients.
- Word onsets and the number of words are known (word-aligned task). No segmentation.
- 5 observations per word means 5 separate recordings of the same word.
- The clinical sentence set is not clinically validated; generative AI helped build it.
- A constrained domain gives the LLM a strong prior (the task prompt alone moves WER from 55.2 % to 36.6 %).

## Why it matters for us
- It is a non-invasive, measured case of a decoder whose gain comes from **non-neural structure in the input**. Our shuffled and zero controls ([error metrics](../concepts/error-metrics.md#control-conditions)) would not catch it: a shuffled trial breaks the timing too, so the control looks "fine" while the real gain is timing.
- The useful control is a **structure-preserving null**: keep every timing and alignment cue, remove the neural content. The paper gives two forms: a synthetic signal cut at the true onsets, and a timing-only input.
- Brain2Qwerty v1 passes this control (App. A.7). This matters for our MEG work: our keystroke decoders use the [SpanishBCBL](../entities/spanishbcbl-dataset.md) v1 setup.
- The noise + LM (97.1 %) and shuffled + LM (88.3 %) rows are the same kind of check as our [hallucination tracks](../concepts/open-benchmark.md#hallucination-tracks-p15-07) (null and swapped).

> **Our take:** add a **timing-only null** to every non-invasive baseline that uses event-locked windows (our synchronous MEG keystroke decoder, the oracle-timed EMG baselines on [emg2qwerty](../entities/emg2qwerty.md) and [Toronto sEMG](toronto-semg-typing.md)), and as a track in the hallucination benchmark. Our continuous CTC decoders take no event times at inference, so the shortcut in this form cannot enter there; but our M1 async decoder uses key times as auxiliary labels in training ([M1-09](../questions/m1-09-async-full-result.md)), which is worth a check. Not yet run.

> **Our take:** the 36.6 % WER needs 5 recorded responses per word and known word positions. It is not comparable with continuous typing or speech WERs.

## Feeds
- [Error metrics: control conditions](../concepts/error-metrics.md#control-conditions)
- [Synchronous vs asynchronous decoding](../concepts/synchronous-vs-asynchronous-decoding.md)
- [Brain2Qwerty v1](brain2qwerty-v1.md)
- [MEG](../concepts/meg.md)
- [Open benchmark: hallucination tracks](../concepts/open-benchmark.md#hallucination-tracks-p15-07)
- [Frontier write-up E3 (hallucination)](../questions/frontier-e3-hallucination.md)
- [Noise control for LLM-backed decoders](../concepts/noise-control.md)
