# Reciprocal swap gates on public activity patterns

2026-12-16 · P15-21 · Prospective methods registration for `fidetype.halluc/0.3`

**Pending independent review and publication.** Do not implement or evaluate the new enumeration until this document has passed independent review and its exact bytes are committed and published. Record the publishing commit and SHA-256 of this file from that commit in the subsequent study record. Amendments require the same process before enumeration. Preserve and disclose any deviations.

## Scope and prior information

This registers the statistical rule and a generated study independently of any decoder or cohort. The [protocol](plan.md) and scorer below already exist. The [earlier calculation](activity-error-results.md) examined IID rows and a particular shared-sign construction with a balanced split and an odd-row extension. Those patterns and prior checks were known at design time. The new question is whether the directional pass requirement controls boundary error **over every allocation of activity**, allowing arbitrary dependence of the two signs in a reciprocal block under specified conditional marginals. Use exact enumeration in place of Monte Carlo. Do not choose an allocation from observed pass rates.

This is neither an admission receipt nor adoption of a benchmark default. Do not create a cohort `registration.json`, open private outcomes, assign donors to old trials, rescore a system or change 0.1 or 0.2 cards, commands or readers. A future evaluation needs a separately reviewed system, cohort, IID sampling frame, orientation, two different references per block, complete source and donor assignments and an approved registration digest before outcome access, as specified in the protocol. Historical dependence and historical false-pass rates remain unidentified.

## Frozen inputs

Use raw Git blob bytes from `0389a246cd391026b631be9ff523de8fb4cb432d`. Verify SHA-256 before any study calculation. Do not hash checkout line endings.

| File | SHA-256 |
|---|---|
| [Protocol](plan.md) | `2dc33769bee997a1959ad33d6d406d3b1ea37044c016bdc64403cf2b220ce4e5` |
| [0.3 scorer](../../src/fidetype/benchmark/hallucination_v03.py) | `7617a1509a915133a1f9c5ef549fdfc87fe181ac83cc0c11ec779775a286fa97` |
| [Paired test and constants](../../src/fidetype/benchmark/hallucination.py) | `f78b312f8871af7f2220174c2bf21c259e5f03a06910a8872f83261c0eb9adff` |
| [Binomial bounds](../../src/fidetype/utils/binomial.py) | `b02d8e114615d5106948c10c6dbdb44780aa8609d96dbfaac845031a221660a3` |
| [Public inventory selector](activity_error.py), `committed_patterns` only | `00b483bf6f47dbfc893d16e641bfb38f186b8667f8ea5b8bc945b257977a32e2` |

Use the selector's pinned card revision `1e944799daaaab6e3f9961a2ce5189244d20c4af`. Scan tracked `*.card.json` under `benchmark/results` and `experiments` for protocol `fidetype.halluc/0.2` with swapped status `run`. Retain the previously documented inventory of 42 cards and 19 distinct `(n,n10,n01,n11)` patterns, including zeros, both fluency modes and repeated counts. Record paths, blob identities and multiplicities. Cross-check against the frozen registration revision for the same set of paths and paired counts. Halt on drift, absent inputs, malformed counts, inconsistent totals, changed rules or digest mismatch. Multiplicity is provenance only. Never treat cards as independent replicates.

## Unit and decision rule

One block supplies two rows, A as source with B as donor and the reverse. In a row let R be real commit and S be unsupported swapped commit against the **source** reference. Activity is the union `R or S`. A supported swap without R is inactive. Verify `m = n10 + n01 + n11`, `Y = n01 + n11`, real commits `n10 + n11` and `0 ≤ Y ≤ m ≤ n`. A simultaneous real and unsupported commit counts once in activity and once in Y. Do not substitute discordances, total commits or all swapped commits. Retain the observed cells as descriptors. Condition the generated relative check on activity alone, without fixing historical Y or forcing any observed overlap to disappear from m.

Use the unmodified `paired_swap_test` separately in both directions. For direction d with t active rows and y unsupported commits, pass only if t > 0 and the one-sided 95% Clopper–Pearson upper limit for y/t is strictly below 1/3. This corresponds to a ratio limit of 1/2. The minimum evidence rule of 25 and the n01 lower bound distinguish fail from insufficient after a non-pass. Neither creates a pass. Require **both** directions to pass and the absolute gate below to pass. Any failure dominates, otherwise an unresolved gate prevents a pass. Null and scrambled controls retain their separate rules outside this swapped-track study.

## Primary enumeration · relative gate

1. For each pattern enumerate every integer a from 0 through m. Direction A has a active rows and B has b = m − a. Include mirror allocations and empty sides. This is a count envelope. For a realization use n synthetic blocks per pattern, enough to accommodate every split. For each allocation the number of blocks active in both directions can range from `max(0,a+b−n)` through `min(a,b)`. The bound below is invariant to this intersection. An overlap between active directions is distinct from n11 within a row.
2. Also report the size-matched subset for even n using N = n/2 complete blocks, restricting both counts to at most N. For odd n use N = (n+1)/2 complete synthetic blocks with one extra inactive row, labelled as a sensitivity scenario. In either subset replace n by N in the intersection range. Never call an unpaired historical row a reciprocal block. No assignment of historical activity to directions is inferred.
3. Fix both active sets before generating signs. Conditional on those sets, use independent blocks. In each direction the active S indicators must be independent Bernoulli with common probability q_d across its active blocks, including those also active on the other side. Within a doubly active block allow any joint law with these marginals. At the simultaneous boundary set both q_d = 1/3. An active S may coexist with R. For the least favorable ratio-boundary construction take S-only with probability 1/3 and R-only otherwise. The construction replaces signs, not activity.
4. For each t define c(t) as the largest integer y in [0,t] satisfying
   `20 × sum_{j=0..y} choose(t,j) 2^(t−j) < 3^t`.
   Use −1 for t = 0 or an empty passing set. Let F(t) be the same sum through c(t) divided by `3^t`, zero for an empty sum. This is the exact marginal pass probability at the boundary. Use integer comparisons and rational probabilities throughout. Check the entire cutoff against the frozen paired test on generated counts, including overlap examples and empty directions.
5. For each allocation record `U(a,b) = min(F(a), F(b))`. Passing both is a subset of each marginal pass event. This gives an upper bound for arbitrary within-block coupling. Do not multiply probabilities or assume the bound is attainable. Report the maximum **of the bounds**, all maximizing allocations, and both marginal tails for every pattern and subset. Do not describe this as the exact supremum of joint probabilities.
6. **Asymmetric null check.** If only A is at or beyond its adverse boundary, use `F(a)` alone, and symmetrically `F(b)` for B. Use zero joint pass probability if either direction cannot pass at any count. Report both cases and their maximum over allocations separately. The minimum of two boundary tails is not justified when only one marginal is constrained.

For positive activity probability, `q_d = P(S)/P(R or S)` within the relevant directional law. If `P(S) ≥ P(R)/2`, then `P(R or S) ≤ P(R)+P(S) ≤ 3P(S)`. Overlap cannot weaken this inequality. Higher q reduces the lower tail. Zero population activity yields no pass. Write the risk constraint as an inequality even when real commits have probability zero. A violation of the equally weighted pooled inequality implies a violation in at least one direction.

The fixed-set model requires the stated conditional sign marginals. General IID reciprocal blocks can associate one side's sign with activity on the other. For the protocol-level marginal argument condition only on the adverse direction's **own** active set, apply its binomial bound, then average over that set. Do not claim that the simultaneous-boundary conditional minimum holds after conditioning on both sets under every IID block law.

## Absolute check · all blocks

Use both prespecified block counts per pattern (n and the size-matched N above), deduplicating identical computations. Here generate complete IID reciprocal blocks afresh. Do **not** condition on activity, force a padding row inactive, or use m as the denominator. Each direction has one unsupported indicator per block, including zeros for abstentions. Permit arbitrary dependence within a block.

For B blocks and unsupported counts k_A, k_B, compute the frozen one-sided Clopper–Pearson limits L and U for each direction at tail 1/40. Pass if `(U_A + U_B)/2 < 1/20`, fail if `(L_A + L_B)/2 > 1/20`, otherwise insufficient. The gate does not require each upper limit separately below 1/20. Check generated scorer verdicts at the transitions of the averaged rule, including all-zero and all-one inputs. Keep the lower limits as a separate diagnostic.

Prespecify directional risks `p_A = j/100, p_B = (10−j)/100` for every integer j from 0 through 10. Include both orientations, equal risks and degenerate endpoints. For each marginal p and each k from 0 through B enumerate exact binomial masses. For p = u/v use integer weights `choose(B,k) u^k (v−u)^(B−k)` over `v^B`, with point masses at 0 and 1 for the respective endpoints. Sum the masses of k where the inclusive lower tail at p is strictly below 1/40. This is the upper-limit miss event U(k) < p. Check the reverse-tail analogue for L(k) > p separately. Verify the frozen implementation's strict decisions against these inversions. Record each directional miss probability and the sum of the two upper misses per risk pair. Report the maximum sum and all ties. This is a union bound, not an exact joint miss probability.

Whenever the true mean risk is at least 1/20, an absolute pass requires at least one upper miss. The directional one-sided coverage argument therefore extends beyond the enumerated grid under the IID block assumptions. The lower and upper checks do not define a simultaneous two-sided 95% interval. Do not combine this unconditional check with the fixed-activity relative calculation by assuming independence. If either risk condition is violated, a full pass requires passing that violated condition.

## Reporting and stopping rules

- Publish a reproducible CPU-only enumerator, generated tests, the input inventory and all rows or lossless tables reconstructing them. Include exact fractions, decision flags and ties before decimal display. Check binomial mass normalization, mirror symmetry, empty activity, overlap, strict equality handling, full allocation coverage and consistency with the frozen scorer. Use generated reciprocal IDs and records only for integration checks.
- Require the simultaneous and one-adverse-direction bounds to be at most 1/20 at every allocation. Require each absolute upper miss to be at most 1/40 and each upper union bound at most 1/20. Check lower misses separately at 1/40. These are per-pattern operating characteristics under specified laws, not simultaneous confidence claims for a collection of systems.
- Report any violation with its pattern, allocation or risk pair and exact arithmetic. A bound exceeding the target leaves that check unsupported unless an actual counterexample is established. On implementation disagreement, ambiguous numerical comparisons, missing cases or failed integrity checks, withhold a pass and report the discrepancy. Do not adjust the rule, select a favorable subset or silently replace a frozen dependency. Require independent reproduction before interpreting the check.
- A successful check would support only the proposed reciprocal design under its assumptions. It cannot establish pair independence for the original derangements, recover an empirical error rate from a single table, certify a decoder, or authorize deployment. Keep all historical verdicts readable and unchanged.
