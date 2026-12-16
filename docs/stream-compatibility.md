# Stream compatibility with NTS 1.0 RC4

Choose the **stream version**, the **output profile** and the **transport** separately. A Python, TypeScript or Rust package version identifies the SDK release. The header's `spec_version` selects the stream rules. Each `trust_decision` carries its own version because a decision log can travel without its input header. [RC4 §§2, 11](../spec/nts-1.0-rc4.md) · [SDK guide](sdks.md)

| What you receive | What a 1.0 consumer does |
|---|---|
| `"0.1"`, or a decision with no version | Apply the 0.1 rules. A stream header still needs its version. |
| `"1.0"` | Apply the 1.0 rules. A 1.0 producer writes this string on the header and every trust decision. |
| A newer minor such as `"1.3"` | Accept the version. Ignore unknown optional keys. Preserve unknown enum strings when forwarding and apply the registry's safe fallback. An unknown action or profile gives no authority to act. |
| `"2.0"`, `"1.0.0"`, `"1.01"` or a numeric version | Reject the version. An older 0.1-only consumer can also refuse a 1.0 header. |

The RC1 header limitation was fixed in RC2. The Python, TypeScript and Rust reference validators accept 1.0 headers, as do the LSL and WebSocket header checks. Their binding versions remain independent. The reference convenience writers still emit `"0.1"` by default. In particular, Python's `StreamWriter` sets the version itself and rejects a `spec_version` override in `extra_header`. To produce explicit 1.0 JSONL, supply the header as an event as shown below. [Appendix C and version rules](../spec/nts-1.0-rc4.md) · [Python writer](../src/fidetype/writer.py) · [1.0 file vector](../spec/conformance/v0.1/v53-version-1-0.jsonl) · [LSL vector](../spec/conformance/fep-0002/l33-header-version-1-0.json) · [WebSocket vector](../spec/conformance/fep-0004/w39-header-version-1-0.json)

## Map decoder output to events

| Producer output | RC4 representation |
|---|---|
| Token scores | Declare one vocabulary and blank index in the header. Send a dense or sparse `frame` for each distribution. An empty vocabulary is permitted for a stream without frames. |
| Boundaries and quality | Use `segment_end` for an utterance, word or trial and `end` for stream completion. `signal_quality` describes the input signal. A discrete decoder `decision` identifies a label and declares its score semantics. A power or strength score needs a range. |
| Time and revisions | Frame times are finite, strictly increasing seconds in `clock_domain` (default `trial`). `frame_period` is nominal. Frames are final on emission. Declare lookahead in `latency`. When supplied, `t_signal_start ≤ t_signal_end ≤ t_decoded ≤ t_emitted`. Compare transport stamps only on a shared clock. A provisional `hypothesis` can be replaced in full by a new hypothesis with `revision_of`. |
| Multiple outputs | Text hypotheses can carry n-best candidates and evidence. The intent profile adds `intent` and `intent_feedback`. The control profile adds `control` and `control_enable`; `pointer` is the legacy movement event. Profiles can share a stream. Each `trust_decision` belongs to one profile (text by default). Consumers act only within supported profiles and respect finality. |

For two frame heads with different vocabularies, use separate streams. RC4 defines one frame vocabulary per stream. Appendix A defers multiple frame heads, embeddings, lattices and general cross-host clock mapping. The mixed-profile vectors illustrate what one stream can carry today. [Appendix A](../spec/nts-1.0-rc4.md#appendix-a-open-questions-resolutions-and-deferrals) · [Text and intent](../spec/conformance/fep-0003/i02-text-and-intent.jsonl) · [Control and click intent](../spec/conformance/fep-0005/c02-click-intent.jsonl)

**Provenance.** Put registered keys such as `decoder.name`, `decoder.version`, `decoder.weights_sha256`, `decoder.calibration_id` and `data.licence` in header `meta`. Their requirements depend on the conformance level and whether calibration was applied. RC4 defines no required top-level provenance block. For a final decision, the recommended audit record links a stream ID or digest, input frame range or event hash, scores and trust configuration ID. Corrections reference earlier records. Keep raw signals and frame arrays out of the ledger. A producer stream's provenance-level pass does not verify a decision log's audit history. [Key registry](../spec/semconv/registry.md) · [Audit API](provenance-and-privacy.md) · [Appendix C, audit coverage](../spec/nts-1.0-rc4.md)

### Control event labels (2026-12-15)

For RC4, follow [section 7.4.3](../spec/nts-1.0-rc4.md#743-control-event). A producer may omit `control.id` or repeat a label across events. If present, `id` must be a string (CTL-4 and GEN-11). It has no role in revisions or in `control_enable`. To trace a decision to its input, use `input.tick` and `input.sha256`. The hash covers the label when present.

[FEP-0005](../spec/feps/0005-control-events.md) records the original proposal. Its `id` row has a blank description. [RC4 section 11.6](../spec/nts-1.0-rc4.md#116-change-process-and-fep-lifecycle) lists the proposal as Draft, even though RC4 incorporates the control profile. The [governance process](../GOVERNANCE.md#4-spec-changes-feps) preserves accepted FEPs as historical records.

## Choose a binding

In Python, pass ordered input events to `TrustLayer.push` to apply a configured policy. Treat a preview as provisional. For text delivery in TypeScript, pass each decision through `DecisionTracker.push` and use `textToForward` on the handled decision. This respects the certified word count of a final text commit. [Python trust guide](trust-quickstart.md) · [TypeScript consumer example](../sdk/typescript/README.md#act-on-trust-decisions)

| Use | SDK path and boundaries |
|---|---|
| Files | Use UTF-8 JSON Lines for new recordings and read ordered event dictionaries with `fidetype.open_stream(path)`. Legacy NPZ represents the frame core. Use the conformance checker for a file verdict. [Python API](../src/fidetype/api.py) |
| Browser or socket client | `nts-ws/0.1` accepts producer events on `/nts`. Subscribers can resume `/decisions` by sequence. The `/events` monitor has no replay. [WebSocket guide](how-to-stream-over-websocket.md) |
| Lab stream | `nts-lsl/0.1` maps frames to a numeric stream and events to a companion string stream, with a separate decisions stream. Use the binding's clock correction and gap handling. [LSL guide](lsl.md) |
| Threads in one Python process | Experimental `InProcessStream` transports ordered input events through a bounded queue. On loss the reader gets `StreamLost`; abort the affected open utterance. [In-process API](inprocess.md) |
| Local protobuf replay | Experimental gRPC serves typed events to loopback subscribers. Check final RPC status. Each subscription starts from the beginning. RC4 defines neither a standard gRPC service nor an in-process binding. [Replay API and service limits](../sdk/grpc/README.md) |

### Preserve sparse frames in Python

Use JSONL when `top_ids` lists every vocabulary token and `rest_log_prob` is finite. The Python reader counts the rest mass when checking normalization but assigns none of it to token columns. After `fidetype.read_stream()`, `fidetype.write_stream()` refuses NPZ export if it would discard that mass or if float32 conversion would break sparse frame normalization.

In a full-width sparse frame, if every entry in `top_log_probs` is `null` and `rest_log_prob` is `0`, no token has any probability mass. On the frames route, Python's `StreamingTrustLayer` abstains for that segment and resumes decoding with the next segment.

## Handle stream boundaries in JSON Lines

When reading events with Python’s `fidetype.open_stream(path)`, TypeScript’s `readNtsEvents` or Rust’s `reader::EventReader`, treat each new `header` before `end` as the start of a new stream with its own clock and vocabulary. The readers stop at the first `end` and ignore all later lines, including an appended `header`. See [RC4 section 4.1, GEN-7](../spec/nts-1.0-rc4.md#41-json-encoding-all-json-forms) and [section 4.4](../spec/nts-1.0-rc4.md#44-end-and-stream-boundaries).

Run `nts-conform check capture.jsonl` to check a JSON Lines file or `nts-conform check -` to read JSON Lines from standard input. The CLI checks each stream independently up to the first `end`. If a new `header` appears before `end`, the report lists separate results for each stream (`#stream-1`, `#stream-2`, and so on). Python’s `check_file`, TypeScript’s `checkStream` and Rust’s `check_stream` check one stream per file and flag a second `header` before `end`. Use a separate file for each stream with these APIs.

## Try a 1.0 file through the in-process API

This example writes three generated events to a temporary file, checks core conformance and consumes the same events in order. The queue can hold the entire example. For a longer stream, run producer and consumer concurrently.

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fidetype import open_stream
from fidetype.conformance import check_file
from fidetype.inprocess import InProcessStream

events = [
    {"type": "header", "spec_version": "1.0", "vocab_type": "char",
     "vocab": ["_", "x"], "blank_id": 0, "source": "generated"},
    {"type": "frame", "t": 0.0, "log_probs": [None, 0.0]},
    {"type": "end"},
]
with TemporaryDirectory() as directory:
    path = Path(directory) / "example.jsonl"
    path.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    assert check_file(path).passes("core")
    channel = InProcessStream(capacity=len(events))
    with channel.writer() as writer:
        for event in open_stream(path):
            writer.send(event)
    with channel.reader() as reader:
        assert list(reader) == events
```
