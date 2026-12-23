# SDKs

The three reference SDKs (Python, TypeScript, Rust) side by side, which one to use, and the Python SDK guide.

**Status:** Alpha ([status levels](glossary.md#status-levels))

Fidetype has three reference SDKs. All three read, write and check NeuralTextStream ([NTS](glossary.md#nts-neuraltextstream)) and give the same conformance verdict on every [golden vector](glossary.md#golden-vector). All three are at version 0.2.0 (released 2026-12-19). Version 0.1.0 was the first registry release.

| | Python | TypeScript | Rust |
|---|---|---|---|
| Package (from 0.1.0) | `pip install fidetype` (PyPI) | `npm install @fidetype/sdk` (npm) | `cargo add fidetype` (crates.io) |
| Folder | [`src/fidetype/`](../src/fidetype/) | [`sdk/typescript/`](../sdk/typescript/README.md) | [`sdk/rust/`](../sdk/rust/README.md) |
| Runtime | Python 3.12+ | Node 18+ and browsers (ESM) | Rust 1.81+; `no_std` + `alloc` core for firmware |
| Runtime dependencies | `numpy` (extras optional) | none | `libm` |
| Writer, reader, checks | yes | yes | yes |
| `DecisionTracker` (consumer rules for `trust_decision`) | yes | yes | yes |
| Conformance profiles `v0.1`, `fep-0001` … `fep-0005` | yes (reference) | yes (`fep-0002` structural) | yes (`fep-0002`, `fep-0004` structural / sans-IO) |
| Trust layer (calibration, decisions) | yes | no | no |
| Collector, adapters (LSL, WebSocket, datasets) | yes | WebSocket client only | WebSocket sans-IO core only |
| CLI | `fidetype` | `fidetype-ts` | `fidetype-rs` |
| Changelog | [CHANGELOG.md](../CHANGELOG.md) | [CHANGELOG.md](../sdk/typescript/CHANGELOG.md) | [CHANGELOG.md](../sdk/rust/CHANGELOG.md) |

Which one to use:

- You write a decoder in Python, or you need the trust layer or the Collector: **Python**.
- You build a web app or a Node service that shows or checks decisions: **TypeScript**.
- You write device firmware or a native service: **Rust**. To make the trust decision on the device too, see [on-device trust decisions](on-device-trust.md).

Versions and releases: [RELEASING.md](RELEASING.md). Parity tests (Python = TypeScript = Rust on the golden vectors and on fuzzed variants) run in CI.

## Python SDK guide

The Python package is the reference implementation. In a Python 3.12 or later virtual environment, run `python -m pip install fidetype`. For development, [install from a clone](getting-started.md#1-install).

For chunked decoder input, try [streaming typing in Python](streaming-typing.md). The example shows previews, candidate scores and a correction. You can enable local CPU acceleration.

### Check your installation

Save this example as `check_stream.py` and run `python check_stream.py` in the same environment. It needs only the base package. It writes one frame of generated decoder scores to a temporary file.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

import fidetype

with TemporaryDirectory() as folder:
    path = Path(folder) / "example.jsonl"
    with fidetype.open_stream(path, "w", source="example", frame_period=0.04) as writer:
        writer.frame(0.0, logits=[0.0] * len(fidetype.VOCAB))
        writer.segment_end(0.0)

    fidetype.validate(path, level="core")
    print([event["type"] for event in fidetype.open_stream(path)])
    stream = fidetype.read_stream(path)
    print(len(stream.frame_times))
```

Expect `['header', 'frame', 'segment_end', 'end']` and then `1`. Closing the writer adds the end event. Use `open_stream(path)` to process JSON Lines events in order, including segment boundaries. Use `read_stream(path)` to load the frame arrays into memory. The explicit Core check raises `fidetype.StreamRejected` if the stream fails validation.

### Use semantic convention keys

The development version includes `fidetype.semconv`. To use it before the next release, [install the checkout](getting-started.md#1-install). The module needs no YAML parser at runtime.

```python
from fidetype.semconv import INPUT_STREAM_ID, META_DEVICE_MODALITY, META_STREAM_ID

meta = {META_DEVICE_MODALITY: "emg", META_STREAM_ID: "example"}
decision_input = {INPUT_STREAM_ID: meta[META_STREAM_ID]}
```

Pass `meta` to `open_stream(..., "w", meta=meta, source="example")`. Each constant is the exact string key inside its JSON object. For example, `META_STREAM_ID` is `"stream.id"` in `header.meta`, while `INPUT_STREAM_ID` is `"stream_id"` in `trust_decision.input`. Use `DECLARATION_` constants for `trust_decision.declaration`. See the [registry](../spec/semconv/registry.md) for the allowed values.

### Write a versioned stream and inspect decisions

In the source checkout, pass `spec_version="1.0"` to the stream writer to
emit a 1.0 header. Omitting the argument keeps the legacy default.

Keep trust decisions in a separate JSON Lines file without a stream header.
Given a sequence of text, intent or control decisions in emission order,
use `fidetype.write_decisions(decisions, path, spec_version="1.0")`.
This checks the complete log before writing. Records with a conflicting
version are rejected. Use `fidetype.read_decisions(path)` to inspect the
validated records. Both operations hold the log in memory.

Reading a log does not authorize actions. It includes provisional records
and can contain private text. Keep it local and use the decision tracker
for live actions.

### Optional features

- Record a user's explicit replacement for a delivered text segment with [private local corrections](local-corrections.md).
- Let a user opt in to [ranking the choices in a final text offer](offer-ranking.md). The user still selects the choice.
- Move focus in your application with [HID switch reports](bci-hid.md), or move its cursor with [relative pointer reports](bci-pointer.md).

### Public API

`import fidetype` loads nothing heavy. All names import lazily.

| Job | Names |
|---|---|
| Produce a stream | `open_stream(path, "w", ...)`, `StreamWriter`, `stream_meta(...)`, `make_stream(log_probs, ...)`, `write_stream(stream, path)` |
| Read and check a stream | `open_stream(path)` (iterator of events), `read_stream(path)`, `validate(path_or_stream, level=None)`, `StreamRejected` |
| Run the trust layer | `TrustLayer` (= `StreamingTrustLayer`), `FrozenTrustConfig`, `calibrate(streams, texts, decode_fn)`, `replay`, `greedy_decoder()`, `Action` |
| Tell a full commit from a prefix commit | `commit_extent(x)` (`"full"`, `"prefix"` or `None`), `is_prefix_commit(x)`, `mark_complete(event)` (from `fidetype.commits`; [typing-ui.md](typing-ui.md#full-and-prefix-commits-in-your-own-code)) |
| Build a local typing view | Import `TypingSession` from `fidetype.typing_ui`. Pass each text decision to `session.add_decision(event)`. Read `session.text()` for the current text or `session.state()` for the whole view, including pending choices. |

A worked example is in [getting-started.md](getting-started.md#3-emit-a-stream-from-your-decoder). More detail, with the design notes: [wiki/concepts/python-sdk.md](../wiki/concepts/python-sdk.md).

### Modules

| Module | Content |
|---|---|
| `fidetype.streams` | NTS data classes, vocabulary, noisy-decoder simulator, test corpus |
| `fidetype.trust` | Trust core, frozen configuration, streaming trust layer, intent and control trust layers, provenance ledger |
| `fidetype.commits` | Distinguish full and partial commits. The helpers also read word-count fields on older decisions. See [full and prefix commits](typing-ui.md#full-and-prefix-commits-in-your-own-code). |
| `fidetype.typing_ui` | Keep the text and choices for a typing session. For a ready-made local page, run `fidetype ui`. See the [typing page guide](typing-ui.md). |
| `fidetype.conformance` | Producer checks, reference consumer, golden vectors |
| `fidetype.collector` | The Collector (FEP-0006) |
| `fidetype.adapters` | LSL, BrainFlow bridge, WebSocket, dataset replay, text n-best |
| `fidetype.benchmark` | Open benchmark v0.1 |
| `fidetype.demo` | Offline demo |
| `fidetype.eval` | Metrics: [CER, WER](glossary.md#cer-wer), ECE (expected calibration error), CTC greedy decode |

### Reuse a learned trust guard

To use the same fitted guard on another machine, save it with
`guard.save(path)` and load it with `fidetype.trust.load(path)`. Check that
the loaded guard has the original `config_id`.

With `confidence="learned"`, fitting again on the same inputs can give a
different ID. The fit rounds finite clip bounds to 10 decimal places and
then to 12 significant digits. For compatibility with saved guards, it
rounds feature means, scales, coefficients and the intercept to 12
significant digits only. Small differences in
floating-point calculations can survive this rounding, especially when
positive and negative values nearly cancel. The tests check fixed IDs for
three generated datasets. They cannot guarantee identical fits for every input.

### Examples

| Script | Shows |
|---|---|
| [`examples/emit_ctc_stream.py`](../examples/emit_ctc_stream.py) | Write CTC log-probabilities as NTS |
| [`examples/hypothesis_stream.py`](../examples/hypothesis_stream.py) | A hypothesis-only stream (a decoder with text output only) |
| [`examples/streaming_trust.py`](../examples/streaming_trust.py) | The streaming trust layer, event by event |
| [`examples/lsl_bridge.py`](../examples/lsl_bridge.py) | An LSL bridge (needs the `lsl` extra) |
| [`examples/simulate_demo.py`](../examples/simulate_demo.py) | The noisy-decoder simulator |
| [`examples/ws-browser/index.html`](../examples/ws-browser/index.html) | A browser page on the WebSocket decisions channel |

### Known limits

These limits of the Python SDK are true today. The TypeScript and Rust SDKs list theirs in the "Open items" section of their READMEs.

| Area | Limit |
|---|---|
| API stability | The package is at 0.x. A minor release can break the API, after the [deprecation rule](versioning.md) (one minor release with a warning). Pin the minor version, for example `fidetype~=0.2.0`. |
| API checks | `tests/test_sdk.py` checks that each name in `fidetype.__all__` imports. No test fails when a public name is renamed or removed (there is no API snapshot). |
| Type hints | The package ships `py.typed`. CI compares mypy diagnostics with a reviewed baseline. Existing type errors remain. |
| Spec version | The writer writes `spec_version` `"0.1"` by default. NTS 1.0 is a release candidate (RC5), not a final spec, so the 1.0 rules that the SDK implements can still change ([spec](../spec/README.md)). |
| Python versions | Python 3.12 or later. CI tests Python 3.12, 3.13 and 3.14 on Linux, 3.12 and 3.13 on Windows, and 3.13 on macOS. Python 3.15 is not tested, because `h5py` has no wheel for it yet. |
| Extras | CI installs the `dev` extra (with `ws`, `emg2qwerty` = `hdf5`, and `sign`) and, in some jobs, `lsl` and `brainflow`, from the source checkout. The clean install test of the built wheel installs no extra. The `data` (`mne`, `scipy`) and `llm` extras are not installed in CI, so their code paths are not tested there. |
| Devices | No adapter has run on a real EEG, EMG or MEG device. The device inputs are tested with synthetic and replayed data only ([device support](device-support.md)). |
| Trust guarantee | A frozen trust configuration is valid only with the `decode_fn` it was fitted with. The bounds were checked on offline replays of public datasets, not in live use ([what is not guaranteed](trust-guarantee.md#4-what-is-not-guaranteed)). |
| Windows clone | Some committed result files have long paths. A `git clone` on Windows can fail with `Filename too long` ([install](getting-started.md#1-install)). `pip install fidetype` is not affected. |

## TypeScript and Rust

The full guides are the SDK READMEs: [TypeScript](../sdk/typescript/README.md) and [Rust](../sdk/rust/README.md). Quick start from a clone:

```sh
cd sdk/typescript && npm ci && npm run build && npm test && npm run conformance
cd sdk/rust && cargo test && cargo run --bin fidetype-rs -- conformance
```

## Bindings for other applications

- Validate a stream from [C or C++](../sdk/c/README.md), [C#](../sdk/csharp/README.md), or [Kotlin](../sdk/kotlin/README.md). See [mobile stream validation](mobile-streams.md) for Kotlin and Swift examples.
- Show typing decisions in [React](../sdk/react/README.md) or validate a stream in a browser with [WebAssembly](../sdk/wasm/README.md).
- Replay a stream through a [local gRPC service](../sdk/grpc/README.md).
- Deliver committed text to an editor with the [Android input method](../sdk/kotlin/ime/README.md), [Linux IBus bridge](../sdk/linux-ibus/README.md), or [macOS input method bridge](../sdk/macos-input/README.md).
