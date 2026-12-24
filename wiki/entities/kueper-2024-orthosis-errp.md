---
title: Kueper 2024 orthosis ErrP (IntEr-HRI, Zenodo 8345429)
type: entity
tags: [dataset, eeg, errp, error-detection, orthosis, human-robot-interaction, felt-error, public, cc-by, licence-clean, firewall]
sources: [al-kork-2026-observer-errp-unseen-people]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Kueper 2024 orthosis ErrP (Zenodo 8345429)

- **Citation:** Kueper N., Chari K., Bütefür J., Habenicht J., Rossol T., Kim S. K., Tabie M., Kirchner F., Kirchner E. A. "EEG and EMG dataset for the detection of errors introduced by an active orthosis device." *Frontiers in Human Neuroscience* 18:1304311, 2024, doi:[10.3389/fnhum.2024.1304311](https://doi.org/10.3389/fnhum.2024.1304311). Data: Zenodo 2023, doi:[10.5281/zenodo.8345429](https://doi.org/10.5281/zenodo.8345429). Data set of the IJCAI 2023 competition CC6 "IntEr-HRI".
- **Link:** https://zenodo.org/records/8345429 (open, no login; this record is the latest version).
- **Licence:** **CC BY 4.0** (Zenodo licence field `cc-by-4.0`, checked 2026-12-23 through the Zenodo records API). The record asks users to cite the paper.
- **Commercial use:** **yes**, with attribution.
- **Files:** `EEG.zip` 2,306,600,676 bytes (MD5 `d482a403159f0dd74d729676ddcf02f9`), `Metadata.zip` 8,259 bytes (MD5 `082685188c372a6d733e2742c66596f7`), `EMG.zip` 358,937,840 bytes (not downloaded). Total record 2,665,546,775 bytes.
- **Al Kork pool:** the "orthosis" display of [Al Kork et al. 2026](../sources/al-kork-2026-observer-errp-unseen-people.md): unseen-person AUC 0.934 [0.888, 0.973], the best of the six displays. See the [pool page](observation-errp-pool-datasets.md).

## People and task

- **People:** 8 healthy students, 4 male and 4 female, 21.8 ± 2.4 years, right-handed (paper). Codes: AA56D, AC17D, AJ05D, AQ59D, AW59D, AY63D, BS34D, BY74D. One session per person (2023-04-21 to 2023-04-27, metadata files).
- **Task:** the person stands and wears an active orthosis on the right arm. A small push starts the movement; the orthosis then moves the elbow between −10° (extended) and −90° (flexed). Each trial is one flexion or one extension.
- **Error:** in 6 of 30 trials per set the orthosis reverses direction for **250 ms**, near −42° (flexion) or −58° (extension). No error in trials 1–2 and no two errors in a row (paper).
- **How the error is shown:** it is **felt** (proprioceptive and tactile: the arm is moved the wrong way). The person looks at a black cross on a white wall to limit eye artifacts, so the error is not a screen event. The paper does not say that the arm is hidden; it can be in peripheral view.
- **Response:** after a felt error the person squeezes an air-filled ball with the **left** hand. Median delay per person 0.61–0.91 s (paper, Table 1C). Our count from the markers (480 errors): 5th percentile 0.556 s, median 0.727 s; 201 delays are below 0.70 s.
- **AQ59D differences:** start position 0° (hard limit), mean error positions −37° / −53°, the EMG was on the extensor (metadata).

## Recording

| Item | Value |
|---|---|
| EEG | Brain Products LiveAmp 64, actiCAP slim, extended 10–20 layout; **64 EEG + 3 accelerometer** (`x_dir`, `y_dir`, `z_dir`, mg) = 67 channels |
| Reference / ground | **FCz** / AFz. FCz is therefore not in the files. |
| Rate | **500 Hz**; DC to 131 Hz; no notch; resolution 0.0407 µV, 32-bit float (`.vhdr`) |
| Channel names | upper case: FP1, FP2, …, FZ, CZ, CPZ, POZ, OZ, PZ; TP9 and TP10 present. All 8 recipe channels except FCz exist: FZ, FC1, FC2, C1, CZ, C2, CPZ. |
| EMG | ANT eego mini, 1,000 Hz, 8 bipolar channels on both arms (separate zip; not downloaded) |
| Impedance | < 5 kΩ, checked before and after each set (`imp/` folder) |
| Format | BrainVision Core 1.0 (`.vhdr`, `.vmrk`, `.eeg`) |

## Files and sets

`EEG/<person>/data/` holds **10 main sets** per person (`<date>_<code>_orthosisErrorIjcai_multi_set<N>`). Set numbers have gaps where a set was rejected; the 10 kept sets are in `data/` (for example AQ59D: set2–set11). Also in `data/`: `baseline_without_error/` (one set of 30 trials, no errors) and, for AQ59D, AY63D and BS34D, `additional sets/` (one extra set each, recorded after sample loss). `imp/` holds impedance recordings. `readme EEG.txt` gives the marker codes. The metadata files list rejected sets and notes (noise, tiredness, an accidental button press, a door buzzer).

## Event coding (`.vmrk`, from `readme EEG.txt` and our counts)

| Marker | Meaning | Count per main set |
|---|---|---|
| `S  1` | EMG start / stop (sync) | 2 |
| `S 64` | start of flexion | 15 (rarely 16) |
| `S 32` | start of extension | 15 |
| `S 48` | "standard": mid-movement, at the mean error position, no error | **24** |
| `S 96` | error introduced | **6** |
| `S 80` | ball squeeze (response) | about 6 |
| `S 16` | not documented | 4 in all 80 main sets |

- **Error label:** `S 96` = error (1), `S 48` = correct (0). Both are placed at the same movement phase, so both classes have a matched marker.
- **Counts (main sets):** 300 trials and 60 errors per person; 2,400 trials and 480 errors in all; error rate 20 %. Every main set has exactly 6 `S 96` and 24 `S 48`.

> **Contradiction:** Al Kork give 311 trials and 62 errors per person (mean). The main sets give 300 / 60. With the 3 extra sets the means are 311.25 / 62.25, so Al Kork probably used the extra sets.

## Caveats

- **Response confound.** The squeeze follows most errors and no correct trial. A window that reaches about 0.5 s can contain motor preparation of the left hand. Al Kork's 0.934 may include part of it; their main text is not public.
- **Mechanical and somatosensory confound.** The error is a real change of arm movement. Error trials can carry movement-related EEG, muscle activity and electrode motion that correct trials do not. The accelerometer channels allow a check.
- **FCz reference.** The best ErrP site is the reference. Re-referencing (for example to mean(TP9, TP10)) brings it back as −mean(TP9, TP10).
- **High-frequency noise** in some channels from skin contact with unisolated orthosis parts (paper).
- **Small:** 8 people, 60 errors each. Person-level CIs are wide.
- **The paper's ERP analysis covers one person** (AQ59D) and is called preliminary; it reports no classification numbers in the parts we read.

## Local copy

- **Path:** `<bci-data>/raw/kueper2024-orthosis-errp/` (`EEG.zip`, `Metadata.zip`); unpacked to `extracted/EEG/EEG/<person>/` and `extracted/Metadata/Metadata/` after the MD5 check. Outside the repo, never committed.
- **Download / resume:** `bash "${FIDETYPE_BCI_DATA:-$HOME/bci-data}/scripts/kueper2024-download.sh"` (`curl -C -`, MD5 check, then unpack with path and CRC checks only if the MD5 is OK). Log `<bci-data>/raw/kueper2024-orthosis-errp.download.log` ends with `md5 OK` (both zips), `DONE` and `EXTRACT DONE`. Listings: `<bci-data>/raw/kueper2024-orthosis-errp.EEG.listing.tsv` (590 entries) and `.Metadata.listing.tsv` (10).
- **Status:** **local and verified** (2026-12-23 15:30). SHA-256 `EEG.zip` `e44e7fb926aacd503d09348e83957a733ff909beb78fab91d059e9bcba8a8803`. Unpacked 3,479,158,949 bytes. [Provenance entry](../../experiments/2026-12-19-ghost-datasets/provenance.json).

> **Our take:** this is the only licence-clean ErrP set in the pool with a display that is not a cursor. Its error is felt, not seen, so it does not stand in for an agent-action preview; it tests whether the recipe moves to a different error display and a different lab. Use a window that ends before the squeeze (the [F5.4.2 prereg](../../experiments/2026-12-23-firewall-pooled-errp/prereg.md) uses 0–0.50 s), and check the accelerometer as a null.

Related: [error-related potentials](../concepts/error-related-potentials.md) · [Iwane 2023](iwane-2023-errp-multisession.md) · [Al Kork pool](observation-errp-pool-datasets.md) · [firewall science roadmap](../questions/firewall-science-roadmap.md) · [firewall on Kueper people, F7.2.11 results](../questions/firewall-kueper-results.md) · [EEG](../concepts/eeg.md)
