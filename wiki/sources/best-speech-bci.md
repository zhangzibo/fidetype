---
title: "BEST: Do Speech BCIs Need Larger Models? (Feng et al., NeurIPS 2026)"
type: source
tags: [intracortical, speech, brain-to-text, end-to-end, whisper, transformer, n-gram, training-speed, scaling]
sources: [best-speech-bci, brain-to-text-25-copytask]
updated: 2026-11-29
---

# BEST: Do Speech BCIs Need Larger Models? (Feng et al. 2026)

## Citation and links
- Z. Feng, W. Wang, X. Chen, C. Guan, T. Han. "Do Speech BCIs Need Larger Models? Rethinking Neural Decoding beyond Scaling." NeurIPS 2026 main track (arXiv comment: "Accepted by NeurIPS 2026 as a Main Track conference paper"). arXiv:2610.23175 (v1 2026-10-16). https://arxiv.org/abs/2610.23175 . Shanghai Jiao Tong University, Nanyang Technological University, Zhejiang University.
- **Licence:** CC BY 4.0 (arXiv abstract page, checked 2026-11-29).
- **Code:** no link in the paper.
- **Local raw path:** `references/papers/feng_2026_best_arxiv_2610.23175.pdf` + `.txt`. Downloaded 2026-11-29. Git-ignored.

## TL;DR
- BEST (Brain-Encoding-Speech-Text) = a hierarchical Transformer neural encoder (frequency-channel attention + iTransformer layers) → phoneme–character fusion → the upper layers of a pretrained Whisper-small encoder and decoder → n-best list → 4-gram (or 5-gram) KenLM rescoring. No LLM.
- WER **6.19 %** (B2T '24, T12) and **1.62 %** (B2T '25, T15) with the 5-gram LM; **5.17 %** on '25 without an LM (our reading of Table 1).
- Each training stage takes **under 2 h** on one RTX 4090 for T15.
- Larger decoders do not help: decoder scale is non-monotonic (Table 2).

## Key facts
| Item | Value | Where |
|---|---|---|
| Training | Stage 1 (encoder) < 1 h T12, < 2 h T15 on one RTX 4090 (24 GiB), about 80 epochs; Stage 2 50 epochs, same times | App. A |
| Fine-tuning | neural encoder and Whisper encoder frozen; only the first Whisper decoder layer and the fusion block trained | §3 |
| B2T '24 (T12) WER | BEST 12.61 %; + 5-gram **6.19 %**; + 4-gram 6.54 % (RNN baseline 9.76 %) | Table 1 (our column reading) |
| B2T '25 (T15) val / test WER | BEST 6.81 / 5.17 %; + 5-gram 2.57 / **1.62 %**; + 4-gram 2.92 / 1.96 % | Table 1 (our column reading) |
| '25 PER / CER | 6.88 % / 8.96 % (same for all three rows) | Table 1 |
| Memory (Table 1) | 5 GiB (no LM), 320 GiB (5-gram), 32 GiB (4-gram) | Table 1 |
| Decoder scale (T15 val WER, partial fine-tune) | Whisper-tiny 28.45 %, Llama3.1-8B 11.63 %, Aero1-Audio 1.5B 9.89 %, Whisper-small (BEST) 6.81 % | Table 2 |
| Edge inference (Jetson Orin Nano) vs BIT | 215.67 ms vs 1189.71 ms; peak 2.79 vs 7.23 GiB | Table 8 |
| Epoch time (RTX 4090, T12) | 56.34 s vs 147.81 s for BIT | Table 8 |
| LM gain | 5-gram vs no LM: −4.24 points WER for BEST, −6.71 Transformer, −5.52 GRU (weaker encoders gain more) | §4, Table 7 |

> **Contradiction (inside the paper):** (1) Table 1 gives BEST **0.059 B** parameters; Table 2 gives its Whisper-small decoder alone **244 M**. (2) The abstract says "3.85 %" of the parameters of comparable methods; the introduction says "3.7 %". (3) The text says the 4-gram ("practical") variant reaches **2.92 %** on '25; Table 1 test gives **1.96 %**, and 2.92 % is the val value. (4) The '25 split (public or private Kaggle) is not stated; Table 1 says "hold-out set". We quote the table values and mark the column reading as ours.

> **Contradiction:** see [FETTUCCINE](fettuccine.md): it claims the best end-to-end WER (4.39 %, '25 public, no LM) and does not list BEST. Different conditions (BEST uses n-gram rescoring; split unknown). Both kept.

## Limitations (stated)
- Single-subject datasets; cross-subject generalisation not tested.
- No code link.

## Why it matters for us
- **Training speed.** A consumer GPU trains a top-tier '25 decoder in hours. This **challenges** a GRU-only plan for new trainings (gaps P15-77 / P15-79 in the [roadmap](../questions/roadmap-standard.md)). Our AMD GPU cannot run the MIOpen GRU on Windows now, so a Transformer encoder is also a practical path.
- **F2.** The Whisper decoder is a text prior inside the model. Same point as for [FETTUCCINE](fettuccine.md).

> **Our take:** the table is hard to read and has internal mismatches, and there is no code. Treat 1.62 % as "reported, unverified" until a second group reproduces it. The useful claim for us is the cost: one 4090-class GPU, hours per stage.

## Feeds
- [Brain-to-Text '25](../entities/brain-to-text-25.md), [End-to-end decoding](../concepts/end-to-end-decoding.md)
- [Decoder quality](../questions/frontier-decoder-quality.md), [Compute setup](../questions/compute-setup.md)
- Related: [FETTUCCINE](fettuccine.md)
