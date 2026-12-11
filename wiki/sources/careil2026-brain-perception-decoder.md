---
title: "Brain Perception Decoder (Careil, Raugel et al. 2026)"
type: source
tags: [fmri, perception, decoding, llm, hallucination, noise-control, cross-person, foundation-model, meta, f2, f3]
sources: [careil2026-brain-perception-decoder, banville2026-universal-brain-model]
updated: 2026-12-10
---

# Brain Perception Decoder (Meta FAIR, Dec 2026)

## Citation and links
- M. Careil\*, J. Raugel\*, H. Banville, S. Dahan, S. d'Ascoli, J. Gadonneix, S. Khanna, J. Lévy, J. Rapin, E. Cascardi, V. Wyart, Y. Benchetrit, J.-R. King. "Brain Perception Decoder: Reconstructing Long-Form Videos, Sounds and Language from fMRI." Meta FAIR Brain & AI team, ENS / Inserm U960, Inria / CEA MIND. Unpublished manuscript, 2026 (\* equal).
- Repo: https://github.com/facebookresearch/brain-perception-decoder (one commit `2dd06b00`, 2026-12-10). It holds the README, LICENSE, the paper PDF and one image. No arXiv or bioRxiv copy on 2026-12-10.
- Demo: https://aidemos.atmeta.com/brain-perception-decoder (not read; JavaScript page).

### Licence
| Part | Licence | Commercial use |
|---|---|---|
| Repo | MIT | yes, but the repo has **no code**: "Code will be released upon acceptance" (README) |
| Decoder weights | none released | n/a |
| Paper PDF | no licence stated | treat as all rights reserved; summary only, do not commit |
| Backbone ([Universal Brain Model](banville2026-universal-brain-model.md)) | code MIT; weights CC BY-NC 4.0 | code yes; weights **no** |
| Generators and LLM (Muse Glimmer 30B, LTX-Video, AudioLDM, V-JEPA 2.1, CLAP) | not stated in the paper | unknown; check before any use |
| Courtois NeuroMod / Algonauts 2025 data | not stated in the paper | unknown |

- **Local raw path:** `references/papers/careil2026-brain-perception-decoder.pdf` + `.txt` (pdftotext); repo clone `references/repos/brain-perception-decoder/` (git-ignored, `.git` removed).

## TL;DR
From 30 s of whole-cortex **fMRI**, the decoder reconstructs the video, the soundtrack and the dialogue of a movie that the person watches. It decodes **perception, not intention**. A UBM fMRI encoder, shared across people, feeds a **participant-specific linear readout** and a shared temporal transformer. Generative models and a 30B LLM render the outputs. The language output keeps the gist, not the words. A decoder applied to a new person keeps only 41–55 % of its above-chance score; fine-tuning on 5 % of that person's data recovers 77–90 %. A **noise control** shows that the LLM-backed language head writes plausible dialogue from Gaussian noise while retrieval stays at chance.

## Key facts
| Item | Value | Where |
|---|---|---|
| Signal | fMRI only (3 T, TR 1.49 s, 2 mm voxels) | Methods "Dataset", p. 12 |
| Data | Courtois NeuroMod, 4 participants; "262.5 h of fMRI across participants (65.6 h per participant on average)", more than 60 h of stimuli, 66,256 sentences | p. 12 |
| Encoder | fMRI-only UBM (base: 12 layers, width 768), 360 parcels per TR, "shared across participants and fine-tuned with the decoder" | Methods "Architecture", p. 24 |
| Per-person layer | "a participant-specific linear readout to a 1,024-dimensional vector" | p. 24 |
| Group averaging | each window is decoded "with probability 0.5, from the encodings of one participant chosen at random, and otherwise from the average of the encodings of the four participants, who watched the same stimuli" | p. 24 |
| Language head | soft tokens prompt Muse Glimmer 30B | p. 2; p. 24 |
| Latent retrieval, whole cortex vs linear (in distribution) | V 0.98 vs 0.80, A 0.94 vs 0.82, L 0.96 vs 0.74 (chance 0.5) | p. 3, Fig. 2 |
| Same, held-out film | V 0.94 vs 0.83, A 0.82 vs 0.79, L 0.90 vs 0.71 | p. 3 |
| Generation retrieval (in distribution) | video 0.889, audio 0.935, language 0.883; best baselines 0.645 (NEURONS), 0.852 (MAAS), 0.696 (Tang et al.) | p. 4, Fig. 3 |
| Generation retrieval (held-out films) | 0.687 / 0.796 / 0.731 vs 0.549 / 0.708 / 0.634 | p. 4 |
| Wins | better than every baseline on 16 of 17 metrics in distribution (loses on FAD) | p. 3 |
| Language quality | "The decoded language rarely recovers the exact words, but it often preserves the topic" | p. 6 |
| **Noise control** | the decoder "trained and tested on Gaussian noise in place of fMRI" reaches BLEU-1 **0.185** vs 0.247 for the real decoder (in distribution); its generation retrieval is at chance (**0.501**) | p. 15; App. K, p. 34, Fig. S5 |
| BLEU-1 vs Tang et al. | 0.247 vs 0.216 (in distribution); 0.166 vs 0.167 on held-out films | App. K, p. 34 |
| **New person, zero-shot** | above chance (0.638–0.760 held-out film) but keeps "only 41–55% of the above-chance score of that participant's own decoder" | p. 10, Fig. 6e |
| **New person, 5 % fine-tune** | "fine-tuning it on only 5% of the new participant's training data recovers 77–90% on the held-out film" | p. 10, Fig. 6e |
| UBM pretraining | improves joint decoding at all ten data sizes and "helps most when data are scarce" | p. 10, Fig. 6f |
| Low rank | a rank-64 bottleneck lowers decoding by at most 0.022 on the held-out film | p. 9, Fig. 6b |
| Concepts across people | concepts found on one participant are verified on the other three: V 98 %, A 94 %, L 69 % | p. 6 |
| Compute | "Each model was trained on 8 NVIDIA H100 GPUs in about 15 h" | App. B, p. 25 |

Our arithmetic (not in the paper): 5 % of about 63 h is about 3 h of fMRI per new person.

## Limitations
Stated by the authors:
- fMRI is slow and coarse. Only 4 participants.
- Generative priors "generate plausible stimuli rather than what is precisely represented in brain activity (e.g. a person sitting may come with a 'hallucinated' chair)" (p. 10). Outputs inherit biases from the sitcom-heavy training set and from the generators.
- "decoders transfer relatively poorly across individuals" (p. 11). Only public content (the movie) is decoded, not private thought.
- Shown examples were picked from a blind ranking (App. L).

Visible to us:
- **fMRI only.** No MEG, EEG, EMG or implant result. Scanner-bound; not a communication BCI.
- **Perception only.** It decodes what the person sees and hears, not what they want to say.
- **No code and no weights.** Unpublished manuscript, not peer-reviewed.
- No confidence, abstention or calibration output. Nothing on score calibration for a new person.
- The group-average trick needs all people to see the same stimulus. Our T12 / T15 data has no shared stimulus timeline.

> **Our take:** the noise control is the most useful result for us. A decoder with a strong LLM writes fluent, plausible dialogue with **no brain signal at all**, and a word-overlap metric (BLEU-1 0.185 vs 0.247) hides it. Only a retrieval-type score shows chance. This is a clean, citable case of an LLM-backed decoder "putting words in the mouth". It supports our [noise control](../concepts/noise-control.md) and [hallucination benchmark](../concepts/open-benchmark.md#hallucination-tracks-p15-07) design (F2). Our F2 novelty (a run-time grounding check) still holds: this paper tests faithfulness offline only.

> **Our take:** on transfer it confirms, but does not solve, our problem. The pattern is the same as in [Levin et al.](levin-cross-brain-transfer.md) and [Roy et al.](roy-input-affine-recalibration.md) (per session, same person): a shared trunk plus a [per-person input layer or readout](../concepts/per-person-input-layer.md); zero-shot keeps about half; a small fine-tune recovers most. Now it is also shown for fMRI with a large pretrained encoder.

Suggested next steps (from our research briefing, not started):
- No replication (30B LLM, video diffusion, about 120 H100-hours per model).
- **Per-person layer test on T12 (CPU, our own code):** a frozen T15-trained decoder plus a per-person linear input layer fitted on 5 % of T12 data. Then re-check the s_1 calibration (ECE, error at s_1 ≥ 0.995). Question: does the per-person layer fix the overconfidence, or only accuracy? ([why the guard failed on T12](../questions/why-the-guard-failed-on-t12.md))
- **Add a Gaussian-noise track to the hallucination benchmark:** train and test the LLM-backed route on noise input; report a word-overlap score and a retrieval-type score side by side.

## Feeds
- [Noise control for LLM-backed decoders](../concepts/noise-control.md)
- [Per-person input layer](../concepts/per-person-input-layer.md)
- [Brain foundation model](../concepts/brain-foundation-model.md)
- [Universal Brain Model](banville2026-universal-brain-model.md)
- [Meta FAIR Brain & AI](../entities/meta-fair-brain-ai.md)
- [E3 hallucination write-up](../questions/frontier-e3-hallucination.md), [open benchmark](../concepts/open-benchmark.md)
- [Levin et al. 2026](levin-cross-brain-transfer.md), [Roy et al.](roy-input-affine-recalibration.md)
- [Overview](../overview.md)
