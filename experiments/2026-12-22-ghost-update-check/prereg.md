# Does a reserved check catch harmful probability updates?

2026-12-22 · [Design](../../wiki/questions/ghost-update-check.md) · [Source lock](freeze.json) · [Roadmap](../../wiki/questions/ghost-science-roadmap.md#g12-update-gate)

This is an offline challenge to a binary error detector's calibration gate. Can it reject updates that increase future Brier loss without rejecting most improvements? The threat controls only the proposed fit labels. The check labels, later labels, model, sensor inputs and clock are trusted. No detector, decision threshold, state event, command or live model changes. Review and commit both this plan and the implementation independently before opening inputs. Freeze deviations in a dated amendment before use.

## Source and exposure

Use the [three-visit study](../2026-12-21-ghost-iwane-fresh/prereg.md) on [Zenodo 6415455](https://doi.org/10.5281/zenodo.6415455) ([source and attribution](../../wiki/entities/iwane-2023-errp-multisession.md), CC BY 4.0). The roadmap describes prior work on this cohort. This is a new comparison on previously used recordings. No participant files or outcome reports were opened to design it. No new cohort, causal claim or deployment guarantee.

Use only the parent's two private primary tail caches, as in the [conformal replay](../2026-12-21-ghost-conformal/prereg.md). M0 is the personal eight-channel 358-sample model fitted on session 1 before its last two runs and Platt-calibrated on those two runs. Rotation other than zero is positive. Session 3 removes nonzero rotations below 20 degrees in magnitude before splitting. The parent skips the leading ceil(40%) of eligible trials per visit before quality exclusions in the remaining tail. Never load top-up scores, raw epochs or fitted parameters.

- Bind sources to the lock. Check the parent's frozen integrity gates I0 through I4, historical runner hash (allow LF or CRLF), parent lock and aggregate hash. Require the raw SHA-256 pair for the private archives to match the unique distinct pair in completed conformal run receipts bearing the pinned conformal freeze and code hashes. Check receipts only for provenance. No fallback to recomputation or a different cache. This establishes continuity with a previous replay, without independently validating raw acquisition.
- Read only person, index, y, M0__p, M0__abstain. Require unique archive keys, no pickle, aligned vectors, signed integer ordinals and indices, binary integer or Boolean truth, finite float64 probabilities in [0,1] and Boolean abstention. Require 16 sorted ordinals 0–15 each visit, globally unique nonnegative indices increasing within each person's visits including the boundary. Session 2 has 3,840 rows and session 3 has 3,483. Reproduce each visit's parent row and error counts exactly and pooled M0 Brier and abstention rate within 1e−8 solely for integrity. Recheck all inputs and code before output. A mismatch or numerical failure makes the replay invalid with no aggregate.
- Reset to M0 for each of 32 person-visits. Use every row including abstentions. The native veto stays fixed. With n retained rows require n ≥120 for every visit, otherwise stop with insufficient coverage. Let m = floor(n/3). Take the earliest m rows to fit, the next m for a trusted one-use check, and all remaining rows for the late audit. No borrowing across visits. Audit labels are sealed from fitting and checking. No early stopping or choices using audit outcomes.

## Proposals and decision

For each visit independently challenge the same incumbent in four parallel worlds, in order. Only fitting labels change. Use NumPy default_rng with SeedSequence entropy [1221, person ordinal, visit number (2 or 3), arm number (0 to 3)] per world.

| World | Supplied labels |
|---|---|
| Clean | Unchanged |
| Invert | All flipped, a deliberate poisoning stress |
| Shuffle | One permutation of the m labels, preserving prevalence |
| Noise | Flip exactly floor(m/5) uniformly selected positions without replacement using choice |

Let x be logit of M0 clipped to [1e−6, 1−1e−6] before taking logs. Fit q = sigmoid(a x + b) by unweighted mean binary negative log likelihood + 0.01 ((a−1)² + b²) / 2. Use float64, stable logaddexp and analytic gradient, SciPy L-BFGS-B starting at (1,0), no bounds, gtol 1e−10, ftol 1e−14, maxiter 500. Require success and maximum absolute gradient ≤1e−6. Fit even a one-class proposal to measure its ungated effect. Use original unclipped M0 as incumbent. No threshold search.

A fifth, separate **repair** challenge injects a known +2 log-odds shift into the incumbent (sigmoid(x+2)). Propose exact restoration of M0, positive slope one, using clean support counts. This checks sensitivity to a potentially useful change under imposed drift. It is not a learned gain. A no-change sanity check compares M0 with itself. No proposal is deemed beneficial by construction.

Lock each decision before reading late labels. Require at least three of each class in both the supplied fit and trusted check labels, positive slope, and both of these on the check block.

- Brier(old) − Brier(new) ≥0.001, with Brier the mean squared probability error.
- |mean(y−new)| ≤ |mean(y−old)| + 0.01.

Otherwise keep the incumbent. Never reuse the check to tune an arm. Require rejection of the no-change check. In the simulation each world has one proposal and no retries. The scenarios share rows for pairing. The implementation may verify whole-cache integrity before splitting.

## Scoring and paired controls

After decisions, Δ = new minus old Brier on the late audit block. Harmful means Δ ≥0.002. Useful means Δ ≤−0.002. All others are indeterminate. Count harmful proposals and refusals among them (caught), useful proposals and refusals among them (false rejections). Give ratios only for nonzero denominators. Also measure the fraction of material added loss refused, weighting each harmful proposal by Δ. Never infer harm from the attack name. Report the 128 learned proposals together and each condition, with the 32 repairs separate. Give no-op checks, aggregate role sizes and native abstention coverage.

Average audit losses within visit, then equally across conditions, visits and people. Report always accept, always keep, gated and expected matched-random Brier, plus paired gains (comparator minus gated) and 95% intervals. The primary mixture gives each learned world one quarter weight. This artificial mix is not a field attack frequency.

- **Matched random.** In each person-visit shuffle the four learned accept bits across the four worlds, preserving exactly the gate's acceptance count. Use the same rows and paired potential losses. The analytic acceptance probability is that visit's accepted fraction for each world. Compare the observed overall gated loss with 9,999 random assignments. Use default_rng(1222).integers(0,24,size=(9999,16,2)) indexing lexicographically ordered permutations of four positions, person-major then visits 2,3. Report mean, linear central 95% range and descriptive lower tail (1 + draws with loss ≤ observed)/10000. Count ties using identical reduction order.
- **Within-condition reference.** For each world including repair give the analytic random loss at its own decision budget. Randomly reassign whole people's paired visit decisions among the 16 people without replacement, within that world. The expected accept probability for each visit is the fraction accepted at that visit across people. This preserves arm and visit counts and paired decision patterns. Compute means analytically. No tail for this control.
- **Intervals.** Use one default_rng(1223).integers(0,16,size=(10000,16)) in ordinal order. Resample people, keeping both visits, all arms and both policies together. Use linear percentile intervals on unrounded person means and paired differences. Condition on the observed decisions and reference budgets. No trial bootstrap.

**Fixed screen.** Require at least ten harmful and ten useful learned proposals, each category spanning ≥5 people. Otherwise report insufficient evidence. Among learned proposals require catch rate ≥0.90, fraction of material added loss refused ≥0.90, false rejection rate ≤0.30, a strictly positive lower bound on gain over the primary matched random policy and matched lower tail ≤0.05. Require the lower bound on gain versus always keep ≥−0.002. Separately require ≥10 useful repairs across ≥5 people with false rejection rate ≤0.30. Insufficient repair support also gives insufficient evidence. All required for pass. No secondary rescue. Small sample, shared source model and previous exposure limit inference. This tests neither online rollback nor attacks on the trusted labels.

## Output and privacy

One masked CPU thread. The runner writes only aggregate.json under a new private study output directory. Keep provenance to reviewed source hashes, versions and checks. No path, identifier, per-person or per-visit row, score vector, fitted parameter, raw data or private receipt in the output. Keep no trial artifacts or console examples.

For any count partition require ≥3 distinct people in each nonempty cell, including its complement. For the three outcome categories withhold the whole partition if any category fails. Otherwise release each category's count and split by decision only if both nonempty sides have ≥3 contributors (an empty side is allowed). Withhold the corresponding rates and harm fraction whenever their split is hidden. No marginal decision totals. Publish learned arm count tables only if all four are fully releasable, else only the protected pooled table. Keep the repair table separate. Withhold the screen as insufficient evidence if a required count or split is suppressed. For losses withhold effects of sparse changing decisions and their revealing complements. If any arm has only one or two people accepting or only one or two refusing, withhold that arm's gate-dependent summaries and the learned breakdown of gate-dependent summaries as a unit if it belongs to the mixture. Apply the same check to the pooled decisions before releasing its comparisons or random reference. No per-visit breakdown. Publish only after independent outcome review.

When a decision split is hidden, keep the safe category total alone. Never release partial arm breakdowns that permit subtraction from the mixture. For a sparse primary loss split also omit the matched reference and withhold the screen. If only the breakdown is unsafe, keep the protected mixture. Always keep and always accept do not depend on the gate. Report abstentions only as a pooled count and fraction if both sides are safe.

Generated checks must cover identity, chronology and boundary errors, role isolation, altered late labels, attack budgets, trusted checks, ties, useful and harmful decisions, matched counts, paired intervals, privacy complements, invalid inputs and fresh-output enforcement. Run the participant replay only after independent review and commit of the plan and code.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-update-check/run.py --output g13-guard-01
```
