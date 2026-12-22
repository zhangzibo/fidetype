# Can an unlabelled eye-electrode baseline help a scalp EEG forecast?

2026-12-22 · [Design](../../wiki/questions/ghost-person-model.md) · [Frozen inputs](freeze.json) · [Science roadmap](../../wiki/questions/ghost-science-roadmap.md#g72-person-model-across-sensors-p21-23)

**Question.** For a new person with an early electrooculography (EOG) baseline, can we estimate a scalp EEG baseline that improves the probability of a later slow or missed Go response? At prediction time the transfer arm uses current scalp features and one fixed setting derived from earlier EOG. It receives no current EOG features, personal response labels or early scalp features.

**Exposure and boundary.** This is a new offline analysis of previously studied [ATTLAPSE](https://doi.org/10.5281/zenodo.17314289) recordings (CC BY 4.0, [attribution](../../wiki/entities/attlapse-sart-dataset.md)). We know the earlier [lapse](../2026-12-21-ghost-attention-lapse/README.md), [conditional](../2026-12-21-ghost-attention-conditional/README.md) and [calibration](../2026-12-21-ghost-shifts/README.md) findings. Prior screens did not establish useful lapse discrimination. The late blocks are untouched by fitting and selection in this analysis. Earlier studies used these data. No new outcomes informed this registration. Independently review and commit both the plan and the implementation before participant access. Any change needs a dated reviewed amendment before use.

## Inputs and time isolation

Use the [parent protocol](../2026-12-21-ghost-attention-lapse/prereg.md), loader and gates for all 56 people. Verify the frozen sources and complete 224-file manifest. Use the parent checkpoint set only if uniquely complete with slots 0–55, correct indices, signatures and parent provenance as in the [shift replay](../2026-12-21-ghost-shifts/regenerate.py). Check the signature against SHA-256 of the parent aggregate's provenance serialized with Python `json.dumps(provenance, sort_keys=True).encode()`. Retain segment indices. If no complete set exists, extract all rows with the parent loader under a fresh private study folder. Never mix runs. Reject ambiguous sets, mismatches or changed inputs. Check the parent aggregate data gate exactly. Full-record outcome counts serve integrity only. Do not gate eligibility on lapse counts or previous performance.

Use the same retained rows for every arm. Each 2,048 Hz Go marker s uses samples [s − 8,397, s − 205). A lapse is a qualifying response at least 1,024 samples late or no response in [s + 205, s + 3,072), using the earliest qualifying press. Keep parent probe boundaries, timing and joint signal-quality exclusions. The shared validity mask uses both sensors. This tests feature access on paired valid windows, without simulating sensor failure.

Preserve sorted ID then sample order. Require finite float64 feature rows with 28 eye columns E and 64 scalp columns S, binary labels and ordered segment numbers 0–14. Use these fixed roles in **every** fold.

| Segments | Use |
|---|---|
| 0–4 | Use exactly the earliest 128 retained rows per person for unlabelled settings. Discard remaining early rows. No labels. |
| 5–9 | Use all retained rows of fitting people for classifiers and of calibration people for probability maps. Ignore held-out people's middle rows. |
| 10–14 | Seal for final evaluation. Score each person only in their held-out fold. No updating, centering on late rows, threshold selection or model choice. |

Require all 15 segments represented and ≥128 rows per person in each of the three periods before early truncation. Otherwise report insufficient coverage and stop. No borrowing across periods. Require no feature or response window crossing these boundaries. Within-period windows may overlap.

Use the parent's `scoring._folds` (seed 321). Each of seven folds has four people from each of two identifier-prefix strata. Test fold k, calibrate on (k + 1) modulo seven, fit on the remaining 40 people. Verify disjoint people and both classes on the middle fit and calibration sets. Use prefixes solely for sampling and matching. Never infer diagnoses or use demographics, probe meaning, behaviour features, labels from settings windows or identities as predictors.

## One transfer direction

1. From the parent feature order reshape E as (2 halves, 2 leads, 7 features) and S as (2 halves, 8 sites, 4 bands). For each person average over the 128 early windows and both halves in float64. Keep the three log-power features per eye lead (last three columns) as a six-number source setting u. Keep the 32 site-band log-power means v as the target setting. Flatten in parent order. Use the full 14 eye means only for the eye self-centering control. This tests whether stable differences in electrical power carry across electrode groups with a small source summary.
2. Learn the correspondence **only from the 40 fitting people's paired settings**, with equal person weights. Standardize each column of u and v separately by its fitting mean and population SD floored at 1e−6. Call the matrices U and V. Solve `(U.T @ U + 40 I) W = U.T @ V`. The penalty is fixed at one on mean squared loss. No outcome enters this ridge fit.
3. For each calibration and test person compute `v_hat = mean_v + sd_v * (z_u @ W)` with the same fitting statistics. No tuning, clipping or test-group moments. Center a window by subtracting the specified setting from each half in the matching column order. A transferred setting stays constant across all later opportunities.

The setting estimates a sensor offset in log-power units. Shared ocular artefacts, hardware and task context can explain a correspondence. A static offset in a linear score changes a person's intercept. It cannot improve within-person ordering under the same monotone map. The primary measure therefore evaluates probability accuracy.

## Arms and probability maps

Fit one readout each for S, S-own, E, E-own and E-static below. On middle fitting rows standardize the indicated features by column using fitting means and population SDs floored at 1e−6. Use the pinned `errp.logistic_fit` (balanced, L2 0.1) and `logistic_score`. For each readout fit an unweighted `platt_fit` (0.001) on the eight calibration people's middle scores and labels only. Use `platt_apply`. T gets a separate map on transferred calibration scores. No label from the held-out person enters any parameter used to predict them.

| Arm | Inputs and frozen parameters |
|---|---|
| S | Current scalp alone, population normalization |
| S-own | Current scalp centered by own early v |
| E | Current eye alone, population normalization |
| E-own | Current eye centered by own 14 early eye means |
| E-static | Six early eye means u repeated across that person's rows. Checks whether the source alone predicts a stable risk. |
| C | Constant middle fitting-row prevalence, no Platt fit |
| T, primary | S-own readout including its fitting standardization. Substitute v_hat for v on calibration and test. Apply T's map. |
| Z, no personal setting | Identical T readout and map. Substitute the fitting mean of v for every test person. |

S-own and the separate baseline prediction check may use test v. Keep that array outside T and Z. E and E-own alone may use current eye features. Freeze every prediction before adjoining late labels. Check dimensions, parameter finiteness and probabilities in [0,1]. Stop on any failure. Score every retained row without an abstention filter or action.

## Wrong-person control

For T replace each test person's entire u by another test person's u **within the same fold and prefix**. Keep a donor fixed across all that recipient's rows. Recompute v_hat with the same W. No refitting or recalibration. Preserve the 128-row donor budget, recipient rows, labels, folds and group sizes. Each donor serves once per draw. Never move individual trials.

Enumerate the nine fixed-point-free permutations of four positions in lexicographic order. With one `default_rng(7221)` draw `integers(0,9,size=(9999,14))`, columns in fold order then P, T, people sorted within group. Precompute all four possible donor predictions per recipient. Use the same assignments for the baseline and forecast checks. This reference asks whether the correct pairing helps over equally sized wrong pairings. Its tail is descriptive because identity assignments are excluded.

## Endpoints and fixed decision

- **Forecast.** Compute each person's mean late Brier loss, then average the 56 losses equally. Gain versus each control is control minus T. Include every person, even if their late labels have one class. Report paired gains, raw losses and intervals. For wrong-person draws use the same mean loss.
- **Baseline check.** After predictions are locked, measure the mean over 32 components of `((v_hat − v) / sd_v)²` per test person. Compare with substituting mean_v and with wrong-person settings. Average equally across people. This secondary check tests whether transfer estimates a baseline even if forecasting fails.
- **References.** For each wrong-person loss distribution report mean, linear 2.5% and 97.5% quantiles, mean minus correct-pair loss and lower-tail fraction `(1 + count(loss <= correct loss)) / 10000`. For paired intervals compare each recipient with their mean loss over all three eligible wrong donors.
- **Uncertainty.** Use one `default_rng(7222)`. For each fold then P, T, sample four sorted-person positions with replacement using `integers(0,4,size=(10000,4))`. Concatenate columns in that order. Carry all arms, settings and blocks for the same person together. Report linear percentile 95% intervals on unrounded means and paired differences. No trial bootstrap. Intervals condition on the fitted models and donor pools. Overlapping training sets and shared donors limit inference.
- **Calibration.** For every named arm report pooled prevalence, mean probability, signed bias (observed minus predicted), pooled ECE and the unweighted mean of each person's absolute mean residual. ECE uses ten equal-width bins, left inclusive, 1 in the last (`searchsorted(arange(1,10)/10, q, side="right")`). Weight absolute observed-minus-predicted bin gaps by row fraction and sum. Report pooled reliability counts, mean predictions and observed fractions subject to suppression. Include paired intervals for personal absolute bias differences (control minus T).

**Transfer screen.** Require all validity gates, T Brier gain ≥0.001 against **both** S and Z with both paired lower bounds >0, positive gain over mean wrong donor with paired lower bound >0 and wrong-person forecast tail ≤0.05. Also require T pooled ECE ≤0.05, absolute pooled bias ≤0.03 and mean personal absolute bias at most S + 0.01. These are operational research margins on the probability scale (Brier in squared probability units). A reduction in baseline error alone cannot pass.

**Stronger comparison.** Report separately whether the transfer screen passes and T also beats S-own, E, E-own, E-static and C by ≥0.001 Brier each with all paired lower bounds >0. No picking the weakest comparator. Report every result including failures. Neither screen establishes family-wise significance, calibrated confidence for each individual, biological specificity, independent-device transfer, drift safety or a live alert. EOG is distinct from gaze. One session and two electrode groups leave [the broader parent](../../wiki/questions/roadmap-standard.md#p21-23-person-model-across-sensors) open.

## Execution and reporting

Use one masked CPU thread. Record version and input receipts privately before scoring and recheck at completion. Generated tests must cover period boundaries, disjoint roles, feature layout, fit-only scaling, donor permutations, fixed recipient counts, ties, null direction, paired intervals, calibration and disclosure limits. With the validity mask fixed, mutating test early scalp, middle rows, late EOG or any test labels must leave that person's T forecasts unchanged. Check that a different early EOG setting can change them.

Only group summaries, checks, software versions and reviewed source hashes may leave the private directory. No identifiers, individual settings, donor matrices, fitted parameters, raw data, trial predictions or per-person estimates. Withhold any subset with fewer than five people or ten rows and revealing complements. For reliability, if any populated bin is unsafe, withhold the whole bin table for that arm. Do not publish fold or prefix results.
