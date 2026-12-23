# Can a short second visit update the spatial filter?

2026-12-22 · [G1.3](../../wiki/questions/ghost-science-roadmap.md#g13-learning-the-detector-itself-not-only-calibration) · [Lock](freeze.json)

## Questions and exposure

1. Does updating the spatial filter improve error detection over spending the **same 80 new labels** on calibration alone?
2. With **only those 80 personal labels**, does a generic model from disjoint donors plus a personal update beat learning solely from the recipient? Also compare with the more data-rich personal models from question 1.

This offline screen reuses a studied cohort. Previous work on these visits is known. This is a new estimator and comparison, with no independent replication claim. Preparation used the roadmap, acquisition notes, source metadata, code and [parent registration](../2026-12-21-ghost-iwane-fresh/prereg.md). No new participant analysis or outcome inspection informed the plan. Review and commit both protocol and code before participant access. Amend prospectively if needed.

## Source and chronology

Use [Zenodo 6415455](https://doi.org/10.5281/zenodo.6415455), cursor rotation, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with [attribution and acquisition notes](../../wiki/entities/iwane-2023-errp-multisession.md). Derive new aggregate estimates. Use only the original archive and its extracted main files. Verify the registered SHA-256 and byte count, original provenance record, pinned sources, member sizes and CRCs, regular paths and unchanged input stamps. Never execute archive contents or use cached predictions. Stop on missing, duplicate, inconsistent or changed inputs.

Follow the parent's chronological rule and frozen label parser. All 16 people have three dated directories (YYYYDDMM). Use visits S1 and S2 only. Within each use direct run-folder text files in sorted order, omit empty runs and ignore nested extras. Require ten populated runs and 400 trials per visit per person. Match each run's ordered trials to rising edges of mask 2 on trigger:1, one to one. Require 512 Hz and the original channel order. Error means nonzero cursor rotation at the trial marker. No text values, angles, outcomes, dates, decoder flags or identities as signal features.

| Source | Role |
|---|---|
| S1 runs 1–8 | Source filter and templates, 320 trials per donor |
| S1 runs 9–10 | Old personal calibration only, 80 trials |
| S2 positions 1–40 (U) | Spatial update or local training |
| S2 positions 41–80 (V) | New calibration |
| S2 positions 81–160 | Unused buffer |
| S2 positions 161–400 (R) | Common locked evaluation, 240 trials per person |

Use one-based positions before any quality check. Require complete, finite 358-sample post-marker epochs for all used trials with no overlap inside a run. Require both classes in each source, old calibration, U, V and R per person. Check the parent pre-drop integrity totals of 5,120 S1 fit and 1,280 S1 calibration trials, 1,280 S2 top-up and 3,840 S2 evaluation trials with 1,571, 409, 376 and 1,160 errors respectively. These counts only verify inputs. Fail closed on a gate failure, nonfinite computation or missing prediction. No row substitutions, fallback fit or performance exclusion.

## Fixed estimator

Use stored microvolts as in the parent's unit clarification. Keep the recorded earlobe reference. EEG channels 1, 3, 4, 5, 8, 9, 10, 14 in acquisition order. Eye control uses all three electrical eye leads 17–19 with no inferred ordering. Process each channel in [marker, marker + 358) independently in float64. Linearly detrend, fourth-order Butterworth 10 Hz low-pass in forward and reverse directions within that epoch, retain every eighth sample starting at zero. This gives 45 points per lead. Use no between-trial filter.

Use a compact xDAWN variant with a fixed source template readout so the only detector update is spatial. For a block X let H0 and H1 be its class-mean channel-by-time matrices and N its average within-epoch sample covariance (time-centered, divisor 44). For a frozen filter use source moments. For an update, blend each of H0, H1 and N with the corresponding U moment, **75% source, 25% U**. For each class take the leading generalized eigenvector of H Hᵀ against N + 10⁻⁶ trace(N) I / channel count, normalized in that metric. Stack the two columns W. Score each epoch by the Frobenius inner product of X with W Wᵀ (H1_source − H0_source). Only W changes with adaptation. Normalize scores by their mean and population SD on the original classifier training rows under that W, floor 10⁻⁶. Fit the pinned unweighted Platt map (L2 0.001) on disjoint calibration labels. No clipping, threshold search or model selection. Use mapped probabilities for every comparison. Predictions precede evaluation scoring.

| Arm | Source | Spatial update | Platt labels |
|---|---|---|---|
| Old | Recipient S1 fit | None | Recipient S1 calibration |
| C | Recipient S1 fit | None | U and V |
| Vonly | Recipient S1 fit | None | V |
| A | Recipient S1 fit | U | V |
| K | Other 15 S1 fit | None | U and V |
| G | Other 15 S1 fit | U | V |
| L | U only | None | V |

For each held person pool only the other 15 people's S1 fit epochs for G and K. Their own S1 never enters those arms or L. A and C have identical prior and new label budgets. Vonly isolates the update at identical calibration size. G and L share the same U and V roles. Repeat A, G and L on eye leads alone (eyeA, eyeG, eyeL). Keep training, update, calibration and test times fixed across modalities. No joint EEG and eye inputs.

## Endpoints and controls

Average each person's AUROC (errors positive, ties half) and Brier loss equally over all 16. Report paired AUROC gain (left minus right) and Brier improvement (right minus left) for A versus C, Vonly, Old and eyeA, G versus L, K, A, C and eyeG, L versus eyeL, and eyeG versus eyeL. Use 10,000 shared whole-person draws with replacement, NumPy default_rng(1311), integers 0 through 15, shape (10000,16) in sorted roster order. Give two-sided 95% linear percentile intervals for means and paired differences conditional on the fitted models. Donors overlap across folds. Report pooled ECE per arm with ten equal-width bins, left-inclusive, 1 in the last, summing absolute bin gaps weighted by row share.

- **Event alignment.** For 999 draws permute R labels independently within each person and original run, preserving all class counts, block sizes, predictions and row pairing. One default_rng(1312), draw then roster then ascending run, shuffle indices in chronological order. Compare each primary paired AUROC gain (A−C and G−L) with its own null. Report null mean and (1 + draws at least observed)/1000 including ties.
- **Person matching.** For A also replace the entire 40-row U by another person's U, including its labels. Keep the recipient's S1, V and R. Recompute filter, score normalization and map for every possible donor. Use 9,999 uniform roster permutations rejected until no self-match, one default_rng(1313). Every donor serves once per draw. Report the observed mean AUROC, mean and central 95% of matched wrong-person means and (1 + draws at least observed)/10000. Descriptive only because identity is excluded.
- **Feedback sensitivity.** Repeat primary point differences on R after excluding trials with parent flag before marker or onset in [0,700) ms. No refit. Withhold the sensitivity if any person loses a class. Online feedback and movement may affect signals. Eye comparisons do not establish a neural mechanism.

**Independent research screens.** For A−C and G−L separately require mean AUROC gain ≥0.01 with paired lower bound >0, event tail ≤0.05, mean Brier increase ≤0.002 and candidate pooled ECE ≤0.10. Also require positive lower bound against the candidate's eye control. A additionally needs positive lower bound over Vonly. Report every condition and both verdicts. Claim person-specific matching support only if the A screen passes and its wrong-person tail ≤0.05. These are exploratory operational margins with no family-wise, live utility or safety guarantee.

## Execution and privacy

Use one masked CPU thread and a fresh private derived directory. Write only aggregate.json with group counts, estimates, intervals, controls, verdicts, versions and provenance. No per-run, per-person, per-fold or event output, identifiers, paths, raw samples, learned parameters or calibration tables. Release no subset with fewer than five people or ten rows or any subtraction revealing such a subset. Publish no flag counts or subgroup denominators. Release the all-person sensitivity only if the omitted set is empty or also meets these floors. No reliability cells. Generated checks cover chronology, marker alignment, signal parity, fit isolation, equal budgets, paired randomizations, gates and privacy.
