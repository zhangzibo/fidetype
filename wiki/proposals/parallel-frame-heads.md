---
title: Parallel frame heads in one NeuralTextStream
type: overview
tags: [nts, frames, compatibility]
sources: []
updated: 2026-12-25
---

# Parallel frame heads in one NeuralTextStream

**Internal NTS 1.1 design for [P1-01](../progress/rc5-scope.md).** [RC5 Appendix A.1, item 6](../../spec/nts-1.0-rc5.md#L1384-L1394) defers several frame vocabularies in one stream. This JSON Lines draft has no adoption status. RC5 and the SDKs stay unchanged.

> **Our take:** Give phoneme rows their own event type. If only a new key distinguishes them from character frames, an older reader could silently decode equal-width rows as characters.

## Proposed wire rules

Use one [ordinary header](../../spec/nts-1.0-rc5.md#L172-L203) with `"spec_version":"1.1"`, a nonempty primary vocabulary and at least one ordinary frame in the stream. Every `frame` uses that vocabulary, blank and [dense or sparse encoding](../../spec/nts-1.0-rc5.md#L293-L306). Never put a side row in `frame` or use a selector to change its meaning. Removing the declaration and all side events must leave a valid, independently usable primary stream.

The optional header entry `meta["fidetype.frame_heads"]` is a nonempty array of side head declarations. The key is literal. Declarations are fixed until the next header. Required fields follow.

| Object | Field | Rule |
|---|---|---|
| Entry | `id` | Case-sensitive ASCII string matching `[a-z][a-z0-9_]*` in full. Unique in this header. Reserve `primary`. |
| Entry | `vocab` | Nonempty ordered array of distinct strings. Column indices start at zero and belong only to this head. |
| Entry | `vocab_type` | One of `char`, `key`, `word`, `phoneme`, `command`, `other`, by token meaning. |
| Entry | `blank_id` | JSON integer in `[0, len(vocab))` or `null` for no blank. Apply GEN-5 and GEN-10. |
| Side event | `type`, `head` | Literal `"fidetype.head_frame"` and the exact string ID of one declared side head. |
| Side event | `t` | Finite signal time in seconds on the header clock. |
| Side event | `log_probs` | Dense array with one natural-log probability per declared column. Each value is finite or `null` (negative infinity). Require at least one finite value and absolute log-sum-exp at most `0.001`. No sparse keys. |

Booleans are never numbers. Side heads may be silent. Their rows are final and for analysis only. Never use them for decisions, actions, trust evidence or primary frame indices. No revisions, fallback, fusion or token remapping.

## Time, boundaries and errors

Apply [TIM-1 through TIM-4](../../spec/nts-1.0-rc5.md#L444-L465) per head. Require strictly increasing `t` within each head across segments. Different heads may tie or interleave out of time order. Do not infer pairs by time or row number. No cross-clock alignment. `frame_period` describes only the primary. All heads must respect the header's lookahead and causal declarations. Reject side clock overrides. Optional finite stamps, when present, follow `t_signal_start <= t_signal_end <= t_decoded <= t_emitted`.

[Segment boundaries](../../spec/nts-1.0-rc5.md#L311-L331) close all heads together in wire order. Each segment with side rows requires an ordinary frame. If present, `segment_end.t` must be at least the largest row time in that segment. A new header closes the stream and clears declarations and times. Ignore lines after `end`.

Reject the extension for the stream on any breach, including a missing declaration for a side row, a duplicate ID or a side `revision_of`. Report the error separately. Validate the core independently. A bad primary still fails. Ignore unrelated unknown keys and event types.

## Generated example

```jsonl
{"type":"header","spec_version":"1.1","vocab":["_","a"],"vocab_type":"char","blank_id":0,"meta":{"fidetype.frame_heads":[{"id":"phones","vocab":["AA","AH","EY"],"vocab_type":"phoneme","blank_id":null}]}}
{"type":"frame","t":0.02,"log_probs":[null,0]}
{"type":"fidetype.head_frame","head":"phones","t":0.02,"log_probs":[-0.693147,-0.693147,null]}
{"type":"frame","t":0.06,"log_probs":[0,null]}
{"type":"fidetype.head_frame","head":"phones","t":0.04,"log_probs":[null,null,0]}
{"type":"segment_end","t":0.06}
{"type":"end"}
```

## Compatibility checks

[VER-3](../../spec/nts-1.0-rc5.md#L1219-L1224) admits the newer minor. [MET-3](../../spec/nts-1.0-rc5.md#L225-L227), [GEN-4](../../spec/nts-1.0-rc5.md#L283-L291) and [EXT-2 through EXT-5](../../spec/nts-1.0-rc5.md#L1253-L1257) allow these names and require unaware consumers to ignore them. The [Python reader](../../src/fidetype/conformance/io.py#L338-L350), [TypeScript](../../sdk/typescript/src/validate.ts#L151-L195) and [Rust](../../sdk/rust/src/validate.rs#L250-L285) validators dispatch on event type. A relay may pass unknown events through. Compare primary rows directly.

| Change to example | Expected result |
|---|---|
| None, then strip the extension | Both core reads give the same two character rows at 0.02 and 0.06. Only the original has two side rows. |
| Give `phones` two tokens and two-column normalized rows | Accept. Still exactly two primary rows. |
| Remove the declaration alone, repeat the ID, or set side blank to 3 | Reject the extension. Core still accepts. |
| Use two values for the three phones, all nulls, or `[0,0,null]` | Reject the extension for width, zero mass or excess mass. |
| Repeat side time 0.02 or move the last side row to 0.08 | Reject the extension for a repeated time or a row beyond the boundary. |
| Change the first side type to `frame`, keeping `head` | Core rejects the wrong width and repeated time. `head` cannot override either check. |
