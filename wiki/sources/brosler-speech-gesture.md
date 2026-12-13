---
title: "Simultaneous speech and gesture decoding from one ECoG implant (Brosler et al. 2026)"
type: source
tags: [ecog, implant, speech, gesture, multi-effector, false-positive, rest-class, unintended-output, f2, intent]
sources: [brosler-speech-gesture]
updated: 2026-12-10
---

# Simultaneous speech and gesture decoding (Brosler et al. 2026)

## Citation and links
- S. C. Brosler, J. R. Liu, A. B. Silva, I. P. Hallinan, C. M. Kurtz-Miott, J. F. B. Dunkel Wilker, A. Tu-Chan, K. Ganguly, E. F. Chang. "Simultaneous speech and gesture decoding for multimodal communication in paralysis." *Nature Neuroscience* 29(10):2445–2455 (2026). Published online 2026-09-14. doi:[10.1038/s41593-026-02446-2](https://doi.org/10.1038/s41593-026-02446-2), PMC13633112.
- Clinical trial: BRAVO, NCT03698149 (UCSF). Code: github.com/ChangLabUcsf/Brosler2026_simultaneous_decoding. ECoG data: restricted-access Zenodo record (doi 10.5281/zenodo.21829509), on request only.
- **Licence:** CC BY 4.0 (licence element of the article XML).
- **Local raw path:** `references/papers/brosler_2026_natneurosci_s41593-026-02446-2_europepmc.xml` (Europe PMC full-text XML) + `.txt` (our tag-stripped copy). Downloaded 2026-11-28. Git-ignored. No PDF: nature.com and the Europe PMC PDF render refused automated access. The XML holds the full main text and Methods; we did not read the Supplementary Information.

## TL;DR
One high-density ECoG array (253 electrodes) over sensorimotor cortex decodes attempted speech phrases and attempted hand gestures **at the same time**, in people with paralysis. Two decoders run in parallel, each with a "rest" class. When the rest class saw only true rest, each decoder **fired on the other behaviour**: up to 76.0 % of gesture-only attempts gave a speech output. Training the rest class with the other behaviour's trials as "rest" cut this to 0.0 %. Decoders trained only on isolated speech or gestures did not generalise to simultaneous attempts; training on both contexts fixed most of it.

## Key facts
| Item | Value | Where |
|---|---|---|
| Participants | 3 (Bravo-1r, Bravo-3: brainstem stroke; Bravo-6: ALS). Simultaneous and avatar results: **2** (Bravo-1r, Bravo-6); Bravo-3 withdrew first | Methods, Participants |
| Implant | 253-electrode ECoG, 3 mm spacing, left hemisphere; HGA 70–150 Hz + low-frequency 1–100 Hz at 200 Hz | Methods, Neural implant; Data acquisition |
| Vocabularies | Bravo-6: 10 phrases, 10 gestures, all 100 pairs. Bravo-1r: 5 phrases, 4 gestures, 12 pairs | Results; Methods, Copy task |
| Decoder | per modality: 1-D conv + 2-layer bidirectional GRU (hidden 274) + linear; classes + rest; ensemble of 10 fold models; one label per trial (trial-locked windows after a go-cue) | Methods, Model architecture |
| Multi-effector classification | 43–45 movement classes; chance 2.22 % (Bravo-3, Bravo-6), 2.33 % (Bravo-1r) | Fig. 1d |
| True-rest FPR, rest class = true rest only | median 0.0 % (95 % CI 0.0–9.1) Bravo-6; 2.7 % (1.4–5.4) Bravo-1r | Fig. 4b |
| **Opposite-modality FPR, rest = true rest only** | **30.6 % (2.6–58.6) Bravo-6; 76.0 % (54.8–95.3) Bravo-1r** | Fig. 4b |
| **Opposite-modality FPR, cross-modality training** | **0.0 %** for both (CI 0.0–9.1 Bravo-6; 0.0–2.7 Bravo-1r); true-rest FPR 0.0 % (Bravo-6), 2.8 % (2.7–4.1, Bravo-1r) | Fig. 4b |
| Cross-modality training | rest class = half true-rest trials, half trials of the other modality | Methods, Cross-modality training |
| FNR, isolated-trained, on simultaneous trials | 14.5 % (7.0–27.5) Bravo-6; 34.9 % (30.6–44.3) Bravo-1r (isolated trials: 0.0 %, 0.8 %) | Fig. 4c |
| FNR, trained on both contexts | isolated 0.8 % / 1.1 %; simultaneous 1.0 % / 4.5 % (Bravo-6 / Bravo-1r) | Fig. 4c |
| Offline simultaneous accuracy (both contexts + cross-modality) | Bravo-6: gestures 68.8 %, speech 77.5 % (chance 9.1 %). Bravo-1r: gestures 88.3 % (chance 20 %), speech 84.0 % (chance 16.7 %) | Results; Supp. Fig. 13 |
| Real-time, G-only copy task | 81.8 % (74.5–89.1) Bravo-6; 61.7 % (55.3–68.2) Bravo-1r (chance 9.1 %) | Fig. 5b |
| **Real-time simultaneous copy task (Bravo-6 only)** | **gestures 66.0 % (59.5–72.5), speech 70.0 % (63.5–76.0)**; 200 S + G trials in 12 blocks | Fig. 5c; Methods |
| Real-time FPR (Bravo-6) | speech 0.0 %, gesture 2.5 % (0.0–7.5) | Fig. 5e |
| Unseen speech–gesture pairs (Bravo-6) | no significant drop: gestures 65.8 % seen vs 66.7 % unseen (P = 0.29); speech 79.3 % vs 80.0 % (P = 0.35) | Fig. 3g,h |
| Stability | frozen decoders stay above chance for days to months; newer training data helps | Supp. Figs. 10–11 (not read) |

> **Contradiction:** the Methods give two counts of rest trials for the Bravo-6 real-time FPR. One sentence says "two rest trials contributed to the FPR calculations for both models". The next paragraph says the gesture-model FPR used "S-only trials (20 trials) and rest trials (12 trials)". We quote the FPR values only and do not use the trial counts.

## Limitations (stated)
- Small closed vocabularies (≤ 10 phrases, ≤ 10 gestures). One label per cued trial; not continuous or open-vocabulary decoding.
- Only 2 participants for simultaneous decoding; 1 for the real-time simultaneous copy task.
- Generalisation to simultaneous attempts "remained imperfect".
- The conversation paradigm is a proof of concept with few trials.
- No calibration, confidence threshold or bound on the false-activation rate. The fix is a training-data choice.

## Why it matters for us
- It is a clean, real-implant measurement of **unintended output**: a speech decoder that outputs a phrase when the user only attempted a gesture. This is the F2 failure "putting words in the user's mouth" ([north star](../questions/north-star.md#f2-faithful-language-model-decoding-e3)), caused by a **non-target behaviour**, not by a language model.
- The size is large: 76.0 % of non-speech attempts in one participant, against a true-rest FPR of 2.7 %. A test on true rest alone would have missed it.
- It is the implant form of our [intent-events](../concepts/intent-events.md) finding: a rest or no-signal state that the calibration never saw breaks the gate.

> **Our take:** two things to adopt. (1) A named metric, **non-target false-activation rate**: the commit rate of a decoder on attempts of another behaviour (other effector, other task), reported next to the true-rest rate. It belongs in the [hallucination tracks](../concepts/open-benchmark.md#hallucination-tracks-p15-07) and in [control conditions](../concepts/error-metrics.md#control-conditions). (2) The paper's fix trains the negatives into the decoder. A trust layer can add a second, model-free check: calibrate the COMMIT threshold with non-target attempts in the calibration set, so that the bound covers them. We cannot test (2) on their data (restricted access); the [Toronto sEMG](toronto-semg-typing.md) or [emg2qwerty](emg2qwerty.md) idle and non-typing segments are a possible stand-in.

## Feeds
- [Frontier write-up E3 (hallucination)](../questions/frontier-e3-hallucination.md)
- [Intent events](../concepts/intent-events.md)
- [Error metrics: control conditions](../concepts/error-metrics.md#control-conditions)
- [Open benchmark: hallucination tracks](../concepts/open-benchmark.md#hallucination-tracks-p15-07)
- [North star](../questions/north-star.md)
- [Noise control for LLM-backed decoders](../concepts/noise-control.md)
- [Kunz et al. 2025](kunz-2025-inner-speech.md): inner speech as another non-target behaviour that can leak into output (added 2026-12-13)
