---
title: Observation-ErrP source datasets (the Al Kork et al. 2026 pool)
type: entity
tags: [dataset, eeg, errp, observation, human-robot-interaction, licence, firewall]
sources: [al-kork-2026-observer-errp-unseen-people]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Observation-ErrP source datasets (Al Kork pool)

[Al Kork et al. 2026](../sources/al-kork-2026-observer-errp-unseen-people.md) pooled six public datasets in which a person watches a machine make errors. This page lists one row per source dataset, with the licence we checked ourselves. Nothing here is downloaded unless the row says so.

| Dataset | Error display | People | EEG (per source page or our notes) | Licence (checked 2026-12-23) | Commercial use | Our status | Unseen-person AUC (Al Kork) |
|---|---|---|---|---|---|---|---|
| Ehrlich & Cheng 2019, [dataset-ErrP-HRI](https://github.com/stefan-ehrlich/dataset-ErrP-HRI), cursor scenario | cursor moves the wrong way | 12 | 27 EEG + 3 EOG ([candidates page](../questions/ghost-errp-multisession-candidates.md)) | **none found** (no licence file; GitHub API `license: null`). Al Kork README says MIT | no (ask the author) | not downloaded; roadmap F2.2.7 | 0.846 |
| Ehrlich & Cheng 2019, same repository, robot scenario | robot head turns to the wrong side | 12 (same people) | as above | as above | no | not downloaded | 0.595 |
| Chavarriaga & Millán 2010, [BNCI 013-2015](bnci-013-2015-errp-dataset.md) | monitored cursor errs about 20 % | 6 | 64 ch, 512 Hz | CC BY-NC-ND 4.0 | no (internal benchmark only) | local, used by Ghost C2 | 0.829 |
| Kueper et al. 2024, [IntEr-HRI orthosis, Zenodo 8345429](kueper-2024-orthosis-errp.md) | orthosis moves the arm the wrong way (felt) | 8 | 64 ch EEG (ref FCz) + 3 accelerometer, 500 Hz; EMG separate | CC BY 4.0 (Zenodo API) | yes | local, MD5-verified 2026-12-23 (EEG + metadata; EMG not downloaded); F5.4.1 | 0.934 |
| Alati, Meattini, Palli 2025, [AMS Acta 8527](https://amsacta.unibo.it/id/eprint/8527) | virtual robot hand in teleoperation, induced errors | 5 | not checked | CC BY-NC 4.0 (record page) | no | not downloaded | 0.567 |
| Iwane et al. 2023, [Zenodo 6415455](iwane-2023-errp-multisession.md) | cursor rotated 20°, 40° or 60° | 16 | 16 EEG + 3 EOG, 512 Hz | CC BY 4.0 | yes | local, MD5-verified 2026-12-21 | 0.73 / 0.82 / 0.88 by size |
| Ehrlich & Cheng 2018, [dataset-ErrP-coadaptation](https://github.com/stefan-ehrlich/dataset-ErrP-coadaptation) | NAO robot reveals its choice with an LED | 16 | 32 ch actiChamp, 1024 Hz, EOG included (repository README) | **none found** (no licence file; GitHub API `license: null`) | no (ask the author) | not downloaded | 0.758 |

> **Our take:** for the [firewall](../questions/firewall-science-roadmap.md) (F2.2.4, F5.4.1), only Iwane and the Kueper orthosis set are licence-clean for any use. They are also the two displays with the best unseen-person detection. That is a selection risk: robot-like displays, which are closer to an agent preview, are the weak ones (0.57–0.60) and are NC or unlicensed. Any result on the clean pair must say this.
