---
title: Ghost layer — kit C buying guide
type: question
tags: [ghost-layer, kit, hardware, openbci, ganglion, cyton, photodiode, electrodes, webcam, emg, mindrove, purchase]
sources: []
updated: 2026-12-20
---

# Kit C buying guide (P21-15)

**Question.** What exactly must the owner buy so that the [self-recording protocol](ghost-self-recording-protocol.md) can run, and what does it cost?

**Roadmap:** [P21-15](roadmap-standard.md#p21-15-kit-c-purchase-and-setup) (purchase and setup) and [P21-16](roadmap-standard.md#p21-16-timing-validation-with-a-photodiode) (photodiode timing). Both are `externally_blocked` on the owner's purchase decision. This page is the input for that decision. It buys nothing.

**Why own data matter.** On public screen tasks, eyes plus machine confidence were enough, and EEG added nothing ([deciding results](ghost-deciding-results.md)). But "ErrP adds to eyes" is untested, not refuted: the public set had no detectable ErrP. A recording with FCz, clear feedback and a webcam is the real test ([P21-18](roadmap-standard.md#p21-18-deciding-experiment-on-own-data)). This kit makes that recording.

**Price check.** All prices are in USD and were read on 2026-12-20 from the vendor's own page or its shop data feed, unless the row says "not verified". Prices exclude shipping, tax and customs. Sale prices can end at any time. Check again on the day of the order.

## Summary

| Order | What | Total (USD, 2026-12-20) |
|---|---|---|
| **Minimum (recommended)** | Ganglion bundle + gold cups + Ten20 + light sensor + Arduino + prep consumables | **629.93 verified**, about **646** with unverified small items. **+54.99** if a webcam must be bought |
| **Upgrade** | Cyton (8 ch) instead of Ganglion | **1,429.92 verified**, about **1,436** with small items. **+199.00** for the optional plug-in trigger kit |
| **Kit D add-on (optional)** | MindRove 8-ch EMG armband | **+679.00** (sale; list 729.00) |

## Minimum order (Ganglion-based)

| # | Part | Why (protocol step) | Vendor and exact product | Price (2026-12-20) | Shipping and stock | Alternatives |
|---|---|---|---|---|---|---|
| 1 | **EEG amplifier bundle**: 4-channel Ganglion board, USB Bluetooth dongle, battery, charger, case, earclip electrode pair, dry polymer electrodes with velcro headband, 50 gel snap electrodes, snap cables | The EEG device of [kit C](ghost-self-recording-protocol.md#kit-c). The earclip pair gives the earlobe reference and ground ([open choice 2](ghost-self-recording-protocol.md#open-choices-for-the-owner)) | OpenBCI, **"EXG Experiment Bundle"** ([link](https://shop.openbci.com/products/exg-experiment-bundle)) | **499.00** (sale; compare-at 999.99) | In stock. Ships from OpenBCI (USA). Shipping at checkout. Customs and import fees are the buyer's cost (OpenBCI product notes) | "Ganglion Board (4-channels)" 624.99 ([link](https://shop.openbci.com/products/ganglion-board)) + "Ganglion Dongle" 19.99 + "Earclip Electrode" 0.5 m 69.99 = 714.97. The bundle is 215.97 cheaper and has more parts |
| 2 | **Gold cup electrodes**, ribbon cable with 10 passive gold cups | The four EEG sites **Fz, FCz, Cz, Pz** ([kit C](ghost-self-recording-protocol.md#kit-c)). Wet cups in paste reach sites inside the hair; the bundle's dry headband reaches only the forehead. Spare cups can go on the mastoids | OpenBCI, **"Gold Cup Electrodes", 1 meter** ([link](https://shop.openbci.com/products/openbci-gold-cup-electrodes)) | **44.99** | 1 m: in stock. 1.5 m (54.99): **sold out** | Ag/AgCl cup electrodes from an EEG supplier (for example EEG Info, 50.00 per single electrode: much more expensive) |
| 3 | **Conductive paste** | Holds the cups on the scalp and gives low impedance ([session step 1](ghost-self-recording-protocol.md#session-plan)). OpenBCI names Ten20 as the paste for its gold cups | OpenBCI, **"Ten20 Conductive Paste 8oz Jar"** ([link](https://shop.openbci.com/products/ten20-conductive-paste-8oz-jar)) | **24.99** | In stock. Water-soluble, warm-water clean-up | EEG Info, "Ten20 Conductive Paste — 4oz Tube (3 Pack)" 31.95 ([link](https://shop.eeginfo.com/products/ten-20-past-4oz-tubes-3-pack)). OpenBCI "Electrode Cap Gel" 24.99 is for caps, not cups |
| 4 | **Light sensor** (analog ambient-light sensor breakout), buy 2 (one spare) | Photodiode for the [timing check](ghost-self-recording-protocol.md#timing-validation) ([P21-16](roadmap-standard.md#p21-16-timing-validation-with-a-photodiode)). Output voltage rises with light | Adafruit, **"Adafruit ALS-PT19 Analog Light Sensor Breakout"**, product 2748 ([link](https://www.adafruit.com/product/2748)) | **2.50 each, 5.00 for 2** | In stock. Supply 2.5–5.5 V. Response time not given on the page: the timing check itself must show it is fast enough | SparkFun TEMT6000 breakout; a passive photodiode such as BPW34 (needs no power; not verified) |
| 5 | **Microcontroller** for the light sensor | Reads the light sensor for the separate-input route and for a bench test of the sensor before any use with the EEG board (see [Timing parts](#timing-parts-how-the-light-sensor-connects)) | SparkFun, **"Arduino UNO R4 Minima"**, SKU DEV-22633 ([link](https://www.sparkfun.com/arduino-uno-r4-minima.html)) | **20.00** | In stock. USB-C. 5 V board | Arduino store, same board (page not reachable today: not verified) |
| 6 | **Abrasive skin prep gel** | Gentle skin prep before the cups ([session step 1](ghost-self-recording-protocol.md#session-plan); [safety](ghost-self-recording-protocol.md#safety-and-comfort)) | EEG Info, **"NuPrep Skin Prep Gel — 4oz Tube (3 Pack)"** ([link](https://shop.eeginfo.com/products/nuprep-4oz-tube-3-pack)) | **35.95** | In stock | Mountainside Medical, "NuPrep Skin Preparation Gel" 55.95 (sale; list 79.95) ([link](https://www.mountainside-medical.com/products/nuprep-skin-preparation-gel)) |
| 7 | **Alcohol prep pads**, 70% isopropyl, 200 per box | Clean skin and electrodes before and after a session ([session step 9](ghost-self-recording-protocol.md#session-plan)) | Mountainside Medical, **"Dynarex Alcohol Prep Pads Sterile, 200/Box"** ([link](https://www.mountainside-medical.com/products/dynarex-alcohol-prep-pads-sterile-200-box)) | **about 2.25–2.29, not verified** (search result only; the vendor page refused automated requests today) | Any pharmacy | Any 70% isopropyl prep pads |
| 8 | **Medical paper tape**, 1 inch | Holds the mastoid cups and the cable runs; reduces cable-motion artefacts | Mountainside Medical, **"Nexcare Micropore Gentle Paper Tape 1 inch x 10 Yards"** ([link](https://www.mountainside-medical.com/products/nexcare-micropore-gentle-paper-tape-1-inch-x-10-yards)) | **about 3.95, not verified** (search result only) | Any pharmacy | 3M Micropore 1530-1 (about 6–7 at retail, not verified) |
| 9 | **Small timing parts**: 2×AA battery holder, a few resistors, jumper wires | Battery power and attenuation for the Ganglion-channel route of the light sensor | Any electronics shop | **about 10, not verified** | — | — |
| 10 | **Webcam** (only if no usable webcam exists) | Gaze, blink and face features for model B and the artefact nulls ([baselines](ghost-self-recording-protocol.md#baselines-and-nulls-recorded-for-p21-18)). No video is stored | Logitech, **"C920s PRO HD Webcam"** ([link](https://www.logitech.com/en-us/shop/p/c920s-pro-hd-webcam)) | **54.99** (sale; list 69.99) | In stock, "ready to ship". 1080p at 30 fps | An existing laptop or USB webcam: USD 0 |

**Minimum total.** Rows 1–6: 499.00 + 44.99 + 24.99 + 5.00 + 20.00 + 35.95 = **629.93 (verified)**. Rows 7–9 add about 16 (not verified): about **646**. With a new webcam: about **701**. Shipping, tax and customs are extra. This is inside the roadmap estimate of USD 550–700 for kit C.

**Not needed in the minimum.** A cap or headset. Ten20 paste holds gold cups in the hair, and a measuring tape plus a washable skin marker gives the 10-20 sites. If the owner wants a cap later: OpenBCI "EEG Electrode Cap Kit" (19 channels, gel) is 799.99 (sale; list 999.99) and needs the "Header Pin to Touch Proof Electrode Adapter" (39.99) and "Electrode Cap Gel" (24.99). The "Ultracortex Mark IV" headset (dry combs, Print-It-Yourself 499.99, Pro-Assembled 1,199.99) is the dry option. Both are prices of 2026-12-20 from the OpenBCI shop.

## Upgrade order (Cyton, 8 channels)

| # | Part | Vendor and exact product | Price (2026-12-20) | Note |
|---|---|---|---|---|
| U1 | 8-channel amplifier with USB radio dongle, battery, charger, case | OpenBCI, **"Cyton Biosensing Board (8-channels)"** ([link](https://shop.openbci.com/products/cyton-biosensing-board-8-channel)) | **1,249.00** | In stock. Dongle included. Replaces row 1 |
| U2 | Gold cups | OpenBCI "Gold Cup Electrodes", 1 m | 44.99 | As row 2 |
| U3 | Ten20 paste | OpenBCI "Ten20 Conductive Paste 8oz Jar" | 24.99 | As row 3 |
| U4 | Earlobe reference and ground | OpenBCI **"Earclip Electrode", 0.5 meter** ([link](https://shop.openbci.com/products/earclip-electrode)) | 69.99 | The Cyton has no bundle with earclips. Gold cups on the mastoids can replace it |
| U5 | Light sensor ×2 | Adafruit ALS-PT19, product 2748 | 5.00 | Wires to the Cyton's own analog pin (see below). No Arduino needed |
| U6 | NuPrep 3-pack | EEG Info | 35.95 | As row 6 |
| U7 | Pads, tape | As rows 7–8 | about 6.24, not verified | |
| Optional | Plug-in trigger kit: trigger PCB, photoresistor module, button module | OpenBCI **"External Trigger Add-on for Cyton Board"** ([link](https://shop.openbci.com/products/external-trigger-add-on-for-cyton-board)) | 199.00 | Ready-made alternative to U5. Cyton or CytonDaisy only |

**Upgrade total.** U1–U6: **1,429.92 (verified)**; with U7 about **1,436**. With the trigger kit: about **1,635**. Webcam as row 10. The Cyton + Daisy (16 ch) is 2,499.00; the protocol does not need 16 channels.

## Ganglion vs Cyton

| Point | Ganglion (minimum) | Cyton (upgrade) |
|---|---|---|
| Channels | 4. All four go to Fz, FCz, Cz, Pz. No spare channel for EOG or EMG | 8. The four midline sites + EOG + spare sites (for example C3/C4) |
| Sample rate in BrainFlow | 200 Hz | 250 Hz ([consumer devices](../../docs/consumer-devices.md)) |
| Link to the PC | Bluetooth LE: native (`--board ganglion --transport native`) or the USB dongle (`--transport bled112`) ([ghost live](../../docs/ghost-live.md)) | USB radio dongle as a serial port (`--board cyton --transport serial`) |
| BrainFlow support | `GANGLION_NATIVE_BOARD`. BrainFlow 5.21+ expects firmware 3; set `fw:2` for firmware 2. The dongle board id exists but the BrainFlow board list no longer describes it ([consumer devices](../../docs/consumer-devices.md)) | `CYTON_BOARD`, fully described in the BrainFlow board list |
| Photodiode timing | No analog trigger pin is documented. The light signal must go into one EEG channel through an attenuator (protocol default route) or into a separate input | Analog pin D12 is the documented photoresistor input; the trigger data replace the accelerometer data in the stream; about 4 ms resolution at 250 SPS ([OpenBCI docs](https://docs.openbci.com/Cyton/CytonExternal/)) |
| Timing risk | Bluetooth LE adds variable delay of tens of ms (briefing, [M]). The ≤ 10 ms jitter gate in the [protocol](ghost-self-recording-protocol.md#timing-validation) may fail. A failed session is kept as `timing_fail` | The light pulse is on the same sample clock as the EEG, so the timing check is direct |
| Real-board tests in Fidetype | None yet (synthetic and fake boards only) | None yet (synthetic and fake boards only) |
| Price | 499.00 in the bundle | 1,249.00 |

> **Our take:** buy the Ganglion bundle first. It is the cheapest correct montage for ErrP (FCz/Cz) and P300 (Pz), and it fits the estimate. Upgrade to the Cyton only if the photodiode check shows Bluetooth jitter above 10 ms in most sessions, or if we need EOG channels next to the four midline sites. The Ganglion's extra cost later is small next to the Cyton price.

## Timing parts: how the light sensor connects

Two routes, as in [open choice 1](ghost-self-recording-protocol.md#open-choices-for-the-owner). The Fidetype tool [`tools/ghost/photodiode.py`](../../docs/ghost-photodiode.md) needs a CSV with `time_s,marker,light` on one clock.

| Route | Wiring | Measures | Kit |
|---|---|---|---|
| **A. One EEG channel (protocol default)** | ALS-PT19 powered by a 2×AA holder; its output through a resistor divider into one Ganglion channel input, for the timing block only | The full path: screen → EEG device → Bluetooth → BrainFlow → LSL | Minimum (rows 4, 9) |
| **B. Separate input** | ALS-PT19 on the Arduino 5 V, GND and A0; the Arduino sends values to the PC over USB serial | Screen and software delay only, **not** the device and Bluetooth delay | Minimum (rows 4, 5) |
| **C. Cyton analog pin** | ALS-PT19 on the Cyton's 3V3, GND and D12 (signal never above 3.3 V), or the OpenBCI trigger kit | The full path, on the EEG sample clock | Upgrade |

- **Safety rule.** Never connect a circuit powered from USB or mains to the EEG board while electrodes are on the body. OpenBCI warns against external triggers that are not battery-powered and suggests an optoisolator ([OpenBCI docs](https://docs.openbci.com/Cyton/CytonExternal/)). Route B is safe because it does not touch the EEG board.
- **Route A is not tested by us.** The sensor gives volts. The EEG inputs expect microvolts to millivolts. The divider values must be designed and checked on the bench in P21-16, with no electrodes on the head, before any use in a session.

## Optional: kit D EMG armband

| Part | Vendor and exact product | Price (2026-12-20) | Note |
|---|---|---|---|
| 8-ch raw EMG armband, 500 SPS, 24-bit, IMU, Wi-Fi, LSL, SDK (C++, C#, Python, MATLAB) | MindRove, **"Armband – Wearable EMG Sensor with 8 Channels"**, SKU MR-ARB-8-V04 ([link](https://mindrove.com/product/emg-armband/)) | **679.00** (sale; list 729.00) | Preparation time 2–3 weeks. Worldwide shipping by MindRove; import duty and customs taxes are the buyer's cost |
| Newer model | MindRove "Armband 2" (same page) | 799.00 (sale; list 899.00) | Detailed specs not on the page |

**Kit C minimum + armband:** about **1,325** (about 646 + 679).

**Honest note.** Our EMG "confirm" detector **failed** on typing data ([EMG confirm results](ghost-emg-confirm-results.md)): at 79% detection it also fired on 59% of other key presses and 53% of rest windows. That test used typing key presses, not a designed gesture. So the armband is worth buying only for **designed gestures**, such as the pinch "yes" of [session step 7](ghost-self-recording-protocol.md#paradigms), and only if the owner wants to test that paradigm. Skip it for the first order.

## Products to avoid (licence blocks raw data)

| Product | Why we avoid it | Source |
|---|---|---|
| Emotiv headsets (for example EPOC X) | Raw EEG needs a paid licence plus a separate API licence; EmotivPRO Standard is USD 149/month (seen 2026-12-19, not re-checked today). An open layer cannot depend on a paid raw-data gate | [Emotiv licensing](https://www.emotiv.com/pages/emotivpro-licensing-monthly) |
| Tobii consumer eye trackers | The consumer EULA forbids storing gaze data without a special licence. The protocol stores derived gaze features | [Tobii EULA](https://gaming.tobii.com/?p=29872) |
| Meta Neural Band | Gives decoded gestures only, no raw EMG. Our detectors and nulls need raw signals | [Neuralang](https://neuralang.org/neural-band) |
| Muse 2, Neurosity Crown (not a licence block) | No midline sites, so no FCz/Cz ErrP and no Pz P300 | [Components briefing](../../references/briefings/2026-12-19-ghost-layer-components.md) |

## Prices that could not be verified today

| Item | Reason |
|---|---|
| Alcohol prep pads, medical tape (rows 7–8) | The vendor pages refused automated requests (rate limit). Prices are from search results |
| Small timing parts (row 9) | Generic parts; no single product chosen |
| Arduino store price for the UNO R4 Minima | The Arduino store refused automated requests. The SparkFun page was verified (20.00) |
| Emotiv licence price | Not re-checked; it only explains why we avoid Emotiv |

**Earlier conflict resolved.** The roadmap noted two Ganglion prices (USD 499 vs 624.99). On 2026-12-20 the OpenBCI shop shows the board alone at **624.99** and the EXG Experiment Bundle (which includes the Ganglion) at **499.00**. The two numbers were probably the two products.

## Owner decisions

1. Minimum (Ganglion bundle, about USD 646) or upgrade (Cyton, about USD 1,436).
2. Webcam: use an existing one, or buy one (+54.99).
3. Kit D armband: skip for now (recommended) or add (+679.00).
4. Order date: sale prices (bundle, webcam, armband) can end; check them again on the day.
