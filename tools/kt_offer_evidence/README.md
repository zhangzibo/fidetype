# KT offer veto from competing key responses

Offline candidate only. The [previous study](../../experiments/2026-11-21-p5-33-withhold/results.md)
kept 103 of 108 real offers and 100 of 108 shuffled offers with a text score.
[Direction and confidence order](../../experiments/2026-12-17-kt-order-offers/plan.md)
also [failed selection](../../wiki/questions/roadmap-standard.md#p5-34-offer-gate-for-kt-semg-lda).
Shuffling genuine windows preserves individual strong key responses.

The [KT linear discriminant](../../src/fidetype/adapters/kt_semg.py) uses log-RMS
features. Each pair of log posteriors differs by a linear contrast of those
features plus a bias. Nearby movements might leave similar patterns among
*competing* keys even as the winner changes. We measure that similarity
after removing stable preferences. This needs no guessed text, LM, individual
key labels, timestamps or extra sensor channels.

## One path for every burst

`paired_decision(guard, frames)` in [gate.py](gate.py) returns the quiet SDK
decision and its filtered view. Use the original ungated KT guard. It renders
one copy of the frames through `nbest_of_frames` with fixed 0.25 s spacing.
Only an offer can change, to a withhold with no choices or stale event.
`veto(result, frames)` is a preview for an already matched decision.
Neither API authenticates assets, column order or burst identity.

Pass the same input type for real, uniform and shuffled bursts. Supply only a
nonempty NumPy float32 or float64 matrix, one row per key window in
`KEY_VOCAB` order (32 columns). Every log probability must be finite,
nonpositive and in float32 range. Each row must have absolute log-sum-exp
at most 1e-5. Malformed or absent frames veto a preview offer and invalidate
a paired comparison. Valid but weak bursts stay in every denominator.

- Require six or more rows. Exclude all tied winners and keys below probability
  0.0001. Require five remaining keys per row. Clip each pair log odds to
  ±6 and subtract its mean over rows where both keys remain. Set unseen
  entries to zero.
- Unit-normalize each residual vector. Give rows below 0.10 RMS over observed
  pairs a zero vector. Require support in at least two thirds
  of rows. Take the median over interior rows of the smaller dot product
  with the two immediate neighbors. Identical neighboring profiles contribute
  zero so repeated copies alone cannot supply support.
- Require a median of at least 0.15 and rank at most 0.05. Rank is one plus
  the number of 99 shuffled medians at least as large, divided by 100.
  Restart NumPy `default_rng(34)` each burst. These internal permutations
  never replace either external control.

The score needs the complete burst. It can miss short sequences and can
pass correlated noise or reversals. It gives no probability of correctness.

## Proposed follow-up

1. Register and independently review a fresh calibration-only study before
   access. Freeze code, environment, guard, sheet, matrix provenance,
   order, sample sizes, seeds and this single rule. Separate selection
   and held-out calibration by recording, including their null pools.
   Exclude prior study inputs, the reserved recheck and test data. Stop
   if a fresh eligible split or either control is unavailable.
2. In each phase require all three sets of original log-posterior matrices.
   Use 300 uniform controls with lengths sampled from the phase and one
   shuffled control per real burst of matching frame count, sampling rows
   with replacement from the phase pool. Use only frame counts for length.
   Apply identical validation and `paired_decision` to each matrix, with no
   arm flag. The older equal-score n-best lists alone cannot supply frames.
   Never substitute missing inputs or count a validation failure as a veto.
3. Check the frozen baseline and sheet first. Refuse missing items, drift,
   unexpected commits or SDK errors. Require identical commits and original
   withholds item by item in all arms and zero control commits. Require
   at least `ceil(0.85 * m)` retained real offers for positive baseline
   offer count `m`. Use [SDK offer_control](../../src/fidetype/trust/dropin.py)
   with all bursts as rate denominators. Each null must offer at most half
   as often as real. It must also have at most `floor(0.05 * n_null)`
   offers or meet the one-sided Fisher threshold for a lower rate (p ≤ 0.05).
4. Require all checks in selection before a single locked held-out check.
   No retuning. Report aggregate counts including unsupported bursts and
   retention by length. Shared windows limit independence. No deployment,
   change to the original plan, or manifest update.

## Generated checks

From the repository root in a CPU-only PowerShell session run

```powershell
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q tools/kt_offer_evidence
```

The tests use generated frames, the SDK renderer and a stub for the fitted
guard decision. They cannot establish real retention or null rejection.
