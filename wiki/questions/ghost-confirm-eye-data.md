---
title: Natural viewing data for accidental eye gestures
type: question
tags: [ghost-layer, confirmation, gaze, blink, datasets]
sources: []
updated: 2026-12-21
---

# Natural viewing data for accidental eye gestures

> **Our take** for [G4.1.2](ghost-science-roadmap.md). Choose [MCFW-Gaze v1](https://zenodo.org/records/18725479) for offline replay of the [three candidate gestures](ghost-confirm-gestures.md). The release lists timed screen gaze and a separate eyelid measurement. Usable bilateral coverage still needs verification.

## Release and subset

The [Zenodo record](https://doi.org/10.5281/zenodo.18725479) lists an open [dataset.zip](https://zenodo.org/records/18725479/files/dataset.zip?download=1) of 1.0 GB with MD5 `1c844a5ec004d951baf85b62a4d9b719`. Pin that record. [Another release](https://zenodo.org/records/20300972) lists a different checksum for the same filename. Both the selected record and the [study abstract](https://research.lycorp.co.jp/en/publications/2687) specify [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit the release, link the licence, describe changes and cite the [ETRA paper](https://doi.org/10.1145/3797246.3806660).

Use only the Titta TSV files under `dataset/data/*/` for three natural screen activities. The [release description and file tree](https://zenodo.org/records/18725479) list `news.tsv`, `shopping.tsv` and `video.tsv`. Each task lasts 600 seconds. Across 15 people this gives 45 planned recordings and **7.5 nominal hours** before gaps, cancellations or time spent disarmed. Exclude authentication, password entry, image tasks, demographics and stimulus files. No screen content is needed.

## What the signals support

The record describes 120 Hz binocular Tobii Pro Fusion samples with device and system times, normalized display gaze, pupil size, eye openness and validity and availability flags. [Tobii's SDK](https://www.developer.tobiipro.com/commonconcepts/eyeopenness.html) describes a separate distance between the lids in millimetres for each eye. It shares the gaze clock and camera images. Each eye can have invalid openness even when a timestamp exists. This is a continuous measurement without verified blink labels.

> **Our take** for the later [replay](ghost-confirm-gestures.md). Freeze the following decisions before examining participant samples.

- Verify the exported [timestamp units](https://www.developer.tobiipro.com/commonconcepts/timestamp-and-timing.html) and [upper-left display origin](https://developer.tobiipro.com/commonconcepts/coordinatesystems.html). Use one clock per recording. Require both eyes' valid on-screen gaze for open holds. Specify how to combine their coordinates.
- Specify open and closed thresholds and a coverage check for both lid channels. Only valid bilateral closure can excuse missing gaze. A lost pupil, missing gaze or unavailable openness never counts as closure. Cancel on uncertain state or gaps over 50 ms. Do not interpolate.
- If lid fields are placeholders or unusable during closures, report the double blink as **unassessable**, never zero triggers. Without verified open states, dwell and return can only be separately labelled gaze-only proxies.
- Use identical simulated preview and arm times independent of gaze. Report valid armed exposure and cancellations separately. Natural browsing can reveal accidental pattern matches under that schedule. It cannot measure intent, deliberate success or live confirmation safety.

This was a metadata review. No matching local raw folder name was found. No archive, headers or recordings were downloaded or inspected.
