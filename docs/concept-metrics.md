# Error rates and effective words per minute

Character error rate (CER) and word error rate (WER) count substitutions, deletions and insertions needed to match the reference. Divide by the number of reference characters or words. Effective words per minute (eWPM) credits correct text after modeled user actions and includes the time those actions take.

**Example.** For reference `cat` and output `cut`, one character substitution gives CER 1/3. The whole word differs, so WER is 1/1. Two interfaces with these same errors can have different eWPM if one offers a quick selection and the other requires retyping.

[Diagram: Benchmark replay and scoring](../wiki/diagrams/index.html#s18)

## Related rules

[SEC-8](../spec/nts-1.0-rc5.md#10-security-and-privacy) keeps scoring targets outside the stream. The benchmark defines the metrics and timing assumptions.

## Next steps

[Compare eWPM with safe WPM](safe-wpm.md) and [run a benchmark](tutorials-03-benchmark.md). [All concept guides](concepts.md).
