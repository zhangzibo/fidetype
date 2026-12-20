---
title: PhysioNet EEG Motor Movement/Imagery dataset (EEGMMI)
type: entity
tags: [dataset, eeg, motor-imagery, rest, intent, public, odc-by, licence-clean, ghost-layer]
sources: []
updated: 2026-12-19
---

# PhysioNet EEG Motor Movement/Imagery (EEGMMI, EEGMMIDB)

- **Citation:** Schalk G. "EEG Motor Movement/Imagery Dataset" (version 1.0.0). PhysioNet, 2009. https://doi.org/10.13026/C28G6P. PhysioNet also asks users to cite Schalk G., McFarland D. J., Hinterberger T., Birbaumer N., Wolpaw J. R. "BCI2000: a general-purpose brain-computer interface (BCI) system." *IEEE Trans. Biomed. Eng.* 51(6), 2004.
- **Link:** https://physionet.org/content/eegmmidb/1.0.0/
- **Licence:** **Open Data Commons Attribution License v1.0 (ODC-By 1.0)** (PhysioNet page, checked 2026-12-19). No login needed.
- **Commercial use:** yes, with attribution.
- **Size:** 3.4 GB uncompressed, 1.9 GB zip (PhysioNet page). Local: 3,059 files, 3,614,967,988 bytes; zip 1,997,435,063 bytes.
- **Subjects:** 109 (S001–S109).
- **Channels:** 64 EEG (10-10 system, BCI2000), plus an annotation channel.
- **Sampling rate:** 160 Hz.
- **Paradigm:** 14 runs per person: eyes-open and eyes-closed baselines, then real and imagined movement of left / right fist, and of both fists / both feet. Annotations `T0` = rest, `T1` and `T2` = the two movement classes of the run.
- **Format:** EDF+ with `.edf.event` annotation files (1,526 EDF files).

## Used by
- No C card of the [ghost-layer work split](../questions/ghost-layer-work-split.md) names it yet. It is the Phase 0 intent / rest reference in the [north star](../questions/north-star.md): many people, with a real rest class for no-signal controls.
- Earlier: two files were already read by the EDF reader test (P4-16, `<bci-data>/raw/p4-16/physionet-eegmmidb/`). P12-09 (guard for actions) plans a confirmation test on it.
- Fit scores: [intent and control datasets survey](../questions/intent-datasets-survey.md) (intent top 1).

> **Contradiction:** none in the sources. Note for the owner: the roadmap item P12-10 "owner clearance for EEGMMI access" (`externally_blocked`) is still open. This download is for card C1 and does not close P12-10.

## Local copy (2026-12-19)
- **Path:** `<bci-data>/raw/eegmmidb/` with `eegmmidb-1.0.0.zip` and the extracted tree `extracted/files/S001/…S109/` (outside the repo, never committed).
- **Checksums:** PhysioNet `SHA256SUMS.txt` saved as `SHA256SUMS.physionet.txt`. `sha256sum -c` of all 3,058 listed files passes (`verify.log`). Zip SHA-256 in the [provenance file](../../experiments/2026-12-19-ghost-datasets/provenance.json).
- **Download / resume:** `bash "${FIDETYPE_BCI_DATA:-$HOME/bci-data}/scripts/ghost-p0-download.sh"` (resumes the zip with `curl -C -`, skips the unzip when `.extracted` exists). Log: `<bci-data>/raw/ghost-p0.download.log`.
- **Status:** **done**. `S001R04.edf` loads in the [smoke script](../../experiments/2026-12-19-ghost-datasets/smoke_load.py): 64 channels, 160 Hz, 125 s, 30 annotations.

Related: [EEG](../concepts/eeg.md)
