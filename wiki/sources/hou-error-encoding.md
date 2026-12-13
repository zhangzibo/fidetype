---
title: "Error encoding in human speech motor cortex (Hou et al. 2025)"
type: source
tags: [implant, intracortical, speech, t15, t12, error-signals, feedback, f1, f2, full-text]
sources: [hou-error-encoding]
updated: 2026-12-13
---

# Hou et al. 2025: error signals in speech motor cortex

## Citation and links
- X. Hou, C. Iacobacci, N. S. Card, M. Wairagkar, T. Singer-Clark, E. M. Kunz, C. Fan, F. Kamdar, N. Hahn, L. R. Hochberg, J. M. Henderson, F. R. Willett, D. M. Brandman, S. D. Stavisky (14 authors; Brandman and Stavisky co-senior). "Error encoding in human speech motor cortex." bioRxiv, v1 posted 2025-06-09. https://doi.org/10.1101/2025.06.07.658426 . No journal version yet (bioRxiv API, 2026-11-24).
- **Licence:** CC BY-NC-ND 4.0 (bioRxiv API; PDF footer). Summary only, no figures.
- **Local raw path:** `references/papers/hou_2025_biorxiv_error_encoding.pdf` (v1) + `.txt` (git-ignored). Full text read on 2026-12-12 and 2026-12-13; numbers below come from it. Before that, this page used the abstract only.
- **Data and code:** "will be available upon publication" (Data and code availability). Not public on 2026-12-13.

## TL;DR
When a speech BCI shows a wrong word, speech motor cortex (ventral precentral gyrus, vPCG) shows an error signal from about 250 ms after the word appears. A classifier reads it in one trial, so the BCI can flag its own errors without any action by the user. The signal also tells **what kind** of error it was (pseudoword, homophone, synonym). The signal was much weaker in the standard sentence task, where a language model corrects errors and the user attends less to each word.

## Key facts
| Task (participant) | Trials | Result | Where |
|---|---|---|---|
| Abstract claim | – | the BCI identifies its own errors "with up to 86% accuracy" | Abstract |
| Sequential Feedback Task: one decoded word at a time at a fixed place (T15) | 335 (215 correct, 120 incorrect) | modulation from about 250 ms; SVM (100-ms window) above chance from 200 ms; **86.6 %** at 390 ms; false positive rate 5 % (window 390–490 ms) | Fig. 1d–g |
| Word Copy Task, open loop, one of five feedback types (T15) | 161 (68 correct, 93 incorrect) | **90.8 %** at 460 ms (leave-one-cue-out, 150-ms window) | Fig. 2c, e |
| Word Copy Task (T12) | 243 (125 correct, 118 incorrect) | **77.9 %** at 430 ms; T12 also has two IFG (area 44) arrays with strong error modulation | Fig. 2c, e; Supp. Fig. 2 |
| Error type (T15) | 93 incorrect (24 pseudoword, 23 minimal pair, 22 homophone, 24 synonym) | **59.4 %** at 410 ms on unseen word sets; minimal pairs not above chance | Fig. 3c–d |
| Error type (T12) | – | vPCG not above chance overall; IFG arrays strong | Supp. Fig. 3 (the text cites Supp. Fig. 4) |
| Standard Sentence Copy Task with eye tracking (T15) | 1,048 (532 correct, 516 incorrect) | **65.7 %** ± 0.33, p = 3.02e-13; aligned to gaze on each word | Fig. 4b–c |
| Emphasized Feedback Task, **online** (T15) | 254 decoded words | **79.5 %** correctly classified; **76.5 %** of errors detected at **8.5 %** false positives; SVM pretrained on Sequential Feedback data | Fig. 5c; Methods |
| Auditory feedback variant (T15, TTS voice) | 209 (88 correct, 121 incorrect) | error information also after spoken feedback | Supp. Fig. 4 |

Other facts:
- Arrays: T15 four 64-electrode Utah arrays in left vPCG (55b, two in 6v, 4); T12 two in vPCG 6v and two in area 44 (IFG) (Methods). T15's d6v array added little and was excluded from error decoding (Results).
- Arrays that help speech decoding most also carry most error information (Supp. Fig. 1).
- Features: spike band power; SVM classifiers; label-shuffle chance with 1,000 permutations (Methods).
- Online decoder: windows of 100 ms with 50-ms stride; the median logit is compared to a fixed threshold. Words shown for less than 300 ms are "skipped" (Fig. 5b; Methods).
- Feedback mix in the Word Copy Task: about 3:1:1:1:1 (correct : pseudoword : homophone : minimal pair : synonym) (Methods).
- Data sessions: 2024-01-11 (T12) to 2024-11-24 (T15) (Supp. Table 1).

> **Contradiction (internal):** the online error window is "between 300 ms and 550 ms" in the Results and in "Online error decoder training and inference", but "300–450 ms post-word display" in the task description of the Emphasized Feedback Task (Methods). We quote 300–550 ms as the main value.

> **Contradiction (internal, minor):** the abstract says "up to 86%"; the Results open with "90% accuracy during open-loop word copy task and 86% during a speech BCI task". The 86 % is the closed-loop Sequential Feedback number; 90.8 % is the open-loop Word Copy number. Both are kept.

## Limitations
- Two participants, both with ALS, both with arrays in vPCG. No public data.
- Mostly visual text feedback. Auditory feedback is a small variant.
- The online test changed the interface (one emphasised word, less frequent feedback) to get a strong signal. In the normal sentence interface the accuracy was 65.7 %.
- Each check costs time: the online window ends 550 ms after the word appears.

## Why it matters for us
A neural error signal is an **implicit feedback** source for F1. It could catch wrong commits that the user does not report (silent errors), and so lower the gap described in [OCP with corrupted feedback](ocp-corrupted-feedback.md). It is a later route; an explicit rating, as in [Card et al. 2026](card-2026-home-use.md), is the first route.

> **Our take (2026-12-13):** for the [faithful-decoding niche](../questions/decision-queue.md), this is the closest published evidence that the **user's brain can flag a word it did not intend**, including a wrong word that a language model chose. Two numbers shape our design. (1) In the LM-corrected sentence task the signal drops to 65.7 %: the more the LM fixes text later, the less the user reacts to each word. A trust layer that shows words **only after** its commit decision may get a cleaner signal than one that streams provisional text. (2) The online check needs 300–550 ms per word and gave 8.5 % false positives. That fits a "hold, then commit" gate better than a hard veto. The data is not public, so our first public test is a proxy: [error-related potentials](../concepts/error-related-potentials.md) and word surprise on the [Podcast ECoG dataset](../entities/podcast-ecog-dataset.md).

## Feeds
- [Error-related potentials](../concepts/error-related-potentials.md)
- [F1 guarantee scope](../questions/f1-guarantee-scope.md)
- [North star F1](../questions/north-star.md#f1-safe-self-improving-bci-e2)
- [Frontier write-up E2 (F1)](../questions/frontier-e2-self-teaching.md), [Frontier write-up E3 (F2)](../questions/frontier-e3-hallucination.md)
- [Kunz et al. 2025](kunz-2025-inner-speech.md) (same participants T12 and T15)
