# FEP-0011: Local text corrections

| | |
|---|---|
| **FEP** | 0011 |
| **Title** | Local text corrections |
| **Author(s)** | Fidetype maintainers |
| **Status** | Accepted at Development stability on 2026-12-11 |
| **Type** | Spec change (optional application-side convention) |
| **Affects** | Consumers of [NTS 1.0 RC4](../nts-1.0-rc4.md) text decisions (§6.1). Related rules include TD-1, TD-4 and INT-F2. |
| **Created** | 2026-12-08 |
| **Decision** | The maintainer [accepted the optional SDK convention](../../wiki/questions/decision-queue.md#decided) at Development stability only. RC4 INT-F2 still forbids free text in intent feedback. |
| **Public review** | The [proposal](https://github.com/zhangzibo/fidetype/commit/6d59c80f1f77ae6b70b6493d563b50307be029b3) reached main on 2026-12-08. The [seven-day objection window](../../GOVERNANCE.md#3-decision-process) closed on 2026-12-15. A check of public issues, pull requests, discussions and commit comments on 2026-12-16 found no maintainer objection. |

## Summary

An SDK can let a person submit a replacement for one complete text segment that their application actually committed. This convention defines a JSON event for a private, opt-in local feedback channel. The application can join the correction to the decision the person saw. The ordinary NTS stream, decision history and committed document keep their existing meanings.

## Motivation

A typing application can already save corrections in its own [local feedback file](../../docs/typing-ui.md#feedback-file). A second local tool needs to know whether a correction refers to a complete segment, a prefix or an unselected suggestion. Guessing from the words gives the wrong answer when the same words appear twice. Corrections can also disclose intended words that never appeared in the decoder output. RC4 prohibits user free text in `intent_feedback` (INT-F2).

## Proposal

The following rules apply to SDKs that elect to implement this convention at **Development** stability.

1. After the person enables feedback, the application MAY assign an opaque random target ID to each complete, final text `COMMIT` it actually delivers. It MUST bind the ID to that one delivered occurrence in a private session-local map. Replaying the same delivery MUST reuse its binding. Identical words in two distinct deliveries require distinct bindings. Applications MUST exclude previews, offers, withheld decisions, partial commits and deliveries whose extent they cannot establish.
2. The application MUST present the target segment and let the person explicitly submit its complete replacement. A keystroke, ordinary document edit, acceptance, undo, cancellation or empty submission MUST NOT generate a correction. This version covers a single replacement per target. A correction describes what the person meant at submission. It neither commands another commit nor changes the historical decision, its confidence or its action.
3. An opted-in local writer emits one UTF-8 JSON object per line to the private destination. The three fields below are required. Writers MUST omit other fields. A reader MUST refuse a malformed event, an unknown field, or a target that has no unique binding in the current authorized session. The target map belongs to the local application and is never added to an ordinary decision record.

| Field | JSON type | Meaning |
|---|---|---|
| `type` | string | Exactly `fidetype.text_correction`. |
| `target_id` | string | 32 lowercase hexadecimal digits drawn from 128 random bits. Check for a collision before assigning. Never derive the ID from words, a person or a device. |
| `replacement` | string | Complete replacement, 1–4096 UTF-8 bytes after JSON decoding. Preserve case, whitespace and Unicode without normalization. Reject an invalid Unicode scalar sequence or an oversized value before storage. |

A receiver MUST apply an identical retry at most once, comparing the decoded fields. A second, different replacement for the same target is a conflict. The receiver MUST reject it and preserve the first label. After the binding expires, a retry MUST fail. A target ID identifies a delivery within a grant. Possession of the ID conveys no permission.

## Examples

In this invented session the ordinary decision log contains one line before the correction. It contains the same line afterward.

```json
{"type":"trust_decision","spec_version":"1.0","profile":"text","is_final":true,"action":"COMMIT","shown":["teal kite"],"p_top1":null,"score_semantics":"none"}
```

The application privately binds the delivered segment to the example ID below. The person opens that segment, enters “teal leaf” and selects **Submit correction**. With a current local grant, the feedback destination receives this line.

```json
{"type":"fidetype.text_correction","target_id":"8b35062a17984073a4c375e1d921b96f","replacement":"teal leaf"}
```

If the application had committed only “teal” from a longer candidate, it would create no target for this convention. It would never copy the unseen suffix into feedback.

## Compatibility

Existing producers, readers and recordings require no upgrade. An SDK without this convention can continue to offer application-local editing. An old feedback file lacks these target bindings. An importer MUST NOT assign one by matching words, timestamps or item positions. A private correction file is neither an NTS decoder input nor an ordinary decision log. GEN-4 lets an NTS reader ignore unknown events, but a relay can still copy their bytes. The writer MUST keep the event off ordinary NTS files, buses and exporters.

## Reference implementation

SDK implementation and conformance work may proceed at the application's delivery and feedback boundaries. Core stream validation continues to enforce RC4. Proposed conformance cases include two identical commits corrected separately, duplicate submission, a conflicting retry, a partial commit, an expired grant and a destination change. A recording sink should verify that disabling or revoking feedback leaves zero correction bytes in ordinary output, telemetry and queued writes. These are proposed checks for a future implementation.

## Alternatives

Keeping all correction labels in application-specific files already supports local editing and avoids a shared sensitive format. It leaves each SDK to define its own joins and consent rules. Extending `intent_feedback` or broadcasting corrections on an ordinary decisions channel would expose words to existing recorders. A transport alone cannot determine who may retain the words.

## Privacy and leakage

Feedback capture MUST start off. Before taking a correction, the application MUST obtain an explicit grant for the current session, a named local destination, the stated purpose and the retention period. Consent to typing, a decoder log or a device connection supplies none of these permissions. The person MUST be able to see the active grant and stop it. Any changed scope requires a new grant. This convention authorizes local feedback only. Export, sync, model fitting and sharing require separate decisions and permissions.

Use memory for the session by default when the person enables capture. Persistence requires a separate opt-in, access restricted to the intended local user, protection at rest and a finite expiry shown before consent. If those conditions cannot be enforced, the writer MUST decline persistence. Revocation stops capture and pending retries immediately. The application MUST discard labels, bindings and pending copies it controls on revocation or expiry, including expired records on restart before reader access. Session-only data expires at session end. A reader MUST check authorization again before each use. The application MUST exclude correction records from backups it cannot expire.

Replacement text is sensitive even when its target ID is random. SDKs MUST keep both values out of diagnostics, telemetry, crash reports and ordinary stream metadata. A failure can report a reason such as `unknown_target` without echoing the record.
