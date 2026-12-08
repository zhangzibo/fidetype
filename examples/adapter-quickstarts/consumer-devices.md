# Capture a stream with a device profile

Start in the checkout with the Python package and the `brainflow` extra installed. The BrainFlow Synthetic board generates 16 channels at 250 Hz. This run needs no board or bridge.

```sh
python -m fidetype.devices live brainflow-synthetic -- --duration 3 --timing fixed --segment-s 1 --out board.jsonl
fidetype validate board.jsonl --level trust-ready
```

Expect `requested level trust-ready: OK`. Read frames from `board.jsonl` and trust decisions from `board.decisions.jsonl`. The synthetic board generates signals independently of the demo typing model. Its displayed characters have no typing interpretation.

To see how two consumer profiles select a source and a preprocessing preset, print their commands. Both dry runs work without a device. The BrainFlow dry run needs the `brainflow` extra to resolve the board ID.

```sh
python -m fidetype.devices live muse-2 --dry-run -- --model local.model.json --guard local.guard.json --preset auto
python -m fidetype.devices live muse-lsl --dry-run --stream-name DemoEEG -- --model local.model.json --guard local.guard.json --preset auto
```

The first selects a BrainFlow EEG board. The second selects a named EEG stream with fixed timing. For a real capture, supply a model trained on the device channels, rate and preprocessing preset, and its calibrated guard. For the LSL profile, install the `lsl` extra, start the device's bridge and substitute its stream name for `DemoEEG`. Remove `--dry-run` and add `--duration 10 --out recording.jsonl` after the separator. Physical board and bridge capture still need hardware verification. [Device requirements](../../docs/consumer-devices.md) · [Preprocessing presets](../../docs/signal-processing.md)
