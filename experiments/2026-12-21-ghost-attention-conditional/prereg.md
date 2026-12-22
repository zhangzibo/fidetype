# G3.2.3 | Conditional scalp EEG gain beyond recorded eye movements

Pre-registration, 2026-12-21. Commit this plan and its SHA-256 freeze before computing any conditional statistic on participant data. This is a follow-up to [G3.2.2](../2026-12-21-ghost-attention-lapse/README.md), using the [C5c conditional permutation method](../2026-12-21-ghost-workload-conditional/prereg.md) on a different task.

## Question and prior exposure

Does adding the 64 scalp features to the 28 eye features improve prediction more than adding a block with the estimated linear eye relationship and randomly reassigned residuals? The operational null assumes residual rows are exchangeable within a fold, role and eye-score bin. The test approximates conditioning on measured EOG. It cannot isolate a neural source.

The prior study on these same recordings is known. Among 39,533 Go opportunities, 6,805 were slow or missed. Mean eligible-person AUC was 0.5039 for EOG and 0.4976 for EOG plus scalp EEG. The paired difference was −0.0063 [−0.0203, +0.0073]. **The previous difference already rules out passing the C5c practical gain requirements.** The new information is the conditional reference distribution, its distance from the observed difference and how residual features alone perform. Report them even if negative. This is neither an independent replication nor a search for a better classifier. No conditional results were examined before this plan.

The conditional margin is also bounded in advance. With the known observed gain and a valid G2 null mean of at least −0.02, the largest possible margin is about 0.013716. It cannot reach 0.02. The conditional tail fraction and the size and direction of the residual effects are still unknown. Keep all thresholds fixed.

## Fixed parent inputs

Use [ATTLAPSE](https://doi.org/10.5281/zenodo.17314289) (CC BY 4.0, [attribution](../../wiki/entities/attlapse-sart-dataset.md)). Verify the pinned parent protocol, implementation and aggregate from `aa7fb7b4`, `3b21689f` and `be93576b`. Verify the complete 224-file manifest before extracting with the same loader and quality checks. Use a new private directory. Do not change or write into the parent. An interrupted run may resume completed work only with matching inputs, sources, environment and indices.

Use the [parent rules](../2026-12-21-ghost-attention-lapse/prereg.md) unchanged for all recorded rows, labels, quality gates, feature definitions, row order, person eligibility, seven person-disjoint folds and role assignment. Let E be the 28 eye features and S the 64 scalp features. Compare unthresholded predictions on all eligible test rows before abstention. For each person compute average-tie ROC AUC, then take the unweighted mean across eligible people. Gain Δ is the mean paired difference from E. For observed and residual controls use the parent's paired, prefix-stratified bootstrap (10,000 draws, seed 322, percentile 95% intervals).

## Conditional permutation (CP)

1. For each fold in order 0 through 6, fit the parent's E-only model. Use its calibrated probabilities on fit, calibration and test rows. Separately in each role, stable-sort the original rows by those probabilities, then split with `numpy.array_split` into ten near-equal bins. Record the lapse fraction per role and bin rank pooled across folds. Never use labels to construct the bins.
2. Fit an intercept and linear regression of raw S on raw E by ordinary least squares on the fitting rows only (`numpy.linalg.lstsq`, rcond=None). Predict the scalp block M for all three roles. Compute R = S − M. Use all 64 columns for CP.
3. For each repeat, within each role and bin, reassign whole R rows by one uniform permutation. Keep the 64 columns together. Set the null scalp block to M on the original row plus the reassigned R. E, labels, windows, person membership, normalization roles and eligibility stay fixed. No exchanges across roles.
4. Refit the full E plus null scalp model for every fold and repeat, including fresh fit-only standardization (floor 1e−6), class-balanced logistic regression (penalty 0.1), and unweighted Platt calibration on calibration scores only (penalty 0.001). Use the parent implementation. Score test rows only. Compare against the unchanged E-only AUCs. Combine all eligible people across folds before taking the mean.
5. Use seeds 1 through 999. For each seed initialize one `numpy.random.default_rng(seed)`. Consume calls in ascending fold order, then fit, calibration, test, then bins 0 to 9, with one `permutation(bin_size)` per bin applied to the stable sorted indices. Use the same ordering for S1 below. No early stopping based on results.
6. For each null report count, mean, linear 2.5th and 97.5th percentiles, maximum, observed Δ minus null mean, number at least as large as observed, and one-sided tail fraction (1 + that count)/(1 + repeats). Null percentiles describe the randomization distribution. They are separate from bootstrap confidence intervals.

## Secondary controls

- **S1** repeats the same calculation with raw S rows swapped inside the same bins, without regression or reconstruction. Use seeds 10001 through 10199. This can also disrupt the eye–scalp relationship.
- **S2** uses the original, unpermuted R. Within each fold drop columns whose fit residual SD is below 1e−6 times the original scalp column's fit SD (population SD). Report dropped counts per fold. Fit E+R and R alone with the same standardization, logistic fit and Platt calibration as above. Report their mean AUCs and the E+R minus E difference with paired intervals. If all columns drop, report S2 unavailable. No new electrode subsets. The workload study's strict subset has no counterpart in this task.
- These controls cannot change the primary verdict. No conditional analysis of diagnoses or probe responses.

## Validity gates and decision

- **G0 and G1.** Require the parent data and eligibility gates, exact parent counts, and reproduction of the two mean AUCs, observed Δ and paired interval endpoints within 1e−9 of the pinned results. Verify all out-of-fold eye scores used for stratification against a separate parent prediction pass within 1e−9. The parent published no individual predictions. Stop before permutation on failure.
- **G2.** Require absolute mean CP gain ≤ 0.02. The workload-specific noise cost does not transfer. Use the same two-AUC-point scale as the parent gain threshold in either direction to guard against a large shift under this null.
- **G3.** In each role at least 40% of rows pooled over folds must lie in bins with lapse fraction in [0.05, 0.95]. Compute the fraction within each fold-role-bin before weighting by its row count. This retains the C5c row-share gate. The mixture range allows for the parent's known 17.21% lapse prevalence, below the balanced workload study's 20% cutoff.
- Any failed gate, incomplete run, invalid permutation, missing class or nonfinite calculation makes the analysis **invalid**. A repair requires a prospective, dated amendment. Report the original outcome. For a valid analysis, **pass** only if the CP tail fraction ≤ 0.05, observed gain exceeds the CP mean by at least 0.02, observed gain ≥ 0.02 and the paired lower endpoint > 0. Otherwise **fail**. Report the conditional tail and margin checks separately from the already known practical checks.

## Limits and evidence

Role-local exchanges can cross people and segments. They break person effects and temporal dependence between overlapping windows. Linear regression and score deciles cannot preserve every nonlinear eye–scalp relationship. The tail fraction is an approximate diagnostic under this scheme. No positive or negative result establishes a physiological mechanism or transfer to other devices. The earlier screens stand.

Check frozen inputs, alignment, role isolation, stable ties, permutations, refits, bootstrap, resume and verdict boundaries with generated tests. Use masked CPU only. Save code and input hashes, versions, gates, control summaries and aggregate null draws for independent review. Keep individual data, trial predictions, features, fitted parameters and checkpoints outside Git. No live events.
