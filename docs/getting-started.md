# Getting started

Install Fidetype, run the offline demo, write your first NTS file and get your first trust decisions, in about 15 minutes.

**Status:** Alpha ([status levels](glossary.md#status-levels))

Fidetype turns decoder output from brain or muscle signals into text that you can trust. Two parts matter on this page:

- **NTS** ([NeuralTextStream](glossary.md#nts-neuraltextstream)) is the open file and stream format for decoder output.
- The **trust layer** ([glossary](glossary.md#trust-layer)) decides for each utterance whether to type the text (commit), show a short list (offer) or type nothing (withhold).

Choose Python, C, [Rust](#rust) or TypeScript to write your first NTS stream from this checkout. You need no hardware or dataset. The [calibrated speller replay](#5-replay-a-calibrated-speller) then uses one Python calibration with Python, C and TypeScript.

**Want the shortest path?** If you already have a decoder, go to the [trust quickstart](trust-quickstart.md). If you want a pretrained decoder for a public dataset, go to [pretrained decoders](pretrained-decoders.md).

## 1. Install

**Windows, no Python?** Use the [Windows installer](install-windows.md) (beta, not signed yet). It installs the typing page, the demo and the `fidetype` command for your user account, with no admin rights. It contains no model weights and none of the extras below. For macOS or Linux, use the [unsigned packages](install-macos-linux.md). The Rust first-stream example uses Cargo directly.

Start in the repository root. The Python examples need Python 3.12 or later. Use an activated virtual environment, then install the checkout. For a C-only, Rust-only or TypeScript-only run, skip the Python installation and use the matching first-stream commands below.

```sh
git clone https://github.com/zhangzibo/fidetype.git
cd fidetype
python -m pip install .
fidetype version              # prints the package version and the spec version
```

**Windows:** some committed result files have long paths. If `git clone` fails with `Filename too long`, clone with `git -c core.longpaths=true clone https://github.com/zhangzibo/fidetype.git`, or clone into a short folder (for example `C:\src`). No Python 3.12? Install it with `uv python install 3.12` (uv) or from python.org.

Optional extras:

| Extra | Adds | Install |
|---|---|---|
| `lsl` | Lab Streaming Layer input and output (`pylsl`) | `pip install ".[lsl]"` |
| `brainflow` | BrainFlow board → LSL bridge (also needs `lsl`) | `pip install ".[lsl,brainflow]"` |
| `ws` | WebSocket input and output ([FEP-0004](../spec/feps/0004-nts-over-websocket.md), `websockets`) | `pip install ".[ws]"` |
| `data` | Dataset loaders and preprocessing (`mne`, `scipy`) | `pip install ".[data]"` |
| `dev` | `pytest` and `ws` | `pip install ".[dev]"` |

## 2. Run the offline demo

```sh
fidetype demo --fast                          # no waiting between phrases
fidetype demo --fast --html demo.html         # also write a static demo page
```

The demo needs no data and no network. It runs synthetic decoder streams through the trust layer and prints COMMIT, OFFER and ABSTAIN phrase by phrase. On a flat (no-signal) stream, the decoder's language model still writes fluent text. "Always commit" types it. The trust layer abstains. A prebuilt page is in [demo/index.html](../demo/index.html).

## 3. Emit a stream from your decoder

### Python

Run the complete [Python writer example](../examples/emit_ctc_stream.py) from the repository root:

```sh
python examples/emit_ctc_stream.py first-python
fidetype validate first-python/live.jsonl --level trust-ready
```

It writes `batch.jsonl` and `live.jsonl` under `first-python`. Both reach `trust-ready`. The command ends with `requested level trust-ready: OK`. It also reports the missing optional provenance fields for this generated decoder.

### C

Install a C99 compiler, a C++ compiler for configuring the example project, CMake 3.16 or later, and Rust with Cargo (1.81 or later). Use a Rust toolchain compatible with your C compiler. In PowerShell or a POSIX shell, run these commands from the repository root:

```sh
cmake -S sdk/c/examples/cmake-consumer -B build/first-stream "-DFIDETYPE_SOURCE_DIR=$PWD/sdk/c"
cmake --build build/first-stream --config Release --target run_first_stream
```

The [C example](../sdk/c/examples/first_stream.c) serializes two generated probability rows as natural log probabilities in JSON Lines. It passes each event to `ft_validator_push` before writing the file. The C API provides the validator. The example supplies the JSON serialization. Expect `first-c.jsonl: 2 frames, 5 events accepted` after the build path. The file is `build/first-stream/first-c.jsonl`. If Python is installed, run `fidetype validate build/first-stream/first-c.jsonl --level trust-ready` for the full conformance report. For an example that also makes commit and offer decisions, see the [C SDK](../sdk/c/README.md).

### Rust

With Rust 1.81 or later and Cargo installed, run these two commands from the repository root. The [Rust writer example](../sdk/rust/examples/first_stream.rs) uses the public SDK to write two generated probability rows, 40 ms apart, to `first-rust.jsonl`. The second command validates that file with the Rust CLI.

```sh
cargo run --locked --manifest-path sdk/rust/Cargo.toml --example first_stream
cargo run --locked --manifest-path sdk/rust/Cargo.toml --bin fidetype-rs -- validate first-rust.jsonl --level trust-ready
```

The example prints `Wrote first-rust.jsonl (2 frames).` The validator lists missing fields for the higher provenance level and ends with `first-rust.jsonl: PASS (level trust-ready; highest level reached: trust-ready)`. For other writer inputs and the streaming reader, see the [Rust SDK guide](../sdk/rust/README.md#write-a-stream).

### TypeScript

Use Node.js 18 or later and npm. From the repository root, enter the SDK folder. Install its locked development dependencies, build the local package, then compile and run the [TypeScript writer example](../sdk/typescript/examples/first-stream.ts):

```sh
cd sdk/typescript
npm ci
npm run build
node node_modules/typescript/bin/tsc --strict --target ES2020 --module NodeNext --rootDir examples --outDir dist/examples examples/first-stream.ts
node dist/examples/first-stream.js
cd ../..
```

Expect `first-ts.jsonl: 2 frames, trust-ready`. The file is `sdk/typescript/first-ts.jsonl`. The example imports the checkout's `@fidetype/sdk`, serializes the events with `toJsonl`, and runs `checkStream` on those bytes. The C and TypeScript examples use the same two probabilities at each timestamp.

### Use your own Python decoder

A [CTC](glossary.md#ctc) decoder gives one row of log-probabilities per frame over `fidetype.VOCAB` (blank first). Write the rows as an NTS file and check it:

```sh
fidetype demo --fast --write-streams demo-streams   # gives demo-streams/trust-config-demo.json
```

```python
import fidetype
from fidetype.demo import build_decoder, make_stream   # stand-ins for your decoder

log_probs = make_stream("the boy found a red box", "strong", seed=0).log_probs   # (T, V) from your decoder
meta = fidetype.stream_meta(modality="eeg", decoder_name="my-ctc", decoder_version="1.0")
with fidetype.open_stream("utt.jsonl", "w", source="my-ctc", meta=meta, frame_period=0.04) as w:
    for i, row in enumerate(log_probs):
        w.frame(0.04 * i, row)                 # or w.frame(t, logits=raw_scores)
print(fidetype.validate("utt.jsonl").level)    # "trust-ready"
```

The same check from the command line:

```sh
fidetype validate utt.jsonl --level trust-ready
```

## 4. Run the trust layer

```python
config = fidetype.FrozenTrustConfig.load("demo-streams/trust-config-demo.json")
layer = fidetype.TrustLayer(config, decode_fn=build_decoder())   # the decoder the config was fitted with
for event in fidetype.open_stream("utt.jsonl"):
    for d in layer.push(event):
        print("final" if d.final else "preview", d.action.value, d.shown)
```

Or from the command line (one `trust_decision` JSON line per decision):

```sh
fidetype trust --config demo-streams/trust-config-demo.json --decoder demo utt.jsonl
```

**Important.** A frozen trust configuration is valid only with the `decode_fn` it was fitted with. With another decoder, its guarantee does not hold. For real use, fit your own configuration on labelled calibration data of the same user:

```python
fidetype.calibrate(streams, texts, decode_fn).save("trust.json")
```

## 5. Replay a calibrated speller

Start in the repository root with the Python package installed. Choose **one** command. The first uses generated EEG flashes. The second reads an existing local copy of bigP3BCI v1.0.0, Study A, with both `Train/RC` and `Test/RC` runs. Replace `local/bigP3BCI-data` with the directory containing `StudyA`. Use a fresh private output directory outside the checkout. The two output files contain decoder candidates or decisions. The example prints only actions and scores. [Dataset layout and attribution](p300-speller.md#data)

```sh
python examples/quickstart-calibrated-replay/replay.py --synthetic ../speller-output
```

```sh
python examples/quickstart-calibrated-replay/replay.py --data local/bigP3BCI-data ../speller-output
```

**Python** fits the flash decoder and calibrates the guard on training runs, then reads the final NTS hypotheses from the test runs. Each line gives an action and `p_top1`, the calibrated score for the decoder's first choice. Read the action before typing anything. A commit permits output, an offer waits for a choice, and a withhold leaves the field alone. A failed calibration control stops the example before it produces SDK inputs.

**C** runs the native guard on the same ranked characters and scores. Use the C toolchain from section 3. From the repository root, run these commands in PowerShell or a POSIX shell:

```sh
cmake -S examples/quickstart-calibrated-replay -B build/speller-c "-DREPLAY_INPUT=$PWD/../speller-output/native.txt"
cmake --build build/speller-c --config Release --target run_replay
```

**TypeScript** reads the Python decision log with the SDK's decision tracker. It uses the score recorded by the guard and checks whether each final decision can forward text. Use Node.js 22.18 or later to run the TypeScript file directly. If you already built the SDK in section 3, run only the last command:

```sh
npm --prefix sdk/typescript ci
npm --prefix sdk/typescript run build
node examples/quickstart-calibrated-replay/replay.mts ../speller-output/decisions.jsonl
```

On the generated replay, expect the same 48 action and score lines in all three programs, with 17 commits, 8 offers and 23 withholds. On the published seven-sequence Study A replay, the pooled guard committed 288 of 468 characters and withheld 180. Two commits were wrong. Each participant supplied too few held-out calibration characters for an individual certificate. [Published results and limits](p300-speller.md)

## 6. Next steps

Pick the row that fits your role.

For replay commands covering handwriting, SpanishBCBL, Toronto sEMG and consumer-device presets, see the [adapter examples](adapter-examples.md). Some routes require separately obtained recordings or model files. The [adapter catalogue](adapters.md) gives the requirements for each source.

| You are | Goal | Read |
|---|---|---|
| Researcher | Decode a public dataset with a pretrained decoder | [pretrained decoders](pretrained-decoders.md), [tutorial 1](tutorials-01-decode.md) |
| Researcher | Score a decoder on the open benchmark | [benchmark](../benchmark/README.md), [tutorial 3](tutorials-03-benchmark.md) |
| App builder | Add the trust layer to your own decoder | [trust quickstart](trust-quickstart.md), [tutorial 2](tutorials-02-trust.md) |
| App builder | Run inputs, trust and outputs as one service | [collector.md](collector.md) |
| App builder | Connect a live device | [live decode](live-decode.md), [device support](device-support.md) |
| Contributor | Prove that your producer or consumer is conformant | [conformance.md](conformance.md) |
| Contributor | Propose a change to the format | [spec and FEPs](../spec/README.md#proposals-feps), [CONTRIBUTING.md](../CONTRIBUTING.md) |
| Anyone | Understand the data model and the decisions | [concepts.md](concepts.md), [glossary](glossary.md) |
| Anyone | More examples (hypothesis-only streams, LSL bridge, streaming trust) | [examples/](../examples/) |
| Anyone | The full Python API | [sdks.md](sdks.md#python-sdk-guide) |

## Command line summary

| Command | What it does |
|---|---|
| `fidetype validate FILE [--level L]` | Conformance check of a stream (levels `core`, `trust-ready`, `provenance`) |
| `fidetype trust --config F FILE` | Streaming trust layer; prints `trust_decision` JSON Lines |
| `fidetype intent`, `fidetype control` | Trust layers of the intent and control [profiles](glossary.md#profile) |
| `fidetype demo` | Offline demo; `fidetype demo live` is the [browser replay demo](demo.md) |
| `fidetype live` | [Live decode](live-decode.md) from LSL, BrainFlow / OpenBCI, a file or a synthetic source, with the trust guard |
| `fidetype ui` | The [typing page](typing-ui.md) in your browser: typed text, partial sentences, guesses; accept, correct, delete |
| `fidetype aac-bridge` | Serve committed text to an AAC app on a local HTTP endpoint ([AAC bridge](aac-bridge.md)) |
| `fidetype devices` | [Consumer device](consumer-devices.md) profiles: `list`, `check`, `scan`, `live` |
| `fidetype decoders` | [Pretrained decoders](pretrained-decoders.md): `list`, `info`, `path`, `verify`, `decode` |
| `fidetype conformance` | The full conformance suite (`check`, `consumer`, `vectors`, `list`) |
| `fidetype collector --config F` | The [Collector](collector.md) |
| `fidetype lsl ...`, `fidetype ws ...` | LSL and WebSocket input and output (extras `lsl`, `ws`) |
| `fidetype benchmark ...` | Open benchmark v0.1 (`tracks`, `prepare`, `score`, `leaderboard`) |
| `fidetype hub ...` | Benchmark hub: dataset registry, verify steps, `replay` and `rerun` ([hub design](hub-design.md)) |
| `fidetype audit no-brain ...` | [No-brain audit](no-brain-audit.md): how much of a score the language model gives without the signal |
| `fidetype ledger ...` | Provenance ledger tools |

Run `fidetype <command> --help` for the options.
