# Sensor layouts for ErrP and P300

Pre-registration, 2026-12-21. [Roadmap G5.1.1 and G5.1.3](../../wiki/questions/ghost-science-roadmap.md#g51-sensor-layout-search) · [freeze](freeze.json)

Which two, four or eight recorded sites rank highest on a small held-out screen? How well do those fixed panels transfer to later recordings, including under lower sample rates and extra noise? This is an offline ranking study. Its unit is a single cursor move or flash. It estimates neither device performance nor an approval rate.

**Stop before participant analysis until the plan and freeze, then the implementation and generated tests, have each passed independent review and been committed.** Record both commits. Any change needs a dated, reviewed, committed amendment before affected work. Prior [ErrP](../../wiki/questions/ghost-errp-results.md) and [P300](../../wiki/questions/ghost-p300-results.md) results, including some reduced layouts, are public. Their evaluation sets recur here. They stay out of this search. This is a new comparison on known cohorts.

## Inputs and site universe

Use only the two local sources below under the data root (FIDETYPE_BCI_DATA, else ~/bci-data). Verify the LF-normalized repository pins and original file SHA-256 values in the pinned inventories, including byte sizes where listed. Resolve unique paths inside the respective raw roots. Reject duplicate files, EEG runs, role overlap, header disagreement, malformed events, nonfinite EEG or changed site sets. Check file identity before and after reading. Normalize only CRLF to LF in repository pins. Never normalize input bytes. No private caches from earlier work.

- **ErrP, internal benchmark** throughout, including every derived report or joint table. [BNCI 013-2015](../../wiki/entities/bnci-013-2015-errp-dataset.md), CC BY-NC-ND 4.0. Use only the 12 MAT entries in the [inventory](../2026-12-19-ghost-datasets/provenance.json). Six people in numeric order, two sessions each, ten runs per session in file order. Verify subject, session, 512 Hz and 64 distinct EEG names after removing a trailing Status label. Use the [C2](../2026-12-19-ghost-errp/prereg.md) event mapping. Convert integral EVENT.POS from one-based to zero-based. Codes 6 and 9 are errors, 5 and 10 correct. Ignore non-action events.
- **P300.** [bigP3BCI v1.0.0 Study A RC](../../docs/p300-speller.md#data), [DOI](https://doi.org/10.13026/0byy-ry86), CC BY 4.0. Retain attribution and describe the transformations. Use all 130 EDF entries in the frozen manifest, 13 people in sorted order, one session each, runs in numerical order. Require 256 Hz (tolerance 0.001 Hz), 32 distinct EEG labels in µV. Use the pinned EDF and bigP3BCI readers and the [Study A checks](../2026-12-21-ghost-confirm-p300/run.py) for inventory, phase, onsets, codes, groups and labels. Require 36 trials each in Train and Test per person. Each trial has seven occurrences of each of the nine rows and eight columns. At StimulusBegin rising edges use the binary target-membership label. All 119 flashes count separately. No target text, grid position, code or trial index as predictors.

**Primary screens, 32 sites each.** Use the ordered list in the freeze, the complete [Study A montage](../../wiki/entities/bigp3bci-dataset.md), mapped by name after removing EEG_ and folding case. BNCI has 64 EEG channels. Use the 32 matching sites in the primary ErrP search. Require every match exactly once and align to the frozen order. No replacements or left/right mirroring. Keep the file reference. No common-average reference, extra sensor inputs or spatial preprocessing. These rules also apply to the supplemental screen.

**Supplemental ErrP screen, internal benchmark.** Search **all 64** BNCI EEG sites. Keep primary indices 0–31, append FCz, C1 and C2 in that order, then append the remaining 29 sites sorted by uppercase ASCII name. Derive this list solely from session 1 headers. Require the same names in all runs, align by name and seal the ordered list with the search. No reference or trigger channel is added. The smaller draw makes this supplemental ranking especially noisy. The two ErrP screens share people, fitting data, some screening rows and the final test set. They are dependent, and a difference between winners cannot isolate the effect of adding sites.

## Split and seal

| Task | Fit for ranking | Held-out ranking pool | Final evaluation |
|---|---|---|---|
| ErrP (internal benchmark) | Session 1 runs 1–6 | Session 1 runs 7–10 | Session 2, all runs |
| P300 | Train01–04 | Train05 | Test06–10 |

Fit within person, select one common panel per screen and size. Use all complete rows in the fitting block. For every run require aligned, in-range marker metadata and strictly increasing action or flash onsets. Use 0.8 s post-onset windows starting at the marker (410 or 205 native samples). Drop and count incomplete ErrP windows only at run ends. No dropped P300 flashes, amplitude rejection or pooling of samples across runs. Require both classes in each person's fit, screen and final blocks. Require identical retained rows for all panels and conditions.

For each person and class separately draw **16** screening rows without replacement from that class in chronological pool order. Use sorted indices from NumPy `default_rng([511, task, person, label]).choice(n, 16, replace=False)`. Task 0 is ErrP, 1 P300. Person is the zero-based sorted ordinal. Positive label is 1. Insufficient rows invalidate the task. Use these same draws for every primary subset. Sampling balances the search cost and people. Adjacent flashes can overlap. Whole files or runs separate the roles.

For the 64-site ErrP screen, index each sorted 16-row draw with the sorted positions from `default_rng([515, 0, person, label]).choice(16, 4, replace=False)`. These four positive and four negative rows per person are fixed across sizes and panels. Fit the same model on the same fitting block. Reuse the exact single-site scores for shared sites. Never draw replacements or rescreen ties on more rows.

Before decoding any final signals or labels, finish and seal all three searches and fixed comparison lists in private storage with their digests. File integrity checks may read bytes beforehand. An invalid task gets a sealed invalid status. Never replace a failed selection. No final information affects draws, winning sites, model choices or simulations.

## Fixed score

Use float64 µV, the original units of both readers. For each site and epoch with L samples, average each half-open bin with edges floor(jL/16), j = 0…16. Subtract the unweighted mean of the 16 bin means from each bin to remove offsets. No other temporal filtering at native rate. Fit independent single-site linear discriminants on the fitting rows:

1. For class c compute its mean vector m_c. Stack the residuals after subtracting each row's class mean. Set S = RᵀR / (n − 2). Require n > 2.
2. Let V = 0.9 S + 0.1 trace(S) I / 16. For zero trace or equal means assign a zero score. Otherwise solve V w = m_1 − m_0. The score is wᵀ(x − (m_1 + m_0)/2). No priors, calibration, channel weights learned across sites or abstention.
3. Quantize each single-site score once to the nearest 0.00001 (ties to even via `np.rint(100000 * score)`, store integer units). The panel score is its exact integer sum. Require finite values and safe arithmetic. Use int32 only when 16 times the maximum absolute integer fits, otherwise checked int64. Use checked int64 for final sums of more than eight sites. Never clip. This fixed resolution makes ties and split sums reproducible.

## Exhaustive held-out ranking

For each screen and size k enumerate all increasing site index tuples in lexicographic order. Count two units for each positive score above a negative and one for equality over **all** positive-negative pairs within person. Sum units U. Divide by twice the total number of pairs for the exact equal-person mean AUC. No cross-person pairs, pair sampling, pruning or approximate ranks.

| Screen | k = 2 | k = 4 | k = 8 | Pairs per person | AUC |
|---|---:|---:|---:|---:|---:|
| ErrP 32, internal benchmark | 496 | 35,960 | 10,518,300 | 16 × 16 | U / 3,072 |
| P300 32 | 496 | 35,960 | 10,518,300 | 16 × 16 | U / 6,656 |
| ErrP 64 supplemental, internal benchmark | 2,016 | 635,376 | 4,426,165,368 | 4 × 4 | U / 192 |

Precompute signed positive-minus-negative vectors per site. Cache sums for each increasing half-tuple of length k/2. For each prefix ending at zero-based site i in an M-site universe, join only to the last C(M − i − 1, k/2) half-tuples, skipping zero-length blocks. Those suffixes start strictly above i. Visit prefixes and suffixes in lexicographic order. Add in bounded batches and count positive plus nonnegative differences. For 64 sites and k = 8 this takes 635,376 cached vectors of length 96. Discard pair arrays after counting.

**Private rank index.** Stream one U per tuple, little-endian uint16 for the primary screens and uint8 for the supplemental screen. Its eight-site vector alone needs 4,426,165,368 bytes (4.43 GB). Check free space before starting. Use uint64 or exact wider integers for global indices, offsets, counts, histogram bins and ranks, including cumulative sums and combinations. Keep a histogram over the full possible U range per screen and size. Rank any tuple by its zero-based lexicographic offset, reading U there and returning 1 + the histogram count strictly above U. All ties share a competition rank. No dense rank array is needed. Report the top tie count. Choose the lexicographically earliest maximizer and verify its U by direct scoring. The winning screen AUC is optimistic. A tie-break does not show a better physical layout.

**Resume.** Write immutable consecutive chunks of at most 2²⁴ scores with atomic publication. Bind each to the ordered sites, screen, draws, fitted score digest and execution pins below. Track start offset, length, histogram, earliest maximum and SHA-256 of score bytes. Verify each completed range against its tuple positions, length, score bounds, digest and recomputed histogram and maximum before reuse. Continue in order from the next tuple, including within a prefix. Ignore unpublished temporary files. Reject overlap, gaps, stale pins or corrupt published chunks. Before sealing require exact tuple coverage, histogram sum and payload length for each row and size in the table.

## Independent evaluation and comparisons

Refit the same additive model within person on **all** fit and ranking-pool rows, including unsampled rows. Score every final row once per condition. Evaluate all three winners from each primary screen and **all three supplemental ErrP winners** on their respective final blocks. Keep all six ErrP selections, with separate screen labels, even on ties or coincidences. Evaluate identical panels once per task and condition. Do not choose between screens using session 2. Include all 32 shared sites together as the fixed reference and these comparisons.

- Both tasks: Fz Cz, Fz Cz Pz Oz, and F7 F8 T7 T8. The last four are a frontal/temporal proxy. They do not match AF7 AF8 TP9 TP10.
- ErrP (internal benchmark) only: Fz FC1 FCz FC2 C1 Cz C2 CPz. Use identical scoring and the file reference, without the prior detector's P9/P10 reference. Give this fixed panel a supplemental rank only.
- Native clean only: per screen and size, draw 99 distinct zero-based tuple indices from the whole size-specific search space with `default_rng([512, screen, k]).choice(count, 99, replace=False)` with 0 for ErrP 32, 1 for P300 and 2 for ErrP 64. Unrank indices by exact lexicographic block counts. Keep coincidences with fixed panels. Evaluate the mean over this list as a size-matched selection control. Never choose another panel from its final scores.

Report named winners and fixed comparisons with native screen AUC, tie count and rank within each applicable search universe, plus final AUC. Never assign a primary rank to a panel with any outside site. Use every positive-negative pair within person with half credit for ties and average people equally. Report paired winner minus all-32 and winner minus mean same-size control from its own screen. The latter compares selection to uniformly sampled layouts, without a significance test. No pooling of tasks. For later device mapping export exact electrode names, channel count, acquisition reference limitations and full available site list. Count a match only for identical sites. Mark approximations separately. No device endorsement.

## Rate and noise study

Use all named final panels including the supplemental winners, with unchanged splits and refits. Exclude the 99-panel controls from simulations. Cross native, 200 and 128 Hz with 0 and 5 µV RMS added white Gaussian noise per channel. Native clean is the identity control. Clean limited-rate and noisy native isolate the two changes. These are hypothetical constraints, independent of any brand.

1. Per continuous run and channel, convert clean native EEG to the selected rate with `scipy.signal.resample_poly` on time, reduced integer output/native ratio, Kaiser 5.0 window and line padding. Skip conversion at native. Treat validated rates as nominal. Place the marker at floor(native index × ratio + 0.5), length floor(0.8 × output rate + 0.5). No crossing run boundaries or changing labels. Invalid if any retained epoch fails. The offline filter can use nearby samples.
2. After conversion, add 5 times independent unit normal samples in float64 in the noisy arm only. Generate a continuous vector per run/site so overlapping windows share noise. Use `default_rng([513, task, person, session, run, site, rate, replicate]).standard_normal(n_samples)`. Sessions and runs are one-based (P300 session 1, runs 1–10). Site is the zero-based index in the ordered 64-site list for ErrP or the 32-site list for P300. Replicates 1–3. Share each realization across panels. Corrupt both training and evaluation under the same condition. Refit each time. No new search.
3. For each panel and condition average replicate AUCs within person (one clean run) before computing means and paired change from that panel's native clean AUC. Include the simultaneous noise and rate conditions. Noise is specified at the output sample rate. The simulation omits contact loss, reference changes, motion and electrode impedance.

For final mean AUCs and paired changes use linear 2.5th and 97.5th percentiles over 10,000 whole-person bootstrap resamples with replacement. Use one shared `default_rng([514, task]).integers(0, P, (10000, P))` matrix per task with P people. Intervals are descriptive, conditional on selection and fixed simulations. The same people contribute to screening and evaluation. No new-person inference, multiplicity claim, required AUC or post hoc rescue. Report negative results unchanged.

## Execution and reporting

One masked CPU core, isolated repository Python, no GPU or network. Test with generated data before any replay. Cover name mapping, role isolation, orientation, ties, nested draws, exhaustive small-universe agreement with direct AUC, rank lookup through the last 64-site tuple, offsets across 2³², mid-prefix restart and corrupt chunks, overflow, refits, noise reproducibility and sharing, marker boundaries, paired intervals and invalid inputs. Checkpoint to a fresh private derived directory for this study only. Bind checkpoints to the freeze, source hashes, input inventories, environment and completed ranges. Verify before resume. Never mix runs or publish partial rankings. Stop the affected task as invalid on any failed gate or integrity check. Record versions, seeds, code hashes, aggregate retained/dropped counts by role and class, rank checks and outcomes. Only aggregates and site names may enter the report. Keep raw and derived data, ranks, identifiers, text, individual scores and fitted parameters out of Git.
