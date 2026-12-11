---
title: Per-person input layer / readout (shared trunk, small personal layer)
type: concept
tags: [cross-person, transfer-learning, input-layers, calibration, low-data, implant, fmri, f3, p19]
sources: [levin-cross-brain-transfer, roy-input-affine-recalibration, chen-falcon-h2-fewshot, careil2026-brain-perception-decoder, banville2026-universal-brain-model]
updated: 2026-12-11
---

# Per-person input layer / readout

**What it is:** a decoder with a large trunk shared by all people (or sessions), plus a small layer per person (or per session). The small layer maps that person's signal into the shared space (input layer) or maps the shared space to that person's output (readout). For a new person, only the small layer is trained, or it is trained first. It needs little data from the new person.

```
person A signal --> [A layer] --\
person B signal --> [B layer] ----> shared trunk --> shared heads --> output
new person      --> [new layer, trained on a few minutes]
```

## Evidence
| Source | Signal | Per-person / per-session part | Result |
|---|---|---|---|
| [Levin et al. 2026](../sources/levin-cross-brain-transfer.md) | intracortical speech, handwriting | per-session affine + softsign input layer | transfer helps only below about 200 sentences; without trainable input layers, transfer is worse than training from scratch |
| [Roy et al. 2026](../sources/roy-input-affine-recalibration.md) | intracortical speech (T12, T15) | per-session 256 × 256 affine map (same person, new day) | lower PER in every held-out T12 session; smaller, not significant on T15 |
| [Chen et al. 2026](../sources/chen-falcon-h2-fewshot.md) | intracortical handwriting (FALCON H2) | input aligner | few-shot cross-day decoding |
| [Brain Perception Decoder](../sources/careil2026-brain-perception-decoder.md) | fMRI | "participant-specific linear readout" after a shared UBM encoder (p. 24) | zero-shot on a new person keeps 41–55 % of the above-chance score; a fine-tune on 5 % of the person's data recovers 77–90 % (Fig. 6e) |
| [Universal Brain Model](../sources/banville2026-universal-brain-model.md) | EEG, MEG, iEEG, fMRI, fNIRS | **none**; channels are placed by 3-D position | stimulus tasks are tested only on people seen in training (A.1.4, p. 31) |

## What it does not solve
- **Score calibration.** None of these sources reports the confidence calibration of a decoder on a new person. Our T12 failure is a calibration failure: the first-word score is overconfident (ECE 0.242 vs 0.047) ([why the guard failed on T12](../questions/why-the-guard-failed-on-t12.md)). A better input layer may raise accuracy without fixing the score.
- **Shared stimulus.** BPD also averages the encodings of all four people half the time. That needs all people to see the same stimulus. T12 and T15 have no shared stimulus timeline.

> **Our take:** the evidence is consistent across implants and fMRI: a shared trunk plus a small personal layer recovers most of the gap with little data, and zero-shot keeps about half. This is the mechanism to test for "works on a new person" ([P19-01](../questions/roadmap-standard.md#p19-01-works-on-a-new-person)). The cheap test: a frozen T15 decoder plus a per-person input layer fitted on 5 % of T12 data, then re-check the s_1 calibration. On MEG, the same test can run on SpanishBCBL with a UBM front end (steps U2 and U3 on the [UBM page](../sources/banville2026-universal-brain-model.md#what-it-means-for-fidetype)).

## Our test: frozen T15 decoder + T12 input layer (P19-06, 2026-12-11, exploratory)

Setup: the E2 base decoder (T15, 8 sessions) is frozen. One dense 512 × 512 affine map + bias (then the decoder's softsign) replaces its day layer for T12. T12 and T15 both give 512 features (threshold crossings + spike-band power on 256 electrodes), but the arrays sit in different places, so the map is full: any T12 channel can feed any T15 input. Fit: CTC on 432 T12 sentences + 48 for early stopping (4.97% of the 9,660 labelled trials). Evaluation: the 1,760 T12 val + pool items. T12 was seen before, so every number is exploratory ([results](../../experiments/2026-12-11-per-person-input-layer/results.md)).

| Decoder on T12 | PER | WER | First-word accuracy | Items the guard gate passes | Items with s_1 ≥ 0.90 |
|---|---:|---:|---:|---:|---:|
| T12-trained decoder (reference) | 0.293 | 0.448 | 0.540 | 1,637 | 949 (22.3% wrong) |
| Frozen T15, no input layer | 0.933 | 0.986 | 0.014 | 192 | 1 |
| Frozen T15 + input layer | **0.720** | 0.984 | **0.111** | 54 | 0 |
| Frozen T15 + input layer, shuffled labels | 0.838 | 1.091 | 0.041 | 12 | 0 |

> **Our take:** on implant speech data, 5% of a new person's data and an input layer alone recover only about a third of the phoneme-error gap (and about half of that gain also comes with shuffled labels). This is far below the 77–90% of the fMRI readout result. The guard stays safe on this decoder (it abstains), but the calibration question cannot be answered with a decoder this weak. Next: a data-dose curve, unfreezing the last layers, and the multi-person decoder ([P19-05](../questions/roadmap-standard.md#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding)).

## Related
- [Brain foundation model](brain-foundation-model.md)
- [Trust personalisation](trust-personalisation.md) (per-user guard, not per-user decoder)
- [Personalisation and drift write-up](../questions/frontier-personalisation-drift.md)
- [North star, F3](../questions/north-star.md#f3-cross-body-language-model-e1)
