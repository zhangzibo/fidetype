# P15-08 · Matched percentages for E1 handwriting transfer

**Draft for review, 2026-12-26. Blocked.** No registration, data access, new result or permission to run.

The [roadmap](../../wiki/questions/roadmap-standard.md#p15-08-e1-cross-body-pretraining-on-willett-handwriting) and [F3 design](../../wiki/questions/north-star.md#f3-cross-body-language-model-e1) count training **sentences**. [E1a](../../experiments/2026-11-19-p15-08-e1-cross-body/plan.md) stopped at writing-time thresholds. Even 100 minutes gave 147 or 160 of 781 sentences, depending on seed. Only the full pools coincide. The [retrospective check](../../experiments/2026-11-19-p15-08-e1-cross-body/results/notes-2026-12-16-transfer-comparison.md) found spread wins at 3 and 100 minutes, both intervals crossing zero, zero primary wins in three budgets and no KT trunk. Interpolation cannot recover the missing fits.

## Proposed matched grid

Keep [E1a split and token rules](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py) at `10cfa34a`. After 33 exclusions, require 781 pool, 106 unused validation and 80 last-block test sentences across ten sessions (3,448 test characters). Preserve sorted session order and original trial order for evaluation. Independently verify identities, cuts and disjoint roles. Use only go-to-end writing bins at 100 Hz to avoid [tail overlap](../handwriting_track/boundaries.md). For each prefix use training-only per-channel population mean and SD pooled over its frames, SD floor 0.1, shared across sessions. These window and normalization changes preclude borrowing even historical full-budget scores.

For each seed 0, 1 take `budget_subset(meta, pool, None, "fidetype-p15-08-2026-11-19", seed)` once. Freeze the ordered list of distinct trial identities and take its first `floor(781 × p / 100)` positions so no fraction exceeds its allowance. Share each prefix across all arms and controls. Report actual counts and writing minutes.

| p (%) | 10 | 25 | 50 | 100 |
|---|---:|---:|---:|---:|
| Sentences | 78 | 195 | 390 | 781 |
| Updates per fit | 1,500 | 2,000 | 2,500 | 3,000 |

Share one fixed source per pretrained arm across seeds and fractions, with the same 100 Hz frame rate. Transfer only the eight width-512 causal blocks, output normalization and 98-token CTC head in E1a order. Always initialize a fresh 192-channel stem with the paired seed.

| Arm | Initialization and lineage |
|---|---|
| R | Random throughout. Willett CC0 only. |
| T | E1a step 30,000 synthetic renderings of generic emg2qwerty keys and timing, no body signal. Research only. |
| E | [P11-01](../../experiments/2026-11-16-p11-01-emg-decoder/results.md) generic wrist EMG checkpoint selected at step 30,000. Like T, CC BY-NC-SA 4.0, research only. |
| K | KT-sEMG only, CC BY 4.0 with attribution. Require an independently verified compatible trunk and head under [P11-06](../../wiki/questions/roadmap-standard.md#p11-06-licence-clean-causal-convctc-on-kt-semg-and-toronto). Propose the [P15-50](../../experiments/2026-11-23-f3-full-data-controls/plan.md) final 30,000-step K recipe. No oracle key times at inference. |

No T15 extension. Pin source rosters, objectives, order, vocabulary, code, weights and licences per checkpoint. Isolate R/K from research artifacts. Resolve [emg2qwerty intended use](../../wiki/entities/emg2qwerty.md) before cross-dataset work. Comparisons with T are research only. K also differs from T in source corpus. Report E and K against scratch descriptively. Person, task and sensor change together.

## Fitting and controls

Run in seed, increasing percentage, R/T/E/K, then normal, timing-only, d0/d1/d2 order. Restart every fit from its assigned initialization. Follow [E1a training](../../experiments/2026-11-19-p15-08-e1-cross-body/run.py) with all layers trainable, AdamW peak 0.0005, warmup 100, cosine toward 0.000001, decay 0.01, clip 1, dropout 0.1, original augmentation and 24,000 padded-frame packing limit. At zero-based step i use `default_rng([seed,p,0,i])` for the two original augmentation/dropout seed draws then packing, identical across arms and controls. Check CTC lengths including adjacent repeats for every assignment. Require finite unmasked loss, gradients and parameters at every update. No tuning or seed replacement.

Seal all final predictions before scoring against test references. Score pooled edits / reference characters, then average the two seed CERs. Greedy is decisive. Also decode the same logits with one frozen local [P15-38 F](../../experiments/2026-11-20-p15-38-e1-lm-willett-blocked/plan.md) blocked character 6-gram (weight 0.5, beta 1, beam 8, prune −8, no lexicon). Keep this readout research-only and descriptive.

- For each normal fit, shuffle whole frames within each test sentence in split order with one fresh `default_rng(12345)`. C1 requires shuffled CER ≥ 0.85 whenever normal CER ≤ 0.70. Report applicability. Separately refit and test with only elapsed frame index divided by 100 repeated across 192 channels in place of normalized input, preserving lengths and training augmentation. Require normal CER strictly below this timing baseline on each applicable run. Report empty applicability explicitly.
- Apply the [P15-46 rule](plan.md) prospectively to every arm and budget on both seeds. For j = 0, 1, 2 take the first fixed-point-free permutation from `default_rng([seed,77+j])` of the prefix positions. Position i receives label perm[i]. Require three distinct permutations. Retain planned and observed assignments, ordered opaque test keys, lengths and edits privately for every condition. Verify pairing and counts before releasing aggregates.
- Per seed let N be normal CER and M the mean of three deranged CERs. Require M and at least two individual CERs ≥ max(0.75, N + 0.10), and paired 95% lower bound for M − N ≥ 0.10. Average deranged edits per sentence and subtract normal edits. [Resample](../../experiments/2026-12-17-alignment-controls/README.md) 80 paired positions with replacement 10,000 times, resetting `default_rng(0)` per comparison, recomputing ratios of sums with linear percentile endpoints. Report both seeds separately. Both must pass. The [five-seed supplement](results.md) used known full-data runs.

## Decision and feasibility

For A in E,K at p in 10,25 compute Δ = mean CER(T) − mean CER(A) and s = max(|T₀ − T₁|, |A₀ − A₁|) using unrounded greedy CER. **Roadmap hit** iff any Δ > s. Equality misses. Report all four comparisons, reverse hits Δ < −s, and paired intervals using seed-averaged edits. Intervals and the 50/100% anchors cannot change that rule. Two seeds mix subset and optimization variability. Intervals condition on these fits and one previously studied person.

Withhold decisions and both D flags for missing, invalid, capped or numerically unstable runs. List each cause as incomplete or unstable. On complete evidence report the raw rule separately. **Inconclusive** if the lowest normal full-budget mean CER > 0.50, any required control fails or no C1 applies. Otherwise report hit or **null** (no hit), naming any negative transfer. A null cannot establish equivalence.

Before running, test [F3 coverage](../../experiments/README.md#outcome-tables-for-future-f3-transfer-studies) on identical core and all scopes. Use four H flags for individual spread hits (E10, E25, K10, K25), two neg flags (E, K, any reverse hit each), and 16 C2 flags in arm then budget order. Verify all 4,194,304 combinations plus validity and reachability. For complete grids report both D flags and ordered coverage even when controls fail. D requires exactly zero hits, zero reverse hits and all C2 passes. It cannot override invalid controls.

**Proposed budget.** 32 normal + 32 timing + 96 deranged fits cost 360,000 target updates (4 arms × 2 seeds × 5 conditions × 9,000). With K pretraining and authenticated existing T/E, 390,000 updates at P15-50's historical 0.31–0.36 s/step imply about 33.6–39 GPU-hours. K throughput is unknown. Propose a 45 GPU-hour cap including setup, evaluation and lost work, split into supervised stages ≤12 hours. Size CPU decoding, memory, storage and recovery separately before registration. Stop before further work at cap or on faults. No partial verdict.

[P15-33](../../wiki/questions/roadmap-standard.md#p15-33-e1-low-data-recipe-that-reads-the-target-signal-before-more-source-arms) still requires the validation-only 30-minute gate and E1a rerun before K. Resolve that dependency first and revisit this proposed recipe before registration. Require independent provenance and rights review, eligible KT training data outside protected splits, authenticated models and LM, a tested runner and scorer, resource checks, critique, committed registration and separate execution approval.
