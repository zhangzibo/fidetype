---
title: "A unified acoustic-to-speech-to-language embedding space for everyday conversations (Goldstein et al. 2025)"
type: source
tags: [ecog, ieeg, language, whisper, speech-production, speech-comprehension, conversation, encoding-model, private-data]
sources: [goldstein-2025-conversation-embedding]
updated: 2026-12-13
---

# Goldstein et al. 2025: Whisper embeddings predict ECoG in real conversations

## Citation and links
- A. Goldstein, H. Wang, L. Niekerken, M. Schain, ..., U. Hasson (23 authors). "A unified acoustic-to-speech-to-language embedding space captures the neural basis of natural language processing in everyday conversations." *Nature Human Behaviour* 9, 1041–1055 (online 2025-03-07). https://doi.org/10.1038/s41562-025-02105-9
- **Licence:** CC BY-NC-ND 4.0. We write a summary only and copy no figures.
- **Local raw path:** `references/papers/goldstein_2025_nathumbehav_s41562-025-02105-9.pdf` + `.txt` (git-ignored). Catalogue slug: `goldstein-2025-whisper-conversations`.
- **Data:** **not public.** The recordings hold patient–doctor conversations under HIPAA. Access needs a signed data-sharing agreement with NYU Langone and IRB onboarding (Data availability). Code: `hassonlab/247-pickling` and `hassonlab/247-encoding`, branch `whisper-paper-1`.

## TL;DR
Four epilepsy patients were recorded 24/7 during free conversations in hospital: about 100 h and 520,209 words. Embeddings from one speech-to-text model (Whisper) predict ECoG with a **linear** map, word by word, on held-out conversations. Speech embeddings fit sensory and motor areas better; language embeddings fit the inferior frontal gyrus (IFG) and angular gyrus better. Before a spoken word, language encoding comes before speech encoding; after a heard word, the order reverses.

## Key facts
| Item | Value | Where |
|---|---|---|
| Patients | 4 | Fig. 1 |
| Electrodes | 676 recorded; 654 left hemisphere; 644 analysed (10 corrupted) | Results |
| Data | comprehension ~50 h, 289,971 words; production ~50 h, 230,238 words | Fig. 2 |
| Per patient | 104–255 electrodes, 17–37 h, 79,654–213,473 words | Results |
| Embeddings | acoustic (encoder input layer), speech (encoder layer 4), language (decoder layer 3); reduced to 50 dimensions by PCA; 384-dim hidden states | Fig. 1; Methods |
| Evaluation | 10 contiguous folds, leave-one-fold-out; lags −2,000 to +2,000 ms in 25-ms steps (161 lags) | Results |
| Significant electrodes, production | acoustic 64, speech 274, language 154 (of 644) | Results |
| Significant electrodes, comprehension | acoustic 46, speech 186, language 135 | Results |
| Encoding strength | correlations up to 0.50 on held-out conversations; 0.2–0.5 across electrodes and models | Results, Fig. 3 |
| Data size | similar results with 25 % of the training data | Results, Supp. Fig. 2 |
| Audio helps language embeddings | language embeddings that also receive the audio predict STG, somatomotor and IFG electrodes better than text-only ones | Fig. 4 |
| Production timing | IFG language encoding peaks at M = −505 ms; somatomotor speech encoding at M = −200 ms | Fig. 7 |
| Comprehension timing | STG peaks at M = 54 ms; IFG language encoding at M = 247 ms | Fig. 7 |
| Symbolic features | phoneme and part-of-speech features add little variance beyond the embeddings | Fig. 5 |
| Phoneme / PoS read-out from Whisper | ~54 % phoneme accuracy (chance 4 %); ~67 % PoS (chance 20 %) | Fig. 6e |

## Limitations
- Four patients and private data. We cannot reproduce or reuse it.
- Encoding models (stimulus → brain), not decoding (brain → text).
- Clinical electrode placement. ECoG is invasive.

## Why it matters for us
It shows that the **same** cortical sites carry both speech-level and language-level information, at different times, during real use. Language encoding in IFG starts about 500 ms before a spoken word.

> **Our take:** for the [faithful-decoding niche](../questions/decision-queue.md), the split between "speech" and "language" embeddings is a possible way to ask how much of a decoded word comes from articulation-like signal and how much from language context. That is the brain-side mirror of our "signal vs language-model share" question. We cannot test it on this private data. The public [Podcast ECoG dataset](../entities/podcast-ecog-dataset.md) ships Whisper-medium and GPT-2 XL features for the same idea on perceived speech.

## Feeds
- [Goldstein et al. 2022](goldstein-2022-shared-computational-principles.md), [Zada et al. 2025](zada-2025-podcast-ecog.md)
- [Podcast ECoG dataset](../entities/podcast-ecog-dataset.md)
- [End-to-end decoding](../concepts/end-to-end-decoding.md) (Whisper-backed decoders)
