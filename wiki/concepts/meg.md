---
title: Magnetoencephalography (MEG)
type: concept
tags: [modality, hardware, meg]
sources: [brain2qwerty-v1, brain2qwerty-v2, jayalath-timing-shortcuts, banville2026-universal-brain-model]
updated: 2026-12-10
---

# Magnetoencephalography (MEG)

MEG measures the tiny magnetic fields produced by cortical neurons. It samples at the millisecond scale (Brain2Qwerty records at 1 kHz) and has a **higher signal-to-noise ratio than [EEG](eeg.md)** ([v1](../sources/brain2qwerty-v1.md), intro).

## In Brain2Qwerty
- **Device**: MEGIN (Elekta) TRIUX, **306 channels** (102 magnetometers + 204 planar gradiometers). It has an online 0.1 Hz high-pass and a 330 Hz low-pass filter. The sensors are **cryogenically cooled (SQUIDs)** inside a magnetically shielded room.
- **MEG vs EEG**: MEG gave more than a 2× improvement over EEG on the same task, with CER 29% vs 65% ([v1](../sources/brain2qwerty-v1.md)).
- **Where the signal comes from**: source reconstruction at keystroke time shows bilateral **primary motor cortex (M1) and SMA**, stronger in the right hemisphere. There is weaker residual activity in left frontal and temporo-parietal language areas ([v2](../sources/brain2qwerty-v2.md), Fig. 1A, S1).
- **Practical constraints**: everything near the scanner has to be non-magnetic. That is why both studies used a custom HybridMojo keyboard with silver springs. The scanner is large and costs millions, which the authors acknowledge makes it "inaccessible to most patients".
- **Sensor count**: decoding degrades gracefully as sensors are removed. With 153 of 306 sensors, WER rises by only about 6 points ([v2](../sources/brain2qwerty-v2.md), Table 2). See [OPM-MEG](opm-meg.md).

## Perceived speech (outside Brain2Qwerty)
- On LibriBrain100 (about 80 h of one listener), a joint word decoder scores almost the same on no-brain synthetic signals as on MEG (22.0 % vs 22.3 %), because overlapping windows leak word timing. Decoding each window alone, averaging 5 recordings per word and an LLM prior gives 36.6 % WER on a 92-word clinical sentence set ([Jayalath & Parker Jones 2026](../sources/jayalath-timing-shortcuts.md), Fig. 1b, Table 1). This is perceived, not produced, speech.

- A foundation model pretrained on 113.1k h of EEG, MEG, iEEG, fMRI and fNIRS (1.6k h of MEG) gains the most from pretraining on MEG (+14.3 points over training from scratch) and from multi-device pretraining (+2.9) ([Universal Brain Model](../sources/banville2026-universal-brain-model.md), B.2, p. 50). On MEG typing it reaches 0.71 median character accuracy vs 0.63 for Brain2Qwerty v1 in the same pipeline (p. 9).

> **Our take:** The obstacle to taking MEG out of the lab is cost and form factor, not signal quality. So the hardware question reduces to whether [OPM-MEG](opm-meg.md) can match it. That makes "how few sensors do you really need?" a research question we can work on from software.

Related: [EEG](eeg.md) · [OPM-MEG](opm-meg.md) · [BrainModule](brainmodule.md) · [Brain foundation model](brain-foundation-model.md)
