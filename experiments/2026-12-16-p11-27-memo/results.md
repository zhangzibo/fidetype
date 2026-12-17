# Native n-best score differences on the X2 windows, 2026-12-16

**P11-27 cause identified for the 2,442 session a/b windows.** The
guard renormalizes the direct input and rounds it back to float32.
The analyser sometimes stores the two inputs under one key. Accounting
for which route wrote that key first reproduces all **203** differences
in [P11-21 X2](../2026-11-21-p11-21-lx-margin/results.md), including
the sign and magnitude of every changed score. Status and ordered native
texts matched throughout. This check did not rerun any guard draws or
test whether downstream decisions change.

## Why the same window can have two results

[The fresh X2 check](../2026-11-21-p11-21-lx-margin/x2_fresh.py) merges
the cached character log probabilities into key columns and gives those
float32 values directly to A16 as float64. In contrast, [wrong_on](../2026-11-21-p11-20-emg-shift-robust/run.py)
and [flags_on](../2026-11-21-p11-23-shift-margin-steps/run.py) pass the
same merged values to `g.decide`. The [adapter](../../src/fidetype/adapters/ctc_logits.py)
subtracts the row log-sum-exp in float64. [NeuralTextStream](../../src/fidetype/streams/spec.py)
stores the result as float32. The [callback](../../src/fidetype/trust/dropin.py)
receives those rounded values as float64. These steps also appear in
the original P11-20 code at `d3511df`. The direct input is already
float32, so a cast alone leaves it unchanged.

[window_key](../2026-11-19-p11-11-emg-nonvacuous/run.py) normalizes
each row again, floors values at −60 and rounds to three decimals before
hashing. [Analyser.get](../2026-11-20-p11-14-emg-lm-confidence/run.py)
adds the decoder name and returns the first cached result for that key.
When both inputs share the key, whichever calls the analyser first
determines the stored score.

The four-worker P11-20 schedule puts M01 on worker 1 and M02 on
worker 3. [fit_model](../2026-11-21-p11-17-emg-calibration-ci/run.py)
calls the direct path on the fit and policy subsets before guard
calibration. The script reconstructed each first draw from its seed,
verified the saved permutation digest, and used the first 305 + 458
positions of session a to predict direct-first entries. All other
shared keys start on the guard path. P11-23 imports P11-20 worker
memos in ascending order, so worker 3 wins conflicts with worker 1.

## Full score comparison

[The replay](run.py) subtracts the P11-21 direct memo from the indicated
memo at each rank. It predicts this signed difference from fresh guard
minus fresh direct scores for guard-first entries, and zero for direct
entries. Threshold for counting changes is absolute difference above
1e−9. The maximum absolute residual was **exactly zero** in every row,
including differences below that threshold. Both P11-21 worker copies
matched each other and the fresh direct scores.

| Lookup | Windows | Ranks | Changed windows | Changed ranks | Max absolute change |
|---|---:|---:|---:|---:|---:|
| P11-23 direct key, original X2 comparison | 2,442 | 11,689 | 203 | 1,043 | 7.9709902e−5 |
| P11-20 worker 1, direct key present | 1,381 | 6,621 | 203 | 1,046 | 7.9709902e−5 |
| P11-20 worker 3, direct key present | 1,381 | 6,621 | 203 | 1,043 | 7.9709902e−5 |
| P11-20 worker 1, guard key | 2,442 | 11,689 | 2,131 | 11,263 | 1.9124639e−4 |
| P11-20 worker 3, guard key | 2,442 | 11,689 | 2,131 | 11,260 | 1.9124639e−4 |
| P11-23, each worker, guard key | 2,442 | 11,689 | 2,131 | 11,260 | 1.9124639e−4 |

The two P11-20 workers disagree on 70 guard-key records. All 2,442
P11-23 guard-key records match the P11-20 union. The guard-key rows
compare a different lookup from X2.

- All 2,442 normalized matrices differed from the direct inputs. There
  were no key collisions across windows. For the 2,137 windows with
  distinct keys, the direct-key X2 comparison had zero differences.
- Of 305 shared keys, 17 had no ranked scores. In the effective P11-23
  memo, 85 scored windows were direct-first and 203 were guard-first.
  Assuming every shared key stored a guard decode leaves 429 unexplained
  ranks on 85 windows. The draw-based prediction removes all 429.
- The replay captured the callback input of `TrustGuard.decide` with a
  probe decoder and unit frame temperature on 2,441 windows. Each matched
  the adapter output after float32 conversion. One 51,077-frame window
  exceeded the 15,000-frame limit and the guard withheld before decoding.
  Both its direct and normalized forms failed the no-signal gate. It
  contributed no scores. The probe did not fit a policy.
- The replay used A16 with its analysis memo bypassed for all shared keys.
  For distinct keys it ran the same native beam, merge and gates without
  the later competitor and confidence calculations. It used no prompt text
  for matching. Decoded text stayed in memory. The conclusion concerns
  these native scores only, excluding other tracks and fitted model digests.

## Reproduce

Use the original local derived caches under `FIDETYPE_BCI_DATA` or
`~/bci-data`. Output is aggregate only. The [tests](test_memo.py) use
generated inputs. Neither command rebuilds the memos.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$dir='experiments/2026-12-16-p11-27-memo'
.venv\Scripts\python.exe -I -B "$dir/run.py"
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q "$dir/test_memo.py"
```
