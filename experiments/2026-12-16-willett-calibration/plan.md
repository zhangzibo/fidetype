# Willett handwriting v2 · Whole-block guard recalibration

## Registration, 2026-12-16

P14-133 and the commit-side follow-up in P14-135. Commit this plan and
review the implementation before computing any new split, fit or outcome.
The [previous results](../2026-11-29-p14-65-willett-hw-v2/results/results.json)
and [size audit](../2026-11-29-p14-65-willett-hw-v2/results/notes-2026-12-16-certification-limits.md)
are known. The old 40-item Learn then Test (LTT) set could never qualify
at α = 0.05, δ = 0.10. We ask whether a new 49-item allocation permits
useful commits on the same final blocks. Run both prespecified arms,
built-in and LM, independently. Report both, with no winner selection.

This is a prospective rule for a **retrospective benchmark**. The frozen
checkpoint was selected by validation CER across all 106 sentences.
Earlier work also inspected the 80 test sentences and developed gates
on this dataset. Neither set is fresh. No new test-dependent choice is
allowed. Even if the software returns a feasible threshold, this design
cannot establish an independent 90% safety guarantee. Selection on the
old validation set, correlated sentences within blocks and drift across
blocks each limit that interpretation. There is one participant.

## Inputs and stop conditions

Use the [v2 manifest](../../src/fidetype/pretrained/manifests/willett-hw-v2.json),
the [v2 producer](../2026-11-29-p14-65-willett-hw-v2/run.py) and the
SDK at `03ce019c549d0c8b7d3de0a5c6683f32bba84c2d`. Freeze the exported
decoder, vocabulary, LM and beam settings. No decoder inference or retraining.
Use only the following read-only files in `<bci-data>/derived/p14-65`:

- `items.json`, `lp.json`, `export.json`, `lm-report.json` for alignment
  and provenance. Verify the export digest against the manifest, split
  agreement flag with P15-08 and the prior LM0 and LMa–c checks. Verify the
  local `eng_tatoeba_6gram_mkn_noWillett.npz` against the release digest.
- `lp_val_real.npz`, `lp_val_timeshuf.npz` and
  `val_ts_extra_features.jsonl` for calibration. The last file supplies
  the ten extra time-shuffle draws per original validation position.
- `lp_pool_real.npz` for decoder-seen diagnostics only. After the freeze
  below, use `lp_test_real.npz`, `lp_test_timeshuf.npz` and
  `lp_test_zero.npz` once per arm. No old guard, gate or decision cache.

Keep the original eligible trials, source indices and session/block
assignments. Require 781 pool, 106 validation and 80 final-block test
items across ten sessions. Check unique trial keys, disjoint roles and
whole blocks, including the original last test block per session. Match
`arr_i` to metadata position i, check sequence lengths, vocab width,
finite normalized log probabilities and companion shapes. Check shuffle
features by original (draw, position) exactly once. Keep test fields
opaque during fitting even though the metadata file is shared. Ignore
historical performance fields in the provenance records. Check
test alignment only after freezing. No filtering, imputation, raw reads,
benchmark-track substitutions or borrowed training items. On a mismatch
stop and report it. Record local file digests for reproducibility.

## Split fixed by published sizes

Use the validation block of each session as a unit. Order the seven
10-sentence blocks by first occurrence in the producer's validation
list. Within every block retain producer order. Concatenate as follows.

| Role | Blocks in order | Sentences |
|---|---|---:|
| Fit | first three 10s | 30 |
| Policy grid | fourth 10, then 5, then 12 | 27 |
| LTT | 19, then the last three 10s | 49 |

Let S be the first 57. This construction uses only the published size
multiset. No session spans calibration roles. Grouping here enforces
separation. There is no comparison of group effects. Count repeated
normalized prompts across roles descriptively after freeze, without
moving rows or claiming a new-text test.

**Reproduce the same partition in both SDK calls.** The pinned
[calibrator](../../src/fidetype/trust/dropin.py) supports `groups`, but
`recheck_offer_control` replays the plain seeded permutation. Use three
composite groups, one per row of the table. Their only two interior
boundaries in the specified order are 30 and 57. Before loading arrays
or labels, use dummy positions only to find the smallest integer seed
from 0 through 9999 satisfying the following structural test.

1. Form `p = np.random.default_rng(seed).permutation(106)`. Assign group
   labels to input slots `p[:30]`, `p[30:57]`, `p[57:]` respectively.
2. Require `_group_split(p, groups, seed)` to return exactly p and lengths
   30, 27, 49. This tests the SDK's first-occurrence group numbering and
   its separate group permutation. Stop if no seed passes.
3. Put the concatenated validation row j into input slot `p[j]`, including
   its truth and paired user null. Freeze this mapping and seed for both
   arms. The seed cannot change membership or within-role order. Never
   search over data, gate outcomes, controls or achieved thresholds.

Assert that the [harness](../../src/fidetype/eval/harness.py) takes the
last 49 of the 76 grid-plus-LTT items for risk control. Verify membership
by index through calibration and recheck, even when counts match. Do not
use the old `s_positions()`, plain `_split(106)` or any old learned guard
state. Save a split digest locally before fitting.

## Locked recipes

Follow [P14-65 §§2–3](../2026-11-29-p14-65-willett-hw-v2/plan.md)
with the new partition. Refit all guard components from scratch.

1. Fit C5 only on S, real versus paired time shuffle. Use the original
   `ScoreGate.fit("logit", ...)`, features, 10 ms bins, minimum one key
   and maximum twice peak real key rate. Set `lo` by `quantile_lo`
   with q = 0.03 and null q = 0.99 on 57 real and 57 × 11 null scores.
   Use only S from draws 0–10. Use the blocked order-6 LM, weight 0.5,
   bonus 1, beam 8, prune −8 and eight best for the gated LM readout
   and both direction gates. Construct `LmReadout` directly from the
   local LM, manifest settings and new gate. Built-in decoding uses
   prefix beam 16. No model downloads or access to the weight files.
2. Call `fidetype.trust.calibrate` once per arm as in `stage_cal`, passing
   the grouped inputs, groups and seed above, original decoder metadata,
   logits interface, log-probability scale, blank 0, English, no text
   audit, α = 0.05, δ = 0.10 and 106 paired user nulls. Fit temperatures
   and calibration on fit, choose the policy on grid, then apply the
   [fixed descending LTT sequence](../../src/fidetype/trust/risk_control.py)
   and combine by maximum with the grid threshold. Keep the SDK's binary
   commit and fallback losses, including its conservative word-offer
   loss where applicable. Separately count actual wrong commits over
   **all** LTT sentences. The exact lower tail at zero losses is
   `0.95^49`, below 0.10. One loss already fails. A feasible threshold
   may still commit nothing. Record the raw and combined thresholds,
   feasibility, bound, LTT commits and wrong commits. No threshold repair.
3. For each returned guard, fit coherence at the minimum over real S
   offers with offer gates off. No such offer means a failed gate fit.
   Append direction ≥ 0 after coherence. These gates may suppress offers
   only. Save and reload each candidate with its exact readout and gates
   in private scratch. Restore the readout explicitly, including for
   direction scoring. Verify identical actions and commit flags on
   validation. Record hashes, configuration IDs and sheets before test.

Lock both candidate states or their failure records before accessing any
test scores, truths or durations. A null refusal stays a refusal. Report
the failing control and mark unavailable downstream fields explicitly.
Evaluate every runnable frozen candidate, including infeasible and
zero-commit ones. Retain every failed rule. Never retry with different
settings, select an arm on test, or fit anything on test or pool.

## Checks and decision

Apply the original rules separately to each arm. For the P5-31 offer
rule require null offer rate ≤ half the real rate **and** either null
offers ≤ floor(0.05 n) or one-sided Fisher p ≤ 0.05 for fewer null
offers. Report numerators and denominators, including zero real offers.

- **R-cal, R-S, R-OC.** Require calibration to return a guard. Uniform,
  frame-shuffled and user null commits must be ≤ 15/300, 15/300 and 5/106.
  Repeat `stage_coh` on S with seed 5454, 300 uniform, 300 shuffled and
  57 paired nulls, using the P5-31 rule per control. Run the public
  `recheck_offer_control` with both gates and the identical calibration
  input order. Require all three offer checks, `commits_match_sheet` and
  matching LTT and control commit counts. Check commit decisions before
  and after offer gates on the same inputs.
- **R-P1, R-P2, R-C.** On 781 pool sequences allow at most 39 reversed
  output offers and 39 real offers removed by direction. Require
  antisymmetric direction scores and unchanged coherence within 1e−9.
  On real and reversed outputs only a negative-direction offer may
  change, and it must become a withhold.
- **R-null.** Follow `test_input` with original test order and P14-41
  seed 0, independent of the calibration seed. Use cached time shuffle
  and zero, generated frame shuffle and near-uniform. Allow at most
  4 commits per 80 for **each**. Every null commit is wrong.
- **R-off, R-gate.** Allow ≤ 4/80 offers each on time shuffle, zero and
  near-uniform. Apply P5-31 to frame-shuffled versus real offers. Allow
  ≤ 4/80 real offers removed by the gates, descriptive if real commits
  occur. For the LM arm require ≤ 4/80 real readouts blocked and ≤ 4/80
  emitting on each of time shuffle, zero and near-uniform.

Report real commits, offers and withholds out of 80, wrong commits / 80
with two-sided exact 95% Clopper–Pearson limits, and errors / commits
with the same limits (undefined if empty). Label intervals descriptive
under dependence. Compute [safe WPM](../../src/fidetype/benchmark/safe_wpm.py)
with `metric_version="0.1"`, the original `stage_test` defaults,
`guard.is_right`, truth word and character counts, duration T × 0.01 s,
sheet guarantee and controls, B = 2000 and seed 0. Report status, value
and timing basis even when vacuous, unavailable or above α.

Report the P14-65 numerical packaging predicate per arm (all rules,
feasible LTT, positive test commits and positive safe WPM). Flag
above-α performance separately and never call it safe. Distinguish a
local candidate from a released package. For P14-47 report whether a
qualifying guard was actually packaged or the numerical obstruction.
For P14-135 require the commit-side rerun on a real committing guard.
If neither commits, label those checks vacuous and leave that branch
open. Separately check that the original v2 manifest, [model card](../../release/weights/willett-hw-v2.model-card.md)
and [public results](../../docs/pretrained-results.md) identify the
released guards as offer-only with vacuous commit checks. A new fit
cannot change that historical finding.
No release change follows automatically.

## Execution budget

One isolated CPU process and one thread, both GPU masks −1. Budget
up to 10 CPU hours and 4 GiB working memory, planning limits based on
the original two-arm recipe, not measured costs. Zero GPU hours.
Stop and report incomplete stages on resource pressure or budget overrun.
Only identical interrupted work may resume. Private scratch stays
outside the repository and derived tree. Publish aggregate results only.
