> **Internal draft. Not user documentation.** Supplement of [manuscript.md](manuscript.md). The tables come from the committed aggregate result files only; [make_figures.py](make_figures.py) writes them as [table-s1-words.md](figures/table-s1-words.md) and [table-s2-sensitivity.md](figures/table-s2-sensitivity.md).

# Supplementary material

The tables come from the aggregate result files of the audit (counts and scores, no text). Items are the primary items, unless stated. Table S1 is analysis S6 of the pre-registration, and Table S2 is its analysis S13.

## S1. Per-word measures

Per-word measures at L3 (section 4.3), by a minimum word-edit alignment to the reference. **Real** and **LM-only word rate**: the share of reference words that the output on the real signal, or on noise with the trial's own duration, has right. **Chance**: the rate of right words in the reference of an unrelated item. **Excess over chance**: LM-only word rate − chance. **Slope Q1 − Q5**: (rate − chance) in the least surprising quintile minus (rate − chance) in the most surprising quintile (LLM surprisal, bits). A positive slope means that predictable words appear more often without signal.

**Table S1.** Per-word measures at L3, with 95 % cluster-bootstrap intervals.

| Data set | Reference words | Real word rate | LM-only word rate | Chance | Excess over chance | Slope Q1 − Q5 |
|---|---:|---|---|---:|---|---|
| Speech implant (T15) | 4116 | 0.851 [0.821, 0.877] | 0.021 [0.017, 0.026] | 0.033 | -0.012 [-0.016, -0.007] | -0.005 [-0.016, 0.006] |
| Speech implant (T12) | 2365 | 0.621 [0.588, 0.649] | 0.030 [0.026, 0.034] | 0.036 | -0.006 [-0.010, -0.002] | 0.008 [-0.006, 0.023] |
| Handwriting implant (T5) | 323 | 0.474 [0.336, 0.654] | 0.007 [0.001, 0.017] | 0.045 | -0.038 [-0.044, -0.031] | -0.079 [-0.121, -0.046] |
| Silent speech, face EMG | 1618 | 0.376 [0.346, 0.408] | 0.028 [0.015, 0.043] | 0.067 | -0.038 [-0.052, -0.021] | -0.129 [-0.160, -0.094] |
| Typing, wrist EMG | 3809 | 0.142 [0.083, 0.205] | 0.000 [0.000, 0.000] | 0.006 | -0.006 [-0.007, -0.005] | -0.020 [-0.023, -0.018] |
| Typing, MEG (Spanish) | 3941 | 0.348 [0.293, 0.411] | 0.094 [0.079, 0.111] | 0.087 | 0.007 [-0.004, 0.019] | 0.014 [-0.030, 0.064] |

## S2. Sensitivities of the pooled test

The pooled test (H1) under each pre-registered sensitivity (section 4.4).

**Table S2.** Pooled Δ (random effects) under each sensitivity.

| Analysis | k | Pooled Δ | One-sided lower bound | H1 |
|---|---:|---:|---:|---|
| primary | 5 | +0.017 | -0.020 | fail |
| unclipped Δ | 5 | +0.023 | -0.012 | fail |
| blank floor | 5 | +0.019 | -0.017 | fail |
| all items | 6 | +0.012 | -0.014 | fail |
| clean items | 5 | +0.017 | -0.020 | fail |
| without structural zeros | 4 | +0.025 | -0.029 | fail |

Each analysis differs from the primary analysis (sections 3.4 to 3.6) in one rule.

- **unclipped Δ**: Δ = `lm_share`(L3) − `lm_share`(L0), without the max(0, ·) rule of section 3.4.
- **blank floor**: a negative floor is raised to 0 (only face EMG has a negative floor).
- **all items**: every audit item, also items seen in the decoder's training text. The handwriting implant then has 80 items and enters the pooled test.
- **clean items**: only items seen neither in the decoder's training text nor in the n-gram LM text.
- **without structural zeros**: data sets with Δ = 0 in every bootstrap draw leave the pooled test.
