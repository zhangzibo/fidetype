# Decoded action provenance

**Non-normative proposal.** This note sketches an application audit record. It adds no NTS fields or registry entries and makes no claim about implementation or measured protection.

## What the stream tells us

A person previews a draft. An agent interprets decoded text as a request to send it. A reviewer needs to distinguish the decoder output, the operation the agent proposed and the action the person approved.

- An [intent decision](nts-1.0-rc5.md#735-intent-trust_decision) identifies a discrete decision by `unit`. For an irreversible intent, an `OFFER` arms the action. A later `COMMIT` links back through `confirmation_of`. The optional `confirmed_via` distinguishes intent from feedback. The [intent rules](nts-1.0-rc5.md#736-intent-safety-rules) allow a decoded confirmation under specified conditions.
- A [control decision](nts-1.0-rc5.md#745-control-trust_decision) carries `tick`, `engagement`, `state`, `velocity` and `ttl_s`. Engagement enables motion within the control rules. It gives no permission to send the draft.
- [Input references](nts-1.0-rc5.md#611-input-keys-recommended) can help trace a decision to its source. The [format rules](nts-1.0-rc5.md#62-format-rules) reserve these keys for audit. A hash alone cannot establish who approved an action.

## Proposed application field

The app could add an `action_provenance` object to its **local action log**. The trusted host would populate it from the decision it received, the operation it resolved and its own confirmation interface. Example members follow.

| Member | What a reviewer could trace |
|---|---|
| `source` | Local stream reference, session, decision sequence and profile. Include the intent unit or control tick and engagement where applicable. |
| `proposal` | A fresh request ID and a reference to an immutable snapshot of the operation, exact target and arguments. For a send, include the recipient and draft version in that snapshot. |
| `confirmation` | Reference to a separate host confirmation for that request and snapshot, or null if none arrived. |
| `outcome` | Whether the host blocked the request, dispatched it or lost track of the result. Dispatch alone does not establish success. |

Keep references local and limit access and retention. Avoid copying decoded text, recipient details or credentials into the log.

## Where the guard acts

Under the [untrusted-input threat model](../docs/trust-guarantee.md#threat-model-for-decoded-actions), the host would show the exact operation and target through a trusted interface independent of the decoded stream. It would accept one explicit approval for the current request, consume it before dispatch and use the approved snapshot. A changed recipient, expired request, disconnect or missing approval would cancel the request. A replayed log entry could never supply approval.

This extra check applies to the application's external action. It leaves [control stops and expiry](nts-1.0-rc5.md#746-control-safety-rules) in force. A stop never waits for confirmation.
