---
title: Public EMG data for a deliberate confirm gesture
type: question
tags: [ghost-layer, confirmation, emg, datasets, typing]
sources: [toronto-semg-typing, generic-neuromotor-interface, emg2qwerty]
updated: 2026-12-21
---

# Public EMG data for a deliberate confirm gesture

> **Our take** for [G4.2](ghost-science-roadmap.md#g42-emg-designed-gestures-not-typing) — Use **wrist extension** in UCI EMG Data for Gestures and test the frozen detector on both rest and typing in Physical Action v2. Both releases use an eight-channel Myo forearm band and CC BY 4.0. This is a small cross-study transfer test. I found no documented release with labelled deliberate gestures, rest and physical keyboard typing on the same people with unchanged electrodes.

## Candidate table

| Release and access | Documented tasks and sensors | Licence and limits for this test |
|---|---|---|
| [UCI EMG Data for Gestures](https://archive.ics.uci.edu/dataset/481/emg+data+for+gestures) · [16.9 MB ZIP](https://archive.ics.uci.edu/static/public/481/emg+data+for+gestures.zip) | 36 people, two series, eight Myo channels and millisecond timestamps. Label 4 is wrist extension, 1 is hand at rest and 0 is unmarked. | CC BY 4.0. Small gesture and rest benchmark. Static extension differs from a quick flick. No typing. Exclude label 0 from rest. |
| [Physical Action v2](https://data.mendeley.com/datasets/bcv9vsxkyc/2) · Download All · [ZIP route, untested](https://data.mendeley.com/public-api/zip/bcv9vsxkyc/download/2) | [Protocol, §§1–2](https://pmc.ncbi.nlm.nih.gov/articles/PMC7718130/) — one person, eight Myo channels at 200 Hz below the elbow. Supported rest and repeated sentence typing, four 70 s recordings each. | CC BY 4.0. Exclude 5 s at each end. Each condition supplies at most **240 s** before window exclusions. Same person for both negatives. No deliberate confirm trials. |
| [EMG-EPN-612 v2](https://zenodo.org/records/4243260) · [5.7 GB ZIP](https://zenodo.org/records/4243260/files/EMG_EPN612_Dataset.zip?download=1) | 612 people, Myo forearm band, pinch, waves, open hand, fist and relaxed hand. Separate 306-person development and test groups. | CC BY 4.0 on this version. Stronger pinch option with the same Physical Action negatives. Verify gesture boundaries before scoring. No typing or long idle stream documented. |
| [NinaPro DB5](https://ninapro.hevs.ch/instructions/DB5.html) · [archives](https://ninapro.hevs.ch/data/DB5.html) | 10 people, 52 movements plus rest, two Myo bands at 200 Hz. Includes grasping and wrist movements. | The instructions request citation. I could not verify an explicit reuse licence there. Defer. No typing. A two-band model cannot be applied directly to one band. |
| [Toronto typing](https://doi.org/10.5683/SP3/KV65VI) · [local inventory](../sources/toronto-semg-typing.md) | [Methods](https://doi.org/10.1038/s41597-025-04763-w) describe pinch and wrist extension for signal checks before paced keypresses. 19 people, two days, eight bipolar channels per forearm at 2 kHz. | CC BY 4.0 for data. The local folder structure and release notes establish typing recordings. They do not establish labelled setup gestures or rest. The five spacebar taps synchronize clocks. Do not treat them as confirmations. |
| [Generic neuromotor interface](https://github.com/facebookresearch/generic-neuromotor-interface) · [discrete gestures TAR](https://fb-ctrl-oss.s3.amazonaws.com/neuromotor-data/data/discrete_gestures/full_data.tar) + [emg2qwerty](https://github.com/facebookresearch/emg2qwerty) | [Prompted pinches and swipes](https://www.nature.com/articles/s41586-025-09255-w) in the 100-person gesture release. [Typing](https://arxiv.org/abs/2410.20081) covers 108 people. Both use 16 channels per wrist at 2 kHz. | Internal research only. The [gesture repository](https://github.com/facebookresearch/generic-neuromotor-interface#license) says CC BY-NC 4.0, the paper says CC BY-NC-SA 4.0. The [typing licence](https://github.com/facebookresearch/emg2qwerty/blob/main/LICENSE) says CC BY-NC-SA 4.0. No verified person pairing or labelled quiet rest. Static arm posture alone cannot establish rest. |
| [KT-sEMG](https://doi.org/10.7910/DVN/AV6XIR) · [local notes](../entities/kt-semg-dataset.md) | One natural typist, 16 channels per forearm at 2 kHz from custom sleeves. | CC BY 4.0. Longer typing stress test only. Sleeve placement differs from both Myo and the wrist bands. |

The [official gesture downloader](https://github.com/facebookresearch/generic-neuromotor-interface/blob/main/generic_neuromotor_interface/scripts/download_data.py) also defines a [three-person subset](https://fb-ctrl-oss.s3.amazonaws.com/neuromotor-data/data/discrete_gestures/small_subset.tar). The [typing archive](https://fb-ctrl-oss.s3.amazonaws.com/emg2qwerty/emg2qwerty-data-2021-08.tar.gz) is already local. This pairing is a fallback for wrist-to-wrist transfer only.

## What the proposed pair can measure

> **Our take** — Hold out entire people for gesture detection and UCI rest. Freeze channel handling, time windows, threshold, trigger reset and refractory period before testing Physical Action. Verify clock units, gaps, channel order, orientation, gain and filtering. A common band model does not guarantee a common electrode position. If alignment cannot be justified, use a predeclared channel-order-invariant representation or stop.
>
> Report detections per deliberate opportunity alongside false triggers, usable time and triggers per hour for each rest source and typing separately. Keep file boundaries intact. In four minutes, one false trigger already scales to 15 per hour. Zero would give little evidence about rare accidents. The one-person typing check cannot establish a population rate or separate a device shift from a task effect.

This search used publication and release documentation, local [Toronto](../entities/toronto-semg-typing-dataset.md), [wrist typing](../entities/emg2qwerty.md) and [gesture](../sources/generic-neuromotor-interface.md) notes, and raw folder names only. Archive links are acquisition leads. No downloads, signal reads or replay. Review and commit the protocol before analysis.
