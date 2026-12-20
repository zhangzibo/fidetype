---
title: BNCI 013-2015 (monitoring error-related potentials)
type: entity
tags: [dataset, eeg, errp, error-detection, public, cc-by-nc-nd, non-commercial, internal-benchmark-only, ghost-layer]
sources: []
updated: 2026-12-19
---

# BNCI 013-2015: monitoring error-related potentials

- **Citation:** Chavarriaga R., Millán J. d. R. "Learning from EEG error-related potentials in noninvasive brain-computer interfaces." *IEEE Transactions on Neural Systems and Rehabilitation Engineering* 18(4), 2010. doi:[10.1109/TNSRE.2010.2053387](https://doi.org/10.1109/TNSRE.2010.2053387). The dataset description asks users to cite this paper.
- **Link:** http://bnci-horizon-2020.eu/database/data-sets (entry 013-2015). Files are served from `lampx.tugraz.at/~bci/database/013-2015/`.
- **Licence:** **CC BY-NC-ND 4.0** (BNCI Horizon 2020 data-sets page, checked 2026-12-19). Licensor: CNBI, EPFL, Lausanne.
- **Commercial use:** **no**. Internal benchmark only. Never use it to train shipped weights. ND: share no modified copy of the data.
- **Size:** 12 files, 3,416,997,751 bytes (3.4 GB), plus `description.pdf`.
- **Subjects:** 6 (mean age 27.83 ± 2.23), 2 sessions each, sessions 50–643 days apart (description, Table I).
- **Channels:** 64 EEG (Biosemi ActiveTwo, extended 10/20), plus a `Status` trigger label (65 labels).
- **Sampling rate:** 512 Hz, recorded at full DC.
- **Paradigm:** the person watches a cursor that moves by itself toward a target and has no control over it. At each step (about 2,000 ms) the cursor moves the wrong way with a probability of about 0.20. 10 blocks of 3 min per session, about 50 trials per block (description).
- **Events:** bitwise trigger codes. Bit 0 = target left, bit 1 = target right, bit 2 = cursor moves left, bit 3 = cursor moves right. Codes 5 and 10 = correct moves; 6 and 9 = erroneous moves (description).
- **Format:** MATLAB v5 `.mat`. Variable `run` = cell of 10 runs; each has `eeg` (samples × 64) and `header` (`Subject`, `Session`, `SampleRate`, `Label`, `EVENT.POS`, `EVENT.TYP`) (our smoke load).

## Used by
- [P21-07 error detector](../questions/ghost-layer-work-split.md) (card C2): ErrP while watching a machine act.
- [P21-11 deciding experiment](../questions/ghost-layer-work-split.md) (card C6), as the ErrP set.
- Background: [error-related potentials](../concepts/error-related-potentials.md).

## Local copy (2026-12-19)
- **Path:** `<bci-data>/raw/bnci-013-2015/` (outside the repo, never committed).
- **Files:** `Subject01_s1.mat` … `Subject06_s2.mat` (12), `description.pdf`. Each file size matches the server `Content-Length`.
- **Checksums:** SHA-256 in `<bci-data>/raw/bnci-013-2015/SHA256SUMS.local.txt` and in the [provenance file](../../experiments/2026-12-19-ghost-datasets/provenance.json). The host gives no checksums of its own.
- **Download / resume:** `bash "${FIDETYPE_BCI_DATA:-$HOME/bci-data}/scripts/ghost-p0-download.sh"` (skips complete files). Log: `<bci-data>/raw/ghost-p0.download.log`.
- **Status:** **done**. Loads in the [smoke script](../../experiments/2026-12-19-ghost-datasets/smoke_load.py).

> **Our take:** this is the closest public match to the ghost-layer case "a person watches an AI act and notices a mistake". It is NC-ND, so every number from it must carry the label "internal benchmark". A licence-clean ErrP set is still needed for anything we ship.

Related: [EEG](../concepts/eeg.md) · [ghost-layer work split](../questions/ghost-layer-work-split.md)
