---
title: NeuroLLM (LLM conditioned on brain tokens)
type: concept
tags: [llm, architecture, alignment, contrastive]
sources: [brain2qwerty-v2, brain2qwerty-code, wang-semg-beam-llm, fettuccine, best-speech-bci, gorenshtein-agents-bci]
updated: 2026-11-29
---

# NeuroLLM

A NeuroLLM is a pretrained LLM, fine-tuned with LoRA, that generates the target sentence while conditioned on **text decoded from the brain** together with **brain-derived embeddings placed directly in the LLM's token space**. Brain2Qwerty v2 is the example ([paper](../sources/brain2qwerty-v2.md)).

## How v2 builds the tokens (the "CTC tokenizer")
1. The [CTC](ctc.md) encoder frames are split wherever greedy CTC emits a *space*. Each chunk becomes one "MEG word".
2. Each chunk passes through a 2-layer MLP and is mean-pooled, then a linear projection maps it to the LLM's hidden size.
3. These MEG words are aligned to the LLM's (non-contextual) **input embeddings** of the true words. Training uses a **SigLIP** loss, and **hard DTW** pairs predicted words with true ones when their counts differ. Repeated words are labelled as duplicate positives.
4. The prompt has the form `CTC: <decoded text> \nMEG: <MEG word embeddings> \nOutput:`.
5. The LLM is trained with cross-entropy and label smoothing 0.02. **Modality dropout** (rate 0.1 on both streams) forces it to use each input stream.

## Does the LLM actually read the brain tokens?
Yes. With the MEG tokens removed, every metric gets worse: WER goes from 0.43 to 0.49 and CER from 0.34 to 0.38, using Qwen3-0.6B ([v2](../sources/brain2qwerty-v2.md), Fig. S4). The authors summarise it this way: "the CTC text anchors the LLM to a plausible linguistic prior, while the MEG tokens carry the residual neural information".

## Tokenization comparison (Fig. 4A)
| Tokenization | WER |
|---|---|
| CTC tokenizer | 0.39 |
| One embedding per sentence | 0.46 |
| Fixed patches | 0.49 |

## Trade-off and failure mode
The NeuroLLM has the best WER and SemER but a *worse CER* (0.31) than CTC + n-gram (0.26). When the signal is weak it **hallucinates fluent but wrong sentences**. See [error metrics](error-metrics.md).

> **Our take:** Possible directions include confidence or abstention ("I'm not sure, here are 3 candidates"), constrained decoding that stays close to the CTC lattice, or letting the user pick from an n-best list. All of these are cheap to try and matter a lot for a real user.

## A related design: LLM correction over the CTC beam (2026-11-28)
For wrist-EMG typing, [Wang et al. 2026](../sources/wang-semg-beam-llm.md) give a LoRA-tuned LLM the top-10 CTC hypotheses per window (text only, no signal embeddings) and filter outputs that the beam does not support. This is the "stay close to the lattice" idea above. It lowers CER (22.56 → 19.65 % generic, Table 2), but the LLM still makes 24.2 % of generic chunks worse (Table 11) and changes real typos toward common spellings (§4.4). An evidence filter alone does not remove fluent-wrong edits.

Related: [Model soup](model-soup.md) · [CTC](ctc.md) · [Auto Research](auto-research.md) · [End-to-end decoding](end-to-end-decoding.md) (ASR-backed decoders with an internal text prior: [FETTUCCINE](../sources/fettuccine.md), [BEST](../sources/best-speech-bci.md)) · [Gorenshtein et al. 2026](../sources/gorenshtein-agents-bci.md) (LLM agents vs a gate)
