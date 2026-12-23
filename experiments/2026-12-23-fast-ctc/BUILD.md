# Exact CTC scorer for the offline timing experiment

## Local build and generated checks

Use the existing 64-bit Windows CPU environment. Set `CLANG_EXE` in the current
PowerShell process to the full path of a trusted local `clang.exe` with
`lld-link.exe` beside it. The local LLVM tools bundled with the nightly ROCm
SDK work as a standalone x86 compiler and linker. No SDK imports, GPU code,
headers, package installation or external libraries are required.

From the repository root, run these commands before independent review.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$dir='experiments/2026-12-23-fast-ctc'
.venv\Scripts\python.exe -I -B "$dir/fast_ctc.py" --build "$env:CLANG_EXE"
if ($LASTEXITCODE) { throw 'CTC build failed' }
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q "$dir/test_fast_ctc.py"
if ($LASTEXITCODE) { throw 'CTC checks failed' }
.venv\Scripts\python.exe -I -B "$dir/test_fast_ctc.py"
```

The build targets `x86_64-pc-windows-msvc` with fast math and contraction
disabled. Python supplies Windows UCRT `exp` and `log1p` to the log-domain
kernel. The build replaces only the local DLL for this source digest in
`__pycache__`. Keep the binary out of Git. Rebuild after a source or compiler
change, before the timing run. Keep the build fixed throughout both arms.
The runner binds the binary at `fast_ctc.DLL` to its measurement. The scorer
never invokes a compiler during import or inference.

## Interface and arithmetic

`fast_ctc.ctc_logliks(x, seqs, blank=0)` returns one float64 log likelihood
per sequence in the original order. Supply a frame-by-symbol log probability
matrix and integer token IDs in the vocabulary. A trie shares the pair of
blank and nonblank forward scores for each common prefix. Each child reads
its parent before the parent advances. A repeated token may extend the
prefix only from its parent's blank state. Each terminal sums both endings,
including when another sequence extends that terminal.

The fast path uses float64 probabilities and a common power of two per frame.
Every alignment consumes every frame, so the final log score subtracts the
same accumulated log scale. No paths are pruned. Inputs or states outside
the bounded range trigger a fresh log-domain forward pass over the entire
trie. This also preserves the historical handling of NaN and positive
infinity. Exact zero emissions remain possible. The fallback can take longer
than 10 ms. The two arithmetic orders can differ in the last bits.

The generated check extracts only the original function from
[P11-14](../2026-11-20-p11-14-emg-lm-confidence/run.py). It requires matching
nonfinite categories and absolute error at most 1e-8 for finite scores.
It also checks small cases by summing all alignments independently.

## Synthetic timing scope

The standalone test script warms both scorers, then times 24 generated
33-symbol windows with 72 unique candidates each. It alternates call order
across groups. Each group contains 400, 700, 1,000 and 1,400 frames with
12, 20, 32 and 40 labels respectively. The 71 alternatives change one
position each in the base sequence. Times include trie construction and
conversion. They exclude generation and verification.

These checks measure only synthetic rescoring. They cannot establish guard
agreement, deployment latency or either deadline on recorded windows.
