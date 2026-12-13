# Lab Streaming Layer (LSL)

Use Fidetype with the lab tools that you already have. Fidetype reads signals from LSL and sends its trust decisions back to LSL, so that LabRecorder, OpenViBE and other LSL programs can record or use them next to the signal.

**Status:** the LSL input and output are tested in CI with the real `pylsl` library on one computer (loopback). No real device and no second computer are tested yet ([limits](#9-limits)).

```
 EEG / EMG device                    Fidetype                                 LSL tools
 (or a bridge app,  --- LSL --->  fidetype live --source lsl  --- LSL --->  LabRecorder (XDF file),
  or a replay)        signal +    decoder -> trust guard         NAME.decisions   OpenViBE, your app
                      markers     (commit / offer / withhold)     NAME, NAME.events
```

## 1. What LSL is

[LSL](glossary.md#lsl) (Lab Streaming Layer) is an open-source system that sends time series between programs on one computer or on a local network. Many EEG, EMG and eye-tracking devices have an LSL app. LSL has these properties:

- A **stream** has a name, a type (for example `EEG`, `EMG` or `Markers`), a channel count, a sample rate and a channel format (numbers or strings).
- An **outlet** sends a stream. An **inlet** receives it. A program finds streams on the network by name or type.
- Each sample has a **timestamp** from `local_clock()`: the seconds of a monotonic clock on the computer that sent it.
- LSL measures the offset between the clocks of two computers (`time_correction()`), so that the receiver can put all streams on one time axis.

Fidetype uses the Python binding `pylsl` (MIT licence). On Windows and on Linux (x86-64), the `pylsl` wheel includes the `liblsl` library; our tests use both. On other systems, you may have to install `liblsl` yourself (see the `pylsl` project page). Fidetype contains no LSL code.

## 2. Install

LSL support is an optional extra:

```bash
pip install "fidetype[lsl]"
```

Without `pylsl`, every LSL command stops with an install hint and exit code 2. The rest of Fidetype works without it.

## 3. List the streams

```bash
fidetype lsl list            # waits 2 s; --wait S to wait longer
```

The command prints one JSON line for each stream that it finds:

```
{"name": "fidetype.replay.synthetic", "type": "OTHER", "source_id": "fidetype-replay-fidetype.replay.synthetic", "uid": "...", "channel_count": 16, "nominal_srate": 250.0, "channel_format": "float32"}
{"name": "fidetype.replay.synthetic.markers", "type": "Markers", "source_id": "...", "uid": "...", "channel_count": 1, "nominal_srate": 0.0, "channel_format": "string"}
```

The output never contains the host name of a stream.

## 4. Decode a live LSL stream

Fidetype reads a raw signal stream (EEG, EMG or any float channels) and, if it exists, a marker stream. It cuts the signal into windows, decodes them with a model, and makes one trust decision per segment.

```bash
fidetype live --source lsl --stream-name MyEMG --model my.model.json --guard my.guard.json
```

- Find the stream by `--stream-name`, `--stream-type` or `--source-id`. `--markers NAME` names the marker stream.
- Consumer devices with an LSL app (Muse, OpenBCI GUI, Unicorn and others) have device profiles: [consumer devices](consumer-devices.md).
- All options, timing modes and the reconnect rules are in [live decode](live-decode.md), section 4.

Test the LSL path on one computer with no device and no data. Open two terminals:

```bash
fidetype live replay-synthetic                                        # terminal 1: synthetic typist -> LSL
fidetype live --source lsl --stream-name fidetype.replay.synthetic    # terminal 2: decode it
```

The synthetic typist is our own signal. Its packaged model decodes only this signal. Fidetype ships no model that decodes text from EEG.

To replay a public EMG typing recording (KT-sEMG, CC BY 4.0) as a live LSL stream, use `fidetype live replay-kt`: see [live decode](live-decode.md), section 5.

## 5. Send the decisions to LabRecorder and other LSL tools

Add `--publish lsl:NAME` to the decode command:

```bash
fidetype live --source lsl --stream-name MyEMG --model my.model.json --guard my.guard.json --publish lsl:demo
```

Fidetype then opens three LSL outlets:

| Stream | Type | Content |
|---|---|---|
| `demo` | `NTS` | One channel per output token, one sample per decoder frame |
| `demo.events` | `Markers` | The other NTS events as JSON strings: hypotheses, segment ends, stream status |
| `demo.decisions` | `Markers` | One trust decision per sample, as a JSON string. 1 string channel, irregular rate |

Without `NAME`, the name is `fidetype.live`. The format of these streams is the NTS-over-LSL binding ([FEP-0002](../spec/feps/0002-nts-over-lsl.md)).

**Record with LabRecorder.** Start the decode first. In LabRecorder, select **Update**, then select the signal stream, its marker stream and `demo.decisions`. Start the recording. LabRecorder writes one XDF file with all streams and their clock offsets. We did not test LabRecorder or OpenViBE ourselves; they read standard LSL marker streams, and the decisions stream is one.

**Read the decisions in your own program.** Resolve the stream by name and parse each sample as JSON:

```python
import json, pylsl

info = pylsl.resolve_byprop("name", "demo.decisions", 1, 10)[0]
inlet = pylsl.StreamInlet(info)
while True:
    sample, ts = inlet.pull_sample()
    d = json.loads(sample[0])
    if d["is_final"]:                      # act only on final decisions
        print(ts + inlet.time_correction(), d["action"], d.get("shown"))
```

One sample from a run with the synthetic typist (the format is FEP-0001; some fields are shortened here):

```json
{"type": "trust_decision", "session": "default", "seq": 1, "utterance": 1, "is_final": true,
 "action": "COMMIT", "reason": "p_top1 0.71 >= 0.70", "p_top1": 0.7095505979072914,
 "score_semantics": "calibrated_prob", "set_size": 2, "config_id": "tcfg-...",
 "shown": ["well call group"], "complete": true, "n_words_committed": 3,
 "input": {"kind": "hypothesis", "t_start": 314358.1789616028, "t_end": 314361.2784592248, "...": "..."},
 "latency_s": 0.0004763000179082155}
```

| Field | Meaning |
|---|---|
| `action` | `COMMIT` commits text, `OFFER` presents choices, `ABSTAIN` withholds text and `ASK` requests another attempt. See [commit, offer, withhold](glossary.md#commit-offer-withhold) |
| `is_final` | Act only on `true`. A non-final decision can change |
| `p_top1` | Calibrated probability that the top text is right |
| `config_id` | The trust guard that made the decision. The stream description also has it |
| `input.t_start`, `input.t_end` | The segment, in the LSL clock of the decoding computer ([section 7](#7-clock-notes)) |

The description of the decisions stream has a `fidetype` element with `role = trust_decisions`, `event_type = trust_decision`, `spec = FEP-0001`, `binding = nts-lsl/0.1` and `config_id`. A program can find the stream by these keys.

## 6. Record

Pick the tool that fits what you want to keep:

| You want | Command | Output |
|---|---|---|
| The raw signal and the decisions in one file, for later analysis | LabRecorder with the signal streams and `NAME.decisions` (section 5) | XDF file |
| The decoder output and the decisions as Fidetype files | `fidetype live ... --out run.nts.jsonl` | `run.nts.jsonl` (NTS stream) and `run.nts.decisions.jsonl` (decision log) |
| A conformance capture of the published NTS streams | `nts-conform capture --lsl demo --out demo.capture.json`, then `nts-conform check` | Capture file and a conformance report ([conformance](conformance.md)) |

Fidetype does not read XDF files yet.

## 7. Clock notes

LSL has one clock per computer. Fidetype maps the LSL times to the time fields of its streams as follows:

| Value | Clock |
|---|---|
| Frame times and segment times (`t`, `input.t_start`, `input.t_end`) in `fidetype live --source lsl` | The receiver's LSL clock: the sample timestamp + the inlet's `time_correction()`. Fidetype asks for the offset again every 5 s |
| Timestamp of a sample in `NAME`, `NAME.events`, `NAME.decisions` | The publisher's `local_clock()`. For a decision, this is the time when Fidetype sent it |
| `clock_domain` in the NTS header | `lsl` for a stream read from LSL |

Notes:

- All inlets from the same sending computer share one clock offset. Offset noise therefore cannot change the order of a signal sample and a marker.
- Your own program adds its own `inlet.time_correction()` to the decision timestamps (see the example in section 5). LabRecorder stores the offsets in the XDF file, and XDF readers apply them.
- The first `time_correction()` call takes about 0.65 s. A loss and a reconnect take about 2.4 s after a 1.5 s outage (measured on one computer).
- `fidetype lsl run --clock sender` keeps the raw sender timestamps (no correction). Use it only when sender and receiver are the same computer.
- The LSL clock is not wall-clock time. It starts at an arbitrary point (often the boot time). It does not jump when the system clock changes.
- A step of more than 2.5 sample periods is a gap. Fidetype makes no decision on a segment that a gap or a stream loss cut ([live decode](live-decode.md), section 4).

## 8. NTS streams over LSL

A decoder can send frames or text hypotheses over LSL. To try the whole path on one computer, open two terminals in the same fresh folder with Fidetype and its `lsl` extra installed. For machine-only discovery, save these lines in `lsl.cfg` and set `LSLAPICFG` to its absolute path in **both** terminals before starting either process.

```ini
[multicast]
ResolveScope = machine
[ports]
IPv6 = disable
```

In PowerShell set `$env:LSLAPICFG = (Resolve-Path ./lsl.cfg).Path`. In a POSIX shell use `export LSLAPICFG="$PWD/lsl.cfg"`. In the first terminal, generate a no-signal example and its matching trust configuration, then start the sender. It waits up to 30 seconds for the receiver.

```bash
fidetype demo --write-streams demo-streams
fidetype lsl replay-to-lsl demo-streams/demo-04-no-signal.jsonl --name howto.nts
```

In the second terminal, select the demo frame decoder and read one final decision. The generated input should withhold text. For your own stream, use the decoder and guard that belong to it.

```bash
fidetype lsl run --config demo-streams/trust-config-demo.json --stream-name howto.nts --decoder demo --max-attempts 1 --max-decisions 1 --outlet --no-text
```

`fidetype lsl run` writes each decision as a JSON line to stdout. With `--outlet` it also publishes them on the LSL stream `fidetype.decisions` (`--outlet-name` changes the name). `fidetype lsl --help` lists all options. A complete example on one computer: [`examples/lsl_bridge.py`](../examples/lsl_bridge.py). The Python API is in [`fidetype.adapters.lsl`](../src/fidetype/adapters/lsl.py) (`open_source`, `LSLTrustRunner`, `DecisionOutlet`, `NTSOutlet`, `replay_to_lsl`).

`fidetype lsl brainflow-bridge` sends a BrainFlow board (for example the BrainFlow Synthetic board) to LSL. It needs the `[brainflow]` extra too.

## 9. Limits

- Tested on one computer only (loopback). The clock correction between two computers is not tested yet.
- No real LSL device is tested. CI uses synthetic signals, replays of public recordings and the BrainFlow Synthetic board.
- LabRecorder and OpenViBE are not tested by us.
- Fidetype does not read XDF files yet.
- A replay of a public speech-BCI dataset over LSL ran on our machine (816 trials, all decisions equal to the offline run). You cannot repeat it yet with one command: the pretrained speech decoder weights are not published.
- The decisions stream has no authentication or encryption. LSL sends to every computer on the local network. Use it on a network that you trust.
- Fidetype is research software. **It is not a medical device.**
