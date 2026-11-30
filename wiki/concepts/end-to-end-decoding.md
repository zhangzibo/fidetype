---
title: End-to-end brain-to-text decoding (vs cascaded pipelines)
type: concept
tags: [decoding, brain-to-text, end-to-end, asr, whisper, n-gram, llm, f2, training-speed]
sources: [fettuccine, best-speech-bci, brain2qwerty-v2, brain-to-text-25-copytask]
updated: 2026-11-29
---

# End-to-end brain-to-text decoding

## Two designs
| Design | Steps | Example | Text prior |
|---|---|---|---|
| **Cascaded** | neural net → phonemes (CTC) → WFST n-gram → top-N sentences → LLM rescoring | B2T '25 GRU baseline: GRU + 5-gram + OPT-6.7B | external n-gram + external LLM |
| **End-to-end** | neural net → text in one model (often a pretrained ASR decoder) | [FETTUCCINE](../sources/fettuccine.md): adapter + LoRA on Whisper / Parakeet | **inside** the ASR decoder |
| Hybrid | end-to-end model → n-best → small n-gram rescoring | [BEST](../sources/best-speech-bci.md): Transformer encoder + Whisper-small + 4- or 5-gram | inside + external n-gram |

[Brain2Qwerty v2](../sources/brain2qwerty-v2.md) is a third kind: CTC encoder → word tokens → an LLM that reads both ([NeuroLLM](neuro-llm.md)).

## Reported numbers (Brain-to-Text '25, T15, test WER)
| System | WER | Condition | Source |
|---|---|---|---|
| GRU + 5-gram + OPT-6.7B (cascaded baseline) | 6.67 % public / 7.00 % private | 320 GB RAM | [FETTUCCINE](../sources/fettuccine.md), Table 1 |
| FETTUCCINE, Whisper Small | 4.39 % public / 5.05 % private | greedy, no LM | [FETTUCCINE](../sources/fettuccine.md), Table 1 |
| BEST, no LM | 5.17 % | split not stated | [BEST](../sources/best-speech-bci.md), Table 1 |
| BEST + 5-gram | 1.62 % | split not stated | [BEST](../sources/best-speech-bci.md), Table 1 |
| Top 5 Kaggle submissions | "≤2% WER" | leaderboard | [FETTUCCINE](../sources/fettuccine.md), §6 |

> **Contradiction:** FETTUCCINE claims the best end-to-end WER and does not list BEST; BEST uses n-gram rescoring and does not state its split. See the notes on both source pages.

## Why it matters for us
- **F2.** "No external LLM" does not mean "no language prior". A pretrained ASR decoder can output fluent text that the neural signal does not support. Our hallucination tests ([E3](../questions/frontier-e3-hallucination.md)) must cover end-to-end decoders too.
- **Trust guard input.** End-to-end decoders give token log-probabilities and n-best lists, not phoneme CTC logits. They enter through the [text n-best adapter](text-nbest-adapter.md), not the [CTC-logits adapter](ctc-logits-adapter.md).
- **Cost.** Inference is cheap (FETTUCCINE runs on a phone). Training cost varies: BEST reports hours per stage on one RTX 4090; FETTUCCINE estimates about 670 GPU h to reproduce all results.

> **Our take:** the leaderboard is moving to end-to-end and hybrid models. Our decoders stay CTC-based for now (E2 comparability). For a new T15 decoder, a Transformer or ASR-backed model is a fair option, but it needs per-word scores for the guard.

## Related
- [CTC](ctc.md), [NeuroLLM](neuro-llm.md), [Text n-best adapter](text-nbest-adapter.md)
- [Brain-to-Text '25](../entities/brain-to-text-25.md), [Decoder quality](../questions/frontier-decoder-quality.md)
