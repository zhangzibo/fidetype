# Calibration and abstention

A guard uses labeled calibration examples to choose when it can commit. Abstaining can reduce wrong commits while also reducing the number of useful commits. Read the risk and the commit rate together. The bound assumes new utterances follow the calibration distribution.

**Example.** If a guard commits on 20 of 100 utterances and two commits are wrong, the observed wrong-commit rate over all utterances is 2%. Among commits the error rate is 10%. Neither fraction alone gives a confidence bound.

[Diagram: Streaming trust layer](../wiki/diagrams/index.html#s12)

## Related rules

[GEN-1](../spec/nts-1.0-rc5.md) leaves calibration to the consumer. [TD-9](../spec/nts-1.0-rc5.md#6-trust-decisions) forbids a final blank text commit in NTS 1.x.

## Next steps

[Read the guarantee sheet and its assumptions](trust-guarantee.md). [All concept guides](concepts.md).
