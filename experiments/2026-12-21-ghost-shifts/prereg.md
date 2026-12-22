# Where does calibration error appear across six detectors?

2026-12-21 · [Shift diagnosis](../../wiki/questions/ghost-science-roadmap.md#g61-shift-diagnosis) · [Source freeze](freeze.json)

This is a retrospective diagnostic on existing test splits. Earlier aggregate results, the [calibration report](../../wiki/questions/ghost-calibration-report.md), producer code and private file schemas are known. No new participant calculations informed this plan. Review and commit both this plan and the implementation before opening participant values. Changes require a dated amendment before the affected analysis. No new detector, calibration fit on test outcomes, confidence guarantee or live-use decision follows from this study.

## Fixed inputs

Use all original scored test rows **before abstention**, with binary target y and probability p of y = 1. Preserve the parent exclusions and row order. Include people ineligible for a per-person AUC. Each opportunity appears once per arm. Never pool arms or datasets. The following order also fixes random stream numbers 1–7. Private locations below are relative to the data root. Use only local inputs.

1. **Error, internal benchmark** (BNCI 013-2015, CC BY-NC-ND 4.0). Use the [recalibration study](../2026-12-20-ghost-errp-recal/prereg.md) LOSO M1 beta map, the detector default. Positive = erroneous move. All six people contribute both sessions. For each test person, the cyclic next person calibrates and the remaining four fit. Read `loso__M1_beta__p`, abstention, y, subject and index in that study's derived `per_trial_predictions.npz`. Join by index to [original](../2026-12-19-ghost-errp/run.py) `epochs_cache.npz` metadata only. Require the exact concatenated LOSO test indices, matching subjects and labels, and M0 probability parity with the original LOSO Platt scores (maximum difference ≤ 1e−9). The earlier report used a different map and only held out session two. Do not mix it into this estimate.
2. **Surprise** ([bigP3BCI Study A RC](../2026-12-19-ghost-p300/prereg.md), CC BY 4.0). Use `within_full` single-flash scores for all 13 people, 32 channels. Target-containing flash = 1. Each person's Train01–04 fit, Train05 calibrates and Test06–10 supply the scores. This tests new runs in one visit per person. Each person has their own fitted model.
3. **Confirm** ([Toronto typing](../2026-12-19-ghost-emg-confirm/prereg.md), CC BY 4.0). Use `real` windows only. Space = 1, letter or rest = 0. Use both visits of all 19 people. Rebuild `make_folds(19)` with seed 20261219, test sizes 4/4/4/4/3, next four people calibrating and remainder fitting. A person's visits stay together. Get the visit from `cache/ghost-emg-confirm/v1/features.npz` session indices into `sessions.json`. Validate two distinct sessions per person, numeric roster order and fold roles. Concatenate in fold, test-person, then original masked row order (kinds 0/1/2). Require exact person, kind and y alignment. Reproduce the original LDA and calibration on the cached features with the original label-free session baseline and check every probability within 1e−9 and every abstention exactly. This guards against a silent visit misjoin.
4. **Workload, internal benchmark** ([STEW](../2026-12-20-ghost-workload/prereg.md), CC BY version unresolved). Use `derived/ghost-workload/per_window_predictions.npz`, primary `AE` with fit-only normalization. High-task condition = 1, rest = 0. Use all finite non-overlapping four-second windows. Verify subject, label and window order against the finite mask in the feature cache. Reconstruct the eight original folds of 34 fit, eight calibration and six test people. Each of 48 people has one protocol with two label-defined recordings. Treating those as sessions would encode the answer.
5. **Mattered** ([delayed replay](../2026-12-21-ghost-mattered-online/prereg.md), ds009147, CC0). No saved online scores assumed. Regenerate features under the parent's source, manifest, onset and validity checks in a fresh private study directory. Follow its `analysis.py` scoring mask and `_predict` for A+E `fixed60`. Use all 38 people and eight original person-disjoint splits with seven calibration people each. Fit-only population scale, unlabelled silent ranks 1–60 for personal baseline, score only ranks 61–120 with remember (1) or forgotten (0) responses. Keep other responses in history. Require 1,458 scored rows. Never substitute the earlier whole-session predictions. Blocks within a study visit give no repeat-visit estimate.
6. **Attention** ([ATTLAPSE](../2026-12-21-ghost-attention-lapse/prereg.md), CC BY 4.0). Primary E (28 eye features). Go lapse = qualifying press at ≥500 ms or missed response under the original event rule. Preserve the pre-stimulus cutoff and all quality gates. Verify the 224-file manifest and reproduce the 56-person roster in sorted order. Use the parent extraction checkpoints only as a complete set with matching slot indices and signature (parent SHA-256 of sorted JSON provenance). If unavailable, regenerate via parent extraction from verified inputs. Require identical aggregate data gate, eligibility and row counts. Reproduce `scoring.py` in ID then sample order. Seed 321, original two sampling strata, seven folds of eight, next fold for calibration, other 40 for fit. One visit per person. Probe segments are not visits.
7. **Attention sensitivity only**. Repeat item 6 with E+S (92 features), identical rows and roles. Report separately regardless of outcome. No selection or claim of incremental benefit.

### Provenance and stops

For items 1–3 the default archive is `derived/<parent directory name>/per_trial_predictions.npz`. Use the parent prefixes for p, abstain, y and subject (person and kind for confirm). Verify pins in `freeze.json` before and after processing. Private score bytes are unverified at registration. Before scoring, record private input digests, source hashes and environment versions privately and recheck for changes. Use read-only inputs, no pickle, no parent entry points that write outputs. Use the parent's approved manifest checks for any regenerated inputs. Keep any new extraction files outside Git in this study's private directory. Do not overwrite parent caches.

For attention, use the unique completed parent checkpoint set, slots 0–55 and `sha256(json.dumps(provenance, sort_keys=True).encode())` from the pinned aggregate. Verify parent code hashes and the manifest against that provenance. If no complete set exists, regenerate all slots. Reject ambiguous complete sets or failed checks. Never combine runs. For all arms use stored row order, or original source row order after masking for regenerated scores.

Require correct dimensions, roster and test coverage, valid indices, binary labels and flags, finite p in [0,1], disjoint fit/calibration/test opportunities and the stated separation of people or runs. For historical score-only archives verify the producer's split recipe and saved membership as far as recorded. Aggregate parity cannot authenticate individual rows or independently prove the original fit. Recompute the following anchors using **parent** bin rules and weighting. Counts must match exactly and unrounded scalar metrics within 1e−8 absolute.

- Error (internal benchmark) LOSO M1 ECE, Brier and abstention from the recalibration summary.
- Surprise, confirm and workload (internal benchmark for workload) pooled N, positives and pooled ECE from `reliability_bins`. Also match the parents' unweighted mean person ECE for surprise and confirm, and primary AE Brier and abstention for workload.
- Mattered and both attention arms, pooled prevalence, scored N, ECE, Brier and abstention from the corresponding aggregate.

On missing or protected scores, report unavailable. On input or parity failure, mark the affected arm invalid and withhold its estimates. A failed shared input invalidates both dependent arms. Continue independent arms. No reconstructed scores from reliability bins, averaged AUCs, threshold decisions or invented session IDs. Recovering unavailable inputs beyond the specified routes requires a new review.

## Estimand

Use float64. Set r = y − p (positive means underprediction). Assign p to ten equal bins with `searchsorted(arange(1,10)/10, p, side="right")`. This includes 1 in the last bin. For a partition H of the N rows define

    Q(H) = sum over nonempty cells c of (n_c/N) × mean(r in c)².

Use nested partitions 0 (all rows), B (bin), BP (bin × person), BPV (bin × person × visit). All terms weight opportunities. The primary table uses **squared percentage points** (multiply Q and differences by 10,000). The terms add exactly to the finest available binned squared calibration error.

| Term | Formula | Interpretation |
|---|---|---|
| Global offset | Q(0) | Squared average bias. Also give signed mean r in percentage points. |
| Map shape | Q(B) − Q(0) | Variation of pooled residuals with score beyond a constant offset. Together with offset this gives pooled map error. |
| Person | Q(BP) − Q(B) | Extra disagreement within bins across people, including fit and fold differences. |
| Session | Q(BPV) − Q(BP) | Extra disagreement across visits of the same person within bins. |

For a single visit per person label the BP increment **person and visit unresolved**. Show separate person and session as N/A. Use BP as the total. Never report missing components as zero. For each refinement give occupied cell count and fraction of rows in parent cells with at least two occupied children. If none can split, label the increment unsupported and retain the coarser total. Verify additivity and nonnegativity within 1e−12 before scaling.

Also report pooled ECE = sum over bins of (n_b/N) × |mean r in b| in percentage points, N, people, visit availability, prevalence, mean p, Brier and abstention fraction. ECE and Brier are separate summaries. The decomposition measures empirical binned calibration, with no within-bin resolution. Its order assigns interactions to deeper levels. Different score support, base rates, serial dependence, finite cells and fold-specific maps can all contribute. It cannot isolate biological causes or identify a correct recalibration function.

## Size-matched controls

For each supported increment use 999 draws without refitting. Use independent NumPy `default_rng(SeedSequence([20261221, arm, level]))` streams with levels 1, 2 and 3 below. Iterate draw then parent cell in ascending bin and sorted person order. Within each parent cell permute its vector of original residuals into its fixed row slots and recompute the increment. Skip parents with fewer than two children. This keeps every child count exact, including unequal sizes.

1. Map shape against random groups of the observed bin sizes over all rows.
2. Person (or unresolved) against random person groups **within each bin**.
3. Session against random visit groups **within each bin and person**.

For each give the reference mean, central 95% range (linear quantiles), observed minus mean without clipping, and (1 + number ≥ observed)/1,000. Also use level 4 for 999 independent Bernoulli(p) label vectors (`rng.random(N) < p`) at fixed scores and memberships. Recompute all terms including offset and give the same summaries. This gives a calibrated finite-sample reference allowing variance to depend on p. Neither reference preserves full temporal dependence. Tail fractions are descriptive, with no significance, pass, dominance or cross-detector ranking rule. No subtraction from the additive table.

## Known shifts to report

Include one section per signal. Distinguish historical observations, the supported contrasts above and unmeasured transfer risks. Cite the [prior curves](../../wiki/questions/ghost-calibration-report.md) and [visit inventory](../../wiki/questions/ghost-multisession-inventory.md). A score-bin pattern alone does not demonstrate a change over time.

| Signal | Evidence already known | Limits to retain |
|---|---|---|
| Error, internal benchmark | High-score overprediction under Platt persisted in part under [beta](../../wiki/questions/ghost-errp-recal-results.md). A [separate replay](../../wiki/questions/ghost-iwane-fresh-results.md) found different top-up behavior across visits. | Calibration person, visit, error prior and task can differ. Six people give weak evidence about other devices. |
| Surprise | Midrange target probability was underestimated. | Person-specific fitting, flashing scheme, target frequency and montage limit transfer. No measured day shift or subjective surprise. |
| Confirm | Pooled ECE hid larger individual gaps. Upper bins were sparse. | Electrode placement, session baseline and typing mix may shift. Full-session baseline is retrospective. Space presses do not validate designed gestures. |
| Workload, internal benchmark | Pooled curve changed residual sign near the decision region. | Condition, recording order and artefacts can coincide. No separable day effect or graded workload label. |
| Mattered | [Past-only replay](../2026-12-21-ghost-mattered-online/README.md) failed the memory screen. | History length, study position and recall prevalence may shift. No measured transfer to personal importance. |
| Attention | [Both screens failed](../2026-12-21-ghost-attention-lapse/README.md) despite low pooled ECE. | Person, time on task, earlier responses and probe context may differ. No measured day effect or basis for alerts. |

Publish only aggregate tables and checks, with an explicit **internal benchmark** label on every BNCI and STEW output. No individual, visit, trial or small-cell values, identifiers, examples, fitted parameters or private paths. Suppress any reported subset with fewer than five people or ten rows and any complement that would reveal it. Before execution test synthetic joins, role isolation, score parity failures, exact bin boundaries, known offset/shape/person/visit cases, sparse and single-visit designs, null cell sizes, deterministic draws and privacy. Use one masked CPU thread. No network or hardware.
