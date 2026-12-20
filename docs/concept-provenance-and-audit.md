# Provenance and audit

Provenance identifies the stream, decoder and settings behind an output. An audit record connects a final decision to those identifiers and the part of the input that the consumer acted on.

**Example.** To investigate an unexpected commit, use its stream ID, frame range and trust configuration ID to locate the producing run. Keep target text in the evaluator's separate truth store. A trial index can link the two.

[Diagram: Data flow from decoder to consumer](../wiki/diagrams/index.html#s7)

## Related rules

[PRV-1](../spec/nts-1.0-rc5.md#65-provenance-and-audit-informative-with-should-rules) describes the recommended final-decision record. [SEC-8](../spec/nts-1.0-rc5.md#10-security-and-privacy) requires keeping ground truth outside the stream.

## Next steps

[Choose provenance fields and privacy settings](provenance-and-privacy.md). [All concept guides](concepts.md).
