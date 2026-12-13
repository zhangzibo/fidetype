# Trust decisions

A text hypothesis can change as more frames arrive. A trust decision tells the app whether to commit text, offer candidates, ask for another attempt or abstain. Check finality before acting on the decision.

**Example.** A provisional `COMMIT` can update a preview. It must never insert text into the focused field. If the final action is `OFFER`, show the candidates and wait for the person's choice before inserting anything.

[Diagram: Streaming trust layer](../wiki/diagrams/index.html#s12)

## Related rules

[TD-1, TD-3 and TD-9](../spec/nts-1.0-rc4.md#6-trust-decisions) cover provisional decisions, forwarding to a lossy output and blank text commits.

## Next steps

[Try the trust quickstart](trust-quickstart.md). [All concept guides](concepts.md).
