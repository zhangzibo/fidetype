# Weaker-noise guard loader review, 2026-12-12

**Changes requested.** Reviewed `guards_v2.py` at `e41f2fc53b39b4cd2a878d4db4fe5dc3f814a726` and `test_guards_v2.py` at `a828ad9e9f0945c3b620c58c82d8dfd9f7c2a2b1`.

**Guard identity misses the saved input scale.** At `guards_v2.py:50`, both a log-probability input and a probability input satisfy the logits-kind check. The saved input codec sits outside the frozen config ID checked at line 82. In a generated guard file I changed only `input.input_scale` from `log_probs` to `probs`. The factory returned all three systems with an empty failure map and the original config ID. The original guard processed a normalized log-probability matrix. The replacement raised a probability-range error on the identical matrix before decoding. Downstream replay would report a guard evaluation failure after the factory had accepted a different input contract.

The pinned P14-03 and P15-05 calibration calls explicitly select `log_probs`, blank index zero, the registered symbol vocabulary and an 80 ms frame period. Check the historical input contract for each arm during loading, or verify the saved artifact against a trusted digest where available. Add a same-config-ID codec substitution test that requires the loader to omit only the affected system.

The three decoder-input rosters, ten path selections, three arm dictionaries and separate joint and single guard files agree with the source at `ce15bfa`. The ten expected config IDs match its published aggregate summary. The callback follows the historical order: the SDK applies the saved frame temperature, then the callback converts to float32 and invokes the supplied pipeline. The grounded arms request the pipeline's commit grounding. Decoder and cache implementation identity remains the responsibility of the caller.

All eight supplied checks passed against isolated source copies and the published aggregate roster. A ninth, independent synthetic probe reproduced the codec finding. Only generated guard files and matrices were evaluated with one CPU thread and both GPU masks set. No historical loader was executed and no measured cards were issued.

## Recheck, 2026-12-12

**PASS. The input-scale finding is resolved.** Verified `guards_v2.py` at `e2efd7de5a41537dc8a33d598f7a148e86b5dd00` and `test_guards_v2.py` at `393c95e0c6239e874d33f8f6a37d03ea26413462`.

Traced the P14-03, P15-05 and P15-06 calibration calls at `ce15bfa`. They pass log probabilities, an 80 ms frame period, blank column zero and the ordered 41-symbol vocabulary. The SDK builds a char codec from that list and defaults the decoder version to `0`. The factory matches the historical intracortical modality and the participant- and arm-specific decoder names. The M4-13 rerun uses the T15 names, and its single-test variant retains the joint guard's codec.

All 19 supplied generated cases and ten independent substitution cases passed on isolated copies. For each roster entry, changing only `input_scale` to `probs` caused the loader to omit that guard before decoding and retain every sibling. The positive tests exercised the temperature-adjusted callback for all ten entries. The published-roster test was excluded from this generated-only recheck.
