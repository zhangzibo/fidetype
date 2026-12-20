# Check the kit path with generated signals

**Personal use only, not for workplace or school emotion monitoring.**

Run this CPU check from the repository root after [installing the
BrainFlow, LSL and signing extras](ghost-quickstart.md). Use a fresh
process on an isolated machine. Close LSL recorders and block inbound
connections. Discovery is local, and LSL samples are unencrypted.

```sh
python -I -B tools/ghost/kit.py
```

The command accepts no device selector. It starts BrainFlow's synthetic
board for each of three in-memory previews. Each preview opens an 800 ms
window. The generator supplies four channels at 250 Hz, with labels from
its board description. The bridge sends 200 samples per channel through
a local LSL outlet and inlet. It aligns generator tick zero to the preview
marker and preserves the measured intervals. This simulates the trigger.
It cannot measure Bluetooth lag or the time a screen takes to change.

The shared pipeline checks quality before calling the abstaining
`constant-stub` detector. A second LSL inlet receives the state event
with the preview's call ID. The [tool firewall](ghost-firewall.md) accepts
only EEG events for probability routing, so the synthetic source takes
the fallback path. Safe and undoable calls require confirmation.
Irreversible calls are blocked. The only registered callable appends to
a list in memory. Expect zero invocations and no recording files.

## Delay report

The JSON report uses the local LSL clock. Each row below shows one
measured preview in milliseconds on a single Windows CPU core with
BrainFlow 5.24.0 and pylsl 1.18.6. All three windows passed the quality
checks and the detector abstained. Times vary with host scheduling.

| Tier | Board window | EEG LSL | Quality + detector | State LSL | Firewall | After window | Marker to decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Safe | 803.961 | 6.618 | 8.604 | 0.249 | 0.016 | 19.448 | 819.448 |
| Undoable | 801.053 | 8.205 | 1.425 | 2.126 | 0.023 | 12.832 | 812.832 |
| Irreversible | 800.813 | 7.694 | 0.454 | 0.327 | 0.024 | 9.311 | 809.311 |

- `board_window` includes starting the generator and waiting for the
  block and the end of the window. Batching separates this wait from
  `eeg_lsl`, which includes draining the buffer and the EEG round trip.
- `quality_detector` includes timing checks, epoch assembly, quality
  checks and prediction when allowed. `state_lsl` includes JSON conversion
  and the event round trip. `firewall` ends when the decision returns.
- The five stages sum to `marker_to_decision_ms` before rounding.
  `after_window_ms` subtracts the 800 ms observation window from that
  total. Compare it with the firewall's 250 ms freshness allowance.
  The synthetic fallback alone cannot demonstrate live deadline handling.
- `setup_ms` covers board and stream setup after imports. `session_ms`
  includes setup, all previews and cleanup. This run took 1,083.545 ms
  to set up and 3,535.136 ms overall.

Check each `quality` and `reason`. A bad window skips prediction.
Generator scheduling jitter can produce `clock_drift`. The command
fails if no window reaches prediction, an event goes missing or a call
executes. A successful run checks signal delivery and fallback decisions
only. It gives no evidence of human error detection or device accuracy.

## Ganglion arrival checklist

1. Confirm the board model, transport and driver against the kit
   instructions. Identify the local serial port for a BLED112 dongle.
   Keep other compatible boards off during discovery.
2. Check the generated run above before connecting a device. Confirm
   three decisions, at least one good window and zero invocations.
3. Keep the computer isolated and recording software closed. Obtain
   permission for local EEG streaming. Stop if consent is absent or a
   privacy concern arises. Keep real tools disconnected.
4. Follow the kit instructions for setup. Check the actual channel order,
   electrode placement and sample rate independently. The generator's
   channel names do not establish Ganglion electrode locations.
5. For an authorized device check, use the separate [live bridge](ghost-live.md).
   Select native Bluetooth LE or the dongle and replace the example port.

   ```sh
   python -I -B tools/ghost/live.py --board ganglion --transport native --allow-eeg-lsl --seconds 3
   python -I -B tools/ghost/live.py --board ganglion --transport bled112 --serial-port COM5 --allow-eeg-lsl --seconds 3
   ```

6. Verify `input` is `eeg` and the test detector abstains. Stop and
   investigate missing samples, drift or bad channels before continuing.
   The live bridge reports delay to the intent guard. It does not connect
   hardware to tools. Keep only aggregate timings and fault counts.
7. Check [marker-to-light timing](ghost-photodiode.md) separately before
   interpreting any response latency. Real hardware, calibration and
   action safety remain unverified by this rehearsal.
