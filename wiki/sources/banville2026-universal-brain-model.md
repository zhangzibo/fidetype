---
title: "Universal Brain Model (Banville, d'Ascoli, Dahan et al. 2026)"
type: source
tags: [foundation-model, meg, eeg, ieeg, fmri, fnirs, pretraining, cross-person, benchmark, typing, meta, licence, f3]
sources: [banville2026-universal-brain-model]
updated: 2026-12-10
---

# Universal Brain Model (Meta FAIR, Dec 2026)

## Citation and links
- H. Banville\*, S. d'Ascoli\*, S. Dahan\*, J. Gadonneix\*, B. Aristimunha\*, ..., C. Pallier, T. Moreau, A. Delorme, J.-R. King. "Universal Brain Model: a unified architecture to scale with human brain activity." Meta FAIR Brain & AI team with Rothschild Foundation Hospital, UCSD SCCN, Donders, Inria, ENS, NeuroSpin, Reality Labs, Emotiv. Preprint, December 2026. 33 authors (\* equal). Jarod Lévy, first author of [Brain2Qwerty v1](brain2qwerty-v1.md), is a co-author.
- Paper PDF: in the code repo, `paper/universal_brain_model.pdf`. No arXiv copy on 2026-12-10.
- Code: https://github.com/facebookresearch/universal-brain (HEAD `8bb91c7`, 2026-12-09). Model and pretraining code live in https://github.com/facebookresearch/neuroai (`neuraltrain`, `neuralset`, `neuralfetch`, `neuralbench` 0.5.0).
- Weights: https://huggingface.co/facebook/universal-brain-base (and `-xtiny`, `-tiny`, `-small`), version 0.1.
- Benchmark: [NeuralBench](../entities/neuralbench.md).

### Licence
| Part | Licence | Commercial use |
|---|---|---|
| `universal-brain` code | **MIT** | yes, with the MIT notice |
| `neuroai` packages | MIT (GitHub API) | yes |
| Weights v0.1 (xtiny, tiny, small, base) | **CC BY-NC 4.0** (p. 41; model card) | **no** |
| Paper PDF | no licence stated | treat as all rights reserved; do not commit |
| Pretraining datasets | per study; some CC0 / CC BY, some NC or data-use agreements | check per dataset |

**The released weights are not the paper's model.** The v0.1 checkpoints were "trained with the 90,000-step recipe of the scaling experiments (Figure 4) on the pretraining studies cleared for release, so they are not the runs of this work" (Table S6, p. 43). The headline model (large, 308M encoder parameters) is not released. All headline numbers below are from the unreleased large model.

- **Local raw path:** `references/papers/banville2026-universal-brain-model.pdf` + `.txt` (pdftotext); code clone `references/repos/universal-brain/` (git-ignored, `.git` removed).

## TL;DR
One masked-autoencoder transformer reads five kinds of brain recording: EEG, MEG, iEEG, fMRI and fNIRS. Each device has its own tokenizer. One shared encoder reads all tokens. It is pretrained on 113.1k hours from 38.1k subjects in 526 public studies. On the NeuralBench benchmark it ranks first on every device. On the [SpanishBCBL](../entities/spanishbcbl-dataset.md) MEG typing task it reaches a median character accuracy of 0.71, against 0.63 for Brain2Qwerty v1 retrained in the same pipeline. Code is MIT. Weights are non-commercial.

## Key facts
| Item | Value | Where |
|---|---|---|
| Devices | EEG, MEG, iEEG (sEEG, ECoG, DBS), fMRI, fNIRS | Abstract; p. 3, Fig. 2a |
| Pretraining data | 113.1k h, 526 studies, 38.1k subjects (subjects counted per study). iEEG 61.1k h, EEG 42.3k h, fMRI 6.5k h, MEG 1.6k h, fNIRS 1.5k h | p. 3, Fig. 2a; p. 4; Table S6, p. 43 |
| Tokens | Device-specific tokenizer (conv net for EEG / MEG / iEEG, linear for fMRI / fNIRS). Each token gets a time embedding, Fourier features of its 3-D position in one MNI space, a sensor-type embedding and a learned **device** embedding | p. 3 |
| Subject handling | No subject embedding and no per-subject adapter is described. A new person's channels are placed by 3-D position. (Our reading of p. 3 and A.4.) | p. 3 |
| Objective | 75 % of brain patches masked; a 4-layer decoder predicts them. Where stimuli exist, it also predicts stimulus features from Llama-3.2-3B (text), w2v-BERT 2.0 (audio) and DINOv2-L (images) | p. 3–4 |
| Stimulus share | stimuli in "only 3 % of the pretraining hours (about 25 % of the windows drawn)" | p. 7 |
| Sizes | xtiny 1.6M to large 308M encoder parameters | p. 41 |
| Compute (large) | "about 590 GPU-hours (73 h on 8 H100 GPUs)" | Table S6, p. 43 |
| NeuralBench score (AP-FT) | EEG 46.9, MEG 38.5, iEEG 43.5, fMRI 52.9, fNIRS 36.1; rank 1 on every device | Fig. 3a, p. 5; Table S6, p. 43 |
| Top-3 | on 73 % of the 132 task–device pairs | Abstract, p. 1; Discussion, p. 11 |
| Rank 1 by category | 52 of 86 Vision, Audition & language, Motor and Executive pairs (60 %); 6 of 28 Traits and Clinical pairs (21 %) | p. 4 |
| **MEG typing** | median character accuracy **0.71 vs 0.63** for Brain2Qwerty v1 retrained on the same data; higher for "every one of the 23 test participants (sign test, p = 2 × 10⁻⁷)" | p. 9, Fig. 5b |
| Typing setup | 29 keys, 23 participants, 26 test sentences different from 84 training sentences (same participants). UBM embeds each keystroke window; Brain2Qwerty v1's sentence transformer and a linear layer map to keys; Llama-3.2-3B beam search corrects both models | A.6, p. 44 |
| Pretraining vs scratch | +10.4 points on average, from 8.7 (fMRI) to 14.3 (MEG) | B.2, p. 50; Fig. 4c |
| Stimulus targets | +1.6 points on average; significant on MEG (+2.4) and fMRI (+1.9) | B.2, p. 50; Fig. 4d |
| Five devices vs one | "adds 1.0 point on average, significantly on NeuralBench-MEG (+2.9) and NeuralBench-iEEG (+1.4)" | B.2, p. 50; Fig. 4e |
| Scaling | loss follows a power law of compute (R² 0.95 to 0.996 in Fig. 4a), no saturation up to the large model | p. 6, Fig. 4a |
| Adaptation | LoRA keeps 95 to 100 % of the full fine-tune score, an attentive probe 70 to 90 %, a linear probe "often ... less than half" | p. 6, Fig. 3d |
| Few labels | highest on every device "from 3 % of the training set" | B.4, p. 51 |
| MEG speech features | r = 0.87, averaged over 48 held-out recordings of a story | p. 9, Fig. 6a |
| New people in stimulus tasks | NeuralBench keeps the same participants in train and test for stimulus decoding, "since decoding new participants is often near chance (Banville et al., 2026)" | A.1.4, p. 31 |
| Two devices at once | combining two simultaneous devices helps on only 1 of 3 datasets | B.5, p. 52 |

## Limitations
Stated by the authors:
- No animal data, no "calcium imaging and single-neuron spiking" (Discussion, p. 12). These stay with separate models.
- NeuralBench is incomplete: few subject-level diagnoses, small test splits, many models near chance; Traits and Clinical scores "remain modest".
- One seed per pretraining configuration. Many recipe choices were not ablated (A.4).

Visible to us:
- **No spiking tokenizer and no EMG tokenizer.** Utah-array data (T12, T15) and wrist or facial EMG cannot be read. Arm EMG appears only as a target predicted from ECoG in one cross-modality task (Fig. S10a, p. 53). The MEG config removes EMG channels.
- **No per-person calibration result.** The typing result is within-subject (new sentences, same people). Few-label results reduce task labels, not minutes of data from a new person.
- The typing result uses **oracle keystroke times** and an LLM beam search. It is not a continuous, causal decoder.
- The released weights are smaller, shorter-trained models than the one in the paper.
- The paper is a preprint, not peer-reviewed.

> **Our take:** this is the first Meta FAIR Brain & AI release with MIT code. [Brain2Qwerty code](brain2qwerty-code.md) is CC BY-NC. We can read, copy and adapt the UBM and `neuroai` code with the MIT notice, also in a commercial product. We cannot ship the v0.1 weights in a product. Weights that we pretrain ourselves with this code on licence-clean data would be ours to licence, within each dataset's terms.

> **Our take:** for non-invasive MEG typing this is the strongest number we know. Our own best SpanishBCBL decoders are at CER 0.447 to 0.475 with a char LM ([M1-15](../questions/m1-15-full-r1-r3-result.md), [M1-09](../questions/m1-09-async-full-result.md)). These numbers are not directly comparable: metric, LM, split and timing differ. A frozen or LoRA UBM front end is the most direct route to a large MEG accuracy gain. For implant and EMG data it gives nothing today.

> **Contradiction:** UBM reports **23 participants** for the SpanishBCBL MEG typing task (p. 9; A.6, p. 44). Our wiki finds **19 unique people under 25 IDs** (S1 = S18, S4 = S14, S5 = S10 = S21; S23 excluded; S13 has no logs) ([repeated participants](../questions/spanishbcbl-repeated-participants.md)). 25 IDs − S23 − S13 = 23. **Our inference, not stated in the paper:** UBM probably counts duplicate IDs as separate participants. If so, its sign test over 23 participants counts some people twice. Check the NeuralBench study class before citing the p value.

> **Contradiction:** do **not** compare UBM's median character accuracy of 0.71 with Brain2Qwerty v1's published **29 % CER** ([v1](brain2qwerty-v1.md)). v1's 29 % is a mean CER with a 9-gram KenLM. UBM's 0.71 is a median accuracy with Llama-3.2-3B beam search, and may count participants differently. The fair comparison is the one inside the paper: 0.71 vs 0.63 for v1 retrained in the same pipeline. Do not write "UBM beats v1's 29 %".

## What it means for Fidetype
| Question | Answer |
|---|---|
| New person with little data ([P19-01](../questions/roadmap-standard.md#p19-01-works-on-a-new-person)) | Not solved. Our T12 failure is on spiking data UBM cannot read, and it is a score-calibration failure ([why the guard failed on T12](../questions/why-the-guard-failed-on-t12.md)). Indirect value: on MEG, a pretrained front end may lower the labelled data a new person needs |
| Accuracy ([P19-02](../questions/roadmap-standard.md#p19-02-reads-more-accurately)) | Large possible gain on MEG / EEG. Nothing on implant or EMG |
| Self-teaching | Nothing direct. The masked objective could use unlabelled daily recordings; the paper does not test this |
| Cross-body model ([P18-04](../questions/roadmap-standard.md#p18-04-cross-body-foundation-model)) | The MIT code is a ready recipe: positional channel tokens, per-device tokenizer, shared trunk, masked targets, stimulus targets. An EMG and a spiking tokenizer would have to be added |

Suggested next steps (from our research briefing, not started):
- **U1:** frozen UBM front end on SpanishBCBL (research only; the data is NC too). Train our per-key and sentence decoders on top. Compare with our raw-MEG baselines on the same split. Report the timing-only null ([Jayalath & Parker Jones](jayalath-timing-shortcuts.md)).
- **U2:** cross-person curve. Leave one person out on the 19 unique SpanishBCBL people; fine-tune on k = 0, 5, 10, 20, 50 sentences of the new person; UBM front end vs raw input.
- **U3:** feed the U2 decoders to the commit guard. Check whether the per-person calibration error falls with the UBM front end.
- **U4:** design note for P18-04 on the MIT tokenizer and encoder code; scope an EMG tokenizer and a binned-spiking tokenizer; pretrain a small size on CC0 / CC BY data only.

## Feeds
- [Brain foundation model](../concepts/brain-foundation-model.md)
- [Per-person input layer](../concepts/per-person-input-layer.md)
- [NeuralBench](../entities/neuralbench.md)
- [Meta FAIR Brain & AI](../entities/meta-fair-brain-ai.md)
- [SpanishBCBL](../entities/spanishbcbl-dataset.md), [repeated participants](../questions/spanishbcbl-repeated-participants.md)
- [Brain2Qwerty v1](brain2qwerty-v1.md), [v2](brain2qwerty-v2.md), [code](brain2qwerty-code.md)
- [MEG](../concepts/meg.md), [EEG](../concepts/eeg.md)
- [Brain Perception Decoder](careil2026-brain-perception-decoder.md) (uses the UBM fMRI encoder)
- [Overview](../overview.md)
