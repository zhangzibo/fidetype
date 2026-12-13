# Study integration cold review, 2026-12-12

**Changes requested for one diagnostic privacy finding.** The `except MemoryError` branch in [study_v2.py](study_v2.py) re-raises the original exception. A generated archive reader raised a `MemoryError` containing a synthetic private path marker. The marker reached the caller in the exception message. The study guide promises a fixed stage diagnostic for shared resource failures. Keep memory exhaustion fatal to the whole call and raise a fresh `MemoryError` with a fixed diagnostic outside the handler. Test that the original message and exception chain are absent and that replay never starts.

All five supplied tests and three independent probes passed on isolated CPU source copies with generated resources. One probe reproduced the finding. Another changed one generated historical card for the guard that also failed to load. The source mismatch took precedence, both sibling systems retained their cards, and their metadata omitted an implementation commit and implementation blobs. The third probe supplied a mismatched checkout and verified rejection before decoding. The supplied tests covered an evaluation failure isolated to one guard, both fluency modes, and ordinary shared exceptions with fixed diagnostics.

The end-to-end fixture covers four generated T15 trials. It exercises archive ordering, the historical signal digest, guard loading, replay, ordered real flags and card verification against generated historical documents. The Git evidence provider and word decoder are substitutes. The downstream source checks cover the split, historical summary and per-system card and outcome files. The caller still supplies the decoder, lexicon and decoder-specific caches. This review establishes no measured result or provenance for those resources. Full-study coverage of T12 and M4-13, including the separately named single-test guard, remains unverified here.

| Reviewed file | Git blob |
|---|---|
| study_v2.py | `c1ae0e771f455426ac1ab9c551555ac7e9bb6251` |
| test_study_v2.py | `8e9f85c26453154636f105f1a8e94d4319c083a3` |
| study-v2.md | `8ce0735337ca1934d60c09889c95ab2c6639d0c4` |
| plan.md | `67bdb070594e4fa72cc08b0d3270f0f8266181ec` |

## Privacy recheck, 2026-12-12

**PASS.** Rechecked `study_v2.py` at `79485e15225a550620435f81272e6b0955f4fb4b` and `test_study_v2.py` at `544b3c888fb2b4414d5c92fd2ca0d874e0b49ad4`. All seven supplied synthetic CPU cases and two independent probes passed on isolated source copies.

The probes injected a chained, annotated `MemoryError` in the archive reader and during the final merge of guard failure reasons. Both calls aborted with a fresh `MemoryError` carrying only the fixed stage message. Its cause and context were empty, and the formatted traceback excluded the generated marker. The reader failure stopped before decoding or replay. The merge failure returned no partial report after decoding. The supplied cases also verified ordinary stage errors, per-guard failure isolation, and successful draft output on generated T15 and T12 inputs. The diagnostic privacy finding is resolved.
