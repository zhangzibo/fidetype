# Conformance levels

A producer stream can meet core, trust-ready or provenance checks. Each stream level adds requirements. A claim about an implementation also identifies its class, the profiles and bindings tested, and the kit version.

**Example.** A file can have valid frames yet lack decoder provenance. Passing the core checks alone gives no evidence that another person can trace the weights. To test a producer, run its normal writer on generated input and check the file it produces.

[Diagram: Decoder-to-consumer data flow](../wiki/diagrams/index.html#s7)

## Related rules

[CNF-3 and CNF-4](../spec/nts-1.0-rc5.md#9-conformance) define the higher stream levels. [CNF-1](../spec/nts-1.0-rc5.md#94-conformance-claims) requires the draft version in the claim. CNF-5 requires evidence from the producer's own writer.

## Next steps

[Run the conformance checks](conformance.md). [All concept guides](concepts.md).
