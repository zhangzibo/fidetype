---
title: How much shown text could a future reference consumer return?
type: question
tags: [nts, trust, conformance]
sources: []
updated: 2026-12-17
---

# How much shown text could a future reference consumer return?

**Non-normative design examples for [P1-27](../questions/roadmap-standard.md#p1-27-fep-0001-conformance-acted_texts-ignores-the-commit-extent-keys).** No option has been adopted. The [FEP-0013 draft](0013-commit-extent.md#proposal) proposes field checks and explicitly leaves the reference consumer unchanged. Changing `acted` would need a separate specification decision. These examples do not close gap 509.

## What RC4 returns today

The [FEP-0001 decision rules](../../spec/feps/0001-streaming-trust-events.md) treat `shown[0]` as the committed text. A final decision ends an attempt. Finality alone does not say whether the trust layer selected the entire top candidate.

Both readers select `trust_decision` events with `is_final` equal to boolean true, `action` equal to `COMMIT` and `profile` absent or equal to `text`. For each match they append the first shown value, or null if the list is absent or empty. Neither reader consults the counts or `complete`.

| Evidence at `af7478e4` | What was checked |
|---|---|
| [Python profile filter](../../src/fidetype/conformance/profiles/fep0001.py#L268-L270) and [acted_texts](../../src/fidetype/conformance/profiles/fep0001.py#L341-L352) | The offline checks call this checkout's function. Python `None` corresponds to JSON `null`. |
| [Rust profile filter](../../sdk/rust/src/profiles/fep0001.rs#L367-L372) and [acted_texts](../../sdk/rust/src/profiles/fep0001.rs#L468-L481) | Source inspection only. The map clones `a[0]` from a nonempty array. The other branch returns `Value::Null`. No Rust build or runtime comparison. |

For example, a producer might show `red blue green` while reporting two committed words out of three. RC4 returns all three words. If the producer already sent only `red blue`, RC4 returns those two words. A reader cannot recover an omitted suffix, and a producer can avoid exposing it by sending only the committed text.

## Options for a later decision

Keeping RC4 preserves every existing output. Two alternatives would limit text using `k = n_words_committed` and `m = n_words_top1`. Both keep the event filter and order. The table gives the entire output array for one event. `[]` skips an event. `[null]` preserves one position and withholds its text. A null supplies no text to insert.

| First shown text | k | m | complete | RC4 | Fallback | Counted |
|---|---:|---:|---|---|---|---|
| red blue green | 2 | 3 | false | `["red blue green"]` | `["red blue"]` | `["red blue"]` |
| red blue | 2 | 3 | false | `["red blue"]` | `["red blue"]` | `["red blue"]` |
| red blue | 2 | 2 | true | `["red blue"]` | `["red blue"]` | `["red blue"]` |
| red blue | 1 | omitted | omitted | `["red blue"]` | `["red"]` | `["red"]` |
| red blue | omitted | omitted | omitted | `["red blue"]` | `["red blue"]` | `[null]` |
| red blue | omitted | omitted | true | `["red blue"]` | `["red blue"]` | `[null]` |
| red blue | omitted | 3 | false | `["red blue"]` | `[null]` | `[null]` |
| red blue | `"1"` | 2 | false | `["red blue"]` | `[null]` | `[null]` |
| red blue | 0 | 2 | false | `["red blue"]` | `[null]` | `[null]` |
| omitted | 1 | 2 | false | `[null]` | `[null]` | `[null]` |
| red blue (preview) | 1 | 2 | false | `[]` | `[]` | `[]` |

**Fallback** would retain legacy text when all three fields are absent. If `k` is missing but some extent information exists, it would return text only for `complete: true` with `m` absent or equal to the displayed word count. A top count alone gives no committed boundary. A prefix flag alone has the same problem.

**Counted** would withhold whenever `k` is missing. This limits exposure when a producer sends extra words. It also suppresses every legacy commit without a count, including a whole commit marked only with `complete: true`.

### Shared choices in the examples

1. Use only the first shown string. Withhold missing, empty or blank text. Never substitute another candidate, input text or a reconstructed suffix.
2. Apply the draft's field types to present values. Counts use JSON integer tokens from 0 through 9007199254740991. A null, boolean, string, fraction, decimal token such as `1.0`, exponent such as `1e0` or out-of-range count leads to withheld text. A present `complete` needs a boolean. Zero is a valid count but supplies no words. A malformed field never triggers the legacy fallback.
3. Count runs of non-whitespace using Unicode `White_Space` plus U+001C through U+001F. Keep punctuation. If the display has exactly `k` words, preserve the original string. For a longer display, cut immediately after word `k`. Preserve leading and internal separators. This cut alone makes no claim about sentence completeness.
4. Withhold if `k` exceeds the displayed word count or the display exceeds `m`. With both counts, a supplied flag must agree with `k == m` for these examples to return text. A whole claim with extra shown words also withholds. A prefix with exactly `k` shown words can be valid because the producer may have removed the suffix.

These consistency choices go beyond the draft's type and range checks. Withholding here describes a hypothetical consumer result. It does not establish whether a stream passes format validation. In particular, an empty `shown` list on a commit violates FEP-0001 rule 8 even though the helper returns a null slot.

## Reproduce offline

Run the [focused checks](../../tools/commit_extent_preview/test_preview.py) from the repository root with the editable CPU environment.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B tools/commit_extent_preview/test_preview.py -v
```

Each [synthetic vector](../../tools/commit_extent_preview/vectors.jsonl) overlays `fields` on `{"type":"trust_decision","is_final":true,"action":"COMMIT"}`. These are helper inputs, not complete logs. Read the original JSON lines directly to preserve the integer versus exponent distinction. The checks compare the three arrays per row and across the ordered stream. They also generate invalid values and vary separators for full and already shortened displays.

The open choice is whether keeping legacy output justifies trusting a missing count. A later decision would also need to settle conflict handling and whitespace preservation before changing either implementation or publishing conformance vectors.
