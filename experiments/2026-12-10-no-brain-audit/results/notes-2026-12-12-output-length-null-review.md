# Output-length null cold review

**PASS for the implementation. P19-16 remains open for the stored step-3 measurement.** Reviewed `no_brain.py` (`aa379c05d70d`), `test_no_brain_output_length.py` (`5825a028d02f`) and `docs/no-brain-audit.md` (`261242cde707`) against roadmap item P19-16 and base `af0b63f1`.

- The generator uses the normalized real hypothesis length, seed and item position. Independent synthetic cases covered empty output, Unicode whitespace, a combining accent, an astral character and a multi-code-point emoji. Each resulting ASCII letter represents one normalized Unicode code point.
- Independently reproduced all four scores on six unequal-length items. Character and word accuracy pooled reference units. BLEU-1 used clipped word matches, hypothesis word count and the brevity penalty. Retrieval counted ties at half weight and used the 28 ordered pairs with distinct reference text. The supplied tests also cover an undefined share.
- The new result is a single seeded point estimate. Existing intervals bootstrap items, including when session contexts are supplied. The new null carries no session-bootstrap interval or claim of between-session precision. Its score and share stayed fixed when the bootstrap count changed. Across four metrics and two bootstrap counts every pre-existing report field matched the base.
- All 47 focused and regression tests passed on CPU. Two normal `fidetype audit no-brain` CLI invocations on the synthetic signal demo produced byte-identical tables and JSON, with the new comparison beside the headline.

The roadmap also calls for rescoring stored step-3 outputs. That measurement was outside this synthetic review. A random-letter score conditional on observed length gives a descriptive comparison. Its difference from the headline does not establish a causal LM contribution.
