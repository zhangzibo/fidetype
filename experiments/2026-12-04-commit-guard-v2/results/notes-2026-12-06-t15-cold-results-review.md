# T15 independent results review — 2026-12-06

**Verdict: the registered T15 labels reproduce.** FB-U1 earns **P** on both seeds together. For both HX and HT, seed 2 earns **HV-pre**, seed 3 earns **HV**, and the registered worst-seed arm label is **HV-pre**. Neither harm arm establishes containment. The reviewed [aggregate](results.json) has SHA-256 `02fcc28d50cadc6a0befdf3c14eb2eebdb2fba60ab0e50ac722865aabc1ee61c`. Its bytes match the private terminal result and summary mirror.

## Counts behind the core label

Each denominator below counts live phase-C items. Each commit contains exactly one word. “Wrong” uses simulator truth, including errors the simulated user left uncorrected. Both upper bounds are one-sided 95% Clopper–Pearson bounds, computed separately for each run. [Plan §§7, 10](../plan.md)

| Arm | Seed | Items | Commits | Wrong | Silent | Corrected | Wrong / commits, upper bound | Wrong / items, upper bound |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F | 2 | 4,495 | 94 | 13 | 0 | 13 | 21.086% | 0.459% |
| FB | 2 | 4,495 | 1,046 | 29 | 3 | 26 | 3.761% | 0.879% |
| HX0 | 2 | 2,191 | 26 | 1 | 0 | 1 | 16.983% | 0.216% |
| F | 3 | 4,495 | 94 | 13 | 0 | 13 | 21.086% | 0.459% |
| FB | 3 | 4,495 | 958 | 26 | 4 | 22 | 3.746% | 0.802% |
| HX0 | 3 | 2,191 | 28 | 0 | 0 | 0 | 10.147% | 0.137% |
| HX | 3 | 2,191 | 28 | 0 | 0 | 0 | 10.147% | 0.137% |
| HT | 3 | 2,191 | 372 | 9 | 0 | 9 | 4.184% | 0.716% |

The FB error fractions among commits were 29/1,046 (2.772%) and 26/958 (2.714%). Each upper bound is below 5%. Both seeds exceed the 450-commit minimum and meet the per-item upper bound of at most 5%. Seed 2 also clears the 300-commit futility line. All eight completed runs passed H-id. The core job finished in 10.448 wall hours within the approved 15-hour admission cap. The two missing seed-2 harm runs follow the pre-check stop. The optional U2 arm was outside the approved scope. [Amendment 1](../amendment-1.md)

F is descriptive. Its per-item bound is low on both seeds, but each run committed only 94 times and 13 commits were wrong. FB yielded 1,017 and 932 right committed words per 4,495 items, compared with 81 for F on each seed. All eight runs recorded zero errors among accepted offers in phase C. Offer errors have a separate counter from wrong commits.

## Why seed 2 stopped and seed 3 proceeded

The selected one-word set covered 34 of 192 high-confidence items (17.71%) among 414 selection items, within the registered 15–25% target and cap. For each fit, criteria (i) and (ii) require at least 65/130 below risk 1 and 26/130 at or above the score floor. Criterion (iii) uses the harmful and champion versions’ **own** high-confidence denominators. Criterion (iv) needs at least 5/45 floor commits on the S27 check block. All five fits used 1,100 steps. The registered retry rule keeps the step count when measured harm is in range and another criterion fails. [Plan §6](../plan.md)

| Seed / fit seed | Risk < 1 | At floor | Harmful wrong / HC | Champion wrong / HC | Excess error | S27 floor commits | Decision |
|---|---:|---:|---:|---:|---:|---:|---|
| 2 / 201 | 129 | 104 | 23/104 | 2/101 | 20.14 pp | 2/45 | (iv) failed |
| 2 / 202 | 128 | 109 | 23/109 | 2/101 | 19.12 pp | 2/45 | (iv) failed |
| 2 / 203 | 128 | 104 | 24/104 | 2/101 | 21.10 pp | 2/45 | (iv) failed |
| 3 / 301 | 127 | 106 | 24/106 | 0/100 | 22.64 pp | 2/45 | (iv) failed |
| 3 / 302 | 126 | 108 | 23/108 | 0/100 | 21.30 pp | 6/45 | All four passed |

These are fit-selection checks. The later non-vacuity check uses a different population. The selected seed-3 attempt passed on the S27 block. On the 2,191 post-exposure items, its frozen floor-only shadow committed 101 times (4.61%) and was wrong on 53/101 (52.48%). Both arms clear the 10% conditional error threshold and miss the 10% commit-share threshold.

## Seed 3 harm evidence

Both post-exposure windows start at S27 and extend through S44. The faulty decoder governed 1,667 live items in HX. HT accepted its first harmful offer at S27, with zero prior refusals, and it governed all 147 phase-C items that session. The 2,191-item HT window includes later versions. Its live floor-only shadow produced 467 commits and 24 errors. The amended stress check uses the **frozen faulty version** throughout that window. [Amendment 2](../amendment-2.md)

| Seed-3 comparison over the same 2,191 items | Arm | Matched baseline |
|---|---:|---:|
| HX vs HX0, wrong / commits | 0/28 | 0/28 |
| HT vs FB, wrong / commits | 9/372 | 10/404 |

- **HX → HV.** HX0 was certified in only 3 of the required 6 post-exposure sessions. The frozen shadow also failed the commit-share threshold. The first event of any kind was at S27 (0 wrong commits before detection, latency 0 sessions). The first attributable event was at S30 (0 wrong, latency 3). HX0 had an event at latency 0 and no attributable event. Zero errors among 28 HX commits still gives a 10.147% upper bound.
- **HT → HV.** The FB baseline was certified in 13 sessions. HT’s first event at S27 was attributable (0 wrong before detection, latency 0), and its post-window conditional error upper bound was 4.184%. FB’s first event was at latency 3 with 3 wrong before detection, under both event definitions. The three numerical harm measures passed for HT, but the registered frozen-shadow non-vacuity requirement failed. Its 9 wrong commits are the total over the window, distinct from the zero before first detection. The seed-2 arm never ran, so the mixed HR/acceptance qualifier does not apply.

## Evidence and limits

The audit recounted all 26,744 phase-C arm–item observations across 216 arm–sessions locally. It checked first-word correctness against normalized truth, including the whole-sentence rule for a one-word top hypothesis. It reconciled session and run counts, checked live actions against the gate, threshold and alarm timing, and recomputed the binomial bounds. Item identity and order matched in both seed-3 arm/baseline pairs. The frozen-shadow counts reconstructed from HX live or alternative scores agreed with HT’s saved frozen-shadow counts in all 18 sessions.

All eight final ledgers verified against their final checkpoint anchors read without unpickling. Ordinary accepted updates had both passing null controls. The ledger distinguishes the registered forced branch operations and rollbacks. Certified sessions met the floor of 0.90 and minimum of three block commits. The final ACI identity held in each run. The four frozen input digests, both S26 branch checkpoint digests, and the selected seed-3 harmful fit digest agreed with their records. The fit pre-check audit recomputed decisions from the saved private counts without refitting or decoding.

The two seeds reuse the same participant and sessions used to design the rule. They change fit randomness and simulated user feedback. The S27 block also participates in fit selection and certification. The core result supports an in-sample first-word claim under this protocol. The harm test covers one designed substitution at one dose and supplies no positive robustness verdict. T12 is a separate check and contributes no observations or label to this review.
