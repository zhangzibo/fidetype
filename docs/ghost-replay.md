# Local recording replay

Use a source checkout with the Python extras `brainflow,lsl,sign` on an
isolated machine. Block inbound LSL connections. Machine-only discovery
does not encrypt traffic. Run the following command from the repository root.

```sh
python -I tools/ghost/replay.py
```

The default takes two seconds of BrainFlow synthetic input. It creates a
temporary generated recording, runs the playback board once and removes the
temporary copy. Use `--synthetic` to bypass the temporary file. For existing
recordings, choose one mode and explicitly permit EEG streaming.

- `--playback FILE --master-id ID --allow-eeg-lsl --markers ai behaviour`
  reads a local tab-separated BrainFlow recording with EEG channels.
  Specify the original board ID. In the first two seconds use marker 1
  for an AI action, 2 for a screen change or 3 for a key press. Enable
  only marker sources you permit. Leave room for each complete window.
- `--edf FILE --allow-eeg-lsl` uses the first two seconds of a public
  microvolt EEG recording, such as a [PhysioNet EEGMMI file](https://physionet.org/content/eegmmidb/1.0.0/).
  A fixed trigger at 0.5 seconds replaces annotations. Use only a file you
  have permission to process. The command downloads nothing.

Replay uses the nominal sample rate and sample indices on a new LSL clock.
Use contiguous, uniformly sampled inputs. It does not reproduce device
jitter or repair gaps. Signals and markers cross LSL before epoch extraction.
Each detector selects channels and a half-open window relative to the marker.
A separate LSL outlet sends the derived event to the intent policy.
The policy can only offer or abstain. The constant stub always abstains.

The log measures two intervals in milliseconds through guard completion.
`marker_to_guard_ms` includes the detector window. `delay_ms` measures
processing from the later of the trigger and end of the required window.
The 100 ms processing target excludes acquisition, screen lag and setup.
The stub alone needs 800 ms of observations. These timings describe
local replay and give no evidence of detection accuracy.
