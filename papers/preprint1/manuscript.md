> **Internal draft. Not user documentation.** Results are filled from the committed audit files only: the aggregate JSON files in [results/](../../experiments/2026-12-13-preprint1-lm-share-audit/results/) and the tables and figures that [make_figures.py](make_figures.py) makes from them. Fig. 1 is a schematic from [make_fig1.py](figures/make_fig1.py). Tables S1 and S2 are in [supplement.md](supplement.md). No number comes from per-item rows. The Discussion is a draft.

# How much of a brain-to-text score needs no signal? A no-brain audit of six decoders

*Draft v0, 2026-12-17. Pre-registration: [prereg.md](../../experiments/2026-12-13-preprint1-lm-share-audit/prereg.md) (frozen 2026-12-17, commit `11777ba7`; amendment A1 in [amendments.md](../../experiments/2026-12-13-preprint1-lm-share-audit/amendments.md)).*

## Abstract

Brain- and body-to-text decoders now pass their output through language models (LMs). An LM can write fluent text that a character or word score rewards, even when the signal carries little. Published decoders rarely report how much of their score remains when the signal is removed. Here we apply one pre-registered protocol to six decoders across five signal types: two speech implants, a handwriting implant, facial electromyography (EMG), wrist EMG and magnetoencephalography (MEG) typing. We replace the signal with zeros or with noise, once at the trial's own duration and once at another trial's duration. Then we measure the share of the character-accuracy score above chance that remains, at four LM levels from none to an LLM rescorer. The pre-registered pooled test did not show that the LM stages raise this share: the pooled change Δ was +0.017 (one-sided 95 % lower bound −0.020; two-sided interval −0.031 to 0.064; five data sets), and only MEG typing passed its own test (Δ +0.065, Holm p = 0.027). With the LLM rescorer, a material share remained without signal on two data sets, facial EMG (0.448) and the T12 speech implant (0.132); on facial EMG the share was the same without any LM (0.452) and came mostly from the trial duration. Without signal, the output had the right word for 0.000 to 0.094 of reference words, and on no data set was this rate above the rate for an unrelated sentence. We release the audit as an open tool, `fidetype audit no-brain`, so any decoder can report this share next to its score.

## 1. Introduction

Text decoders for brain and body signals report a character error rate (CER) or a word error rate (WER). Most current systems add an LM stage: an n-gram LM in the beam search, an LLM that rescores the n-best list, or both (Willett et al. 2023; Card et al. 2024; Banville et al. 2026). The LM makes the output fluent. It also gives a part of the score that does not depend on the signal. A decoder that writes a common sentence of the right length gets some characters right by chance.

Earlier work measured this in parts. Jayalath and Parker Jones (2026) showed that a timing cue alone gives most of the score of a perceived-speech MEG decoder. Careil et al. (2026) trained on Gaussian noise and got a BLEU-1 of 0.185 against 0.247 with real fMRI. Gorenshtein et al. (2026) split the score of an EEG P300 speller into a prior part and a signal part, across 25 LM priors. Each of these covers one decoder and one signal type. No work we know measures, with **one protocol across signal types**: (1) the share of the score that needs no signal, (2) how it changes with LM strength, (3) which words carry it, and (4) how much of it is a duration cue.

We ask two questions. First, do the LM stages raise the share of the score that needs no signal (H1, pooled; H2, per decoder)? Second, where a material share needs no signal, where does it come from: the LM, the decoder's own prior, the duration of the trial, or chance letters?

## 2. Related work

Table 1 lists the published controls of related decoders. Each control covers one decoder and one signal type. None crosses a signal-free input with LM levels.

**Table 1.** Published controls for the LM stage or for output without signal, per work. Numbers as the sources give them.

| Work | Signal and task | What it reports | Separates the share that needs no signal? |
|---|---|---|---|
| Brain2Qwerty v1 (Lévy et al. 2026) | MEG, typing | LM ablation on real input: CER 0.67 → 0.36 → 0.29 (convolution → + transformer → + LM; Fig. 2) | No |
| Jayalath and Parker Jones (2026), control of Brain2Qwerty v1 | MEG, typing (re-run by another lab) | Synthetic input with the same aligned windows and no brain data: 6.8 % balanced character accuracy against 34.9 % with real MEG (test); chance 3.45 % (App. A.7) | Timing part only; no LM levels |
| Jayalath and Parker Jones (2026) | MEG, perceived speech | Synthetic no-brain input 22.0 % against real MEG 22.3 % balanced word accuracy (Fig. 1b). WER with the LM: noise 97.1 %, shuffled MEG 88.3 %, real MEG 36.6 % (Table 2b) | Timing part, one decoder; no LM levels |
| Brain2Qwerty v2 (Zhang et al. 2026) | MEG, typing | The LLM reads only the encoder's text, without MEG tokens: CER 0.38, WER 0.49, worse than the full model (Fig. S4). With a weak signal, the LLM writes fluent but wrong sentences | No: the encoder text still carries the signal |
| Universal Brain Model (Banville et al. 2026) | MEG, typing, oracle key times | Median character accuracy 0.71 against 0.63 for Brain2Qwerty v1 in the same pipeline, both with Llama-3.2-3B beam search (p. 9; App. A.6) | Not reported |
| Brain Perception Decoder (Careil et al. 2026) | fMRI, perceived movies | A decoder trained and tested on Gaussian noise: BLEU-1 0.185 against 0.247 for the real decoder; retrieval at chance, 0.501 (App. K) | Partly: one decoder, no LM levels |
| Card et al. (2026), home use | intracortical, attempted speech | n-gram beam search with LLM rescoring, in daily use for nearly two years | Not reported |
| This work | five signal types, six decoders | zeroed, noise and lengthswap inputs through each decoder at four LM levels | Yes: `lm_share`, prior part P, duration part D, and Δ over LM levels |

The closest work is Gorenshtein et al. (2026). It measures a prior share in a P300 speller and finds no link between the prior share and the LM size. We borrow its per-word measures (phantom agreement, prior overturn). We add signal-free nulls, a duration split and sequence decoders.

## 3. Methods

Fig. 1 ([fig1-method.png](figures/fig1-method.png)) shows the audit. All rules below were frozen before any audit item was read. Section 14 of the pre-registration lists each rule that changed after the dev data were seen, and the direction of each change.

### 3.1 Decoders and data

**Table 2.** Data sets and decoders. Audit items before the exposure filter of section 3.6.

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

**Table 3.** LM tiers.

| Tier | Meaning |
|---|---|
| L0 | no external LM: greedy readout, or a lexicon beam with LM weight 0 |
| L1 | character n-gram LM in the beam (speech implants: the packaged phoneme-to-word LM) |
| L2 | word trigram (speech implants only) |
| L3 | Qwen2.5-1.5B rescoring of the n-best list of the tier below |

Each L3 weight was chosen on dev items before the freeze (prereg §3c). L3 runs at that weight even where it is worse than L1 on dev.

### 3.3 Conditions

**Table 4.** Input conditions. The null conditions are zeroed, noise and lengthswap.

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

**Table 5.** Measures.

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

We resample clusters (session or participant; two-way participant × sentence for MEG) with 10,000 bootstrap draws. H2: a one-sided test of Δ > 0 per data set, Holm-adjusted over the family. H1: the random-effects mean of Δ (DerSimonian–Laird τ², Hartung–Knapp–Sidik–Jonkman interval), with a one-sided 95 % lower bound above 0. A data set with fewer than 50 primary items leaves the pooled test and is reported alone. The readings of each outcome were fixed in advance (prereg §9; Table 6).

**Table 6.** Pre-registered readings of the outcomes.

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

Table 7 ([table7-main.md](figures/table7-main.md)) gives the main result. Items are the primary items. Intervals of `lm_share` are fixed-floor 95 % intervals (section 3.5). Δ intervals are two-sided 95 % cluster-bootstrap intervals.

**Table 7.** Share of the score that needs no signal, without an LM (L0) and with the LLM rescorer (L3), and the change Δ.

| Data set | Items | Clusters | Accuracy L0 → L3 | Floor | lm_share L0 [95 % CI] | lm_share L3 [95 % CI] | Δ [95 % CI] | Holm p | H2 |
|---|---:|---:|---|---:|---|---|---|---:|---|
| Speech implant (T15) | 617 | 41 | 0.766 → 0.899 | 0.090 | 0.068 [0.021, 0.106] | 0.055 [0.021, 0.084] | -0.014 [-0.025, 0.003] | 1.000 | fail |
| Speech implant (T12) | 396 | 10 | 0.615 → 0.727 | 0.088 | 0.062 [0.025, 0.146] | 0.132 [0.109, 0.191] | +0.070 [-0.008, 0.128] | 0.156 | fail |
| Handwriting implant (T5) | 40 | 10 | 0.647 → 0.748 | 0.005 | 0.095 [0.055, 0.153] | 0.075 [0.057, 0.092] | left out: fewer than 50 items | — | — |
| Silent speech, face EMG | 97 | 7 | 0.539 → 0.594 | -0.129 | 0.452 [0.359, 0.526] | 0.448 [0.400, 0.488] | -0.004 [-0.043, 0.044] | 1.000 | fail |
| Typing, wrist EMG | 953 | 16 | 0.444 → 0.456 | 0.079 | -0.218 [-0.271, -0.182] | -0.192 [-0.251, -0.156] | 0.000 [0.000, 0.000] | 1.000 | fail |
| Typing, MEG (Spanish) | 637 | 19 | 0.494 → 0.552 | 0.212 | 0.058 [0.033, 0.115] | 0.123 [0.095, 0.177] | +0.065 [0.016, 0.096] | 0.027 | pass |

Pooled Δ (random effects, k = 5): +0.017, one-sided 95 % lower bound -0.020, two-sided [-0.031, 0.064], τ² = 0.0008. H1: fail. Material share (L3 fixed-floor lower bound above 0.10): Silent speech, face EMG; Speech implant (T12).

**H1.** Five data sets enter the pooled test. The handwriting implant has 40 primary items, so it leaves the pooled test (section 3.5). The pooled Δ is +0.017. Its one-sided 95 % lower bound is −0.020, and its two-sided interval is −0.031 to 0.064 (τ² = 0.0008). The lower bound is not above 0, so **H1 is not shown**. The two-sided interval includes 0, so the "LM stages lower the share" reading does not apply either.

**H2.** One data set passes: MEG typing (Spanish), with Δ = +0.065 (95 % CI 0.016 to 0.096; Holm p = 0.027). This data set is fresh for the audit question, so this is a confirmatory result for one data set. The speech implant T12 has the largest point estimate, Δ = +0.070 (95 % CI −0.008 to 0.128), but its Holm p is 0.156, so it fails. The speech implant T15 (Δ = −0.014) and face EMG (Δ = −0.004) fail with intervals that include 0. Wrist EMG has Δ = 0.000 in every bootstrap draw. Its null outputs score below the floor at L0 and at L3, so both shares are negative and the rule of section 3.4 sets Δ to 0 (a structural zero). The handwriting implant, reported alone, has Δ = −0.020 (95 % CI −0.061 to 0.002). With 10 clusters, its one-sided bound is biased toward 0 (section 6).

**The n-gram and LLM steps.** The pre-registration splits Δ into the n-gram step (L0 to the tier that the LLM rescores: L2 for the speech implants, L1 for the others) and the LLM step (that tier to L3). On every data set the LLM step is small: −0.003 (95 % CI −0.005 to −0.001) for T15, +0.001 (−0.003 to 0.003) for T12, −0.002 (−0.002 to 0.000) for the handwriting implant, −0.002 (−0.003 to 0.000) for face EMG, 0.000 for wrist EMG, and +0.007 (−0.002 to 0.029) for MEG typing. The n-gram step carries the MEG Δ (+0.058, 95 % CI 0.005 to 0.087) and the T12 Δ (+0.069, −0.009 to 0.130). On MEG typing, the step from L0 to L1 also changes greedy readout to beam search. So this Δ is the effect of the LM stage as shipped, not of the LM weights alone.

**Pre-registered reading.** H1 fails, and two data sets have an L3 `lm_share` with a fixed-floor lower bound above 0.10: face EMG (0.448, 95 % CI 0.400 to 0.488) and the speech implant T12 (0.132, 95 % CI 0.109 to 0.191). The reading is therefore: **H1 not shown; a material share needs no signal on face EMG and on T12.** This reading makes no claim of an LM effect. Sections 4.2 and 4.3 report where these shares come from. MEG typing is near the line (L3 `lm_share` 0.123, lower bound 0.095) but is not above it.

Fig. 2 ([fig2-share-by-tier.png](figures/fig2-share-by-tier.png)) shows `lm_share` at each LM tier, one panel per data set, with fixed-floor 95 % intervals and the 0.10 line. The share is flat over the tiers on T15, the handwriting implant, face EMG and wrist EMG. It rises from L0 to L1 on T12 and on MEG typing, and stays flat from L1 to L3.

### 4.2 Where the share comes from: prior and duration

Fig. 3 ([fig3-prior-and-duration.png](figures/fig3-prior-and-duration.png)) and Table 8 show the prior share P and the duration share D at L0 and at L3, with 95 % intervals (floor resampled with the items). These are descriptive.

**Table 8.** Prior share P and duration share D at L0 and at L3 (95 % intervals).

| Data set | P at L0 | D at L0 | P at L3 | D at L3 |
|---|---|---|---|---|
| Speech implant (T15) | 0.024 [-0.026, 0.066] | 0.044 [0.031, 0.058] | 0.027 [-0.014, 0.063] | 0.028 [0.019, 0.038] |
| Speech implant (T12) | -0.086 [-0.116, -0.061] | 0.147 [0.102, 0.195] | 0.015 [-0.008, 0.036] | 0.117 [0.086, 0.149] |
| Handwriting implant (T5) | 0.081 [-0.212, 0.308] | 0.014 [0.001, 0.030] | 0.066 [-0.182, 0.282] | 0.009 [0.001, 0.018] |
| Silent speech, face EMG | 0.042 [-0.132, 0.218] | 0.410 [0.264, 0.565] | 0.048 [-0.093, 0.197] | 0.399 [0.259, 0.541] |
| Typing, wrist EMG | -0.218 [-0.267, -0.182] | 0.000 [0.000, 0.000] | -0.211 [-0.269, -0.171] | 0.000 [0.000, 0.000] |
| Typing, MEG (Spanish) | -0.020 [-0.062, 0.020] | 0.078 [-0.031, 0.200] | 0.052 [0.023, 0.082] | 0.071 [-0.020, 0.176] |

**Face EMG.** The share is already 0.452 at L0, where no external LM is used. It does not change with the LM tiers (0.448 at L3). Most of it is a duration part: D = 0.410 at L0 and 0.399 at L3, and the P intervals include 0 at both tiers. Noise with the trial's own duration scores much higher than the same noise with another trial's duration. So this share comes from the decoder: its output length follows the input length, and character accuracy rewards a right length. It does not come from an external LM. The floor of this data set is below 0 (−0.129): an unrelated sentence scores below a blank output. A positive share is therefore easier to reach here (section 4.4).

**Speech implant T12.** At L3 the share is 0.132. The duration part is D = 0.117, and the P interval includes 0 (0.015, 95 % CI −0.008 to 0.036). So at L3 most of the share comes from the trial length. At L0 the share is lower (0.062), with a negative P (−0.086) and a larger D (0.147). The LM stages raise P to about 0 and lower D a little. The change of the whole share from L0 to L3 (Δ = +0.070) is not shown by the Holm test (section 4.1). Part of the L3 share is therefore already present at L0, and belongs to the decoder. The present data do not show that the rest comes from the LM stages.

**Other data sets.** On MEG typing, P rises from −0.020 at L0 to 0.052 at L3 (95 % CI 0.023 to 0.082), and D stays near 0.07 with intervals that include 0. On wrist EMG, P is negative at both tiers and D is 0.000, because noise of any duration gives the same null output. The pre-registered "duration shortcut only" reading needs every P interval to include 0. The P intervals of wrist EMG (both tiers) and of MEG typing (L3) exclude 0, so this reading does not apply to the family.

### 4.3 Which words appear without signal

Table S1 (supplement) gives the per-word measures at L3 for the primary items. "Chance" is the rate of right words in an unrelated reference. The slope is (rate − chance) in the least surprising quintile minus (rate − chance) in the most surprising quintile. A positive slope means that predictable words appear more often without signal.

Without signal, the L3 output has the right word for 0.000 (wrist EMG) to 0.094 (MEG typing) of reference words. On five data sets this rate is below chance, and the excess interval is below 0. On MEG typing the excess is +0.007, and its interval (−0.004 to 0.019) includes 0. So on no data set do the LM stages write right words without signal more often than an unrelated sentence does. The two material shares of section 4.1 (face EMG, T12) do not come from right words: their excess over chance is −0.038 and −0.006.

Fig. 4 ([fig4-words-by-surprisal.png](figures/fig4-words-by-surprisal.png)) shows the excess over chance per surprisal quintile, at L0 and at L3. No L3 slope interval is above 0. The intervals of T12, T15 and MEG typing include 0. The intervals of the handwriting implant, face EMG and wrist EMG are below 0: on these data sets the least surprising words are the furthest below chance. By the pre-registered rule, the "predictable words" reading does not hold on any data set.

### 4.4 Sensitivities

Table S2 (supplement) gives the pooled test under each pre-registered sensitivity. H1 fails under every sensitivity. "All items" adds the handwriting implant (80 items), so k = 6. Without the clipping rule, wrist EMG gets Δ = +0.026 (95 % CI 0.014 to 0.033) and would pass H2 (Holm p = 0.004). Its LM-only word rate is 0.000 at L3. This is the artefact that the clipping rule was made to remove (section 3.4): the negative share of a below-floor null output moves toward 0 when the LM improves the real output. MEG typing passes H2 in this sensitivity as well (Holm p = 0.022). The blank floor raises the negative face EMG floor to 0 and moves its Δ from −0.004 to +0.007 (95 % CI −0.042 to 0.071). The material-share list (face EMG, T12) is the same in every sensitivity.

## 5. Discussion

*Draft. To be reviewed before release.*

**Main result.** Across five decoders, the pre-registered test did not show that the LM stages raise the share of the score that needs no signal. The pooled interval (−0.031 to 0.064) includes 0 and also includes small positive effects. This is not evidence that the effect is zero. At this family size the test has low power for small effects (pre-registration, section 8). One data set, MEG typing, passed its own test. There the change came with the n-gram stage, which also changes greedy readout to beam search, and not with the LLM step. We do not generalise this single pass to other decoders.

**A material share without signal is mostly a duration effect here.** Two decoders keep a material share of their score without signal. On face EMG this share (about 0.45) is present without any LM and comes mostly from the trial duration. On T12 most of the L3 share (0.132) is also a duration part. On no data set did the output without signal contain right words above chance. The open LMs we test did not write the reference text. On these data sets, the signal-free score came mainly from the output length, not from right words.

**Fixed points.** These points do not depend on the outcome:

- A character score above chance is not evidence of signal. A decoder report should show its score next to the score of the same pipeline on signal-free input.
- Δ measures the LM stage as shipped: search, length bonus and LM together. It does not isolate the LM weights.
- L0 is not "no prior". Every decoder learned a prior in training. A share at L0 is the decoder's own. The face EMG result shows this: its share is the same with and without an external LM.

**Practical advice (draft).** A decoder report can add two numbers at low cost: the score on noise with the trial's own duration, and the score on noise with another trial's duration. Their difference shows how much of the score the trial length alone gives. Character accuracy is sensitive to this. The rate of right words without signal was at or below chance on every data set here.

**Scope.** Each implant data set has one person. Four data sets were used before and are descriptive. The LLMs have at most 1.5B parameters. Larger LLMs may behave differently (section 6).

## 6. Limitations

**Table 9.** Limitations and their effect on the results.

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

The audit tool, the adapters and the frozen harness are open (Apache-2.0) in the Fidetype repository. The committed results hold counts and scores only, never text, signals or weights. Every result figure and table is made by [make_figures.py](make_figures.py) from those files. The data sets are public under their own licences.

## References

- Banville H., d'Ascoli S., Dahan S., et al. (2026). Universal Brain Model: a unified architecture to scale with human brain activity. Meta FAIR preprint, December 2026. https://github.com/facebookresearch/universal-brain (paper/universal_brain_model.pdf).
- Card N. S., et al. (2024). An accurate and rapidly calibrating speech neuroprosthesis. *N. Engl. J. Med.* 391(7), 609–618. doi:10.1056/NEJMoa2314132. Data: Brain-to-Text '25, Dryad doi:10.5061/dryad.dncjsxm85 (CC0).
- Card N. S., Singer-Clark T., et al. (2026). Long-term independent use of an intracortical brain–computer interface for speech and cursor control. *Nat. Med.* 32(7), 2504–2510. doi:10.1038/s41591-026-04414-6.
- Careil M., Raugel J., et al. (2026). Brain Perception Decoder: reconstructing long-form videos, sounds and language from fMRI. Meta FAIR, unpublished manuscript. https://github.com/facebookresearch/brain-perception-decoder (paper/brain_perception_decoder.pdf).
- DerSimonian R., Laird N. (1986). Meta-analysis in clinical trials. *Control. Clin. Trials* 7, 177–188.
- Gaddy D., Klein D. (2020). Digital voicing of silent speech. *Proc. EMNLP 2020*, 5521–5530. doi:10.18653/v1/2020.emnlp-main.445.
- Gorenshtein A., Omar M., et al. (2026). Quantifying large language model influence in brain computer interface communication for amyotrophic lateral sclerosis. medRxiv. doi:10.64898/2026.08.20.26360941.
- Hartung J., Knapp G. (2001). A refined method for the meta-analysis of controlled clinical trials with binary outcome. *Stat. Med.* 20, 3875–3889.
- Holm S. (1979). A simple sequentially rejective multiple test procedure. *Scand. J. Stat.* 6, 65–70.
- Jayalath D., Parker Jones O. (2026). Removing timing shortcuts improves non-invasive brain-to-text. arXiv:2609.40359.
- Jo H., Yang Y., et al. (2024). Are EEG-to-text models working? arXiv:2405.06459.
- Jo H., Yang Y., et al. (2026). Evaluating EEG-to-text models through noise-based performance analysis. *Sci. Rep.* 16, 350. doi:10.1038/s41598-025-29587-x.
- Lévy J., Zhang M., Pinet S., et al. (2026). Noninvasive decoding of typed sentences from human brain activity. *Nat. Neurosci.* 29(10), 2438–2444. doi:10.1038/s41593-026-02303-2.
- Qwen Team (2024). Qwen2.5 technical report. arXiv:2412.15115.
- Sivakumar V., Seely J., et al. (2024). emg2qwerty: a large dataset with baselines for touch typing using surface electromyography. *NeurIPS 2024 Datasets and Benchmarks*.
- Tang J., LeBel A., Jain S., Huth A. G. (2023). Semantic reconstruction of continuous language from non-invasive brain recordings. *Nat. Neurosci.* 26, 858–866. doi:10.1038/s41593-023-01304-9.
- Willett F. R., Avansino D. T., Hochberg L. R., Henderson J. M., Shenoy K. V. (2021). High-performance brain-to-text communication via handwriting. *Nature* 593, 249–254. Data: Dryad doi:10.5061/dryad.wh70rxwmv (CC0).
- Willett F. R., et al. (2023). A high-performance speech neuroprosthesis. *Nature* 620, 1031–1036. doi:10.1038/s41586-023-06377-x. Data: Dryad doi:10.5061/dryad.x69p8czpq (CC0).
- Zhang M., Lévy J., et al. (2026). Accurate decoding of natural sentences from non-invasive brain recordings. arXiv:2608.18114. doi:10.48550/arXiv.2608.18114.
- Zhang, Liu, Lu, Woolgar, Wang (2026). What are we actually decoding? Source attribution for non-invasive brain-to-language retrieval. arXiv:2605.24524.