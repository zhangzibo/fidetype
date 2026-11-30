---
title: "sEMG typing with a Conformer and a beam-aware LLM corrector (Wang, Shu & Koike, EMNLP 2026), with Typing Matters (Durgam et al. 2026)"
type: source
tags: [emg, semg, typing, emg2qwerty, ctc, conformer, llm, n-best, error-correction, causal, state-space, f2, f3]
sources: [wang-semg-beam-llm, emg2qwerty]
updated: 2026-11-29
---

# sEMG typing: beam-aware LLM correction (Wang et al. 2026) and Typing Matters (Durgam et al. 2026)

This page covers two emg2qwerty papers. The main source is Wang et al. (CC BY). Typing Matters (Durgam et al.) is **CC BY-NC-ND**, so we give a short summary only, with no figures and only short quotes.

## Citation and links
**Main: Wang et al.**
- Y. Wang, L. Shu, Y. Koike. "sEMG Typing Transcription with Conformer Encoding and Beam-Aware Large Language Model Correction." *Proceedings of EMNLP 2026* (main), pp. 13763–13780, 2026-10-24..29. https://aclanthology.org/2026.emnlp-main.598/ . Institute of Science Tokyo.
- Code: github.com/Hunyxx/beam-aware-semg-typing.
- **Licence:** CC BY 4.0 (ACL Anthology).
- **Local raw path:** `references/papers/wang_shu_koike_2026_emnlp_semg_conformer_llm.pdf` + `.txt`. Downloaded 2026-11-28. Git-ignored.

**Second: Durgam et al. (summary only)**
- A. Durgam, N. Siddiqui, M. Shah, Q. Fu. "Typing Matters: Muscle, Language and Typing Behaviour in Live Keystroke Decoding from sEMG." arXiv:2611.18464 (v1 2026-11-13, v2 2026-11-16), preprint. https://arxiv.org/abs/2611.18464 . University of Central Florida.
- **Licence:** **CC BY-NC-ND 4.0** (arXiv). No derivatives: we do not copy figures, tables or text beyond short quotes. No code reuse.
- **Local raw path:** `references/papers/durgam_2026_typing_matters_arxiv_2611.18464.pdf` (v2) + `.txt`. Downloaded 2026-11-28. Git-ignored.

## TL;DR
- **Wang et al.:** a CNN–Conformer CTC front end (9.8 M parameters; trained with 100 ms future context, no causality claim) sets the best full-session emg2qwerty CER among the systems it compares: **19.94 %** generic, **3.43 %** personalised (beam search + 6-gram character LM). A LoRA-tuned Qwen3.5-9B then corrects 3-window chunks from the **top-10 CTC hypotheses** of each window. In its own windowed protocol it lowers CER 22.56 → 19.65 % (generic) and 3.42 → 2.01 % (personalised). An untuned LLM makes things worse. The LLM still over-corrects real typos toward common spellings.
- **Durgam et al.:** a **strictly causal**, zero-lookahead Mamba decoder reads the whole session as one stream. A typing prior is trained on WikiText rewritten as keystrokes with typos and backspaces. Generic (cross-user) CER **25.13 %**, which they call state of the art.

## Key facts: Wang et al.
| Item | Value | Where |
|---|---|---|
| Split | official emg2qwerty: 100 users train / val, 8 held-out users test | §3.1, §4.1 |
| Front end | raw 2 kHz sEMG; multi-scale CNN (stride 20, about 100 Hz) + split-and-share Conformer (6 layers, 256 hidden); auxiliary key-position and typing-activity heads; 4-s windows with 900 ms past and 100 ms future context; 9.8 M parameters | §3.2; Table 1 |
| **Full-session CER, generic** | greedy 29.58 ± 5.80 %; **beam + 6-gram 19.94 ± 6.38 %** (mean over 3 seeds, ± over the 8 users) | Table 1 |
| **Full-session CER, personalised** | greedy 6.45 ± 2.40 %; **beam 3.43 ± 1.44 %** | Table 1 |
| Baselines in their table | emg2qwerty 55.38 / 51.78 % (generic greedy / beam), 11.28 / 6.95 % (personalised); SplashNet 44.78 / 35.67 %; Mehlman et al. Large Transformer (109 M) 30.5 % greedy | Table 1 |
| Windowed protocol (LLM stage) | 4-s windows decoded alone; top-20 exported, top-10 shown; 3 non-overlapping windows per chunk; backspaces applied before the LLM ("displayed text") | §3.3; App. A.4 |
| **LLM correction, generic** | CER **22.56 → 19.65 %**, WER 58.86 → 44.09 % | Table 2 |
| **LLM correction, personalised** | CER **3.42 → 2.01 %**, WER 17.51 → 9.11 % | Table 2 |
| Untuned Qwen3.5-9B | 22.66 % (generic), 3.72 % (personalised): worse than rank-1 | Table 2 |
| Top-10 candidate oracle (choose one per window) | 16.16 % generic, 1.18 % personalised | Table 2 |
| On the full-session output (matched) | 20.07 → 18.61 % (generic), 2.85 → 2.40 % (personalised); single checkpoint | App. A.5, Table 8 |
| Beam size ablation | top-1 23.22 %, top-5 20.11 %, top-10 19.65 %, top-20 19.26 % (generic CER) | Table 9 |
| Chunk-level outcomes, generic | CER improved on 61.6 % of chunks, **worsened on 24.2 %** | Table 11a |
| Already-correct rank-1 chunks that the LLM corrupted | 5 / 17 (generic), 43 / 332 (personalised) | Table 12 |
| Over-correction of real typos | among task-unseen tokens already correct in rank-1, the LLM changed 7 / 54 (generic) and 30 / 285 (personalised) "toward more common spellings" | §4.4 |
| Output filter | falls back to rank-1 on prompt leakage, length jumps or low beam support; pass rate 99.3 % / 99.9 % (fine-tuned), 50.5 % / 52.8 % (untuned) | §3.5; Table 10 |
| Latency (RTX 5090, batch 1) | front end 1,483 ms per 4-s window (beam search 1,475 ms); LLM +358 ms per chunk; expected delay about 3.84 s after a segment ends | App. A.2, Table 5 |

## Key facts: Durgam et al. (summary)
| Item | Value | Where |
|---|---|---|
| Decoder | Mamba encoder (8.06 M) on causal log-spectrogram features at 125 Hz, causal running normalisation, no downsampling; CTC | §3.2; App. A.1 |
| Typing prior | Mamba next-key model (8.18 M) over the same key set, backspace and enter as ordinary tokens; trained on WikiText-103 rewritten as keystrokes with an error and correction model fitted on the Aalto 136M keystroke logs; no emg2qwerty text | §3.2–3.3 |
| Search | CTC prefix beam search adding encoder and typing-prior scores at each frame | §3.2, Eq. 7 |
| Protocol | official generic split; test = 16 whole sessions of 8 unseen users, decoded in one causal pass; CER pooled over all keys, backspace and enter as literal characters | §4.1 |
| **Generic CER** | **25.13 ± 0.51 %** (5 seeds); previous best named: Mehlman et al. Large, 30.5 % | Table 1 |
| Their prior on the Mehlman Large encoder | 30.5 → 26.77 % | §4.2 |
| Prior ablation | greedy readout 36.69 %; prior on raw keystroke logs 34.91 %; on prose 33.62 %; on prose rewritten as typing 25.13 %; random-error rewriting 28.46 % | Tables 2–3 |
| State reset | every 256 s: +0.29; every 32 s: +3.20 CER points | Table 4 |
| Causality test | emissions before a cut are bit-identical when the future is truncated, replaced by noise or shuffled | App. A.4 |
| Carried state | priming on another session of the same user costs +0.82; the authors say "nothing here supports a claim that the decoder adapts to its user" | App. A.3 |
| Size of the "5.4 %" | 30.5 − 25.13 = **5.37 CER points** (absolute), not a relative gain | Abstract; §4.2 |

> **Contradiction:** Durgam et al. call 25.13 % the state of the art on the emg2qwerty cross-user benchmark. Wang et al. report 19.94 % generic CER on the same official split and the same 8 test users, published about three weeks earlier. Durgam's Table 1 does not list Wang et al. The protocols differ in ways that matter: Wang's front end trains on windows with 100 ms of future context and the paper makes no causality claim; Durgam's decoder is strictly causal with zero lookahead. Wang's ± is over users (mean of per-user CER); Durgam's ± is over seeds and the CER is pooled over keys. So 19.94 % is the best **non-causal** full-session number and 25.13 % is the best **causal** number that we know of. We keep both and do not rank them.

> **Contradiction (added 2026-11-29):** a third cross-user number, **28.75 %** (causal, beam + WikiText 6-gram, SplashNet splits), comes from [NHN](nhn-neuromotor-hierarchy.md) (arXiv 2610.07713, posted 2026-10-06). NHN does not list Wang or Durgam; neither lists NHN. NHN's greedy causal 38.62 % is close to Durgam's greedy 36.69 %. Protocols differ; we keep all three.

> **Contradiction:** the 2026-11-28 literature-check notes (abstract level) gave Wang's LLM gain as 22.53 → 19.65 % and 3.41 → 2.01 %, and Typing Matters as "5.4 % relative better". The full texts say 22.56 → 19.65 %, 3.42 → 2.01 %, and 5.37 CER points absolute. This page uses the full-text values.

## Limitations
- **Wang (stated):** the LLM cannot recover text that is absent from the beam; it "can still over-correct toward more common words"; no test set for names, URLs, passwords or code; fixed 3-window chunks; 8 test users only; a 9-B LLM is not on-device. No causality claim (our reading).
- **Durgam (stated):** CER is computed after the recording ends, like every number on this benchmark; not tested with the intended users. The WikiText prior has small n-gram overlap with the test prompts (1.13 % of prose words inside a shared 8-gram; App. A.7).

## Why it matters for us
- **F2.** Wang et al. is a careful LLM corrector with an evidence filter, and it still changes correct text: 24.2 % of generic chunks get worse in CER, and real typos are "corrected" toward common words. It has no commit / abstain decision and no bound. It is a natural test system for our grounding check and hallucination tracks ([E3 write-up](../questions/frontier-e3-hallucination.md)), and the beam-size question is the one [Damri & Laufer-Goldshtein](damri-risk-controlled-asr.md) bound with LTT.
- **Matched targets for our EMG decoder.** Durgam gives the first published **causal** generic numbers: 36.69 % (greedy, no LM) and 25.13 % (with a typing prior). Our causal generic decoder is 53.52 % greedy, no LM, on our own split ([emg2qwerty](../entities/emg2qwerty.md#continuous-decoder-p11-01-done-2026-11-19)). See the [matched-target table](../questions/frontier-decoder-quality.md#matched-emg-decoder-target-p11-25-2026-11-21).
- **F1.** Durgam treats backspace runs as typing behaviour that a prior can model. A backspace after a committed key is also implicit "reject" feedback.

> **Our take:** two cheap ideas. (1) Report Wang-style LLM gains together with a **corruption rate on already-correct text** (Table 12 form); it is the precision side that WER hides. (2) In emg2qwerty keylogs, backspace and retype events after a key are free labels for the F1 feedback loop. Neither is run yet. The Wang code and Durgam's method are not licence-clean for product use on emg2qwerty data (CC BY-NC-SA); Durgam's paper is NC-ND, so we use only its numbers and ideas, not its text.

## Feeds
- [emg2qwerty (dataset)](../entities/emg2qwerty.md), [emg2qwerty (paper)](emg2qwerty.md)
- [Frontier write-up: decoder quality](../questions/frontier-decoder-quality.md)
- [Frontier write-up E3 (hallucination)](../questions/frontier-e3-hallucination.md)
- [Damri & Laufer-Goldshtein 2026](damri-risk-controlled-asr.md), [MONA LISA](mona-lisa.md)
- [NHN (He Wang et al. 2026)](nhn-neuromotor-hierarchy.md): a third cross-user number (causal conv, 0.88 M)
- [NeuroLLM](../concepts/neuro-llm.md), [CTC](../concepts/ctc.md)
