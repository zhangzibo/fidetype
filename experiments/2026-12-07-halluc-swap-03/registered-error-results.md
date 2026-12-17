# Reciprocal swap gates on public activity patterns · 2026-12-16

**All registered arithmetic and scorer checks passed. Independent reproduction passed.** The largest relative upper bound with only one adverse direction was 0.049985604. The largest absolute upper-miss union bound on the risk grid was 0.042423090. Both were below 0.05 before rounding. These are generated operating bounds. They give no historical system a new verdict.

## Registration and inputs

The [registration](registration.md) was published at `22bd268078eb6592154407d608308b4f06b74140` before implementation and enumeration. Its raw Git SHA-256 is `60ec59600a8d2f10b49dcdc9545cc7e1228e341a2f0d71c51f29bfe3d3a288bc`. No amendments or study deviations. The registration discloses the [prior balanced-split calculation](activity-error-results.md).

The [enumerator](registered_error.py) checked all five source digests at `0389a246cd391026b631be9ff523de8fb4cb432d` and matched the runtime scoring sources. The frozen selector and a separate Git tree scan agreed on 42 public 0.2 cards and 19 distinct (n, n10, n01, n11) patterns. Paths and blob IDs agreed across the card revision `1e944799daaaab6e3f9961a2ce5189244d20c4af`, source revision and registration commit. Repeated cards and fluency modes contribute multiplicities only. No private inputs, historical donor assignments or cohort admission.

## Relative gate

Activity counts a real commit or an unsupported swapped commit against the source. A row with both contributes once to activity and once to unsupported commits. The study kept each pattern's total activity, replacing the signs. It checked all 531 directional cutoffs from zero through 530 active rows. For each active count the unmodified paired scorer was checked at zero and on both sides of the monotone pass cutoff where defined, with and without overlapping real commits. An empty side cannot pass.

| Allocation set | Rows | Both at boundary | Only A adverse | Only B adverse |
|---|---:|---:|---:|---:|
| n synthetic blocks | 2,598 | 0.049314305 | 0.049985604 | 0.049985604 |
| Size-matched subset | 2,240 | 0.049314305 | 0.049985604 | 0.049985604 |

Cells show maxima of **bounds**. The simultaneous maximum occurs at (113,143) and (143,113) for pattern (701,115,115,26). The one-adverse maximum occurs with 143 active rows on that side for nine envelope patterns and eight matched patterns. All ties are in the exact tables. The matched subset uses 200 blocks for 400 rows. For 701 rows it uses 351 complete synthetic blocks with one extra inactive row, an odd-size sensitivity check. The two sets overlap.

For each fixed pair of active sets, the stipulated conditional marginal signs are independent across blocks within each direction. The adverse boundary gives a binomial lower tail at 1/3. With both directions constrained, a joint pass is contained in each marginal pass event, regardless of the active-set intersection or coupling within blocks. The smaller tail bounds the joint chance. Attainability is unknown. With only one adverse side, use its own tail alone, or zero if either side cannot pass.

For general IID reciprocal blocks, one direction's sign may depend on the other direction's activity. Condition only on the adverse side's own activity and average over it. If P(S) ≥ P(R)/2 then P(R or S) ≤ 3P(S), so the active unsupported share is at least 1/3 whenever activity has positive probability. A larger share reduces the pass tail. A pooled violation implies at least one directional violation. The fixed-both-sets minimum needs the stronger conditional assumptions above.

## Absolute gate

Fresh complete IID blocks include abstentions and no forced padding. Each row below covers all 11 ordered risk pairs (j/100, (10−j)/100). The two directional misses use tail 1/40 each. The lower check is a separate diagnostic.

| Blocks | Largest upper miss | Largest lower miss | Largest upper sum | Maximizing j | Generated scorer probes |
|---:|---:|---:|---:|---|---:|
| 200 | 0.018250758 | 0.024198552 | 0.035838704 | 2, 8 | 80 |
| 351 | 0.024391422 | 0.024723763 | 0.042423090 | 3, 7 | 138 |
| 400 | 0.023484547 | 0.023800968 | 0.038092061 | 5 | 158 |
| 701 | 0.023793244 | 0.023665329 | 0.041248874 | 3, 7 | 280 |

Every marginal miss was at most 0.025. Integer inclusive-tail inversions agreed with frozen Clopper–Pearson comparisons at every count. Generated reciprocal records checked the averaged rule at transitions and both extremes. The [tests](test_registered_error.py) also bracketed the relevant endpoints using exact binomial sums at decimal rationals. An initial test expected the table to omit the constant-fail suffix. The writer retains every row. The corrected test checks that suffix explicitly. No computation or rule changed.

At a true mean unsupported risk of at least 0.05, passing the averaged upper gate requires an upper miss in at least one direction. The union bound applies beyond the grid under the IID assumptions. It is neither an exact joint miss probability nor a simultaneous two-sided interval. If either absolute or relative safety fails in the population, passing the entire rule requires passing that violated gate. No multiplication of the two error probabilities is justified.

## Reproduction and table key

Run from the repository root with the pinned Git history available and the CPU environment. The enumerator replaces only its adjacent [exact JSON](registered-error-results.json). The generated file's SHA-256 is `b0994197ef4b09663bd8f6a21f0384342de5b7a20fe882da812ba8ae93c8474b`.

```powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$study = 'experiments/2026-12-07-halluc-swap-03'
.venv\Scripts\python.exe -I -B "$study/registered_error.py"
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider "$study/test_registered_error.py"
```

The local run used CPython 3.12.16. Eight focused checks passed. Rational strings preserve probabilities before decimal display.

- `inventory[path]` gives the card blob and four counts. Each `relative` entry gives those counts, multiplicity, activity and both allocation sets.
- `tails[t]` gives the last passing count (−1 if none), F(t) and its 1/20 check. Each allocation row gives a, b, minimum and maximum shared active blocks, then three indices into `tails` for the simultaneous, A-only and B-only bounds. The two marginal tails are indexed by a and b. Zero indices encode impossible passes. Each maximum includes the exact value, all tying a values and a decision flag.
- `absolute[B].marginals[j]` gives the last upper-miss count and first lower-miss count (−1 and B+1 for empty regions), exact upper and lower probabilities and their two flags. `upper_sums[j]` pairs j with 10−j and records the sum and flag. Maximum ties index j. Each transition row gives k_A, the first non-pass k_B and the first fail k_B, using B+1 when absent.

The registered checks concern the proposed 0.3 design under its assumptions, per pattern. They cannot validate independence of prior derangements, infer historical false-pass rates, certify a decoder or replace separate null and scrambled controls. Historical 0.1 and 0.2 results and readers remain unchanged. Independent integer convolution reproduced the exact tails, allocation bounds and ties. Independent inverse-beta limits matched all transition boundaries and 656 probes. A separate full replay reproduced the JSON byte for byte.
