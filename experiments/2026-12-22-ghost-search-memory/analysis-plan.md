# Search targets with measured behaviour

Independently review and commit this plan with the [acquisition rules](prereg.md),
then review and commit the implementation before participant analysis. This supplements
the [memory replay](../2026-12-22-ghost-memory-ranking/prereg.md) and the
[fixed-budget protocol](../../wiki/questions/ghost-recall-test-protocol.md).
It tests offline coverage of later remember responses. It cannot measure
a change in recall caused by keeping an item.

## Boundary and inputs

The caller verifies [ds005189](https://openneuro.org/datasets/ds005189/versions/1.0.1)
(CC0), excludes the anomalous 55-pair recording by markers alone, and aligns
50 chronological Search targets in each of 29 people in fixed roster order.
Use scene trigger 10. Exclude practice, Memorization, distractors and lures.
RT in Memorization is a display interval. The caller checks tracking
at the person and scene level. Zero dwell means no recorded fixation on
that object. Tracking may be incomplete within trials and dwell may include
views on other Search trials. No recognition fields enter the features.
Use only encoding windows. Windows can
include a response, motor activity or a change of display. Object identities
may recur across people. Generalization here concerns people, not new objects.

`evaluate(A,E,dwell,rt,y)` takes finite artefact and EEG blocks from
`epoch_features` of shape (29,50,18) and (29,50,224). Other inputs have
shape (29,50). Dwell is nonnegative measured object fixation duration in
ms. RT is nonnegative elapsed ms or NaN for timeout only. Use the within-person
median of observed RTs for timeouts and require an observed RT per person.
B contains raw dwell, filled RT, timeout indicator and position 1–50.
Labels are 1 for remember and 0 for every other valid outcome. Reject
missing labels, shape errors, invalid values and nonfinite fits or scores.

## Prediction and denominators

Use NumPy default_rng throughout. Within each person standardize each
column across all 50 items using population SD plus 1e−9. This retrospective
normalization and imputation use no labels. Use the permutation of 0…28
from seed 2240 as a circle. Hold each person out exactly once, use the next
five for calibration and the other 23 for fitting. Keep original roster
order within roles. Require both classes separately in fit and calibration.
Never use held labels for fitting, calibration, assignment or prioritization.

Use A+E as the detector and fit A+B, A+B+E, A and B as offline comparisons.
Use the same `MatteredDetector(needs_baseline=False)` feature methods on
each matrix, with fit-only rescaling, balanced logistic regression (λ 0.1),
separate Platt calibration (λ 0.001), and the detector's 20% calibration
band. Use `fit_features`, `calibrate_features`, `proba_features` and
`abstains`. Only A+E has the deployed feature layout. Do not export models.

Score all 50 items before evaluation. Use the same people with at least
one positive and one negative for both endpoints. Require at least 20.
This excludes constant outcomes and may bias coverage. Average people
equally. Use one paired bootstrap over these held people in roster order,
10,000 draws with replacement from seed 2241, linear 2.5 and 97.5 percentiles.
Do not refit in bootstrap draws. Intervals describe held predictions with
overlapping training sets. No multiplicity correction or causal claim.

## EEG contribution

Compute within-person AUROC with ties worth half, including abstentions.
Primary gain Δ is A+B+E minus A+B. Report A+E, A and B descriptively.

- Label check. For j = 1…99, use seed [2242,j] to permute the 50 labels
  separately for each person in roster order. Reuse each permutation
  across folds. Refit and recalibrate A+B+E and A+E, evaluating against
  original held labels. Both mean null AUROCs must lie in [0.45,0.55].
  Otherwise both endpoints are INVALID.
- Conditional temporal control. Fit least squares E on an intercept
  and A+B using only fit people per fold (numpy.linalg.lstsq, rcond=None).
  Retain fitted means and residuals in all roles. For j = 1…199 draw one
  integer offset per person uniformly from 5…45 with seed [2243,j].
  Roll whole residual vectors forward within person, reusing offsets
  across folds. Add back the fitted means. Refit and recalibrate the full
  model, keeping A+B unchanged. Report the null gains' mean, central 95%
  range and add-one upper tail (1 + number ≥ observed)/200. Require mean
  null gain in [−0.03,0.02] or mark this endpoint INVALID.
- PASS requires both validity checks, Δ ≥ 0.02, paired lower bound > 0,
  Δ minus null mean ≥ 0.02 and upper tail ≤ 0.05. Otherwise a valid
  result is FAIL. Linear residualization and circular shifts do not
  guarantee exchangeability or isolate neural activity.

## Selection

Keep exactly three of 50 (6%, near 24/360). Rank A+E by decreasing
probability with abstentions last and unscored. Apply this to all model
arms. Rank dwell alone by decreasing raw ms, without abstention.
Use a common random permutation per zero-based roster index i from seed
[2310,i] to break ties stably and fill abstentions. Compare also its
unmodified random order, uniform positions 8,25,41 (zero-based), and
analytical chance 3/50. Score each person's selected positives divided
by all their positives. Report coverage as fractions and paired A+E
minus comparator differences in percentage points.

Use 100 shifts with seeds [2311,j], j = 1…100, drawing offsets as in
the residual control for all 29 people. Roll A+E probabilities and
abstentions together, keeping the tie order at recipient positions.
Use mean shifted coverage per person for the paired comparison and
the 100 group means for the central range and add-one upper tail.
Selection PASS requires the label check and strictly positive paired
lower bounds against both exact chance and measured dwell. Otherwise
a valid result is FAIL. A separate robustness flag additionally requires
positive lower bounds against A, A+B and mean shifted coverage and a
shift tail ≤ 0.05. Neither endpoint can rescue the other.

## Disclosure and checks

Return only group JSON. No paths, IDs, predictions, inputs, individual
metrics, coefficients, label totals, precision, bins or draw arrays.
For a ranked list require at least five people and ten items in each
of selected positives, selected negatives, unselected positives and
unselected negatives. For the shift summary apply this check to distinct
person-item pairs pooled across shifts in each cell. Never release
individual shifts. Withhold a later arm if its per-person metric differs
from an already released arm for only one to four people (absolute
tolerance 1e−12). Prioritize A+B, A+B+E, A+E, A, B for AUROC and A+E,
dwell, A, A+B, B, A+B+E, random, uniform, shifted for coverage. Use null
for withheld estimates, dependent contrasts, controls and decisions.
Exact chance coverage is public. No disclosure exceptions on a pass.

Generated tests cover input guards, fold and label isolation, detector
parity, control seeds and boundaries, tie and fill rules, paired arithmetic,
thresholds, sparse complements and serialization. No study execution here.
