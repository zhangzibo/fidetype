# Third-party collector components

[OpenBCIPacketReceiver](openbci_packet_receiver.py) replays a finite OpenBCI GUI v5+ Cyton recording and measures packet continuity. Run the example from the repository root with Fidetype and NumPy installed. The demo creates six synthetic samples in a temporary file.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I contrib/openbci_packet_receiver.py --demo
```

To replay a local recording, replace `--demo` with `--recording path/to/recording.txt`. The [OpenBCI GUI adapter](../src/fidetype/adapters/openbci_gui.py) reads the whole file into memory and checks its Sample Index. Use a file that fits in memory. The runner emits NTS JSON Lines on standard output. It emits only a header, quality events and an end event. Each quality event gives the two sample counts and their ratio, received / (received + missing). Missing samples belong to the chunk immediately after the gap. Time is the last sample's time in seconds since the first sample. The demo's affected chunk has two received samples and one missing sample, so its value is 2/3. This measures packet delivery. It cannot measure electrode contact or decoding accuracy.

Use a completed file that stays unchanged during replay. The receiver checks that each counter is an integer from 0 through 255. It accepts board labels `Cyton` and `OpenBCI_GUI$BoardCytonSerial` for stride one, and `Cyton+Daisy` and `OpenBCI_GUI$BoardCytonSerialDaisy` for stride two. For a file with multiple samples, the declared stride must be the unique most frequent counter difference modulo 256. For example, a plain Cyton recording that consistently advances by two is refused before output. A complete counter wrap can conceal missing packets. The fraction counts only loss detected by the adapter. Check the runner's exit code before using saved output.

To use the public collector CLI, copy [packet-quality.toml](packet-quality.toml) into a scratch directory. Save the runner's stdout as UTF-8 in `packet-quality.jsonl` beside the config, then run `fidetype collector --config path/to/packet-quality.toml`. On Windows PowerShell 5.1 use `Set-Content -Encoding ASCII` for this ASCII-only stream. Plain shell redirection there writes UTF-16. This file interface also works for components written in another language.

## Write a receiver

1. Choose an [adapter](../docs/adapters.md) and open its source in the receiver's `start()`. Choose a stable stream ID that can appear in logs. Build public events from the fields needed for your measure. Recording names, channel readings, absolute timestamps and marker text can stay inside the adapter.
2. Implement the [Receiver interface](../src/fidetype/collector/receivers.py). Return bounded batches of `(stream_id, event)` pairs from `poll(timeout)`. Emit the header first. A gap status precedes the affected chunk. For this finite replay, exhaustion produces an end event and a closed status. A live adapter may return an empty poll while it waits for data. Handle exhaustion and timeouts according to the adapter's contract.
3. Use `finish()` to report a lost stream on interruption and `stop()` to release resources, including on partial startup. The example's `replay()` explicitly constructs the receiver, validator, stdout exporter and pipeline in Python. Run your component by invoking its script. The collector configuration accepts its built-in types.
4. Test with generated input through the script. Check event order, loss counts, interruption and the fields that reach the exporter. To process the exported JSON Lines again, save stdout as UTF-8 and configure the [collector file receiver](../docs/collector.md) for that file. Internal stream-status messages stay in the original pipeline.
