# Two-image decisions with frozen EEG scores

## Registration, 2026-12-16

P16-15. This prospective CPU reanalysis uses the [A1 design](../2026-11-24-a1-things-eeg2-image-gate/plan.md).
The 200-way results, retrospective rank bounds, file keys, shapes and
producer code are known. No paired outcome has been computed. Commit and
review this plan before scoring. No new training or access to recordings.

**Question.** Does a selective two-image decision commit on new concepts,
and how often is it wrong or active on null inputs? The two candidates
include the target by construction. This is a closed choice. It does not
demonstrate open image reconstruction or provide a deployment certificate.

## Frozen inputs and rule

Use the A1 sub-01 and sub-02 local score caches, independently. Reject
nonfinite or out-of-range cosines (absolute value above 1.000001).
Require the original [producer layout](../2026-11-24-a1-things-eeg2-image-gate/a1run.py).
Use only the 1,000 order rows of scores_cal.npz to choose each cutoff.
The [gallery builder](../2026-11-24-a1-things-eeg2-image-gate/a1data.py)
puts truth first. Compare columns 0 and 1, the first stored distractor.
Set the cutoff to the 950th smallest absolute cosine difference.
The target is about 5% selection on order data. This quantile rule
replaces the 200-way gate. It does not certify precision.

Freeze both cutoffs before reading test scores. Use scores_test.npz,
4,000 four-trial units per person with 20 per image, IDs 0 to 199.
Shuffle the 200 image indices once with NumPy PCG64 seed 1615. Pair
adjacent indices, fixing 100 disjoint two-image galleries. Both source
images and all four conditions use the same two columns in that order.
The scorer sees only the two similarities and the cutoff. Select the
larger if the absolute difference reaches the cutoff. Abstain on ties.
Keep these settings even if no commit occurs.

## Evaluation

Report separately for each person on test_sim and A1 controls N1_sim
(trial shuffle), N2_sim (time reversal), N3_sim (spectrum-matched noise).
Report counts and rates of commits per unit, wrong commits per unit and
wrong commits per commit. Null correctness is descriptive. No commits
means undefined conditional error and a conservative upper bound of one.

For each rate give the one-sided 95% Clopper-Pearson upper limit and
the nearest-rank 95th percentile of 10,000 cluster bootstrap replicates.
Resample 100 **pairs** with replacement using PCG64 seed 0, same draws
for each condition and person. Each selected pair includes both images
and all their units. Assign error one to empty bootstrap denominators.
The unit interval ignores dependence. The bootstrap cannot remove the
shared model or participant effect. Neither guarantees transfer.

Use A1 rules (i) and (ii). Each null needs commit rate at most 10%
and both upper limits at most 20%. Real selection must reach 5% with
conditional wrong rate at most 10% and both upper limits at most 20%.
Report each failure. Only if both people meet all four checks does
this gate meet the study target. No conformal sets or A1 outcome label.
Keep aggregate results only. Do not change any A1 artifacts.
