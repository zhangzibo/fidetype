---
title: "Shared computational principles for language processing in humans and deep language models (Goldstein et al. 2022)"
type: source
tags: [ecog, ieeg, language, llm, gpt-2, prediction, surprise, error-signals, perceived-speech, podcast, f2]
sources: [goldstein-2022-shared-computational-principles]
updated: 2026-12-13
---

# Goldstein et al. 2022: the brain predicts the next word and signals surprise

## Citation and links
- A. Goldstein, Z. Zada, E. Buchnik, ..., O. Devinsky, U. Hasson (32 authors; Princeton, Google Research, NYU). "Shared computational principles for language processing in humans and deep language models." *Nature Neuroscience* 25, 369–380 (March 2022). https://doi.org/10.1038/s41593-022-01026-4 (PMC8904253).
- **Licence:** CC BY 4.0 (article footer, Crossref, Europe PMC).
- **Local raw path:** `references/papers/goldstein_2022_natneurosci_s41593-022-01026-4.pdf` + `.txt` (git-ignored). Catalogue slug in [`references/README.md`](../../references/README.md): `goldstein-2022-shared-principles`.
- **Data:** the ECoG recordings are now public as the [Podcast ECoG dataset](../entities/podcast-ecog-dataset.md) ([Zada et al. 2025](zada-2025-podcast-ecog.md)).

## TL;DR
Nine epilepsy patients listened to a 30-min podcast during ECoG. The paper reports three principles that the brain shares with an autoregressive language model (GPT-2): (1) it predicts the next word **before** word onset; (2) it compares that prediction with the heard word and shows **post-onset surprise**, which peaks about 400 ms after onset; (3) it represents words with **contextual** embeddings. Principle 2 is a natural-speech version of the classic N400 surprise effect.

## Key facts
| Item | Value | Where |
|---|---|---|
| ECoG participants | 9 (10 recorded; 1 removed for epileptic activity and low SNR) | Results; Methods |
| Electrodes | 1,339 in total: 1,106 left, 233 right hemisphere | Fig. 3a; Results |
| Stimulus | "So a Monkey and a Horse Walk Into a Bar: Act One, Monkey in the Middle" (*This American Life*), 30 min, 5,113 words | Results; Methods |
| Neural feature | high-frequency broadband power, 70–200 Hz | Results; Methods |
| Behavioural prediction | 50 online raters per word; mean predictability 28 % (s.e. 0.5 %); "the" baseline 6 % | Fig. 2 |
| Human vs GPT-2 predictability | r = 0.79 (P < 0.001); top-1 match in 49.1 % of words | Fig. 2e |
| Context window | correlation rises from r = 0.46 (2 words) to an asymptote of r = 0.79 (100 words) | Fig. 2g |
| Electrodes used for the main analyses | 160 left-hemisphere electrodes with significant GloVe encoding | Fig. 3c, 4a |
| Pre-onset encoding | above chance up to 800 ms before word onset (GloVe); peak 150–200 ms after onset | Fig. 4a |
| Incorrect predictions | before onset the signal matches the **predicted** word; after onset it matches the **heard** word | Fig. 4b |
| Surprise | activity rises for incorrectly predicted words about 400 ms after onset; GPT-2 cross-entropy correlates with post-onset activity and peaks around 400 ms; entropy correlates negatively with pre-onset activity (partial correlations) | Fig. 5 |
| Contextual embeddings | GPT-2 encoding significant in 208 left-hemisphere electrodes (+34 right), 71 not found with GloVe | Fig. 6a |
| Word decoding | GPT-2-based classifier: mean AUC 0.74 at lag 150 ms; GloVe and arbitrary 0.68 each; information from about −1,000 ms | Fig. 8 |
| Filter leak | non-causal preprocessing leaks at most about 93 ms of future signal (wavelet 43 ms + smoothing 50 ms; impulse test about 90 ms) | Methods, Extended Data Fig. 10 |

## Limitations
- Perception only: the participants listen. Nobody produces or checks decoded text.
- Group-level encoding and averaged responses. The surprise result is a correlation across words, not a single-trial detector.
- One story. Clinical electrode placement, so coverage differs per person.
- The preprocessing is non-causal (zero-phase filters). An online system needs causal filters and must accept up to about 93 ms less look-ahead.

## Why it matters for us
Principle 2 says that the brain computes a word-level prediction error during comprehension. For the [faithful-decoding niche](../questions/decision-queue.md) this is a **proxy** for the error signal that we want: a brain response that marks a word the listener did not expect.

> **Our take:** surprise at an unexpected word is not the same event as noticing that a BCI wrote a word you did not intend. [Hou et al. 2025](hou-error-encoding.md) measure the second event directly. Goldstein et al. show only that word-level surprise is present in ECoG during natural speech. The first cheap test is whether that surprise can be read **per word, in one trial**, on the public data ([Podcast ECoG](../entities/podcast-ecog-dataset.md)). A positive result is a lower bound for the error-signal idea, not proof. See [error-related potentials](../concepts/error-related-potentials.md).

## Feeds
- [Error-related potentials](../concepts/error-related-potentials.md)
- [Podcast ECoG dataset](../entities/podcast-ecog-dataset.md), [Zada et al. 2025](zada-2025-podcast-ecog.md)
- [Goldstein et al. 2025](goldstein-2025-conversation-embedding.md) (same lab, conversations)
- [Frontier write-up E3 (F2)](../questions/frontier-e3-hallucination.md)
