---
title: bigP3BCI (P300 speller dataset)
type: entity
tags: [dataset, eeg, p300, speller, als, public, cc-by, licence-clean, not-downloaded]
sources: [gorenshtein-agents-bci]
updated: 2026-11-29
---

# bigP3BCI

- **Citation:** Mainsah B., Fleeting C., Balmat T., Sellers E., Collins L. "bigP3BCI: an open, diverse and machine learning ready P300-based brain-computer interface dataset." Version 1.0.0. PhysioNet, 2025. https://doi.org/10.13026/0byy-ry86
- **Link:** https://physionet.org/content/bigp3bci/1.0.0/
- **Licence:** **CC BY 4.0** (PhysioNet page, checked 2026-11-29). Commercial use allowed with attribution.
- **Size:** 44.6 GB uncompressed (PhysioNet page).
- **Content (from [Gorenshtein et al. 2026](../sources/gorenshtein-agents-bci.md)):** several P300 speller studies. Four studies (B, F, L, N) recorded people with ALS: 3,395 online selections from 47 participants over 9 sessions, online accuracy 0.816 (some participants below 0.50). The other studies are able-bodied. The corpus stores binary stimulus-flash indicators, **not** an online decoder posterior.
- **Status:** not downloaded.

## Fit for Fidetype
| Use | Fit | Why |
|---|---|---|
| Trust-guard evaluation on non-invasive EEG text entry | ✔ | real speller selections with known targets, CC BY, people with ALS |
| Decoder confidence | ~ | must be reconstructed from calibration EEG (no posterior stored) |
| Continuous typing / sentence decoding | ✘ | discrete letter selections, copy-spelling |

> **Our take:** a licence-clean EEG set where the target users (ALS) are present. It is a candidate for a matched-coverage guard test against the deterministic gate of Gorenshtein et al. Not planned yet.

Related: [public datasets survey](../questions/public-datasets.md) (lists BigP3BCI studies A–F via MOABB / NEMAR) · [EEG](../concepts/eeg.md)
