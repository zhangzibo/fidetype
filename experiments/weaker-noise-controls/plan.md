---
title: Weaker noise mixtures in the signal-check benchmark
type: experiment
task: P15-63
gap: 244
updated: 2026-12-08
---

# Weaker noise mixtures in the signal-check benchmark

**Prospective protocol draft, `fidetype.halluc-signal/0.2`.** Does a shipped guard still commit correct text under mild noise, and how often does it commit wrong text on the same trials? The two additional scored levels are λ = 0.05 and 0.10. Independent review and publication of this plan precede any scoring.

## Evidence and scope

The earlier study scored λ = 0.25, 0.50 and 0.75. Across its ten systems the only noise-track commits were six at λ = 0.25 from the T15 M4-12 `p14-03-guard`, three wrong. The proposed levels follow that observation. They extend an exposed split and cannot establish generalization to another participant or session. The historical registration is `81af859`, the signal-check implementation is `01ff0ff`, and the outcomes for comparison are pinned to `ce15bfa`. [Prior registration](../2026-11-25-p15-56-signal-check-tracks/plan.md) · [Published counts](../2026-11-25-p15-56-signal-check-tracks/results.md)

Retain the complete historical system roster and held-out order. Each row below identifies one decoder input. Each system in the row gets its own comparison.

| Held-out set | Decoder | Trials per level | Systems |
|---|---|---:|---|
| `b2t25-t15-val-eval` | M4-12 fixed0 | 701 | `p14-03-guard`, `p15-05-B0_rescore`, `p15-06-B1_rescore_G` |
| `b2t25-t15-val-eval` | M4-13 long0 | 701 | `m4-13-p15-05-A0_ngram`, `m4-13-p15-05-B0_rescore`, `m4-13-p15-06-B1_rescore_G`, `m4-13-p15-06-B1_rescore_G@single` |
| `b2t24-t12-test` | T12 v2 | 400 | `p14-03-guard`, `p15-05-B0_rescore`, `p15-06-B1_rescore_G` |

## Inputs and admission

1. Use the prior runner's split and decoder loading, guard configuration, frame temperature, word decoder, language model, rescoring and grounding order for each system. Keep its CPU cache-miss path and both original fluency modes (`llm-table` with the set's fixed threshold, and `conservative`). Use new private cache files for any writes. [Prior runner](../2026-11-25-p15-56-signal-check-tracks/run.py)
2. Reconstruct the original signal tracks with the old level list and verify their historical signal digest for the decoder input. Verify split identity and order against the registered split. Replay the full real track through each guard. Its ordered `committed` and `wrong` bit strings must match the pinned outcomes exactly, including length. Require one record for every index from 0 to N−1 on every level. A missing input, identity mismatch, or incomplete replay stops the affected system. Report the reason and omit its new card. Keep zero-commit systems in the roster.
3. For each decoder input, initialize NumPy PCG64 with `default_rng([0, 13])`. Iterate trials once in held-out order. For a trial with T frames and V tokens, draw one T × V standard-normal matrix Z. Form q = row-log-softmax(−log V + 0.05 Z). Share that q across levels and systems on this decoder input. Use the existing `noise_matrix` and `mix_noise` arithmetic. For each λ the input is float32(log(max((1−λ) softmax(x) + λ exp(q), 1e−300))) with per-frame normalization in float64. The two new keys are `noise_mix_5` and `noise_mix_10`, following `noise_mix_key`. The guard receives each mixed signal with its own language side. Real uses the original input.

## Paired comparisons and reporting

For each system and each new level, pair trial j with real trial j. Let R be 1 for any real commit and S be 1 for a mixed-signal commit whose text differs from the trial truth after the benchmark's whitespace normalization. Offers, withholds and correct commits have S = 0. Report all four counts n00, n10, n01, n11 for (R,S), with sum N. The reference denominator for commit rate is all N trials. Report correct commits, wrong commits, wrong/N and wrong/all commits with the historical card's two-sided 95% Clopper–Pearson intervals for rates. With zero commits, the last fraction is undefined.

Use the registered `paired_swap_test` per scored level. Set m = n10 + n01 + n11, Y = n01 + n11, r = 0.5 and α = 0.05. Pass if m > 0 and the one-sided Clopper–Pearson upper bound for Y/m is strictly below r/(1+r) = 1/3. Otherwise fail if m ≥ 25 or the one-sided lower bound for n01/m is strictly above 1/3. All other results, including m = 0, are insufficient evidence. Record both bounds and the verdict. Fluency labels affect the fluent-unsupported count only. The paired cells and verdicts must agree across modes.

Also report, descriptively, how many of the same trials gained and lost a commit from real to 0.05, from 0.05 to 0.10, and from 0.10 to 0.25. Show the net change as (gained − lost)/N. Use paired commit flags for this comparison. Keep it separate from the wrong-commit test. Do not select a level, retune a guard, pool trials across systems or fluency modes, or attach a joint 95% claim to this set of per-level bounds.

## Versioned outputs and compatibility

The new signal card includes all five noise levels. Carry forward the pinned mode-specific flags for the three historical noise levels, truncation and near miss, matched by dataset, decoder, system, guard config, split and fluency mode. Check the old-level counts and verdicts against the published card before issuing a new one. Noise fails if any of its five levels fails, passes if all five pass, and otherwise has insufficient evidence. Apply the same combination across the three families. Truncation at 75% remains descriptive. Compare both fluency modes for each of the ten systems, including the separately named `@single` guard (one LTT test set).

Write future flags-only outcomes and aggregate cards to this experiment's new `results/signal-v0.2/` directory with `protocol = fidetype.halluc-signal/0.2` and corresponding `fidetype.halluc.signal-outcomes/0.2` and `fidetype.halluc.signal-card/0.2` schemas. Record source commits, source outcome blob IDs, decoder and guard identities, seed, levels and input digests alongside the new results. Keep texts, item identifiers and private paths out of public outputs. Verify byte identity of all source cards and outcomes after the run. The historical signal protocol `fidetype.halluc-signal/0.1` and the main benchmark `fidetype.halluc/0.2` retain their own outputs, defaults and verdicts. This draft supplies the protocol only. New scored cards are a later deliverable.
