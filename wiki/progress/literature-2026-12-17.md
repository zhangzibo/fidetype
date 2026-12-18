---
title: Candidate literature for adaptive and grounded decoding
type: overview
tags: [literature, p15-57, f1, f2, f3]
sources: [adaptive-conformal-inference, conformal-gating-mi-bci]
updated: 2026-12-17
---

# Literature candidates · 2026-12-17

**For owner discussion only.** I recommend discussing the MEG and shielding
papers first. They bear directly on how narrowly to describe the
[F2 and F1 claims](../questions/novelty-check-2026-11.md). No ingest or
change to the [north star](../questions/north-star.md) is proposed without discussion.

## Priority candidates

**F2 · [Integrating Language Models into Listened and Imagined Speech Decoding from MEG](https://arxiv.org/pdf/2609.31997v1)**
— 25 September, Table 1 and Figs. 2–3.
With 13 participants and two repeated poems, the proposed decoder reached
7.05% top-1 word accuracy on mapped imagined speech versus 3.93% with
shuffling. These are decoder results before language-model fusion. In a
separate beam search, the language model ranked only MEG-proposed words
using decoded history. For mapped imagined speech, joint ranking beat the
language-only baseline only near the best fusion weight.
**Discuss** this as prior work on constraining generation at inference.
Candidate restriction alone gives no bound on unsupported commits.
Repeated prompts limit generalization to spontaneous text.

**F1 · [Online Conformal Shielding](https://arxiv.org/pdf/2612.10763v1)**
— 7 December, Assumption 1 and Theorem 1.
The policy and risk scorer can both change. The method observes the cost
of executed task actions only. Under non-anticipating interaction it bounds
their realized average cost with high probability at a specified budget.
The finite-sample allowance depends on how often the system acts.
**Discuss** the analogy between executing an action and committing text.
A sparse commit stream can leave a large allowance. The theorem does not
establish a per-update BCI guarantee when users leave errors uncorrected.

## Additional candidates

**F3 · [Few-Shot Cross-Subject Intracortical Speech Decoding Using the Shared Response Model](https://arxiv.org/pdf/2612.21595v1)**
— 14 December, Table I.
Four participants, seven word classes and 140 target calibration trials.
With a shared representation, mean accuracy was 41.05% when classifier
training used target calibration alone and 42.51% when it also used source
trials. The paired difference was 1.46 percentage points. One participant's
accuracy fell from 34.57% to 33.29%. Both conditions used source data to
learn the representation. **Consider** this comparison for separating
alignment from pooling. It tests transfer between people within one sensing
modality and leaves open cross-sensor transfer to free text.

**F1 · [Capacity-Constrained Delayed Feedback for Online Conformal Risk Control](https://arxiv.org/pdf/2611.17059v1)**
— 12 November, Assumption 1, Eq. 10 and Theorem 1.
The method randomly chooses how long to track predictions and reweights
observed losses. The arbitrary-delay result assumes a known upper bound
on delay. Its target is expected average loss over rounds. **Keep as a
methods reference** for limited correction queues. A correction that never
arrives because a user missed an error differs from a label lost through
the tracking policy. The result does not certify error among commits.

## Search boundary

Cutoff 17 December 2026 inclusive. One reviewer searched arXiv and bioRxiv
via web search for adaptive BCI feedback, delayed conformal risk, neural
evidence versus language priors, and few-shot speech transfer. I checked
the four linked preprints in full text and searched the wiki for identifiers
and distinctive title phrases. I excluded existing coverage of
[timing shortcuts](../sources/jayalath-timing-shortcuts.md),
[FETTUCCINE](../sources/fettuccine.md) and [BEST](../sources/best-speech-bci.md).
Indexing delays, alternate titles and incomplete venue coverage can hide
studies or duplicates. This targeted search cannot establish priority.
No replication or peer-review status check was performed.
