# P19-10 generated MEG alignment

**2026-12-24. Offline CPU check passed on three generated recordings.**
This checks the [draft protocol](protocol.md) against Universal Brain 0.1.1,
NeuralSet and NeuralTrain 0.5.0, MNE 1.13.2 and Torch 2.16.0+cpu.

| Native Hz | First sample | Native length | At 100 Hz | At 200 Hz | Difference from twice 100 Hz length |
|---:|---:|---:|---:|---:|---:|
| 1000 | 0 | 35116 | 3512 | 7023 | -1 |
| 1000 | 12347 | 35116 | 3512 | 7023 | -1 |
| 2048 | 12347 | 71680 | 3500 | 7000 | 0 |

Each generated MNE RawArray has a separate pulse time per channel. The
100 Hz MNE resample and the official Base processor read independently
from the native clock. The processor reads a temporary FIF saved once per
fixture. All 918 peaks landed at the predicted 100 Hz index and exactly
twice that index at 200 Hz. Both 1000 Hz fixtures produced byte-identical
Base signals. The odd length meets the one-sample duration tolerance.

A fresh processor per file preserves the generated nonalphabetical order.
The check compares its channel registry, signal markers and all eight
geometry columns against the generated triplets transformed with the
device-to-head matrix and MNE's bundled fsaverage transform. Position
and direction tolerance is 1e-7 absolute. Coil flags match exactly for
102 magnetometers and 204 gradiometers.

The SDK segment builder takes recording-relative trigger samples.
For 16 onsets per fixture, including repeats, patch and stride boundaries
and both edges, the check compares every sample passed by pooled_keys
against the full processed block. A fixed first/last-sample projection
checks both coil means and both patches through decoder_input. A short
interior segment also exercises edge repetition across a stride boundary.

## Reproduce

After CPU admission, attach the reservation to the isolated test process.
Set both GPU masks to -1, OMP, OpenBLAS and MKL thread limits to 1 and
HF_HUB_OFFLINE to 1. In the installed CPU environment run
`python -I -B tools/ubm_meg/test_alignment.py <config-folder>` with the
[verified Base folder](base-source.md). Only config.json is read there.
Release the reservation after exit. Ordinary test collection runs only
generated refusal checks. These include a one-sample signal shift,
same-type swaps, geometry drift and a two-sample duration error.

Installed SHA-256 prefixes are `f1b15ee33126304f` for processor.py,
`ff6bef5b9045ca02` for neuro.py, `d5ef1368c35ebc70` for channels.py,
`de7ec7f0e5f814db` for etypes.py and `a30002293d88c1a3` for the MNE
transform.

This verifies synthetic clock and geometry handling only. It omits real
trigger alignment, historical cache preprocessing beyond resampling,
MaxShield handling and learned weights. Verify actual block identities,
timing and channel order separately before release. Training-only sizing,
independent review, registration and both study comparisons remain open.
