# Output-length null review handoff

Review base `af0b63f1`. The unstaged changes are this note and the files below.

| File | Working blob |
|---|---|
| `src/fidetype/benchmark/no_brain.py` | `aa379c05d70d` |
| `tests/test_no_brain_output_length.py` | `5825a028d02f` |
| `docs/no-brain-audit.md` | `261242cde707` |

The output-length null adds a descriptive score and share alongside the audit headline. It draws letters using only the normalized real hypothesis length, seed and item position. The original input-duration intervention, headline and verdict still use their original computations. The null estimates the score attained under one specified random-letter model given observed output length. A difference from the decoder's score does not isolate the causal contribution of its LM.

## Step-3 evidence from the writer schema

The [step-3 writer](../../2026-12-11-gaddy-emg-path/run_step3.py) specifies two private files under `<bci-data>/derived/2026-12-11-gaddy-emg-path/step3-test/`. In `rows-audit-test.jsonl`, each real-condition row carries the zero-based `item`, normalized `hypothesis` and corresponding `truth`. The writer attaches the reference by indexing the same test list used for scoring. The separate `rows-test.jsonl` writer stores `id`, `hyp` and `ref` together in test order. Thus the schema carries the pairs needed to calculate lengths and score the control. The aggregate report alone cannot reconstruct them. File presence, completeness and values were not checked.

For the outstanding measurement, use the saved real audit rows in item order. Check that all expected positions occur once and that the real score and the seed-0 deranged-reference floor reproduce the saved aggregate to its reporting precision. Compute the null from those pairs and the full-precision denominator. Report the aggregate score and share beside the historical headline. This requires no front-end decode and no change to the frozen step-3 run or its C3 verdict. The writer did not request `lengthswap` in that run. The stored rows do not supply a measured input-duration intervention.

## Verification

The focused generated tests and existing audit tests passed (47 total) under the isolated CPU interpreter and masks. They cover all four primary metrics, output/reference length mismatch, normalized spaces and Unicode, empty outputs, seed and item position, an undefined share, report formatting and compatibility with earlier reports. The public wording check and scoped diff check passed. Independent review and the aggregate-only step-3 rescore remain open.
