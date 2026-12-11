---
title: Noise control for LLM-backed decoders
type: concept
tags: [hallucination, null-control, llm, evaluation, metrics, f2]
sources: [careil2026-brain-perception-decoder, jayalath-timing-shortcuts, brosler-speech-gesture]
updated: 2026-12-10
---

# Noise control for LLM-backed decoders

**What it is:** train and test the full decoder on input that has no brain signal (for example Gaussian noise of the same shape), then score its output with the same metrics as the real decoder. The score of the noise decoder is the floor that the language prior alone reaches. A real result counts only above that floor.

## Why it matters
An LLM-backed decoder writes fluent text even without signal. Word-overlap metrics reward frequent words, so they can give a no-signal decoder a good score.

| Source | Noise result | Real result | Lesson |
|---|---|---|---|
| [Brain Perception Decoder](../sources/careil2026-brain-perception-decoder.md) (fMRI, 30B LLM) | BLEU-1 **0.185**; generation retrieval **0.501** (chance 0.5) | BLEU-1 0.247; generation retrieval 0.883 | BLEU-1 hides the problem; a retrieval-type score shows chance (App. K, p. 34; p. 15) |
| [Jayalath & Parker Jones 2026](../sources/jayalath-timing-shortcuts.md) (MEG words) | 22.0 % on no-brain synthetic signals | 22.3 % on MEG | a timing shortcut can carry the whole score |
| [Brosler et al. 2026](../sources/brosler-speech-gesture.md) (ECoG speech) | phrases on up to 76.0 % of gesture-only attempts | — | non-target behaviour must be tested too |

## Kinds of null input
| Null | What it keeps | What it tests |
|---|---|---|
| Gaussian noise, trained and tested on noise | shape only | the language prior alone (BPD) |
| Uniform log-probs (`null` track) | nothing | commits without evidence ([open benchmark](open-benchmark.md#hallucination-tracks-p15-07)) |
| Frame-shuffled input (`scrambled`) | marginal statistics | use of temporal structure |
| Signal of another trial (`swapped`) | real signal, wrong text | grounding to this trial |
| Timing-only null | event times, window layout | timing shortcuts |
| Non-target behaviour | real signal of another act | false starts |

> **Our take:** add a Gaussian-noise track, trained and tested on noise, to our hallucination benchmark. Report a word-overlap score and a retrieval-type score side by side for the LLM-backed route. Our current `null` track feeds uniform log-probs to a decoder trained on real data; BPD's control trains the whole pipeline on noise, so it measures the prior that training on text alone builds. This supports F2 ([E3 hallucination write-up](../questions/frontier-e3-hallucination.md)).

> **Our take (2026-12-10, P19-07):** the [no-brain audit](../../docs/no-brain-audit.md) now reports word overlap (BLEU-1) and a retrieval score side by side for real, zeroed, noise, phase-randomised and shuffled inputs, plus the share of the score that stays without the signal. It tests a pipeline as it is; the train-on-noise control of BPD is still open. First run: [willett-hw audit](../../experiments/2026-12-10-no-brain-audit/results.md).

## Related
- [No-brain audit docs](../../docs/no-brain-audit.md)
- [Open benchmark, hallucination tracks](open-benchmark.md#hallucination-tracks-p15-07)
- [Error metrics, control conditions](error-metrics.md#control-conditions)
- [E3 hallucination write-up](../questions/frontier-e3-hallucination.md)
- [End-to-end decoding](end-to-end-decoding.md) (text prior inside the model)
