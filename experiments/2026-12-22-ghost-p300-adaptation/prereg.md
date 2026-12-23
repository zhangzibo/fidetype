# Session top-ups for P300 probabilities

2026-12-22 · [Scope and provenance](../../wiki/questions/ghost-p300-adaptation.md) · [Pins](freeze.json)

**Before execution.** Independently review and commit the plan and freeze,
then independently review and commit code and generated tests. No participant
access for this study until both gates pass. Prior work used these recordings.
This is a prospective secondary comparison. Planning used roadmap status,
protocols, inventory metadata and code only. No parameter choice from new
results. Changes require a prospective reviewed amendment.

## Questions and roles

G1.1.5 tests W075, the fixed 75% candidate from the [shrinkage protocol](../2026-12-21-ghost-topup-shrink/prereg.md).
P100, the other prespecified candidate here, is secondary. Neither candidate
has established general superiority. G1.1.6 independently tests label-free
mean and spread matching (L). Decide each against a frozen no-update map
M0. No other result rescues either test. [Study N](https://doi.org/10.13026/0byy-ry86)
is the primary study. The error-score check below is separate and descriptive.

Use all eight pairs in the [dry/wet protocol](../2026-12-21-ghost-dry-wet/prereg.md).
Use its pinned verify_inputs and load_epochs, including manifest and exact
80-file verification, path, clock, units, site, class and completeness
gates. Use chronological SE001 then SE002 within sorted people, never
order by electrode. Require five disjoint Train files per visit sorted
by numeric suffix, even with skips. Use all 205 samples at 256 Hz per
StimulusBegin rise in phase 2, binary StimulusType as flash target truth.
No Test files, text, target indices or quality exclusions.

- Visit one positions 1–3 fit a P300Detector shrinkage LDA. Use its
  bin_features on raw µV, [0, 0.8), 16 bins at Fz, Cz, P3, Pz, P4,
  PO7, PO8, Oz. No filtering or balancing. Positions 4–5 supply reference
  scores and calibration labels. Keep the classifier fixed. This differs
  from the [conformal split](../2026-12-21-ghost-visit-coverage/prereg.md).
- Concatenate visit two flashes by file then onset. For n scores take
  T = [0, ceil(n/5)), reserve the intervening gap, and test all arms
  and controls on R = [ceil(2n/5), n). These are the [curve](../2026-12-21-ghost-topup-curve/prereg.md)
  fractions. Require no shared raw samples between T and R. Within-role
  overlap is expected. No moment, cutoff, fit or model choice uses the
  gap or R. Hold out R labels until predictions are fixed. Require both
  classes for visit-one fits, calibration and each scored tail.
- Report pooled row and positive counts for fit, reference, T and R,
  and gap size. Visit and electrode type change together. No separation
  of those effects, subgroup selection, live use or error-label claim.

## Maps

Use float64 and the G1 Platt convention for every supervised map including
M0, rather than detector-native probability fitting. Minimise mean logistic
loss plus 0.5 × 0.001 × slope², no intercept penalty, L-BFGS-B from two
zeros, analytic gradient, maxiter 1000. Use sigmoid of the fitted logit.
Keep every prediction in calibration metrics.

| Arm | Fixed transformation per person |
|---|---|
| M0 | Fit on visit-one calibration scores and labels. Apply unchanged. |
| U20 | Refit on T alone. Require at least ten of each class, otherwise use M0. |
| W075 | Blend both coefficients as 0.25 M0 + 0.75 U20, same fallback. |
| P100 | Fit jointly with unit weight per T row and total weight 100 shared equally among reference rows. Normalize weights to sum one. Require at least one of each class in T, otherwise use M0. |
| L | Transform each new score s to reference mean + (s − T mean) × reference SD / T SD. Use population SD. Apply M0 to this transformed score. If either SD ≤ 1e−12, leave M0 unchanged. No T labels, prevalence or class checks enter L. |

Use the visit-one fit prevalence as fixed decision threshold τ. Report pooled
balanced accuracy at p ≥ τ before abstaining. Report the fraction with
|logit(p) − logit(τ)| strictly below its linear 20th percentile on each
arm's T predictions (reference for M0 and fallbacks). Clip only for logs
at 1e−9 and 1−1e−9. This is a calibration diagnostic. No veto changes
the scoring denominator. Check identity at blend weights zero and one.
Mean matching can respond to prevalence or noise as well as sensor drift.

## Matched controls

Keep the same data, budgets and predictions of M0. For 99 draws use
independent NumPy default_rng([1315, family, j]) with j from 1 to 99.

1. Family 1 rotates T labels forward by a uniform integer from 1 through
   length minus one within each person's T in roster order. Refit W075
   with the same fallback and original M0. This keeps the positive count
   and can preserve temporal structure.
2. Family 2 randomly permutes people, retrying until nobody keeps their
   own correction. Express each correction as T mean relative to reference
   mean in reference SD units, and T SD divided by reference SD. Apply the
   donor's shift and spread to the recipient's reference-standardized R
   scores, then undo the reference scaling and use the recipient's M0.
   A degenerate donor or recipient uses identity. This tests whether the
   personal correction matters. Permuting T order alone leaves L unchanged.

Report the median and linear 2.5 and 97.5 percentiles of pooled HCE, ECE
and Brier across draws and number at or below the corresponding real arm
(lower is better). Report undefined counts. Controls are descriptive.
Neither shuffling nor success on a ranking metric is a pass rule.

## Metrics and frozen criteria

Pool R flashes for ten-bin ECE, HCE and Brier. Use np.digitize with
np.linspace(0,1,11)[1:-1], equal edges go right. ECE is sum of absolute
within-bin totals of p − y divided by N. HCE restricts that sum and
denominator to H = p ≥ 0.5 under the arm itself. Report |H|, signed mean
p − y on H and on p ≥ 0.3 (G), and mean squared probability error (Brier).
Report reliability counts, positives, mean p and rate. As a support check,
also compute ECE on the fixed M0-high rows using all ten bins of the
evaluated arm. Report mean within-person AUC with half credit for ties.
No empty-denominator replacement.

Use 10,000 paired whole-person draws, default_rng(1316).integers(0,n_people,
(10000,n_people)), shared across maps within a study. Recompute pooled
metrics after resampling people, preserving their entire tails because
flashes overlap. This changes the earlier trial bootstrap. Use unrounded
values and linear 95% percentile intervals for metrics and paired changes
from M0. Also compare HCE and absolute G against U20 on P300. Drop and
count undefined draws per metric or paired contrast. If any required point
or interval is undefined or has fewer than 9,500 valid draws, no pass.

Apply the [shrinkage rules](../2026-12-21-ghost-topup-shrink/prereg.md#4b-per-map-lines-every-map-and-size-on-r)
with the [later scaled support rule](../2026-12-21-ghost-iwane-fresh/prereg.md).

- Beats M0 requires upper ΔHCE < 0, point ΔECE ≤ +0.010, point ΔBrier
  ≤ +0.002 and |H| ≥ ceil(0.03 N). Differences are arm minus M0.
- Target requires HCE ≤ 0.10, its upper endpoint ≤ 0.15 and the same
  ECE, Brier and support limits.
- Flag overshoot for G ≤ −0.05 and upper endpoint < 0. Flag residual
  overconfidence for G ≥ +0.05 and lower endpoint > 0.
- Clean requires both beats and target, with neither flag. W075 clean
  alone passes G1.1.5. L clean alone on P300 passes G1.1.6. Report each
  separately even on a negative result. No equivalence, multiplicity,
  independent replication or deployment claim.

## Separate cached ErrP check

Use only the two primary M0 probability archives from the [prior producer](../2026-12-21-ghost-iwane-fresh/run.py)
([Zenodo 6415455](https://doi.org/10.5281/zenodo.6415455), CC BY 4.0).
No raw epochs or refits. Require byte hashes matching the existing
[conformal](../2026-12-21-ghost-conformal/run.py) input receipt, both
pinned receipt producer files and freeze identity. Require sorted aligned
numeric arrays, 16 common keys, 3,840 S2 and 3,483 S3 rows, unique increasing
original indices within person and S2 before S3. Use all available S2
scoring-tail probabilities as reference. Apply the T, gap and R fractions
above to each S3 cached tail in order. The original prefix is absent.
This further split and its label-free update cannot test the original
session-start intervention.

Use clipped M0 logits as scores and the identity logit map. M0 uses exact
saved probabilities. L applies sigmoid after matching. Compare M0, L and
family 2 on identical R. Only S3 R labels enter metrics. No supervised
top-up, threshold, abstention or pass decision for this check. Never pool
tasks. If receipt or archive gates fail, report this check unavailable
with a generic reason and no partial estimates. Never substitute another
cache. This cannot alter the P300 decision.

## Integrity and disclosure

Check repository SHA-256 after CRLF to LF normalization, exact private
input bytes, CPU masks and source locations. Check pins and input identity
before and after. Fail an affected study on missing roles, inconsistent
counts, nonfinite scores, numerical failures or pin changes. Use generated
tests for provenance, role boundaries, transforms, controls, bootstrap,
thresholds and disclosure. Use a fresh private directory and one masked
CPU thread. Save only aggregate.json. Keep all records outside Git.

Withhold an arm's entire reliability table if any populated bin has fewer
than five contributors or ten rows. For H and the 0.3 threshold, check both
the subset and its complement with the same rule (zero is allowed).
If unsafe, suppress threshold summaries across arms including counts,
dependent intervals, flags, controls and decisions. Apply the same guard
to control HCE over draws. Suppress a nontrivial fallback count if either
side has fewer than five people. No condition splits, individual values,
raw paths, trials, scores, fitted parameters or model files in output.
