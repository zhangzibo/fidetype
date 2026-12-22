---
title: Which devices can place the selected sensors?
type: question
tags: [ghost-layer, eeg, hardware, placement]
sources: []
updated: 2026-12-21
---

# Which devices can place the selected sensors?

**All error numbers are an internal benchmark.** Every error winner needs Cz and every P300 winner needs C4. Neither fixed headset below includes those sites. Of these four options, the four-channel board is the smallest configurable board that can place the two- and four-site panels. An eight-site panel requires the larger board. D-62 still holds the purchase.

## Placement check

The number after each signal is the number of candidate sites in that search. Each row is a screen winner. AUC comes from the [held-out replay](../../experiments/2026-12-21-ghost-layouts/README.md), with the original reference and sampling rate. A board marked **Fits** has enough inputs for separately placed electrodes. A fixed device needs every named recording site. Neither check establishes measured performance.

| Search | Exact sites | Replay AUC | Muse 2 | Ganglion | Cyton | EPOC X |
|---|---|---:|---|---|---|---|
| Error (internal benchmark) 32 | Cz O1 | 0.8027 | No | Fits | Fits | No |
| Error (internal benchmark) 32 | Cz PO8 FP2 P7 | 0.8116 | No | Fits | Fits | No |
| Error (internal benchmark) 32 | Cz Pz PO7 PO8 FP2 F7 P7 PO4 | 0.8205 | No | No | Fits | No |
| Error (internal benchmark) 64 | Cz P7 | 0.8112 | No | Fits | Fits | No |
| Error (internal benchmark) 64 | Cz Pz POz AF8 | 0.7698 | No | Fits | Fits | No |
| Error (internal benchmark) 64 | Fz Cz Pz FP2 F8 POz AF8 IZ | 0.7913 | No | No | Fits | No |
| P300 32 | C4 F8 | 0.6765 | No | Fits | Fits | No |
| P300 32 | C4 F8 FC6 P7 | 0.6832 | No | Fits | Fits | No |
| P300 32 | F4 C4 T8 FP1 F8 CPz P7 O2 | 0.7012 | No | No | Fits | No |

## What the devices provide

- [Muse 2](https://choosemuse.com/products/muse-2-premium-subscription-bundle) records TP9, AF7, AF8 and TP10 at 256 Hz with an FPz reference. The study's F7, F8, T7, T8 comparison is only a rough spatial proxy.
- [OpenBCI Ganglion and Cyton](https://docs.openbci.com/FAQ/HardFAQ/) provide four channels at 200 Hz and eight at 250 Hz respectively. Both need [separately positioned electrodes and a reference setup](https://docs.openbci.com/GettingStarted/Biosensing-Setups/EEGSetup/). Counts assume all signal inputs are free. A simultaneous eye or timing channel would reduce capacity. The replay simulated 200 Hz and 128 Hz. It did not test 250 Hz.
- [Emotiv EPOC X](https://emotiv.gitbook.io/epoc-x-user-manual/introduction/technical-specifications) has 14 recording sites at 128 or 256 Hz. They are AF3, F7, F3, FC5, T7, P7, O1, O2, P8, T8, FC6, F4, F8 and AF4. Reference contacts do not count as spare EEG channels.

## What still needs the kit

1. After the [kit decision](ghost-kit-buying-guide.md), check the actual display-to-device delay using the [100-flash timing block](../../docs/ghost-photodiode.md#check-a-session). The software recovered 40 ms from a generated trace. We have no measured hardware delay or jitter.
2. Before collecting recordings, lock the task, reference, selected layout, scoring split and comparison rule. For a four-input kit the primary error panel needs Cz, PO8, FP2 and P7. The P300 panel needs C4, F8, FC6 and P7. These require separate placements. Compare each with the fixed midline layout under matched conditions on held-out recordings. Follow the session and consent rules. Both studies still need actual recordings.

No purchase or human study is authorized by this page. White noise in replay cannot establish contact quality, comfort or the effect of a different reference.
