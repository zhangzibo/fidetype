# P15-63 decoder parity review, 2026-12-12

**Changes requested for one grounding discrepancy.** Reviewed `decoder_v2.py` blob `3007720866884046f754562278b089501351885b` and `test_decoder_v2.py` blob `6cb3ef23c4f1b833917b470751e5af88dd31b42b` against `ce15bfa5933ea1659dda9b4e46d256f2da91650b`.

At [decoder_v2.py line 105](decoder_v2.py#L105), B1 grounds candidates on the C-contiguous copy made for the cache key and word decoder. The historical [ordinary arm](../2026-11-16-p15-07-halluc-bench/run.py) grounded on the incoming float32 matrix with its original layout. For a generated Fortran-order 11-frame matrix, the same candidate's grounding deficit was 0.07574942964968753 historically and 0.07574942964968688 in the new decoder. With a generated threshold of 0.0757494296496872, the historical arm demoted that candidate and the new arm ranked it first. The registered thresholds were not used for this boundary probe. The current replay producer passes C-order copies, so the demonstrated difference concerns direct decoder calls with a supported layout. No historical card impact was measured.

Preserve the incoming float32 layout for the grounding calculation while retaining the canonical byte key and word-decoder stream. Add a generated B1 regression comparing the complete grounded list on a non-C-contiguous input. The existing Fortran-order test exercises A0, then uses a C-order input for B1.

All seven supplied tests passed. An independent CPU probe executed only the frozen ordinary-arm, cache-miss and anchor methods with generated inputs. On C-order matrices, 162 complete candidate lists, 54 anchors and 15 cache-miss streams matched across the three decoder configurations. Cases included P6-over-P5 cache collisions, prior-cache fallback, empty hits, repeated calls and fresh decodes. All scoring used generated in-memory fixtures.

## Final B1 recheck, 2026-12-12

**Pass.** Rechecked `decoder_v2.py` at `63ef11b480b7021b13c4b43804a3c4c0db7e8f29` and `test_decoder_v2.py` at `8fc95cf1e48996f947926470556eca7fc86f750c`. On the original generated 11-frame Fortran-order boundary case, both the revised arm and the frozen arm demoted the same candidate and returned the same first choice. Across the three configurations all 162 complete candidate lists, 54 anchors and 15 decode-miss streams matched the pinned methods. All nine focused generated tests passed, including both new layout regressions. The prior finding is resolved.
