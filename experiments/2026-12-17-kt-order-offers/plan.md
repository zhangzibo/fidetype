# P5-34 prospective KT offer recheck

Prospective plan dated 2026-12-17. Registration takes effect only after
independent approval and commit of the reviewed plan and code. Neither this
plan nor registration grants permission to execute, access data or assets,
or deploy. Respect the audit hold. No test recordings, training, new guard, default
policy change or manifest write are part of this procedure.

## Fixed inputs

- [Candidate](order_gate.py) at `77daffb2`, Git blob
  `a2d75af54656141a209518223703d6f69c1afcba`. Use its selection and
  final-offer adapter unchanged. The adapter can only turn an offer into a
  withhold. The original guard decides commits.
- Follow [P5-31](../2026-11-21-p5-31-offer-control/recheck_kt.py) at
  `367ad72` and [P5-33](../2026-11-21-p5-33-withhold/run.py) at `9ce8006`.
  The portable P5-33 reader at `a1610be8` has the same KT sampling recipe.
  Use the SDK `recheck_offer_control` at that revision for both arms.
- The operator must verify the card, weights and guard against the
  [KT manifest](../../src/fidetype/pretrained/manifests/kt-semg-lda.json)
  at `a1610be8`, the fixed P5-33 `eng_tatoeba_6gram_mkn.npz` character LM,
  and the calibration run and burst order. Refuse unknown provenance.
  The callable cannot authenticate those inputs from in-memory objects.
  Load `tcfg-d8a73194fe539e72` with offer gates disabled.
- Only guard runs 14, 15, 16, 19, 22 and 23 in that order. Use their 173
  live n-best lists, rendered calibration string lengths and pooled per-key
  log posteriors. For each user null, sample max(1, length) rows with
  replacement from that pool and use `nbest_of_frames` at 0.25 s spacing.
  Both phases share this pool. Independent draws and separate real items
  do not establish independence across recordings or participants.

## One selection

Use the first 108 indices of `default_rng(0).permutation(173)` (43 fit,
65 policy). Reserve the last 65 for LTT recheck. No LTT decision or recheck
count enters selection. With separate generators seeded 3305 draw 300
equal-score lists with replacement from the 108 (omit confidences), and one
user null per selected length in permutation order.

For each original offer use the highest-score rendered text. Direction is
forward minus reversed LM log score without EOS, times mean character
confidence, divided by character count. Confidence order is twice the sample
variance of confidences minus mean squared adjacent difference. Require
confidences and at least two or three characters respectively. Missing
features sort first and never pass a gate. This mechanically suppresses
equal-score controls without confidence. It cannot alone show order sensitivity.

For m real offers take ascending zero-based rank `m // 20` for each single.
Keep values at or above the cutoff. Discard nonfinite cutoffs. A choice must
retain at least ceil(0.85 m) with m positive and pass both controls below.
Choose the eligible single with lowest worst null offer rate, direction first
on ties. Only if neither qualifies and both singles have finite cutoffs, try
their conjunction once at ranks `m // 40` with the same eligibility rule.
Reject any selection commit before interpreting the choice. A valid selection
with no choice ends the procedure before evaluation. Never substitute a runner-up.

## Frozen recheck and verdict

In an authorized process with the P5-33 `kt_data()` tuple and LM already
available, use this call from the repository root. The sampler regenerates
the original seed-0 controls only after the choice is fixed.

```python
import runpy
check = runpy.run_path("experiments/2026-12-17-kt-order-offers/recheck.py")
guard, nbests, _, nulls_for, lengths = kt_inputs
report = check["select_and_recheck"](guard, lm, nbests, lengths, nulls_for)
```

Run the SDK on the ungated guard, then the locked candidate with identical
inputs. Each call repeats the sheet permutation, scores the 65 LTT items and
draws 300 uniform controls from all 173 using the advanced sheet RNG.
Use a separate seed-0 generator for 173 user nulls in original burst order,
named `shuffled`. Require the [P5-31 baseline](../2026-11-21-p5-31-offer-control/results/recheck-kt.json)
of 65/65, 300/300 and 173/173 offers and zero commits throughout.

All three gates must pass together.

1. Each null offer rate must be at most half the real offer rate in the same
   phase. Also require at most floor(0.05 n) offers or one-sided Fisher
   p <= 0.05 for a lower null rate. Use SDK tests on counts. The allowances
   are 15 uniform, 5 selection user and 8 evaluation user offers.
2. Both arms must match the original sheet. Require identical zero LTT,
   uniform and user-null commit counts. Any new commit fails.
3. Retain at least ceil(0.85 × 65) = 56 LTT offers.

Refuse malformed inputs, wrong configuration, split or control inventory,
unexpected selection commits, baseline drift or SDK errors. A failed gate
is a negative result. Keep only aggregate counts, thresholds and checks.
No retries with changed seeds, features or thresholds. A passing recheck
still requires independent review and separate manifest work to close P5-34.
