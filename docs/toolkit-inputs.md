# Read BCI2000 and OpenViBE exports

Run Fidetype and the exporting toolkit in separate processes. Choose the route that matches what the toolkit sends.

| Toolkit output | Transport | NTS output |
| --- | --- | --- |
| BCI2000 P3Speller text selection | UDP on the same computer | One final hypothesis per plain-text selection |
| OpenViBE Designer signal | Regularly sampled numeric LSL outlet | Decoder frames and final hypotheses |

## BCI2000

In P3SpellerTask, set **DestinationAddress** to `127.0.0.1:3582`. Start this receiver before running the speller. Replace `YOUR_BUILD` with the version of the exporting program. Use a new output filename.

```sh
python -m fidetype.toolkit_inputs.bci2000 --decoder-version YOUR_BUILD --out selections.jsonl
```

Each datagram contains `P3Speller_Output`, one space, the selected matrix cell's **Enter** field, and a CRLF terminator. The receiver accepts printable UTF-8, including ASCII. It preserves spaces and repeated selections. It skips malformed datagrams and entire fields containing angle brackets, including edits such as `<BS>`. The file therefore records literal selections. It cannot reconstruct an edited transcript. UDP can lose or reorder packets, and this format has no sequence number or source timestamp. [P3SpellerTask output format](https://www.bci2000.org/mediawiki/index.php/User_Reference%3AP3SpellerTask#DestinationAddress)

For a generated example, add `--max-selections 1` to the receiver command. Run this in another terminal on the same computer after the receiver prints its listening port.

```sh
python -c "import socket; s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.sendto(b'P3Speller_Output A\r\n', ('127.0.0.1', 3582)); s.close()"
```

The receiver closes the stream on Ctrl+C, after `--duration SECONDS`, or after the requested number of accepted selections. Each selection has one candidate with `score_semantics: none` and its own segment boundary. The speller exports neither a confidence value nor a trust decision.

To check a native BCI2000 installation without electrodes, start SignalGenerator and P3SpellerTask with **TestMode** enabled. Set **DestinationAddress** as above, enable **DisplayResults**, and use plain-text matrix entries. Start the receiver with `--max-selections 3` and use the mouse to select a letter twice and a space once. Check the three final NTS hypotheses in order, including the literal space. This native check requires an authorized BCI2000 distribution with P3SpellerTask. [TestMode](https://www.bci2000.org/mediawiki/index.php/User_Reference%3AP3SpellerTask#TestMode) · [BCI2000 binary access](https://www.bci2000.org/mediawiki/index.php/BCI2000_Binaries)

## OpenViBE

In Designer, connect the signal output of **Acquisition Client** or **Channel Selector** to **LSL Export**. Set **Signal stream** to a unique name such as `example-signal`. Start the scenario. This wiring and setting are documented for Designer 3.5.0. [Designer setup, figures 17–20](https://manuals.plus/m/72a831b0de6715f333baac533eb0aeee31e8bafb2561ef31f74e64695ef47258)

Use Fidetype with its `lsl` extra. Supply a decoder trained for the signal's channel order, units and sampling rate, and the corresponding guard. Choose the duration of one text segment in seconds. Use a fresh path for each recording because the live writer opens its output for replacement.

```sh
python -m fidetype.toolkit_inputs.openvibe --stream-name example-signal --model decoder.model.json --guard decoder.guard.json --segment-s 2 --out decoded.jsonl
```

The live reader decodes numeric samples in fixed windows and groups those windows into segments. It ignores the stimulation outlet. The file contains the model's NTS events. The terminal shows decision summaries with text hidden. [Live decoding](live-decode.md)

To try the signal route without Designer or hardware, run these commands in separate terminals from the repository root. The first process generates 16 channels at 250 Hz. The bundled model and guard serve only this plumbing check.

```sh
python examples/toolkit-inputs/signal_outlet.py --stream-name example-signal
python -m fidetype.toolkit_inputs.openvibe --stream-name example-signal --model builtin:synthetic-keys --guard builtin:synthetic-keys --segment-s 1 --max-decisions 1 --out generated.jsonl
```

## Verification and licences

On Windows, the native OpenViBE 3.5.0 scenario player exported one **Time signal** channel at 256 Hz through the **Send LSL** box. Fidetype decoded it in a separate process using a model fitted on generated features. One segment produced four ordered frames, one final hypothesis, a segment end and a stream end. The file passed trust-ready conformance. This check exercises the headless player with generated samples. Designer's graphical Acquisition Client and LSL Export box, hardware and decoding accuracy remain unverified. [Windows 3.5.0 distribution](https://openvibe.inria.fr/pub/bin/win64/openvibe-3.5.0-64bit-setup.exe)

To reproduce it, set `FIDETYPE_OPENVIBE_350_ROOT` to the distribution directory containing `bin` and `share`. From a development checkout with the LSL extra, run the command below. The test checks the player and tutorial hashes, builds a temporary two-box scenario from the installed LSL tutorial, and uses machine-only discovery.

```sh
python -m pytest -q tests/test_toolkit_openvibe_native.py
```

The separate BCI2000 receiver check used generated datagrams matching P3SpellerTask manual revision 11541 and passed trust-ready conformance. A native P3SpellerTask export remains unverified.

Fidetype ships the receivers under Apache-2.0. BCI2000 offers its software under the GPL. The OpenViBE project lists AGPL v3. Each toolkit runs independently and supplies only its network output. [BCI2000 licensing](https://www.bci2000.org/mediawiki/index.php/BCI2000_Licensing) · [OpenViBE licence](https://www.nitrc.org/projects/openvibe/)
