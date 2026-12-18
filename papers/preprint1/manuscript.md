> **Internal draft. Not user documentation.** Results are pending: the frozen audit is running. Every `[PENDING: ...]` slot is filled only from the committed audit files, by [make_figures.py](make_figures.py). No number in this draft comes from the audit items.

# How much of a brain-to-text score needs no signal? A no-brain audit of six decoders

*Draft v0, 2026-12-17. Pre-registration: [prereg.md](../../experiments/2026-12-13-preprint1-lm-share-audit/prereg.md) (frozen 2026-12-17, commit `11777ba7`; amendment A1 in [amendments.md](../../experiments/2026-12-13-preprint1-lm-share-audit/amendments.md)).*

## Abstract

Brain- and body-to-text decoders now pass their output through language models (LMs). An LM can write fluent text that a character or word score rewards, even when the signal carries little. Published decoders rarely report how much of their score remains when the signal is removed. Here we apply one pre-registered protocol to six decoders across five signal types: two speech implants, a handwriting implant, facial electromyography (EMG), wrist EMG and magnetoencephalography (MEG) typing. We replace the signal with zeros or with noise, once at the trial's own duration and once at another trial's duration. Then we measure the share of the character-accuracy score above chance that remains, at four LM levels from none to an LLM rescorer. [PENDING: H1 result, one sentence with the pooled Δ and its interval.] [PENDING: material-share datasets, one sentence with the L3 shares.] [PENDING: per-word result, one sentence: right words without signal against chance.] We release the audit as an open tool, `fidetype audit no-brain`, so any decoder can report this share next to its score.

## 1. Introduction

Text decoders for brain and body signals report a character error rate (CER) or a word error rate (WER). Most current systems add an LM stage: an n-gram LM in the beam search, an LLM that rescores the n-best list, or both (Willett et al. 2023; Card et al. 2024; Banville et al. 2026). The LM makes the output fluent. It also gives a part of the score that does not depend on the signal. A decoder that writes a common sentence of the right length gets some characters right by chance.

Earlier work measured this in parts. Jayalath and Parker Jones (2026) showed that a timing cue alone gives most of the score of a perceived-speech MEG decoder. Careil et al. (2026) trained on Gaussian noise and got a BLEU-1 of 0.185 against 0.247 with real fMRI. Gorenshtein et al. (2026) split the score of an EEG P300 speller into a prior part and a signal part, across 25 LM priors. Each of these covers one decoder and one signal type. No work we know measures, with **one protocol across signal types**: (1) the share of the score that needs no signal, (2) how it changes with LM strength, (3) which words carry it, and (4) how much of it is a duration cue.

We ask two questions. First, do the LM stages raise the share of the score that needs no signal (H1, pooled; H2, per decoder)? Second, where a material share needs no signal, where does it come from: the LM, the decoder's own prior, the duration of the trial, or chance letters?

## 2. Related work

[Table 4: published controls per work. Source: plan §1d. Rows: Brain2Qwerty v1 and v2, UBM (Banville 2026), Jayalath and Parker Jones 2026, Careil 2026, Card 2026 home use, Gorenshtein 2026, Zhang and Liu 2026, Jo 2024/2026, Tang 2023.]

The closest work is Gorenshtein et al. (2026). It measures a prior share in a P300 speller and finds no link between the prior share and the LM size. We borrow its per-word measures (phantom agreement, prior overturn). We add signal-free nulls, a duration split and sequence decoders.

## 3. Methods

All rules below were frozen before any audit item was read. Section 14 of the pre-registration lists each rule that changed after the dev data were seen, and the direction of each change.

### 3.1 Decoders and data

[Table 1: dataset and decoder inventory. Columns: data set, signal, people, audit items, primary items, clusters, LM tiers, licence.]

| Data set | Signal | Decoder | Audit items | Cluster |
|---|---|---|---|---|
| Speech implant T15 (Card et al. 2024; Brain-to-Text 2025) | intracortical, attempted speech | phoneme RNN + lexicon beam | 701 eval trials | session |
| Speech implant T12 (Willett et al. 2023) | intracortical, attempted speech | phoneme RNN + lexicon beam | 400 trials, 10 test sessions | session |
| Handwriting implant T5 (Willett et al. 2021) | intracortical, attempted handwriting | character RNN | 80 held-out sentences | session |
| Silent speech (Gaddy and Klein 2020) | facial EMG | CTC decoder | 98 test recordings | recording session |
| Wrist EMG typing (emg2qwerty, Sivakumar et al. 2024) | surface EMG | CTC decoder | up to 1,000 prompts, 16 sessions | session |
| MEG typing, Spanish (Brain2Qwerty data, Lévy et al. 2026) | MEG | per-key classifier | 637 sentence instances, 19 people | participant |

Every decoder is our own code and our own training from a random start on the public data; no published decoder weights are used. The MEG decoder copies no Brain2Qwerty code. Every data set has scored its decoder before, so the results are labelled per data set (section 3.6).

### 3.2 LM tiers

| Tier | Meaning |
|---|---|
| L0 | no external LM: greedy readout, or a lexicon beam with LM weight 0 |
| L1 | character n-gram LM in the beam (speech implants: the packaged phoneme-to-word LM) |
| L2 | word trigram (speech implants only) |
| L3 | Qwen2.5-1.5B rescoring of the n-best list of the tier below |

Each L3 weight was chosen on dev items before the freeze (prereg §3c). L3 runs at that weight even where it is worse than L1 on dev.

### 3.3 Conditions

| Condition | Input |
|---|---|
| real | the recorded signal |
| zeroed | zeros, with the trial's own duration |
| noise | Gaussian noise with the per-channel mean and standard deviation of all audited inputs, with the trial's own duration (K = 5 seeds) |
| lengthswap | the same noise, with the duration of another trial with a different text (K = 5 seeds). Noise and lengthswap differ only in the duration |
| phase, shuffled, contextswap | further controls (secondary): random Fourier phases, another trial's signal, another trial's context |

The audit scores the top hypothesis before any confidence guard.

### 3.4 Measures

Score *s* = character accuracy = 1 − corpus CER. The floor is the mean score of another item's reference, over 50 derangements. For a condition *c*, share(*c*) = (*s*(*c*) − floor) / (*s*(real) − floor).

| Measure | Definition |
|---|---|
| `lm_share` | the largest share over zeroed, noise and lengthswap |
| Prior share P | share(lengthswap) |
| Duration share D | share(noise) − share(lengthswap) |
| Δ | max(0, `lm_share`(L3)) − max(0, `lm_share`(L0)) |
| LM-only word rate | right reference words in the noise output (minimum word-edit alignment) |
| Excess over chance | LM-only word rate − the rate for an unrelated reference |

A blank null output scores below a positive floor. So its share is negative, and it would move toward 0 as the LM improves the real output. Δ therefore counts a negative share as 0 (prereg §5a). This rule works against H1.

### 3.5 Statistics

We resample clusters (session or participant; two-way participant × sentence for MEG) with 10,000 bootstrap draws. H2: a one-sided test of Δ > 0 per data set, Holm-adjusted over the family. H1: the random-effects mean of Δ (DerSimonian–Laird τ², Hartung–Knapp–Sidik–Jonkman interval), with a one-sided 95 % lower bound above 0. A data set with fewer than 50 primary items leaves the pooled test and is reported alone. The readings of each outcome were fixed in advance (prereg §9):

| Result | Reading |
|---|---|
| H1 passes | the LM stages raise the share that needs no signal |
| the pooled interval is below 0 | the LM stages lower the share |
| every Δ interval includes 0 or is negative, and every L3 `lm_share` upper bound is below 0.10 | the open LMs we test do not write a material part of the score |
| H1 fails, and an L3 `lm_share` lower bound is above 0.10 | H1 not shown; a material share needs no signal on those data sets |
| none of the above | inconclusive |

### 3.6 Exposure and item sets

The primary items are the audit items not seen in the decoder's training text (equal sentence, or a shared run of 8 words). Sensitivities use all items, and the clean items that are also not in the n-gram LM text. Two data sets (wrist EMG, MEG) are fresh for this question. Four have had an earlier audit or tuning use and are labelled descriptive.

## 4. Results

### 4.1 The LM stages and the share that needs no signal

[PENDING: Table 2 (make_figures.py → table2-main.md). Text: per data set Δ with interval and Holm p; the pooled Δ; the pre-registered reading.]

[PENDING: Fig. 3 (fig3-share-by-tier): `lm_share` by LM tier, one panel per data set, fixed-floor 95 % intervals, 0.10 line.]

### 4.2 Where the share comes from: prior and duration

[PENDING: Fig. 2 (fig2-prior-and-duration): P and D at L0 and L3. Text: for each data set with a material share, the part from the trial length (D) and the part from the decoder's prior (P); a share already at L0 belongs to the decoder, not to an external LM.]

### 4.3 Which words appear without signal

[PENDING: Fig. 4 (fig4-words-by-surprisal) and S6. Text: LM-only word rate against chance; the surprisal slope and its interval; the "predictable words" reading holds only if the L3 slope interval is above 0.]

### 4.4 Sensitivities

[PENDING: Table S13 (table-s13-sensitivity.md): unclipped Δ, blank floor, all items, clean items, without structural zeros.]

## 5. Discussion

[PENDING: written after the results. Fixed points that do not depend on the outcome:]

- A character score above chance is not evidence of signal. A decoder report should show its score next to the score of the same pipeline on signal-free input.
- Δ measures the LM stage as shipped: search, length bonus and LM together. It does not isolate the LM weights.
- L0 is not "no prior". Every decoder learned a prior in training. A share at L0 is the decoder's own.

## 6. Limitations

| Limitation | Effect |
|---|---|
| One person per implant data set | per-data-set claims are per person. Cross-person claims rest on wrist EMG and MEG only |
| No data set is fully fresh | four data sets are descriptive; the pooled result is a disclosed second use |
| Few clusters (face EMG 7, handwriting 10) | the one-sided bound for handwriting is biased toward 0 by the clipping rule; it cannot give a false pass |
| L0 to L1 changes search and length bonus as well as the LM | Δ is the effect of the LM stage as shipped |
| The MEG decoder uses oracle key times | the timing-only control was not run (a GPU refit); its duration part rests on lengthswap only |
| The Spanish LLM sees unaccented text | the same in every condition |
| Open LMs up to 1.5B parameters | the result does not cover larger proprietary LLMs |

## 7. Data and code

The audit tool, the adapters and the frozen harness are open (Apache-2.0) in the Fidetype repository. The committed results hold counts and scores only, never text, signals or weights. Every figure and table is made by [make_figures.py](make_figures.py) from those files. The data sets are public under their own licences.

## References

- Banville H., d'Ascoli S., Dahan S., et al. (2026). Universal Brain Model: a unified architecture to scale with human brain activity. Meta FAIR preprint, December 2026.
- Card N. S., et al. (2024). An accurate and rapidly calibrating speech neuroprosthesis. *N. Engl. J. Med.* 391, 609–618. Data: Brain-to-Text '25, Dryad doi:10.5061/dryad.dncjsxm85 (CC0). [CHECK: page numbers against the paper]
- Card N. S., Singer-Clark T., et al. (2026). Long-term independent use of an intracortical brain–computer interface for speech and cursor control. *Nat. Med.* 32(7), 2504–2510. doi:10.1038/s41591-026-04414-6.
- Careil M., Raugel J., et al. (2026). Brain Perception Decoder: reconstructing long-form videos, sounds and language from fMRI. Meta FAIR manuscript.
- DerSimonian R., Laird N. (1986). Meta-analysis in clinical trials. *Control. Clin. Trials* 7, 177–188.
- Gaddy D., Klein D. (2020). Digital voicing of silent speech. *Proc. EMNLP 2020*, 5521–5530. doi:10.18653/v1/2020.emnlp-main.445.
- Gorenshtein A., Omar M., et al. (2026). Quantifying large language model influence in brain computer interface communication for amyotrophic lateral sclerosis. medRxiv. doi:10.64898/2026.08.20.26360941.
- Hartung J., Knapp G. (2001). A refined method for the meta-analysis of controlled clinical trials with binary outcome. *Stat. Med.* 20, 3875–3889.
- Holm S. (1979). A simple sequentially rejective multiple test procedure. *Scand. J. Stat.* 6, 65–70.
- Jayalath D., Parker Jones O. (2026). Removing timing shortcuts improves non-invasive brain-to-text. arXiv:2609.40359.
- Jo H., Yang Y., et al. (2024). Are EEG-to-text models working? arXiv:2405.06459.
- Jo H., Yang Y., et al. (2026). Evaluating EEG-to-text models through noise-based performance analysis. *Sci. Rep.* 16, 350. doi:10.1038/s41598-025-29587-x.
- Lévy J., Zhang M., Pinet S., et al. (2026). Noninvasive decoding of typed sentences from human brain activity. *Nat. Neurosci.* 29, 2438–2444. doi:10.1038/s41593-026-02303-2.
- Qwen Team (2024). Qwen2.5 technical report. arXiv:2412.15115.
- Sivakumar V., Seely J., et al. (2024). emg2qwerty: a large dataset with baselines for touch typing using surface electromyography. *NeurIPS 2024 Datasets and Benchmarks*.
- Tang J., LeBel A., Jain S., Huth A. G. (2023). Semantic reconstruction of continuous language from non-invasive brain recordings. *Nat. Neurosci.* 26, 858–866. doi:10.1038/s41593-023-01304-9.
- Willett F. R., Avansino D. T., Hochberg L. R., Henderson J. M., Shenoy K. V. (2021). High-performance brain-to-text communication via handwriting. *Nature* 593, 249–254. Data: Dryad doi:10.5061/dryad.wh70rxwmv (CC0).
- Willett F. R., et al. (2023). A high-performance speech neuroprosthesis. *Nature* 620, 1031–1036. doi:10.1038/s41586-023-06377-x. Data: Dryad doi:10.5061/dryad.x69p8czpq (CC0).
- Zhang M., Lévy J., et al. (2026). Accurate decoding of natural sentences from non-invasive brain recordings. arXiv:2608.18114.
- Zhang, Liu, Lu, Woolgar, Wang (2026). What are we actually decoding? Source attribution for non-invasive brain-to-language retrieval. arXiv:2605.24524.