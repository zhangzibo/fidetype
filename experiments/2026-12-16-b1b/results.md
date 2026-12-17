# B1b · Person-specific memory targets on Penn RAM FR1

**Outcome B.** The neural decoder ranked later-recalled words above chance on average. No person had a certified high-recall threshold. With zero flags on 7,200 words, the gate missed the 5% usefulness criterion. Its wrong-flag rate and precision are undefined. The safety screens passed vacuously wherever they required flags. This is no evidence that individual predictions are safe.

## What was frozen

The [plan and runner](plan.md) at `3a911dee` fixed the original B1 roles, decoder and controls. Training used the earlier sessions, calibration used order and certification lists from the penultimate session, and evaluation used the last session. Each G+ target was the person's order recall rate plus 0.10. The gate tested each person separately with δ = 0.10/30. The change from B1 therefore includes a multiplicity correction and smaller certification samples. It does not isolate the effect of the target alone.

Fit checked the private B1 gate's public projection and feature inventory. The [freeze manifest](results/manifest.json) was committed at `b6185b5a` before scoring. On 2026-12-16, the [scoring process](b1b.py) rechecked provenance and the frozen bundle before applying the models. The run used one CPU thread and the original derived cache. No raw files were needed. These last sessions were previously evaluated in [B1](../2026-11-24-b1-memory-state-gate/results.md). This is a reanalysis. The private historical feature inventory has no independent Git pin.

## Primary result

Intervals below use paired resampling of people, with 10,000 draws, seed 0 and the 2.5th and 97.5th percentiles. AUC is the mean of within-person raw-logit AUCs. The full-group SD was 0.0767 and the two-sided one-sample test against 0.5 gave p = 0.000011. All 30 AUCs were defined, so V1 passed.

| Group | People | Words | AUC (95% interval) | G+ flags (95% rate interval) | One-sided 95% upper on flag rate |
|---|---:|---:|---|---|---:|
| Full | 30 | 7,200 | 0.5743 (0.5472–0.6008) | 0 (0–0%) | 0.0416% |
| Matched for N6 | 26 | 6,276 | 0.5654 (0.5372–0.5922) | 0 (0–0%) | 0.0477% |

The last column gives descriptive Clopper–Pearson bounds on word counts. Words within a list or person are dependent. Every person was classified as uncertified. All 10,000 resamples in each group lacked flags, so no precision, wrong-rate, flag-weighted or equal-person excess interval exists. The zero-width flag-rate intervals reflect the observed cohort alone.

## Controls

- **N1** permuted labels within sessions. **N6** exchanged labels across people within original order-rate strata and role, with no self-donors. The training-slot constraint excluded strata containing four people (924 test words) from N6 only. Neither control certified any G+ threshold in any of 20 refits each, below the limit of four seeds. Neither produced a flag. Across seeds, mean AUC ranged from 0.4805 to 0.5241 for N1 and 0.4850 to 0.5143 for N6. Compare N6 with the matched row above. Its intervals condition on the donor assignments. Seeds are repeated controls on the same cohort.
- **N2** reversed epochs and **N3a** randomized phase. Mean AUCs were 0.5743 and 0.5559. Mean within-person score correlations with real scores were approximately 1.000 and 0.672. Complete G+ agreement follows from universal abstention.
- **N3b** session-spectrum noise, **N4** shuffled scores and **N5** constant scores had mean AUCs of 0.5131, 0.5113 and 0.5000. All had zero G+ flags on both supports. N3b meets the flag-rate and upper-bound limits. Its ratio to real flag rate and N4 precision are undefined.
- **Behaviour qualifier applies.** B0 certified for two people and flagged 84/7,200 words (1.17%, interval 0–3.31%). Of these flags 38 were wrong (45.24%, interval 39.39–66.67%, 1,228 zero-flag draws omitted). B0 reached mean AUC 0.5763. This meets the registered comparison against zero neural flags. It cannot establish that behaviour accounts for all neural information. B0+N and pre-stimulus P0 reached 0.5826 and 0.5201, both with zero G+ flags.

## Secondary outcomes and limits

G− flagged predicted forgetting on 115/7,200 words (1.60%, interval 0–4.97%). Thirteen flags were wrong (11.30%). Only one person contributed these flags. All defined resamples therefore had the same wrong rate and 3,595 resamples were undefined. OFFER covered the observed label on 89.72% of words and gave a singleton on 58.74%.

The [aggregate report](results/summary.json) contains both directions, bootstrap omissions, count bounds, matched comparisons and individual seed aggregates. No result here establishes stability across future sessions, everyday memory benefit or a basis for intervention. The original B1 outcome C stands.
