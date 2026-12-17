# Can B1 certify a good encoding moment for each person?

2026-12-16 · Retrospective feasibility check for [P16-11](../../wiki/questions/roadmap-standard.md#p16-11-b1b-memory-state-gate-with-per-subject-targets). Committed aggregates and generated examples only. No new fits, threshold selection or participant-level records.

**Keep B1b open.** The existing split cannot give each person an independent session-level certificate. A preregistered comparison of within-person excess on the next session is still possible in principle. It would need an eligibility check for the new null. The public counts do not establish its feasibility for every person.

## The original question and the new one

The [plan](plan.md), [amendment](amendment-1.md) and [runner](b1run.py) use earlier sessions for training, the penultimate session for calibration and the last session for testing. Each person's order lists fit the Platt transform. In B1, the pooled order recall rate was 594/2,352. The [G+ gate](results/gate.json) targeted this rate plus 0.10, or 0.35255. It certified at 0.54 with 52 recalled among 126 flags on 5,088 certification words.

The [test summary](results/summary.json) gives mean within-person AUC 0.5743, 208/7,200 flags (2.89%, below the 360 needed for 5%) and 130/208 wrong flags (62.50%). Only 12 of 30 people had any flags. The subject-bootstrap 95% intervals were 1.06–5.44% for flag rate and 56.40–70.75% for wrong flags. N1 certified in 14/20 runs and N4 precision was 0.3443 against a 0.2849 limit. Outcome C stands.

The [exploratory diagnosis](results.md#diagnosis-exploratory-not-pre-registered) compares 0.375 precision with a flag-weighted **test** base of 0.285. The 0.090 difference cannot evaluate a gate fitted to each person's **order** rate. Changing the target changes which thresholds pass and who gets flagged. An unflagged person's precision is undefined.

## What one certification test could detect

Let b be one person's order recall fraction, τ = b + 0.10, and m the number of flags at one fixed threshold. B1's [precision test](../../src/fidetype/trust/precision_bound.py) compares the upper binomial tail for recalled flags with δ = 0.10. For 0 < τ < 1, even m successes need τ^m ≤ δ. An order rate ≥0.90 puts the target outside the open interval. Prespecify how to report such people without clipping or dropping them after seeing test results.

For independent Bernoulli outcomes, let h be the smallest success count with Pr[Bin(m,τ) ≥ h] ≤ δ. If none qualifies, power is zero. Otherwise power at true precision p is Pr[Bin(m,p) ≥ h]. These illustrative alternatives set p = τ + 0.10. They do not estimate B1b performance. Counts are **flags**, not opportunities. The last two columns use Bonferroni δ = 0.10/30 for a possible simultaneous claim.

| τ | p | All-correct minimum | First m with ≥80% power | Simultaneous minimum | Simultaneous first m with ≥80% power |
|---:|---:|---:|---:|---:|---:|
| 0.20 | 0.30 | 2 | 88 | 4 | 235 |
| 0.35 | 0.45 | 3 | 111 | 6 | 302 |
| 0.50 | 0.60 | 4 | 115 | 9 | 313 |
| 0.60 | 0.70 | 5 | 105 | 12 | 293 |
| 0.80 | 0.90 | 11 | 63 | 26 | 170 |

Power can fall when the integer cutoff increases. These are first crossings for one eligible test. The actual ordered chain can stop earlier. A random flag count, uncertainty in b, session drift and dependence within lists also change power. Thirty tests each at 0.10 do not preserve B1's “any certificate” null. If independent and each false-positive probability were exactly 0.10, at least one would occur with probability 1 − 0.9^30 = 95.76%. Define the family before applying the 4/20 N1 rule.

## Which unit is independent?

The [run record](results.md#run-record) has 99 sessions for 30 people. Training used 39 sessions. Calibration and test used 30 each. The 620 calibration lists split into 196 ordering and 424 certification lists. No person invoked the short-session exception F10.

| Hypothetical unit | Support per person | Power at τ = 0.35, p = 0.45, δ = 0.10 |
|---|---|---|
| Independent session | One calibration session shared with ordering, zero separate certification sessions | Even one independent flagged session could not pass. |
| Independent list | 424/30 = 14.13 certification lists on average | At 14 flagged lists, 8 successes needed, 25.86% power. |
| Independent word | 5,088/30 = 169.6 certification words on average | At 170 flags, 68 successes needed, 91.78% power. At 8 flags, 6 needed, 8.85% power. |

The list and session examples require a defined binary outcome, for example one prespecified flagged word per cluster. They would weight clusters differently. Treating all flags in a list as independent or counting one entire session as many independent lists does not justify word-level certification. At the illustrative 111-flag requirement even flagging every list could supply at most three people. At 302 flags even all 5,088 words could supply at most 16 people. These are capacity ceilings for the examples, not rules for B1b.

At least 21 of the 30 people have only three sessions because there are only nine sessions beyond the minimum. Reserving a separate session each for training, ordering, certification and testing for everyone would need at least 120 sessions. Even this would give just one certification session per person. At τ = 0.35, three error-free independent flagged sessions plus training, ordering and test would need six sessions per person. The [original source inventory](plan.md#subjects-fixed-now) lists only five of 74 eligible people with at least six sessions. This rules out that specific design for the full cohort.

## Can labels be exchanged across people?

Fix base-rate strata from ordering information alone, without using test labels or the old results to tune bins. Specify the exchangeable label block and match its layout across donors, including session roles, list lengths and serial positions. For a whole-block reassignment without self-donations within compatible cells of sizes n_j, the eligible count is the sum of n_j over n_j ≥ 2. A cell of two has only one swap. Twenty draws need not be twenty distinct assignments. Report singletons, matched coverage and distinct assignments. A forced swap is a diagnostic control. An exact randomization test needs its own exchangeability argument and reference distribution.

The aggregates do not give joint rates and layouts. For example, assign 14 people six order lists and 16 seven lists of 12 words each. This gives exactly 196 lists. Assign 20 total lists to the first group and 21 to the second, adding one list to four people in the second group. This gives 620 lists and respects floor(total/3). Within the resulting groups of 14, 12 and 4, give each person respectively 18, 21 and 21 recalled order words, then add three recalls each to two of the last four. All 594 recalls are accounted for and everyone has an exact rate and list-count peer. Alternatively distribute 11–24 recalls across the first 14, and 14–28 plus 34 across the other 16. The same total permits **zero** exact rate and list-count peers. These are generated allocations, not reconstructed participants. Coarser strata can change eligibility but need justification. Whole-session compatibility can only add restrictions.

## A defensible narrower comparison

Before a new run, register the cohort, target, handling of empty flags and single-class sessions, multiplicity, matching, seeds and null decisions. Check eligible counts without opening evaluation outcomes. Keep unmatched people visible and compare matched real and null results on identical support. Preserve all B1 controls including the 20 full N1 refits, N2 and N3a invariance checks, N3b session-spectrum noise, N4 shuffled signal and N5 constant reference. Include behaviour-only and pre-stimulus comparators. For the new null, specify which labels are conditioned on, rerun all affected fits and gates, and keep evaluation labels out of selection.

Report AUC, flags/words, wrong/flags and intervals, plus per-person flag counts and precision relative to each person's base. One descriptive pooled contrast is the sum over flagged words of (recall − own order rate), divided by total flags. Report both flag weighting and equal-person summaries, their denominators and zero-flag cases. Resample people with paired arms intact. A shared fitted threshold requires refitting inside resamples for training uncertainty. One later session per person can assess a cohort contrast, not within-person stability across future sessions. Disclose prior B1 use. No B1b outcome or exact future-session guarantee follows here.

[Aggregate and generated checks](test_2026_12_16_per_user_feasibility.py)
