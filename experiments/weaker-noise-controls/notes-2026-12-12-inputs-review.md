# P15-63 input-loader review, 2026-12-12

**Pass for generated input preflight.** Reviewed `inputs_v2.py` at `d256c95d6b1c64f2d8feaaf5b046a76b3f70a289` and `test_inputs_v2.py` at `b400501953122db8148badce6e5258bfe87b9bff`. All 17 focused CPU tests passed.

An independent probe executed the selected historical loader functions from `ce15bfa` against generated archives. It covered M4-12, T12 and both M4-13 locations with C- and Fortran-order arrays. Across eight comparisons, the trial IDs, reference normalization and order matched. All 36 score matrices matched the historical float32 bytes, shapes and strides, including big-endian float64 input, masked scores and a value distinguishable from 1 in float32. Eight archives with duplicate member names were rejected. The M4-13 primary path took precedence over its fallback.

The loader checks the T12 checkpoint and the registered ordered split before reading score matrices. It checks the legacy signal digest before returning inputs. The focused tests cover wrong lookahead, width, missing members, reference and digest drift, and refusal of pickled object arrays. Private-input errors omit paths and trial IDs, and the returned object's default representation omits its contents. Ordered real commit and wrong flags remain a downstream admission check. This review used generated inputs only and issued no replay or card.
