---
title: Which recordings can test a P300 session top-up?
type: question
tags: [ghost-layer, p300, calibration, provenance]
sources: []
updated: 2026-12-22
---

# Which recordings can test a P300 session top-up?

Use the existing [Study N inventory](ghost-dry-wet-data.md) for
[G1.1.8](ghost-science-roadmap.md#g11-session-top-up-design). The
[earlier freeze](../../experiments/2026-12-21-ghost-dry-wet/freeze.json)
records the verified local copy. No additional download is needed.

| Source field | Evidence |
|---|---|
| Release | [bigP3BCI 1.0.0](https://doi.org/10.13026/0byy-ry86), PhysioNet, Study N. Retain the creator and citation credit listed on the release. |
| Licence | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We transform flash EEG into detector scores and group calibration summaries. |
| Material | 8 paired people × 2 visits × 5 Train EDFs = 80 files, 554,927,840 bytes. The earlier inventory check verified every file against the [official hashes](https://physionet.org/files/bigp3bci/1.0.0/SHA256SUMS.txt). |
| Identity | SHA-256 of the official list is `75ce052ae8626a73b43887c994c4c0d17e5b0d775ad3083f759af20028e32fbb`. The sorted Train subset digest is `4a0181d283f938f2ab50b8ab8f7bc29f9b5d34c9f3bf2c5d1b9d13453cede14d`. |
| Recording | Continuous EDF+, 16 EEG sites at 256 Hz. Use the eight analysis sites and three marker channels in the [verified reader](../../experiments/2026-12-21-ghost-dry-wet/run.py). |

The [new protocol](../../experiments/2026-12-22-ghost-p300-adaptation/prereg.md)
orders visits by session directory. Each person changes between dry and
wet electrodes. Six start dry. Day, equipment and order can all matter.
Use only the fixed calibration task because the online task allows
adaptive stopping. This is a secondary analysis of existing recordings.
A better probability map would establish neither electrode equivalence
nor the safety of an automatic update.

A separate label-free check can use [existing error-score caches](../../experiments/2026-12-21-ghost-iwane-fresh/run.py)
from [Zenodo 6415455](https://doi.org/10.5281/zenodo.6415455), CC BY 4.0.
The cached primary probabilities cover only the earlier scoring tails.
The new comparison uses an earlier tail as reference and splits a later
tail chronologically. It cannot reproduce an update at the original
session boundary. The tasks have different events and denominators.
