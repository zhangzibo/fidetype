---
title: "FETTUCCINE: fast and efficient brain-to-text decoding on mobile devices (McCart et al., NeurIPS 2026)"
type: source
tags: [intracortical, speech, brain-to-text, end-to-end, asr, whisper, lora, mobile, drift, calibration, e2, f2, training-speed]
sources: [fettuccine, brain-to-text-25-copytask]
updated: 2026-11-29
---

# FETTUCCINE (McCart et al., NeurIPS 2026)

This paper is **CC BY-NC-ND 4.0**. We give a summary with numbers only: no figures, no tables copied, short quotes only.

## Citation and links
- J. D. McCart\*, P. I. Deevi\*, M. Azabou, N. H. Krishna, C. A. McKinney, N. S. Card, S. D. Stavisky, C. Pandarinath. "FETTUCCINE: Fast and efficient brain-to-text decoding on mobile devices." NeurIPS 2026. arXiv:2611.18561 (v1 2026-11-13). https://arxiv.org/abs/2611.18561 . Project page: https://fettuccine-brain2text.github.io . Georgia Tech, Emory, Mila, U. Montréal, UC Davis.
- **Licence:** **CC BY-NC-ND 4.0** (arXiv). No derivatives: no figures or tables reproduced here.
- **Code:** not released: "due to ongoing IP review, the full training codebase cannot be released at this time" (checklist).
- **Local raw path:** `references/papers/mccart_2026_fettuccine_arxiv_2611.18561.pdf` + `.txt`. Downloaded 2026-11-29. Git-ignored.

## TL;DR
- An end-to-end brain-to-text decoder: a neural adapter plus LoRA on frozen ASR models (Whisper, Parakeet). No n-gram, no external LLM. See [end-to-end decoding](../concepts/end-to-end-decoding.md).
- [Brain-to-Text '25](../entities/brain-to-text-25.md) (T15) test WER as low as **4.39 %** (public split, Whisper Small, greedy) vs **6.67 %** for the cascaded GRU + 5-gram + OPT-6.7B baseline.
- Runs on an iPhone 15 Pro Max: up to **372.7×** real time (Whisper Tiny, val WER 8.4 %).
- **Drift:** it "does not generalize zero-shot to held-out sessions". About 15 minutes (~50 sentences) of labelled data from the new session recover usable WER.

## Key facts
| Item | Value | Where |
|---|---|---|
| Data | B2T '25 (T15, 45 sessions, 20 months, 10,948 sentences); B2T '24 (T12, ~10,000 sentences, 25 sessions) | §3 |
| T15 test (n = 1,450), public / private WER | Whisper Tiny 7.70 / 7.61; Base 6.61 / 6.72; **Small 4.39 / 5.05**; Large v3 Turbo 4.64 / 4.91; Parakeet TDT 6.39 / 6.34; Parakeet EOU 10.33 / 9.56 | Table 1 |
| T12 test (n = 1,200) WER | best 11.04 % (Parakeet TDT); Whisper Small 15.98 % | Table 1 |
| Cascaded baselines (reported) | GRU + 5-gram + OPT-6.7B: T15 6.67 / 7.00, T12 9.76; LightBeam: 5.77 / 6.47, T12 9.37 | Table 1 |
| Other end-to-end (reported) | BrainWhisperer 8.70 (T15); BIT 11.06 (T15), 15.67 (T12) | Table 1 |
| Compute (A40, batch 1, greedy) | Whisper Small: 0.25 B params, latency 98.2 ± 7.8 ms; cascaded GRU baseline 494.8 ± 2457.7 ms, 320,000 MB RAM | Table 1 |
| Cascade latency tail | median 94 ms, worst case 15.9 s per sentence | §2 |
| Mobile (val WER, RTFx) | Whisper Tiny 8.4 %, 372.7×; Base 7.0 %, 194.3×; Small 5.6 %, 55.1×; peak memory 209–676 MB | Table 2 |
| Causal session split | train 34 sessions (Aug 2023 – Apr 2024), test 5 sessions (May – Jul 2024) | §4.3 |
| Zero-shot on new sessions | fails; fine-tuning on the target session "rescues performance to usable WERs" | §4.3 |
| Calibration needed | "reasonable WERs with just 15 minutes of calibration data on average (∼50 sentences), or even as few as 7 minutes" | §4.3 |
| Previous-session decoder | fine-tuned on the session before gives better zero-shot WER than the pretrained model | §4.3, Table 13 |
| Pretraining scale | WER on held-out sessions improves about log-linearly with N = 1, 5, 10, 20, 34 pretraining sessions | §4.3 |
| Leaderboard context | "the top 5 submissions achieve ≤2% WER" | §6 |
| Reproduction cost | about 670 GPU hours (A40 / H100) | App. (compute) |

## Limitations (stated)
- WER is competitive among end-to-end models but not the lowest on the benchmark.
- One participant per dataset.
- Code not released.

## Why it matters for us
- **E2 (self-teaching).** Labelled per-session calibration is still the standard, and zero-shot fails on later sessions. This is the gap that [E2](../questions/frontier-e2-self-teaching.md) targets. Their "previous-session decoder" result is the same idea as nightly updates from daily use, but with full labels.
- **F2 (hallucination).** No external LM does not mean no text prior. The ASR decoder is a language model inside the network. Our [hallucination controls](../questions/frontier-e3-hallucination.md) must also run on end-to-end decoders, not only on external LLM rescorers.
- **Training speed.** End-to-end is cheap at inference, but 670 GPU h to reproduce is far above our budget.

> **Our take:** FETTUCCINE gives a strong licence-clean data target (B2T '25 is CC0) but no code. A trust guard needs per-token or per-word scores; a Whisper-style decoder gives token log-probabilities, so our [text n-best adapter](../concepts/text-nbest-adapter.md) route applies. We do not plan a reproduction.

> **Contradiction:** FETTUCCINE says it "outperforms previous end-to-end methods". [BEST](best-speech-bci.md) (arXiv 2610.23175, posted 2026-10-16, about four weeks earlier) reports 1.62 % ('25) with a Whisper-small decoder plus n-gram rescoring, and 5.17 % without an LM. FETTUCCINE does not list BEST. BEST does not say which '25 split it reports, and it uses an n-gram LM, so the two are not the same condition. We keep both numbers and do not rank them.

## Feeds
- [Brain-to-Text '25](../entities/brain-to-text-25.md), [B2T '25 copy-task source](brain-to-text-25-copytask.md)
- [End-to-end decoding](../concepts/end-to-end-decoding.md), [NeuroLLM](../concepts/neuro-llm.md)
- [Frontier write-up E2](../questions/frontier-e2-self-teaching.md), [Frontier write-up E3](../questions/frontier-e3-hallucination.md), [Decoder quality](../questions/frontier-decoder-quality.md)
- Related: [BEST](best-speech-bci.md), [Card et al. 2026 home use](card-2026-home-use.md)
