# Consumer EEG and EMG devices

Which consumer headbands, boards and armbands work with Fidetype, how each one connects, and which ones need a vendor account or a paid licence.

**Status:** Alpha ([status levels](glossary.md#status-levels))

**No profile on this page has run on a real device yet.** The project has no EEG or EMG hardware. The tests use the BrainFlow Synthetic board, BrainFlow's own board descriptions and LSL streams that the tests make. The facts about the vendors and the bridges come from their public pages (links in the tables), checked on 2026-11-29.

## How devices connect

Fidetype does not talk to each vendor. It reads devices through two popular open standards that many devices already support:

| Standard | What it is | How Fidetype reads it |
|---|---|---|
| [BrainFlow](https://brainflow.org) (MIT) | One library for many boards. It talks Bluetooth, USB, WiFi or the local network to the device. | `fidetype live --source brainflow`, in the same process. Extra `[brainflow]`. |
| [Lab Streaming Layer (LSL)](glossary.md#lsl) (MIT) | A network protocol for live signals. A bridge program reads the device and sends an LSL stream. | `fidetype live --source lsl`. Extra `[lsl]`. |

```
device --Bluetooth / USB / WiFi--> BrainFlow (in Fidetype) ---------------> fidetype live -> trust guard
device --Bluetooth / USB / WiFi--> bridge app (muse-lsl, OpenBCI GUI, ...) --LSL--> fidetype live -> trust guard
```

A **device profile** holds the facts for one device and one path: the BrainFlow board or the LSL bridge, the channel names, the unit, the sample rate, how to find the LSL stream, and the defaults for `fidetype live`. Devices that only a vendor SDK can read have a profile too, marked "optional plugin, later". They have no code.

## Quick start

For a hardware-free check, install the `brainflow` extra and run only the synthetic board command below. It stops after ten seconds and prints the decision counts. Its generated signals carry no intended text. The scan and Muse commands are for separate device setups.

```
pip install "fidetype[brainflow,lsl]"

python -m fidetype.devices list                     # all profiles
python -m fidetype.devices show muse-2              # one profile
python -m fidetype.devices check                    # profiles vs. the installed BrainFlow
python -m fidetype.devices scan                     # LSL streams on the network, and the profiles that fit

# no device: the BrainFlow Synthetic board through the same path as a real board
python -m fidetype.devices live brainflow-synthetic -- --duration 10

# a Muse 2 over Bluetooth through BrainFlow (prints the command first)
python -m fidetype.devices live muse-2 --dry-run -- --model my.model.json --guard my.guard.json

# a Muse through muse-lsl: terminal 1 runs the bridge, terminal 2 runs Fidetype
muselsl stream
python -m fidetype.devices live muse-lsl -- --model my.model.json --guard my.guard.json
```

`fidetype devices ...` is the same command as `python -m fidetype.devices ...` (for example `fidetype devices list`).

`live` puts the profile's options in front of your options and runs [`fidetype live`](live-decode.md). Your options come last, so they win. For an LSL profile it first finds the one stream that fits. If more than one stream fits, give `--stream-name`.

**A model must match the device.** The built-in demo model expects 16 channels at 250 Hz (the synthetic source and the BrainFlow Synthetic board). A Muse sends 4 or 5 channels at 256 Hz, so it needs its own model and guard ([bring your own model](live-decode.md#7-bring-your-own-model-and-guard)). `fidetype live` refuses a model whose channel count or rate is different from the source.

Third-party bridges send no Fidetype marker stream. So LSL profiles use fixed timing (`--timing fixed`) or onset detection (`--timing detect`).

## Which device works how

"Account or paid licence?" answers this question: can you use the path with no vendor account and no paid licence? "Vendor library" means that BrainFlow loads a closed library from the vendor. You do not need an account or pay a fee for it. "Signal" gives the modality, the channel count and the rate of the profile. A dash means that the bridge or the user sets it.

<!-- BEGIN device table: made by `python -m fidetype.devices table --write`. Do not edit by hand. -->

### Works with no vendor account and no paid licence

| Device | Path | How | Signal | Account or paid licence? | Bridge licence, cost | Profile | Notes | Refs |
|---|---|---|---|---|---|---|---|---|
| OpenBCI Cyton (USB dongle) | BrainFlow | board `CYTON_BOARD`; connect with serial_port | EEG, 8 ch, 250 Hz | No | MIT, free | `openbci-cyton` | Open hardware. The labels are BrainFlow's default montage; your electrode places can differ. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| OpenBCI Cyton + Daisy (USB dongle) | BrainFlow | board `CYTON_DAISY_BOARD`; connect with serial_port | EEG, 16 ch, 125 Hz | No | MIT, free | `openbci-cyton-daisy` | 16 channels at 125 Hz. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| OpenBCI Ganglion (native Bluetooth) | BrainFlow | board `GANGLION_NATIVE_BOARD`; connect with mac_address (optional) | EEG, 4 ch, 200 Hz | No | MIT, free | `openbci-ganglion` | 4 channels. BrainFlow 5.21 and newer expect firmware 3; for firmware 2 set other_info 'fw:2'. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| OpenBCI Ganglion (BLED112 dongle) | BrainFlow | board `GANGLION_BOARD`; connect with serial_port | EEG, 4 ch, 200 Hz | No | MIT, free | `openbci-ganglion-bled` | 4 channels. The board id exists, but the current BrainFlow board list no longer describes it. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| OpenBCI Cyton + WiFi Shield | BrainFlow | board `CYTON_WIFI_BOARD`; connect with ip_address, ip_port | EEG, 8 ch, 1000 Hz | No | MIT, free | `openbci-cyton-wifi` | 8 channels at 1000 Hz. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| Interaxon Muse 2 (native Bluetooth) | BrainFlow | board `MUSE_2_BOARD`; connect with serial_number (optional: the Muse name) | EEG, 4 ch, 256 Hz | No | MIT, free | `muse-2` | 4 EEG channels. BrainFlow talks Bluetooth LE directly: no Muse app, no account. Windows 10 (build 19041) or newer, macOS 10.15 or newer; on Linux BrainFlow must be built with BLE. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| Interaxon Muse 2 (BLED112 dongle) | BrainFlow | board `MUSE_2_BLED_BOARD`; connect with serial_port | EEG, 4 ch, 256 Hz | No | MIT, free | `muse-2-bled` | The same device through a BLED112 dongle. The board id exists, but the current BrainFlow board list no longer describes it. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| Interaxon Muse S (native Bluetooth) | BrainFlow | board `MUSE_S_BOARD`; connect with serial_number (optional) | EEG, 4 ch, 256 Hz | No | MIT, free | `muse-s` | 4 EEG channels. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| Interaxon Muse S Athena (native Bluetooth) | BrainFlow | board `MUSE_S_ATHENA_BOARD`; connect with serial_number (optional) | EEG, 4 ch, 256 Hz | No | MIT, free | `muse-s-athena` | 4 EEG channels (the optical channels are not read). Needs BrainFlow 5.22.1 or newer. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| Interaxon Muse 2016 (native Bluetooth) | BrainFlow | board `MUSE_2016_BOARD`; connect with serial_number (optional) | EEG, 4 ch, 256 Hz | No | MIT, free | `muse-2016` | 4 EEG channels. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| g.tec Unicorn Hybrid Black | BrainFlow | board `UNICORN_BOARD`; connect with serial_number (optional) | EEG, 8 ch, 250 Hz | No (BrainFlow loads a closed vendor library) | MIT, free | `unicorn` | 8 EEG channels. BrainFlow loads g.tec's Unicorn library (Windows, Ubuntu). Pair through the dongle that comes with the device. No account. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html), [2](https://github.com/unicorn-bi/Unicorn-Suite-Hybrid-Black) |
| OYMotion gForce Pro armband | BrainFlow | board `GFORCE_PRO_BOARD`, EMG rows | EMG, 8 ch, 500 Hz | No (BrainFlow loads a closed vendor library) | MIT, free | `gforce-pro` | 8 EMG channels. Windows only. The values are ADC counts, so a model trained on microvolts needs its own calibration. No account. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| OYMotion gForce Dual | BrainFlow | board `GFORCE_DUAL_BOARD`, EMG rows | EMG, 2 ch, 500 Hz | No (BrainFlow loads a closed vendor library) | MIT, free | `gforce-dual` | 2 EMG channels. Windows only. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| BrainBit Callibri (EMG mode) | BrainFlow | board `CALLIBRI_EMG_BOARD`, EMG rows | EMG, 1 ch, 1000 Hz | No (BrainFlow loads a closed vendor library) | MIT, free | `callibri-emg` | 1 EMG channel. Windows 10, macOS. BrainFlow loads the vendor's library. No account. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| BrainBit headband | BrainFlow | board `BRAINBIT_BOARD` | EEG, 4 ch, 250 Hz | No (BrainFlow loads a closed vendor library) | MIT, free | `brainbit` | 4 EEG channels. Windows 10, macOS. BrainFlow loads the vendor's library. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| Enophone headphones | BrainFlow | board `ENOPHONE_BOARD`; connect with mac_address | EEG, 4 ch, 250 Hz | No | MIT, free | `enophone` | 4 EEG channels in the ear cups. Classic Bluetooth: pair it first. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| FreeEEG32 (open hardware) | BrainFlow | board `FREEEEG32_BOARD`; connect with serial_port | EEG, 32 ch, 512 Hz | No | MIT, free | `freeeeg32` | 32 EEG channels. Open hardware. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| PiEEG (Raspberry Pi shield) | BrainFlow | board `PIEEG_BOARD`; connect with serial_port | EEG, 8 ch, 250 Hz | No | MIT, free | `pieeg` | 8 EEG channels on a Raspberry Pi. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| Interaxon Muse 2 / S / 2016 through muse-lsl | LSL | muse-lsl ('muselsl stream'), stream type `EEG` | EEG, 5 ch, 256 Hz | No | BSD-3-Clause, free | `muse-lsl` | Python, Windows / macOS / Linux. Stream name 'Muse', type 'EEG', 5 channels (4 EEG + 1 auxiliary) at 256 Hz. The model must have the same channel count. | [1](https://github.com/alexandrebarachant/muse-lsl) |
| Interaxon Muse through BlueMuse (Windows) | LSL | BlueMuse, stream type `EEG` | EEG, 5 ch, 256 Hz | No | GPL-3.0, free | `bluemuse` | Windows 10 (1809) or newer. Start the stream in BlueMuse, then run Fidetype. Fidetype only reads the stream; it does not include BlueMuse code. | [1](https://github.com/kowalej/BlueMuse) |
| OpenBCI boards through the OpenBCI GUI | LSL | OpenBCI GUI, Networking widget (LSL), stream type `EEG` | EEG, -, - | No | MIT, free | `openbci-gui-lsl` | In the Networking widget choose LSL and the time-series data. Give the stream name that you typed in the widget (--stream-name). | [1](https://docs.openbci.com/Software/OpenBCISoftware/GUIWidgets/) |
| g.tec Unicorn through UnicornLSL | LSL | UnicornLSL (in the Unicorn Suite) | EEG, -, - | No (BrainFlow loads a closed vendor library) | vendor terms, free with the device | `unicorn-lsl` | Windows. The stream can also carry accelerometer, gyroscope and other rows; check the channel count of your model. | [1](https://github.com/unicorn-bi/Unicorn-Suite-Hybrid-Black) |
| Brain Products amplifiers (LiveAmp, actiCHamp) through their LSL apps | LSL | LSL-LiveAmp, LSL-actiCHamp, LSL-BrainVisionRDA, stream type `EEG` | EEG, -, - | No | MIT, free | `brainproducts-lsl` | Lab amplifiers. The newer BrainVision LSL Connector has its own licence; check it before commercial use. | [1](https://github.com/brain-products) |
| Any EEG amplifier with an LSL output | LSL | the vendor's LSL app or a lab LSL app, stream type `EEG` | EEG, -, - | No | varies, varies | `generic-lsl-eeg` | Fall-back profile: a stream of type EEG. Give --stream-name to pick one. | [1](https://labstreaminglayer.org) |
| Any EMG device with an LSL output | LSL | the vendor's LSL app or a lab LSL app, stream type `EMG` | EMG, -, - | No | varies, varies | `generic-lsl-emg` | Fall-back profile: a stream of type EMG. | [1](https://labstreaminglayer.org) |

### Works after a one-time set-up with a free vendor account

| Device | Path | How | Signal | Account or paid licence? | Bridge licence, cost | Profile | Notes | Refs |
|---|---|---|---|---|---|---|---|---|
| Neurosity Crown (OSC over the local network) | BrainFlow | board `CROWN_BOARD`; connect with ip_port (OSC port, optional) | EEG, 8 ch, 256 Hz | Once: a free account to switch on the local output | MIT, free | `neurosity-crown` | 8 EEG channels. BrainFlow reads the Crown's local OSC output. You switch on OSC once in the Neurosity console, which needs a Neurosity account. The firewall must let UDP in. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html), [2](https://docs.neurosity.co/docs/api/osc) |
| Neurosity Notion 2 (OSC over the local network) | BrainFlow | board `NOTION_2_BOARD`; connect with ip_port (optional) | EEG, 8 ch, 250 Hz | Once: a free account to switch on the local output | MIT, free | `neurosity-notion-2` | 8 EEG channels. The same OSC route as the Crown. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html), [2](https://docs.neurosity.co/docs/api/osc) |

### Works only with a paid licence or a vendor account

| Device | Path | How | Signal | Account or paid licence? | Bridge licence, cost | Profile | Notes | Refs |
|---|---|---|---|---|---|---|---|---|
| Emotiv EPOC X / Insight / MN8 through EmotivPRO | LSL | EmotivPRO, LSL output | EEG, -, - | **Yes** | vendor terms, paid EmotivPRO licence | `emotiv-pro-lsl` | The LSL output of EmotivPRO needs an Emotiv account and a paid licence. If you have both, this profile reads the stream 'EmotivDataStream-EEG' (128 or 256 Hz, set in EmotivPRO). | [1](https://emotiv.gitbook.io/emotivpro-v3/lab-streaming-layer-lsl/about), [2](https://github.com/Emotiv/labstreaminglayer) |
| Interaxon Muse through Petal Metrics | LSL | Petal Metrics, stream type `EEG` | EEG, 4 ch, 256 Hz | **Yes** | closed source, paid monthly plan, sign-up needed | `petal-metrics` | Use muse-lsl, BlueMuse or the BrainFlow Muse profiles instead (free, no account). | [1](https://petal.tech/downloads) |

### Vendor SDK only: optional plugin, later (no code in Fidetype)

| Device | Path | How | Signal | Account or paid licence? | Bridge licence, cost | Profile | Notes | Refs |
|---|---|---|---|---|---|---|---|---|
| Emotiv EPOC X / Insight / MN8 through the Cortex API | vendor SDK (plugin, later) | Cortex API | EEG, -, - | **Yes** | vendor terms, raw EEG needs a paid licence | `emotiv` | The Cortex API needs an Emotiv account and an app id and secret. BrainFlow has no Emotiv board. Optional plugin, later. | [1](https://emotiv.gitbook.io/cortex-api) |
| Neurosity Crown through the Neurosity SDK | vendor SDK (plugin, later) | Neurosity SDK (Python, JavaScript) | EEG, 8 ch, 256 Hz | **Yes** | MIT SDK, vendor service terms, free | `neurosity-sdk` | The SDK signs in with a Neurosity account (e-mail, password, device id). Optional plugin, later. Use the 'neurosity-crown' BrainFlow profile instead. | [1](https://github.com/neurosity/neurosity-sdk-python) |
| MindRove armband (EMG) | vendor SDK (plugin, later) | MindRove SDK ('pip install mindrove') | EMG, -, - | No | Apache-2.0, free | `mindrove` | Not a board in BrainFlow. The vendor's own SDK reads it. Optional plugin, later. | [1](https://github.com/MindRove/MindRoveSDK) |
| IDUN Guardian (in-ear EEG) | vendor SDK (plugin, later) | idun-guardian-sdk | EEG, -, - | **Yes** | vendor terms, not stated | `idun-guardian` | Not a board in BrainFlow. The SDK uses an IDUN API token for its cloud features. Optional plugin, later. | [1](https://pypi.org/project/idun-guardian-sdk/) |

### No known open path

| Device | Path | How | Signal | Account or paid licence? | Bridge licence, cost | Profile | Notes | Refs |
|---|---|---|---|---|---|---|---|---|
| Thalmic Labs Myo armband (discontinued) | none | none maintained | EMG, 8 ch, 200 Hz | - | -, - | `myo` | Not a board in BrainFlow and no maintained LSL bridge. The community library pyomyo reads the band; your own small pylsl script could then send it to the 'generic-lsl-emg' profile (not tested). | [1](https://github.com/PerlinWarp/pyomyo) |
| Mendi headband (fNIRS) | none | none | FNIRS, -, - | - | -, - | `mendi` | Raw data only for research partners with an approved proposal. | [1](https://help.mendi.io/hc/en-gb/articles/23428952336028-API-Raw-Data-for-Research-Partners) |

### Test with no device

| Device | Path | How | Signal | Account or paid licence? | Bridge licence, cost | Profile | Notes | Refs |
|---|---|---|---|---|---|---|---|---|
| BrainFlow Synthetic board (no device) | BrainFlow | board `SYNTHETIC_BOARD` | EEG, 16 ch, 250 Hz | No | MIT, free | `brainflow-synthetic` | Sine waves and noise, no text. Use it to test the set-up with no device. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |
| BrainFlow Synthetic board, EMG rows (no device) | BrainFlow | board `SYNTHETIC_BOARD`, EMG rows | EMG, 16 ch, 250 Hz | No | MIT, free | `brainflow-synthetic-emg` | The same synthetic board, read as 16 EMG channels. | [1](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) |

37 profiles: 25 work with no account, 2 need a one-time free account, 2 need a paid licence or an account, 4 wait for a vendor plugin, 2 have no known path, 2 are for tests.

<!-- END device table -->

## Notes per device family

- **Muse (Interaxon).** BrainFlow reads the Muse 2, Muse S, Muse 2016 and Muse S Athena over native Bluetooth LE. You do not need the Muse app or an account. Free LSL bridges also work: muse-lsl (BSD-3-Clause, all systems) and BlueMuse (GPL-3.0, Windows). Petal Metrics now has paid plans only. Mind Monitor is a paid phone app that sends OSC, not LSL. Fidetype does not read OSC.
- **OpenBCI.** BrainFlow reads the Cyton, the Cyton + Daisy and the Ganglion. The OpenBCI GUI (MIT) can also send LSL from its Networking widget. Fidetype already reads OpenBCI GUI recording files ([device support](device-support.md)).
- **Neurosity Crown and Notion.** BrainFlow reads the device's OSC output on the local network. You switch on OSC once in the Neurosity console, and the console needs a Neurosity account. After that, the data stays on your network. The Neurosity SDK path always signs in, so it is a later plugin.
- **Emotiv.** BrainFlow has no Emotiv board. Raw EEG comes only through EmotivPRO (LSL output) or the Cortex API. Both need an Emotiv account and a paid licence. If you have them, the `emotiv-pro-lsl` profile finds the EmotivPRO stream. A direct plugin is for later.
- **EMG armbands.** BrainFlow reads the OYMotion gForce Pro and gForce Dual (Windows only). Their values are ADC counts, not microvolts. The Myo is discontinued, and no maintained bridge exists. The MindRove armband has its own open SDK (Apache-2.0), not BrainFlow, so it is a later plugin.
- **g.tec Unicorn.** BrainFlow reads it through g.tec's Unicorn library. The UnicornLSL app comes with the Unicorn Suite. You do not need an account for either path.
- **Mendi.** It gives raw data only to research partners with an approved proposal. It has no open path.
- **Any other device with an LSL app** (for example lab amplifiers): use the `generic-lsl-eeg` or `generic-lsl-emg` profile with `--stream-name`.
- **Any other BrainFlow board**: use `fidetype live --source brainflow --board-id N` directly. The [BrainFlow board list](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html) gives the ids. Some old board ids (the BLED112 dongle boards) still work in BrainFlow, but the current BrainFlow board list no longer describes them.

## In Python

```python
from fidetype.devices import get_profile
from fidetype.devices.connect import check_board, find_stream, live_args, open_source

p = get_profile("muse-2")
print(p.channels, p.sample_rate, p.access)   # ('TP9', 'AF7', 'AF8', 'TP10') 256.0 open
print(check_board(p).ok)                       # True when the installed BrainFlow agrees with the profile
src = open_source("brainflow-synthetic")       # a fidetype live source (BrainFlowSource)
src.close()
print(live_args("muse-lsl"))                   # the fidetype live options for this profile
```

## Limits

- No profile has run on real hardware. Real-device tests need hardware and volunteers, so they wait for outside help.
- The facts about each vendor and bridge can change. Each row links the page that states them. Facts that BrainFlow reports (rate, channel names) are checked against the installed BrainFlow by `python -m fidetype.devices check` and by the tests.
- Channel labels are the default montage of the vendor or BrainFlow. Your electrode places can differ.
- Fidetype does not include or copy any vendor SDK, bridge program or vendor library. It only reads their output.

## See also

- [Live decode](live-decode.md): `fidetype live` with BrainFlow, LSL, files and the synthetic source.
- [Signal processing](signal-processing.md): built-in filters and normalisation for each sensor type, with `open_processed` for these profiles.
- [Device support matrix](device-support.md): every adapter, file reader and dataset, with its test evidence.
- [Adapters](adapters.md): the full catalogue.
