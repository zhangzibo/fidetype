---
title: Brain foundation model (one model across people and recording devices)
type: concept
tags: [foundation-model, pretraining, cross-person, cross-device, meg, eeg, ieeg, fmri, fnirs, implant, f3]
sources: [banville2026-universal-brain-model, careil2026-brain-perception-decoder, ndt3, possm, levin-cross-brain-transfer]
updated: 2026-12-10
---

# Brain foundation model

**What it is:** one large neural network, pretrained on many hours of brain recordings from many people, studies and recording devices. Users adapt it to a task with a small head (probe, LoRA or full fine-tune). It replaces one small model per dataset.

## How it is built (common parts)
| Part | Job | Example |
|---|---|---|
| Tokenizer per device | Turns raw channels into tokens. One per device type | UBM: conv net for EEG / MEG / iEEG, linear for fMRI / fNIRS ([UBM](../sources/banville2026-universal-brain-model.md), p. 3) |
| Position of each channel | Lets any montage or electrode layout work | UBM: Fourier features of 3-D MNI position |
| Shared trunk | One transformer for all tokens | UBM: Llama-style encoder, 1.6M to 308M parameters |
| Self-supervised objective | Learns from unlabelled data | UBM: 75 % masked patches; NDT3: autoregressive prediction |
| Stimulus objective (optional) | Aligns brain tokens with features of a pretrained AI model | UBM: Llama-3.2-3B, w2v-BERT 2.0, DINOv2-L features |
| Per-person or per-session layer (optional) | Absorbs differences between people or days | [Per-person input layer](per-person-input-layer.md) |
| Task head | Small trained part for one task | UBM: attentive probe, LoRA, full fine-tune |

## Known models
| Model | Signals | Data | Per-person layer | Code / weights | Page |
|---|---|---|---|---|---|
| Universal Brain Model (2026) | EEG, MEG, iEEG, fMRI, fNIRS | 113.1k h, 38.1k subjects, 526 studies | none described | code MIT; weights CC BY-NC 4.0 (v0.1, not the paper's model) | [UBM](../sources/banville2026-universal-brain-model.md) |
| NDT3 (2025) | intracortical spiking + motor variables | about 2,000 h, over 30 monkeys and humans | see page | see page | [NDT3](../sources/ndt3.md) |
| POSSM (2025) | intracortical spiking (pretrained on monkey reaching) | 148 sessions, 26,032 units | single-spike tokens (see page) | see page | [POSSM](../sources/possm.md) |
| Brain Perception Decoder (2026) | fMRI (uses the UBM fMRI encoder) | 4 people, 262.5 h | participant-specific linear readout | no code, no weights | [BPD](../sources/careil2026-brain-perception-decoder.md) |

## What the evidence says
- **Pretraining helps every device.** UBM gains +10.4 points on average over training from scratch, from 8.7 (fMRI) to 14.3 (MEG) ([UBM](../sources/banville2026-universal-brain-model.md), B.2, p. 50).
- **Several devices help a little.** Pretraining on five devices instead of one adds 1.0 point on average, significantly on MEG (+2.9) and iEEG (+1.4) ([UBM](../sources/banville2026-universal-brain-model.md), B.2, p. 50).
- **Scale helps.** UBM loss follows a power law of compute with no saturation up to 308M parameters ([UBM](../sources/banville2026-universal-brain-model.md), Fig. 4a).
- **New people are still hard.** NeuralBench keeps the same people in train and test for stimulus decoding, because "decoding new participants is often near chance" ([UBM](../sources/banville2026-universal-brain-model.md), A.1.4, p. 31). In BPD, a decoder on a new person keeps only 41–55 % of its above-chance score ([BPD](../sources/careil2026-brain-perception-decoder.md), Fig. 6e).
- **Text transfer across devices is not shown.** UBM's text-type result (MEG typing) is fine-tuned on MEG alone. No study we know shows text decoding transfer from one device to another.

> **Our take (2026-12-10):** the field is expanding here: large shared brain models across people and recording devices, with open code but non-commercial weights. For Fidetype this is a source of ideas and MIT code, and a research-only front end for MEG / EEG. It does not cover spiking implants or EMG, where our trust results live. A licence-clean cross-body model ([P18-04](../questions/roadmap-standard.md#p18-04-cross-body-foundation-model)) would reuse the recipe with our own tokenizers and data. See the [overview](../overview.md).

## Related
- [Per-person input layer](per-person-input-layer.md)
- [Noise control for LLM-backed decoders](noise-control.md)
- [NeuralBench](../entities/neuralbench.md)
- [Data scaling](data-scaling.md)
- [North star, F3](../questions/north-star.md#f3-cross-body-language-model-e1)
- [Levin et al. 2026](../sources/levin-cross-brain-transfer.md)
- Language datasets in the UBM pretraining list that we plan to use for the faithful-decoding niche: [Podcast ECoG](../entities/podcast-ecog-dataset.md), [MEG-MASC](../entities/meg-masc-dataset.md), [Nieuwland 2018](../entities/nieuwland-2018-dataset.md). Frozen UBM features have seen these recordings, so report that next to any result on them (added 2026-12-13).
