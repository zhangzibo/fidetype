# FEP-0012 Spanish character vocabulary and Unicode scalar tokens

| | |
|---|---|
| **FEP** | 0012 |
| **Title** | Spanish character vocabulary and Unicode scalar tokens |
| **Author(s)** | Fidetype maintainers |
| **Status** | Draft |
| **Type** | Spec change |
| **Affects** | NTS 1.0 RC4 §§3.1, 3.3 and 12.4, HDR-15, NTS-VOCAB-ID and NTS-VT-CHAR |
| **Created** | 2026-12-08 |
| **Discussion** | Pending maintainer review |

## Summary

This draft proposes a Development registry entry for the ordered 37-class Spanish alphabet used by the Python character LM. It also defines how a reader would count characters in a `char` token. Today producers can send the Spanish vocabulary explicitly and omit its ID. [Spanish model and reproduction instructions](../../docs/spanish-character-lm.md)

## Motivation

A decoder may put its largest posterior in column 33. The receiver needs to know whether that column means `ñ`. Two tables can contain the same characters in different orders. A language tag describes the text and cannot identify the column order. A second issue arises when a reader counts UTF-16 code units, Unicode scalar values or user-perceived grapheme clusters. Those counts can differ for the same string.

## Proposal

If adopted, the registry would add `char.es-37` with the following definition. Producers naming this ID MUST send the explicit `vocab`, use `vocab_type="char"` and set `blank_id=0`. A reader implementing this entry MUST check those values and the exact array order under NTS-VOCAB-ID. The proposed entry uses the existing optional string `vocab_version`; the initial registry version is `"1"`. Future changes to class order or meaning need a new ID.

| Index | Token |
|---|---|
| 0 | `<blank>` |
| 1–26 | ASCII lowercase `a` through `z`, in order |
| 27–35 | `á é í ó ú ü ñ ¿ ¡`, one token each |
| 36 | U+0020 SPACE |

For NTS-VT-CHAR, each nonblank token MUST consist of exactly one Unicode scalar value (U+0000 through U+D7FF or U+E000 through U+10FFFF). Readers MUST inspect the token as sent. They MUST NOT normalize, split or fold it before testing its size or comparing a registered table. The blank entry is exempt from the single-scalar test. An explicit table can contain a single scalar outside the Basic Multilingual Plane. A decomposed character, Indic conjunct or emoji ZWJ sequence containing multiple scalars fails this profile check. JSON escaping of a valid scalar does not change the token.

## Examples

This JSON fragment shows the vocabulary fields a producer can send today.

```json
{"vocab_type":"char","blank_id":0,"vocab":["<blank>","a","b","c","d","e","f","g","h","i","j","k","l","m","n","o","p","q","r","s","t","u","v","w","x","y","z","á","é","í","ó","ú","ü","ñ","¿","¡"," "]}
```

After adoption, a producer could add `"vocab_id":"char.es-37","vocab_version":"1"` to that header. A peak at index 33 would still decode as `ñ`. Swapping entries 32 and 33 would fail the named-table check.

## Compatibility

All three current SDKs pass NTS-VT-CHAR on the JSON escapes `\uD800` and `\uDFFF` when each occurs alone in a nonblank token. The proposed scalar rule rejects both. Implementations that replace malformed escapes with U+FFFD must detect the unpaired surrogate before replacement. A literal U+FFFD and a valid escaped surrogate pair each represent one scalar.

The English registry entry keeps its existing order and checks. Old readers can still decode a new ID by following the explicit table. They may skip the identity check for an unknown ID. Such a skip gives no evidence that the table matched. Old streams without an ID keep their current interpretation. A missing or conflicting display language must never cause a reader to reorder model classes.

## Reference implementation and review vectors

The existing Python registry supplies the Spanish alphabet via `lang.get("es").vocab`. It leaves `vocab_id` unset. The Python, Rust and TypeScript validators each carry their own registry copy. The proposed implementation would extend all three together. Use the generated candidate cases to test two checks separately: a known ID must match its table, and single-scalar admission uses the token exactly as supplied. Promote cases to the normative conformance suite only after the proposal decision. [Candidate cases](../../tests/fixtures/lang/spanish-vocab-proposal.json)

## Alternatives

Explicit tables alone work today and remain available. Inferring a table from `meta.language` would give the wrong indices for other Spanish models. Extended grapheme clusters could serve a future token type, but would require a versioned segmentation algorithm, normalization policy and a collision rule.

## Privacy and leakage

The public ID contains no text, model or personal identifier. A language tag can disclose a language preference. This proposal does not require it or authorize transmission of user text. The candidate vectors contain generated symbols only.

## Open questions

Should maintainers adopt the Spanish entry and scalar clarification together, request an independent SDK implementation and vector review first, or retain the explicit-table convention? Registering the ID, accepting conformance vectors and tagging a specification remain separate actions under the [FEP process](README.md).
