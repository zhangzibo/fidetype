# FEP-0013 Commit extent on text trust decisions

| | |
|---|---|
| **FEP** | 0013 |
| **Title** | Commit extent on text trust decisions |
| **Author(s)** | Fidetype maintainers |
| **Status** | Accepted (2026-12-18, owner decision; the review period was waived). Implemented in [NTS 1.0 RC5](../nts-1.0-rc5.md) |
| **Type** | Spec change |
| **Affects** | NTS 1.0 RC5 sections 6.1, 6.2 (TD-F2) and 6.4 (new rule TD-16), and the text decision format in FEP-0001 |
| **Created** | 2026-12-15 |
| **Discussion** | Accepted without a public review period (owner decision of 2026-12-18) |

## Summary

This FEP adds three optional, typed fields to a text `trust_decision` in RC5. They tell a reader whether a commit covers the whole top candidate and how many words the trust layer committed. The fields already appear in decision logs. The proposal keeps their names and location and adds format checks for values that RC4 treats as custom data.

## Motivation

A typing interface receives “please call” from a decoder whose top candidate was “please call tomorrow”. The trust layer committed two words. A final decision ends the attempt, but the sentence can still be partial. The interface needs to distinguish that case from a full commit of “please call” without receiving the withheld word.

The [Python trust guard](../../src/fidetype/trust/dropin.py) already emits these fields. The [typing interface](../../docs/typing-ui.md#full-and-prefix-commits-in-your-own-code) uses them. Under [RC4](../nts-1.0-rc4.md) section 6.1, a different producer can send the string `"false"` and still pass the decision format check.

## Proposal

The following requirements are part of RC5. RC5 adds these rows to the section 6.1 field table and register them at **Development** stability. Each field is a direct member of the decision object, outside `input` and `declaration`.

| Field | Type | Required | Meaning on a final text `COMMIT` |
|---|---|---|---|
| `complete` | boolean | No | `true` means the commit covers the whole top candidate. `false` means it covers only a prefix. |
| `n_words_committed` | integer ≥ 0 | No | Number of words committed from the start of the top candidate. |
| `n_words_top1` | integer ≥ 0 | No | Number of words in the top candidate before the trust layer selects or caps a prefix. |

**Scope.** Apply TD-F2 to these fields when `profile` is absent or equals `"text"`. Check every present field even on previews and other actions. Only a final text `COMMIT` conveys commit extent. Producers SHOULD omit these fields on other text decisions. Consumers MUST NOT interpret them as evidence of a commit. On intent, control and other non-text profiles the names remain custom keys under PRF-5 and GEN-4. They acquire no text-specific type check or meaning there.

**Presence and types.** Producers MAY omit any subset of the three fields independently. Omission makes no assertion for that field. It does not encode zero or `false`. Under GEN-11 a consumer MUST reject a present field of the wrong type, including `null`. It MUST NOT coerce strings or numbers to booleans. Each count MUST be a JSON integer from 0 through 9007199254740991 (2⁵³ − 1), inclusive. GEN-5 and GEN-10 exclude booleans, fractions, exponent notation and larger values. For example, `2.0` and `2e0` both fail, even if a JSON library returns the number 2.

**Counting.** Count each maximal run of non-whitespace characters as one word. Use Unicode `White_Space` plus U+001C through U+001F, matching the reference producer's whitespace split. Repeated separators add no words. Punctuation attached to a word stays in that word. Zero is a valid count and describes zero words. Existing rules on blank commits still apply.

**Producer guidance.** Producers SHOULD send all three fields for a prefix and SHOULD send only committed text in `shown[0]` when present. For counts `k` and `m` in table order, producers SHOULD report `k ≤ m` and set `complete` to `k == m` when they supply the flag. A prefix-capable decoder can commit the entire candidate. The flag describes the result, independent of decoder mode and `is_final`.

**Limits.** The format check (TD-F2) checks field types and ranges only. It adds no rejection for inconsistent combinations or disagreement with `shown`. Inconsistent combinations change only the consumer result (see the decision below). The finality rules do not change.

## Decision: the committed text (rule TD-16)

On acceptance (2026-12-18) the owner also chose the consumer rule. It is the "counted" option: no valid count, no text. RC5 writes it as rule TD-16 (section 6.4). It changes the `acted` list of the [FEP-0001](0001-streaming-trust-events.md) reference consumer.

- The committed text is the first `k = n_words_committed` words of `shown[0]`: the string up to the end of word `k`. Separators before and between these words stay.
- The consumer withholds the text (the `acted` entry is null) when `shown[0]` is missing or has no word, `k` is missing, a field has a wrong type, `k` is 0 or more than the shown words, the shown words are more than `n_words_top1`, `complete` is true while `shown[0]` has more than `k` words, or `complete` disagrees with `k == n_words_top1`.
- A bridge never types more than `k` words, another candidate or a rebuilt suffix.

| First shown text | k | m | complete | RC4 `acted` | RC5 `acted` |
|---|---:|---:|---|---|---|
| red blue green | 2 | 3 | false | `["red blue green"]` | `["red blue"]` |
| red blue | 2 | 2 | true | `["red blue"]` | `["red blue"]` |
| red blue | omitted | omitted | omitted | `["red blue"]` | `[null]` |
| red blue | 0 | 2 | false | `["red blue"]` | `[null]` |

*Why:* without a count a reader cannot know whether `shown[0]` holds only committed words. The rule withholds every final text COMMIT without a count, also an old log. A producer adds the three fields to every final text COMMIT.

## Examples

A decision log can omit all three fields. This line is valid, but an RC5 consumer does not act on its text (TD-16).

```jsonl
{"type":"trust_decision","spec_version":"1.0","is_final":true,"action":"COMMIT","shown":["please call"],"p_top1":null,"score_semantics":"none"}
```

With the fields, these independent examples distinguish a two-word prefix of a three-word candidate from a complete two-word candidate. The second producer omits the optional top-candidate count.

```jsonl
{"type":"trust_decision","spec_version":"1.0","is_final":true,"action":"COMMIT","shown":["please call"],"p_top1":null,"score_semantics":"none","complete":false,"n_words_committed":2,"n_words_top1":3}
{"type":"trust_decision","spec_version":"1.0","profile":"text","is_final":true,"action":"COMMIT","shown":["please call"],"p_top1":null,"score_semantics":"none","complete":true,"n_words_committed":2}
```

## Compatibility

RC4 and RC5 both use `spec_version` `"1.0"`. A reader cannot select a release candidate from this value. An RC4 reader can ignore the fields as extensions. A producer that omits them or already sends correctly typed values needs no wire change. A reader that ignores them may miss the partial-sentence indication.

The RC5 check is stricter for existing text logs. For example, an RC4-valid custom `"n_words_committed":null` would fail. Producers with unknown counts should omit those keys. Apply the same optional-field check to all text decisions accepted through the RC5 reader, following the GEN-11 precedent in RC4 Appendix B. This includes absent or explicit `"0.1"` versions and supported `"1.<minor>"` versions. Existing version-specific rules and unknown-key handling otherwise continue to apply. The tagged RC4 rules remain available for historical validation.

## Reference implementation

RC5 carries out this work. Two parts differ from the plan: the fields are registered in the 6.1 field table, the proto file and the generated [reference pages](../reference/data-model.md), not in the YAML key registry (it lists only keys of `meta`, `input` and `declaration`); and the reference consumers follow TD-16 (above).

- Extend TD-F2 in the Python, Rust and TypeScript `fep0001` profile validators. Use the text-profile predicate before checking these keys because other profiles reuse the format checks. No change to `fidetype.streams.spec` or decoder input events is needed.
- Add optional `bool` and two optional `uint64` fields to [TrustDecision](../proto/neuraltextstream/v1/trust.proto). Preserve presence for `false` and zero. Apply the text profile condition to the generated schema, including the default profile. Check integer spelling in the wire validators because JSON Schema alone cannot distinguish `2` from `2.0`.
- Regenerate the schema and reference pages, and check agreement with the field table and proto.
- Add shared accept and reject vectors for `FEP1-TD-FORMAT` (RC5: F67 … F76). Cover omitted fields, each field alone, both booleans, zero, the maximum, full and partial commits, and legacy version handling. Reject `null` for each field, `"false"` and `0` for the flag, and `true`, `"2"`, `-1`, `2.0`, `2e0` and `9007199254740992` for each count. Check that the same custom keys on otherwise valid intent and control events leave their verdicts unchanged. Compare all three SDKs on the new cases and the existing suite.

## Alternatives

Keeping the keys private or listing them only as informative conventions would leave malformed values unchecked. Moving them into `input` would change existing producers and place output information in an audit object. A new transport field in LSL would leave JSON Lines and WebSocket consumers without a common decision format.

## Privacy and leakage

The fields carry no candidate text or ground truth. The counts can reveal the length of withheld text. Producers MAY omit either count when that information is sensitive. A producer can signal a partial sentence with `complete: false` alone. Examples and conformance tests should use synthetic text.

## Open questions

- Does the whitespace definition match the word boundaries of independent producers? Comments on RC5 can raise it.
