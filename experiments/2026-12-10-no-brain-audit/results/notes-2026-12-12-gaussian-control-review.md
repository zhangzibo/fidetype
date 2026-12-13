# Independent review of the Gaussian-noise control

**Verdict: fail.** Reviewed against `af0b63f1`. Working-tree blobs were `ae924cf56e97` for the benchmark, `cc5118cf7950` for its new tests and `3cf37c10c7db` for the documentation.

1. **The control can replace a varying channel with a constant.** At `src/fidetype/benchmark/hallucination.py:1768`, the command calls `pooled_stats`. Its second-moment subtraction in `src/fidetype/benchmark/no_brain.py:213` loses small variance at large offsets. Through the documented module CLI, two float64 signals of lengths 32 and 64 alternated between 99,999,999 and 100,000,001. Their pooled standard deviation was exactly 1. With seed 13, both arrays received by the decoder had a range of 0. The command still emitted a normal card. Use a centered or stable online variance estimate. Test the arrays delivered to the decoder on this fixture.
2. **Conflicting truth IDs silently change both scores.** At `src/fidetype/benchmark/hallucination.py:1787`, the truth reader overwrites earlier rows with the same ID. Moving one conflicting row from first to last changed BLEU-1 from 0.606531 to 0.5 and retrieval from 1.0 (two ordered pairs) to null (zero pairs). Both CLI runs exited 0. Reject ambiguous IDs before decoding and cover both row orders.

**Checks.** Both submitted tests passed on CPU. A separate synthetic subprocess run through `python -I -m fidetype.benchmark.hallucination gaussian-noise` confirmed truth alignment with reversed row order. Two matching hypothesis words against three reference words gave corpus BLEU-1 of exp(-0.5). Both directed retrieval comparisons won. The decoder in this probe used only trial length, illustrating the duration effect documented for this descriptive control.

**Roadmap scope.** The command exposes both requested metrics inside the hallucination benchmark. The numerical finding blocks a pass for the Gaussian control. The P19-07 done-when also requires a T15 decoder-plus-language-model run reporting the four conditions and the language-model-only share. This synthetic review supplies no evidence for that separate criterion.

## Recheck 2026-12-12

**Verdict: fail. Finding 1 remains open for integer signals. Finding 2 passes.** Reviewed Git blobs `5359135663d495f2b56af5a3f3d2b9c7adb51b0d` (hallucination.py) and `255ab9165061f612d867424d2d85347675d20fa8` (test_hallucination_gaussian.py). Five focused CPU regression cases passed. The earlier passing checks carry forward.

1. Centering fixes the original float64 fixture. With seed 13 the decoder received the exact expected draws, with ranges 5.0223 and 4.8058. Repeating the same fixture through `run_gaussian_noise` with supported int32 and int64 signals exposed a remaining precision loss. Both inputs have pooled standard deviation 1. The final cast to float32 rounded every delivered sample to 100,000,000 in both trials for each integer dtype. The function returned a two-item card. Preserve float64 precision for integer inputs and cover the arrays delivered to the decoder.
2. The Gaussian command checks for conflicting truth rows before loading the pipeline. Both row orders raised the expected error before decoding. Each order left an absent output absent and preserved an existing card byte for byte.

## Final integer precision recheck, 2026-12-12

**PASS for the Gaussian control. Both review findings are closed.** I reran the two integer CLI regression cases on CPU. For both int32 and int64 sensor inputs alternating between 99,999,999 and 100,000,001, the decoder received float64 noise. Every delivered value in the 32- and 64-sample trials matched the expected seed-13 Gaussian draws with mean 100,000,000 and standard deviation 1. The earlier passing checks carry forward. The separate T15 roadmap criterion remains open.

Reviewed Git blobs: `9802203e1085112dbb4d1f008b5e2079e283c0fa` (hallucination.py) and `a98ee237cf73fad8ccb1b6b7ae86230808416b24` (test_hallucination_gaussian.py).
