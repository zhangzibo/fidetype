# CPU scorer with shared CTC prefixes and suffixes

## Local build

Use the existing Windows x64 CPU environment. Set `CLANG_EXE` to the path
of a trusted local `clang.exe` with `lld-link.exe` beside it. The LLVM tools
bundled with the local ROCm SDK can compile freestanding x86 code. The
scorer needs no GPU libraries, packages, headers or downloads.

Run from the repository root in PowerShell.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$dir='experiments/2026-12-23-ctc-range'
$py='.venv\Scripts\python.exe'
& $py -I -B "$dir/range_ctc.py" --build "$env:CLANG_EXE"
if ($LASTEXITCODE) { throw 'CTC build failed' }
& $py -I -B -m pytest --noconftest -p no:cacheprovider -q "$dir/test_range_ctc.py"
if ($LASTEXITCODE) { throw 'CTC checks failed' }
& $py -I -B "$dir/test_range_ctc.py"
```

Clang targets `x86_64-pc-windows-msvc` with fast math and contraction
disabled. Python supplies UCRT `exp` and `log1p` for the log recurrence.
Only the explicit build command creates a library. Rebuild after changing
the compiler or C source. Keep the source and DLL fixed during comparison.
`range_ctc.DLL` names the source-keyed local file under `__pycache__`.
Do not publish binaries.

## Full alignment sum

`range_ctc.ctc_logliks(x, seqs, blank=0)` takes frame-by-symbol log weights
and integer sequences. It returns a float64 array in input order. Duplicates
and empty candidates retain their slots. The first candidate determines
which suffixes to share. This choice affects work and arithmetic order only.

For each candidate split off the longest suffix shared with the first
candidate. A forward trie scores the remaining prefixes. A reverse pass
scores the shared suffixes. Both track blank and label endings separately.

For a nonempty suffix, sum over the first frame of its first label run.
At frame `t` multiply the following two masses.

1. Forward mass for the prefix through `t-1`. Include the blank ending.
   Include the label ending only if the labels at the split differ.
2. Reverse mass for the reversed suffix through frame `t`, including
   its nonblank ending only. This supplies the emission for frame `t`.

Every alignment has exactly one such frame. A repeat across the split
needs an intervening blank. With no suffix, sum both final forward states.
No path is pruned, and no beam or candidate set changes.

## Range and arithmetic checks

Normalize each row by its sum of exponentials. Restore the sum of the
log normalizers at the end. Both directions start at `2^960`. Divide the
larger factor of each join by that scale before multiplication. Use
`frexp` to remove the remaining scale in log space.

For one candidate, the outgoing transitions from a state use distinct
symbols. Their normalized probabilities sum to at most one, so future
frames cannot amplify a lost state mass. A blank token inside a candidate
uses the original log recurrence instead. The following checks leave
headroom for binary64 rounding.

- A scaled result below the normal range corresponds to unscaled mass
  below `2^(-1022-960)`. The same bound applies when scaling the larger
  join factor underflows, since the smaller factor is then below one.
  Require normalized log probability at least −1240. This leaves over
  130 natural log units of margin. There are at most 8192 frames and a
  reachable sequence has at most that many labels, so even summing this
  loss over both directions and all joins leaves ample margin.
- Emission conversion precedes scaling. With row maxima in [−32, 1] and
  at most 1024 symbols, finite inputs at least −680 give normal weights.
  A smaller finite input has normalized weight at most `exp(-648)`.
  If any used column contains one, require normalized log probability
  at least −600. Even losing all such emissions costs at most
  `8192 * 1024 * exp(-648)` in absolute probability. Unused columns
  need no such test. Negative infinity represents exact zero.
- Account for rounding of the [frozen log recurrence](../2026-11-20-p11-14-emg-lm-confidence/run.py)
  as well. Log-sum-exp propagates at most the largest input error.
  Use an engineering allowance of eight binary64 epsilons per frame
  times the normalized terminal log magnitude plus the sum of absolute
  log normalizers plus 100. The last term covers smaller intermediate
  masses. States more than 100 log units below the normalized terminal
  can contribute at most their mass, even over all frames and positions.
  Require the allowance to fit within 1e-8.

Recompute uncertain candidates from frame zero in the original log-add
order. Zero terminals also take this route. Invalid row ranges, NaN,
positive infinity and oversized work buffers select the log path for the
whole batch. This fallback and batches with little sharing can be slower.
The checks above do not replace direct score comparison.

## Generated checks only

The tests extract only the frozen scorer with Python's AST. They enumerate
short alignments and compare scores, shapes, ordering and nonfinite classes.
Require absolute error at most 1e-8 with no relative allowance.

The standalone script warms the library once. It then times 24 generated
batches of 1400 frames, 98 symbols and 72 candidates of length 98. Each
alternative changes one token. The four cases combine scattered or peaked
emissions with low values of −100 or −500. Time includes topology and
conversion. Check each output outside the clock. The synthetic goal is
linear-interpolated p95 below 8 ms. This check cannot establish guard
agreement or end-to-end latency.
