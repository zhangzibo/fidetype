# Live EEG through BrainFlow and LSL

Use an isolated machine with the `brainflow,lsl,sign` Python extras installed
from a source checkout. Block inbound LSL connections. Discovery uses the
local machine. LSL traffic is unencrypted and other local processes can
read the raw EEG stream. Close any recording software before starting.
This tool is not for workplace or school emotion monitoring.

From the repository root, start a fresh process for each run. Try the
BrainFlow software generator first.

```sh
python -I -B tools/ghost/live.py --board synthetic --allow-eeg-lsl --seconds 3
```

Every run needs an explicit board and `--allow-eeg-lsl`. That flag permits
acquisition and local streaming for this process only. The bridge keeps
samples in memory and writes no recording. The default budget is two
seconds. Choose 1 to 30 seconds with `--seconds`. Connection setup, driver
shutdown and event delivery take additional time.

## Device options

Use one of these argument sets in place of `--board synthetic`. Replace
the example port with the local port for your dongle. Hardware support
depends on the installed BrainFlow build, operating system and drivers.
Only the software generator has been tested end to end.

| Device | Board and transport arguments |
| --- | --- |
| OpenBCI Cyton USB radio | `--board cyton --transport serial --serial-port COM4` |
| OpenBCI Ganglion, native Bluetooth LE | `--board ganglion --transport native` |
| OpenBCI Ganglion, BLED112 dongle | `--board ganglion --transport bled112 --serial-port COM5` |
| Muse 2, Muse S or Muse 2016, native Bluetooth LE | `--board muse-2`, `--board muse-s` or `--board muse-2016` |
| Muse with BLED112 dongle | Add `--transport bled112 --serial-port COM5` to the Muse board choice |

Serial ports can also use local names such as `/dev/ttyUSB0` or
`/dev/cu.usbmodem1`. Bluetooth defaults to native. Where the driver
supports it, use `--mac-address` with six colon-separated hex pairs or
`--serial-number` for a native Muse. Keep other compatible devices off
during discovery. Device identifiers can remain in shell history.

## Reading the output

EEG samples in microvolts pass through an LSL outlet and inlet. Each
complete 800 ms window goes through the [replay](ghost-replay.md)
quality checks. A second LSL stream carries the JSON state event to
the same intent guard. The command prints one summary per window after
the run. Three seconds allow three windows. The constant test detector
always abstains. A `good` window exercises prediction without executing
any action. `delay_ms` measures time from the end of the window through
the guard and can include driver shutdown.

The bridge maps BrainFlow timestamps to the local LSL clock. It checks
the received timestamps for gaps and drift, including the transition
between windows. It also checks the wrapping sample counter on Cyton and
the generator. Bluetooth packet formats vary, so loss that leaves no
timestamp gap can go undetected on those devices. Bursty hardware timestamps
can cause an abstention even when the link works.

The generator uses its first four EEG channels because later channels
can exceed the amplitude limits. When the generator emits bursts on a
coarse system timer, the bridge checks counter continuity, rejects gaps
above 50 ms and estimates clock drift from the fitted sample rate with
an allowance for scheduling jitter. Hardware uses the original sample
intervals. Bad quality or an incomplete window at the deadline skips
prediction and reports `ABSTAIN` with a reason. A missing state event
stops the command.
