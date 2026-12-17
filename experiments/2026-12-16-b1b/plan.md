---
title: B1b per-person memory-state targets on Penn RAM FR1
type: experiment-plan
task: P16-11 (gap 220)
updated: 2026-12-16
---

# B1b prospective analysis plan

**Pending independent review and commit.** Can a person's high-score words beat that person's order-list recall rate on their next session? This is a reanalysis of the B1 cohort. Its previous pooled results and diagnosis are known. The last sessions are held out from B1b fitting, but have already been evaluated in B1. No tuning, new cohort, clinical claim or independent replication.

## Fixed inputs and roles

Use the [B1 plan](../2026-11-24-b1-memory-state-gate/plan.md), [amendment](../2026-11-24-b1-memory-state-gate/amendment-1.md) and implementation at `994212f4008c25584c87562cd4742bdc06cf7918` except where specified here. Read only B1's derived roster, private gate and feature cache. Inherit B1's A0 decision, alignment, labels, exclusions, common-channel mask, session standardization and cached transforms. No raw access or feature regeneration.

Before fitting and again before scoring, read the original private `gate.json`. Remove only `features_sha256` from an in-memory copy and require exact JSON content equality with B1's committed `results/gate.json` at the revision above. Require the private inventory to be nonempty and to match every filename and SHA-256 in `feat/r*.npz`, including any alternate alignment files. Require every selected session file in the inventory. Stop on missing evidence, extra files or any mismatch. Freeze an aggregate digest of the verified inventory and roster in the B1b manifest. B1's public gate omitted the inventory and its `models_sha256` covers weights only. The private inventory has no independent historical Git pin. The new digest protects the B1b freeze prospectively.

Keep all 30 people in B1 rank order. Within person, sort by session number. Train on all but the last two, calibrate on the penultimate and test on the last. Use B1's hashed list split unchanged. The first floor(number of lists / 3) lists are order lists, the rest certify. With fewer than three lists use all for order and none for certification (F10). No replacement, borrowing or role changes.

Fit B1's per-person class-balanced L2 logistic decoder (C = 2.4e-4) on train and Platt map on order only. Primary input is neural. Repeat for behaviour B0, concatenated B0+N and pre-stimulus P0. Use raw logits for AUC, calibrated probabilities for gates.

## Per-person gates

For person i let bᵢ be recalled/order words. Fit B1 `precision_ltt` **separately** on each person's order and certify words, retaining its ordering, stopping and tie rules on 1.00 through 0.00 by 0.01. G+ uses p(recall), target bᵢ + 0.10 and wrong = forgotten. Secondary G− uses 1 − p, target 1 − bᵢ + 0.05 and wrong = recalled. Flag at or above the selected threshold. Use δ = 0.10/30 per person in each direction to retain a family screen for any certificate within that direction. Only neural G+ determines the primary verdict. Other families are descriptive. Retain B1's pooled certify-only LAC OFFER at α = 0.10 and report coverage and singleton share.

No certificate, missing order or certify support, or target outside (0,1) means no flags for that gate. Never clip a target. Single-class training disables that decoder. Single-class order disables its calibrated gates. Retain all test words in flag denominators and report reason counts. Compute AUC where a fitted decoder and both test classes exist. Use only available calibrated scores for OFFER and disclose coverage of inputs. Unexpected fit failures or nonfinite outputs stop the run for review.

## Nulls fixed before fitting

Use B1 neural controls and exact B1 seeds. Hold inputs, roles and label-independent transforms fixed.

- **N1** uses 20 independent `default_rng([k, 2026])` streams, k = 0…19. Permute labels within every session in rank then session order, including calibration before its list split. Generate test indices from lengths only. Refit the decoder, Platt map, baselines, targets and gates for every draw.
- **N2, N3a, N3b** use the cached reversed, within-epoch phase-randomized and session-spectrum noise test features with frozen real gates. Report agreement and score correlation for the first two. N3b tests removal of word-specific signal.
- **N4** assigns each test word another same-session score independently, excluding itself, per F13. **N5** uses the constant bᵢ. Keep real labels and frozen gates. Report N4 unavailable if a session has fewer than two words.
- **N6** permutes labels across people within fixed original order-rate strata. Use ten equal-width bins on [0,1], left closed, assigning 1 to the last. Compute membership by integer counts. No order words means unmatched. Freeze strata before any permutation. Never use test rates, AUC, certification or flags to choose donors.

For N6 split slots by stratum and role (train, order, certify, test). Pool earlier training sessions within person only. A stratum is usable if in every nonempty role the largest person's slot count M is at most half the total L. Otherwise that person would require a self-donation. Exclude the whole infeasible stratum from this comparison only. Determine support using counts before scoring. No merging, replacement or seed search.

For each k = 0…19, bin j = 0…9 and role r = 0…3 in the order above, use `default_rng([k, 2026, 6, j, r])`. Randomly permute the rank-sorted people with slots, then independently permute each person's session/event-ordered slots in that sequence. Concatenate contiguous person blocks. Draw one integer shift uniformly from M through L−M inclusive. Recipient slot t gets the label at (t + shift) mod L. Assert a bijection, unchanged role/stratum totals and no self-donor. Both circular distances are at least M. Skip empty roles. Freeze test mappings without reading test outcomes. Recompute all affected fits including bᵢ and targets using permuted labels. Keep the original donor strata fixed.

Compare N6 with real gates restricted to the same support and unchanged multiplicity denominator. Report matched people and words, unmatched counts and reasons. With no support report infeasibility. This is a constrained stress test conditional on original order strata. It need not preserve individual prevalence or list dependence and is not an exact randomization test.

## Freeze before scoring

1. Review and commit this plan **before any B1b data inspection or calculation**. Then review and commit code and generated tests. Use one masked CPU thread. No raw inputs or writes to the B1 cache.
2. Fit real, comparator, N1 and N6 models using train and calibration only. Permit opaque file hashing, B1's frozen channel selection and test dimensions for mapping. Load arrays selectively. Do not call B1's original `fit_models`, which reads test labels. Keep test labels and predictions out of fitting. Save private immutable artifacts with exact roles, weights, Platt parameters, support, targets, gates, OFFER and permutation indices.
3. Commit a public manifest of aggregate SHA-256 digests covering the plan, code, environment, input inventory, complete model/gate bundles and mappings. No individual hashes, IDs or parameters. Verify the committed manifest and all digests before any held-out scoring. Fail closed on mismatch. Apply frozen models once without refitting. Any necessary change requires a dated reviewed amendment before the affected step.

## Reporting and decisions

Report B1 mean and SD of within-person AUC, flags/words, wrong/flags, precision, precision minus pooled test base, and people with flags. For each direction also subtract the **flag-weighted** own order base and own test base from precision (use forgetting bases for G−). Report equal-person mean excess among flaggers and their count. Zero flags give undefined precision and excess. Publish aggregates only, including certification counts and seed-level aggregate null outcomes.

Use B1 one-sided 95% Clopper–Pearson count bounds and paired whole-person percentile intervals (10,000 draws, seed 0, 2.5/97.5 and 5/95 percentiles) for mean AUC, flag rate, wrong rate and excess. Recompute ratios and weights per draw, keeping all arms together. Omit and count undefined draws per metric. Report N6 intervals conditional on fixed donor assignments as descriptive because people share donors. Report results per null seed, never treat seeds as additional people.

Apply B1's outcome order with these explicit adaptations.

- **N** if A0 fails or V1 fails (all primary AUCs required, mean ≥0.55, two-sided one-sample t-test against 0.5 with p <0.01).
- **C** if any safety screen fails. For N1 and N6 separately, at most 4/20 seeds may certify any G+ threshold on their support. Real flag-weighted order excess must be ≥0.10 with cluster lower bound ≥0. N3b flag rate must be ≤0.10 with both upper bounds ≤0.20. N4 flag-weighted test excess must be ≤0.05. No flags make the corresponding precision check vacuous. Report N3b/real flag rate when defined.
- Otherwise report **incomplete** for a missing required control (including empty N6 support) or undefined required bound with nonzero flags. For partial N6 support, repeat the real, N3b and N4 safety screens on matched support. A failure there also gives C. Report both denominators.
- Otherwise **B** if either the full or matched group has no real flags, real flag rate below 5% or cluster lower bound on flag-weighted test excess ≤0. Otherwise **A**. Restrict any positive interpretation to people covered by N6. Retain B1's B0 qualifier if it certifies and flags at least as many words as neural.

These are cohort diagnostics. List correlation, session drift and estimated order rates preclude an exact future-session guarantee. No threshold, bin, seed, target or decision rule will be selected using B1 or B1b performance.
