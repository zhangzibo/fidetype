# Adapter examples

Start in the repository root with the checkout installed in a Python 3.12 or newer virtual environment. Use a new output file for each run. Keep files derived from recordings in a private output directory. [Installation](getting-started.md)

## Replay a public P300 recording

Use a local copy of bigP3BCI Study A with row-column runs. Replace `local/bigP3BCI-data` with the directory containing `StudyA`. Keep the training and test EDF files under their original participant and session directories, for example `StudyA/A_01/SE001/Train/RC/` and `Test/RC/` under the same session. Include the calibration runs. The trust layer needs at least 20 labelled calibration characters.

```sh
python -m fidetype.demo.p300_speller --data local/bigP3BCI-data --study A --paradigm RC --out p300-out
fidetype validate p300-out/nts/run-000.jsonl --level trust-ready
```

The adapter reads flashes and EEG from the EDF files. The demo fits a flash classifier on calibration runs and writes an NTS file per test run, with stimulus events and character hypotheses. `p300-out/results.json` records the outcomes. The console includes intended characters from the recordings. For a generated rehearsal, replace `--data local/bigP3BCI-data` with `--synthetic` and choose a fresh output directory. The public files are CC BY 4.0. [Dataset, attribution and replay details](p300-speller.md)

## Replay published handwriting predictions

Install the `data` extra with `python -m pip install ".[data]"`. Use an extracted copy of the public handwriting dataset with MATLAB 5 files at `Datasets/<session>/sentences.mat`. The script reads the published RNN outputs, skips excluded trials, and writes the first closed-loop trial that emitted a character. This route needs no model weights. [Replay script](../examples/adapter-quickstarts/handwriting_replay.py)

```sh
python examples/adapter-quickstarts/handwriting_replay.py local/handwriting handwriting.jsonl
fidetype validate handwriting.jsonl --level trust-ready
```

Expect one frame per emitted character, with 31 character probabilities stored in log form. The timestamps are seconds from the go cue. The script prints only a count and the conformance level. Keep the replay private since the frame scores can reveal the decoded characters.

## SpanishBCBL typing MEG

**Read a log.** Install the `data` extra for SciPy. Supply one behavioural MATLAB file from `MEG/logs`. The reader prints trial and key-press counts. Raw MEG preprocessing is a separate step.

```sh
python examples/adapter-quickstarts/spanishbcbl_log.py local/MEG/logs/S3-session1_block1_list1.mat
```

**Write a segment.** This example generates three frames of uniform scores. It needs only the base install. To replay decoder output, supply a NumPy array for one segment with shape `(frames, 28)`. Each row holds normalized natural log probabilities in the project character vocabulary (blank, a through z, space). Set the period in seconds to match the export. Each clock starts at zero.

```sh
python examples/adapter-quickstarts/spanishbcbl_stream.py generated-meg.jsonl
python examples/adapter-quickstarts/spanishbcbl_stream.py segment.jsonl --log-probs local/segment.npy --period 0.04
fidetype validate segment.jsonl --level trust-ready
```

Expect one frame per row and level `trust-ready`. The MEG adapter carries the dataset's CC BY-NC 4.0 research-only metadata. Replay from actual signals requires local MEG data and a decoder export. [Reader](../examples/adapter-quickstarts/spanishbcbl_log.py) · [Writer](../examples/adapter-quickstarts/spanishbcbl_stream.py)

## Toronto forearm sEMG

Generate three windows and run the toy key-press CNN with random weights. The output has three key frames. The example prints the frame count and conformance level.

```sh
python examples/adapter-quickstarts/toronto_stream.py generated-keys.jsonl
fidetype validate generated-keys.jsonl --level trust-ready
```

For a local Toronto session, install the `data` extra for SciPy. Supply the extracted `CleanData/P<n>/T<m>` folder with its 16-channel, 2 kHz `Data/*.rhd` recordings, `Keylogs.txt` and `LAG_TIMINGS.csv`. The reader uses the full session to scale the channels. It takes key times from the log and writes the first recording with complete aligned windows. Each frame contains scores for 27 keys.

```sh
python examples/adapter-quickstarts/toronto_stream.py keys.jsonl --session local/CleanData/P1/T1 --weights local/toronto-weights
fidetype validate keys.jsonl --level trust-ready
```

Use the matching release weights for trained predictions. Omit `--weights` to exercise the same file reader with random predictions. The model has no calibrated guard. The data are CC BY 4.0. [Replay script](../examples/adapter-quickstarts/toronto_stream.py) · [Decoder requirements and release files](pretrained-decoders.md)

## Replay an MNE RawArray

Install the `data` extra with `python -m pip install ".[data]"`. The example creates 16 generated channels at 250 Hz in memory. It replays them in chunks through the bundled synthetic key decoder, writes NTS, then checks the result through the collector file receiver. Expect two final hypotheses and one end record. [MNE source and units](mne-raw.md)

```sh
python examples/mne-raw/replay.py generated-raw.jsonl
```

## Receive a BCI2000 speller selection

Start the receiver in one terminal. When it prints its loopback address, run the sender in a second terminal on the same computer. The generated datagram has the P3SpellerTask selection prefix and CRLF terminator. The receiver exits after one accepted selection or 60 seconds.

```sh
python -m fidetype.toolkit_inputs.bci2000 --decoder-version generated --max-selections 1 --duration 60 --out generated-selection.jsonl
```

```sh
python -c "import socket; s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.sendto(b'P3Speller_Output A\r\n', ('127.0.0.1', 3582)); s.close()"
```

After receipt, the file contains one final hypothesis with the symbol `A`, followed by a segment boundary and an end record. The speller supplies no confidence score. [Native exporter setup and supported fields](toolkit-inputs.md#bci2000)

## Decode an OpenViBE-format signal outlet

Install the `lsl` extra with `python -m pip install ".[lsl]"`. This requires pylsl and a loadable liblsl. The example starts the generated numeric outlet and the receiver in separate processes with machine-only discovery. A bundled synthetic decoder reads 16 channels at 250 Hz. The receiver closes after one one-second segment and the example checks the output file. Expect `Received one generated segment. NTS trust-ready.` [Designer setup and model requirements](toolkit-inputs.md#openvibe)

```sh
python examples/adapter-quickstarts/openvibe_replay.py generated-outlet.jsonl
```

## Send a generated stream over ROS 2

Use two terminals with the same ROS domain and a Python environment that can import Fidetype, `rclpy` and `std_msgs.msg`. For ROS 2 Jazzy on Linux, run `source /opt/ros/jazzy/setup.bash` and `export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` in both terminals. Start the receiver first, then run the publisher from the checkout in the second terminal.

```sh
python -m fidetype.adapters.ros2 receive nts --output received-nts.jsonl
```

```sh
python -m fidetype.adapters.ros2 publish nts --input spec/conformance/v0.1/v02-char-valid.jsonl
```

The receiver writes each message on a separate line and exits on the stream's end event. Run `fidetype validate received-nts.jsonl --level core` to check the capture. The bridge also carries a separate decision topic. Its native DDS round trip requires a working ROS 2 installation. [Decision-log example and delivery rules](ros2.md#try-a-local-round-trip)

## Example for each implemented adapter

The table covers the 17 tested and seven experimental adapters in the public registry. The generated examples exercise software paths. Hardware verification remains open. [Adapter catalogue and support levels](adapters.md)

| Adapter ID | Example and required input |
|---|---|
| `b2t25` | Convert a local published `t15_copyTask.pkl` to per-trial phoneme streams with final word hypotheses. [Published-output converter](../tools/benchmark/make_b2t25_published.py) |
| `bci2000-speller` | Send one generated UDP selection to the loopback receiver. [Speller selection](#receive-a-bci2000-speller-selection) |
| `bigp3bci` | Replay local training and test EDF files, or start with generated runs. [P300 recipe](#replay-a-public-p300-recording) |
| `brainflow`, `consumer-devices-brainflow`, `consumer-devices-lsl` | Capture a synthetic board and inspect BrainFlow and LSL commands for real device profiles. [Device profile example](../examples/adapter-quickstarts/consumer-devices.md) |
| `ctc-logits` | Convert a local score matrix with its vocabulary and frame period to an NTS file. [CTC converter command](../wiki/concepts/ctc-logits-adapter.md) |
| `edf`, `openbci-gui` | Read EDF/BDF or OpenBCI GUI text with the live file source. Match the decoder's channel count and rate. [Recording file examples](live-decode.md#3a-recording-files---source-file) |
| `emg2qwerty`, `kt-semg` | Decode a wrist EMG HDF5 session or a forearm EMG CSV with timing and key logs. The pretrained route needs matching weights. emg2qwerty requires the research-only opt-in. [Decoder examples](pretrained-decoders.md) · [Runnable script](../examples/pretrained_decode.py) |
| `kt-semg-lsl-replay`, `lsl-signal-source` | Send a recorded KT-sEMG run over LSL and decode the raw signal and markers. A generated signal source is also available. [Raw LSL replay](live-decode.md#5-replay-a-public-recording-over-lsl-kt-semg) |
| `lsl` | Send generated decoder events through an LSL outlet to the trust layer. [LSL bridge](../examples/lsl_bridge.py) |
| `mne-raw` | Replay an annotated, generated MNE recording. [RawArray example](#replay-an-mne-rawarray) |
| `openvibe-lsl` | Decode a generated numeric LSL outlet. [Signal replay](#decode-an-openvibe-format-signal-outlet) |
| `ros2` | Send and receive a checked-in NTS fixture over a local ROS topic. [ROS 2 example](#send-a-generated-stream-over-ros-2) |
| `spanishbcbl-reader`, `spanishbcbl-meg` | Count trials in a log or write decoder scores for one segment. [MEG examples](#spanishbcbl-typing-meg) |
| `synthetic-typist` | Decode a generated typist signal with the packaged model and guard. [Synthetic source](live-decode.md#2-first-run-synthetic-typist-no-hardware-no-data) |
| `text-nbest` | Convert a local CSV or JSON Lines candidate list to hypothesis events. [Text converter command](../wiki/concepts/text-nbest-adapter.md) |
| `toronto-semg` | Write key scores from generated windows or aligned session recordings. [Toronto example](#toronto-forearm-semg) |
| `willett-handwriting` | Read the published decoder output from a local MATLAB session. [Handwriting example](#replay-published-handwriting-predictions) |
| `ws` | Display streamed trust decisions in a browser. The example includes server and replay commands. [WebSocket example](../examples/ws-browser/index.html) |
