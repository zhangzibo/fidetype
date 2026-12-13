# Private assessment scorer review, 2026-12-12

**PASS for the frozen-export adapter.** All 17 supplied generated checks and one independent two-arm CLI check passed on isolated CPU source copies.

- Compared 12 generated decisions against the first-word loss, score eligibility and whitespace normalization from frozen revision `804ca00`. Both arms used the same reference files, written in reverse roster order, with different references across items. Changing a one-word prediction into a multiword prediction changed its loss as expected. The adapter joined by item ID and preserved assigned order.
- Gate-failed and scoreless items retained their denominator positions with null loss and needed no reference file. Eligible rows retained Boolean loss below cutoff, under alarm and in an uncertified block. The adapter consumes the recorded combined gate and first-prefix score. Their provenance, including conversion of an absent or mismatched guard score to null, remains the frozen exporter's responsibility.
- Both actual scoring CLI outputs passed through the curator and paired producer using generated candidate counts. The private intermediate retained item IDs and dropped words and reference text. The final report contained none of the six item IDs. Reordered, missing and extra rows and a substituted reference identity were rejected. A malformed final line after otherwise valid evidence produced exit 1, empty stdout and the fixed diagnostic.
- The supplied round-trip fixture derives candidate words from expected loss flags. The independent check instead fixed predictions and references separately and compared the resulting labels with the historical functions. This verifies scoring and integration on generated evidence. Actual guard capture, source authentication and measured transfer performance remain outside this verdict.

| Reviewed file | Git blob |
|---|---|
| score_assessment.py | `4201df6661ca7d7b1c6b551568e02adf02006af6` |
| test_score_assessment.py | `bc417aafa1c2cb87778d322862c5df0465ed3334` |
| score-assessment.md | `149f08de63b1895a658a6d28e650d3e528fc9482` |
