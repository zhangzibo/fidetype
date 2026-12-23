---
title: An auditory direction task under instructed fixation
type: question
tags: [ghost-layer, attention, datasets]
sources: []
updated: 2026-12-22
---

# An auditory direction task under instructed fixation

Can posterior alpha separate left from right when the screen is dark? [AV-GC-AAD](https://doi.org/10.5281/zenodo.11058711) gives two such trials per listener. The [source paper](https://doi.org/10.1088/1741-2552/ad2214) investigates bias in spatial decoding. Its findings about gaze make an eye-only comparison necessary. This is an exploratory reuse with prior knowledge of the study, not a blind replication.

The authors released 13 of 16 recordings under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Keep all files local. Put the 13 MAT files from the linked record under `<bci-data>/raw/ghost-covert-11058711/` with original names. The [plan](../../experiments/2026-12-22-ghost-covert-alpha/prereg.md) pins the published checksums. The analysis changes the reference, selects trials and derives group statistics. Credit the dataset and paper above and retain the licence on adapted material.

The sound sources swap ears halfway through playback. The listener keeps following the same speaker. The target is the instructed side. No gaze tracker verifies fixation. The fixed switch can also reveal time or stimulus effects. This limits [what we can conclude](ghost-science-roadmap.md#g33-where-attention-goes).
