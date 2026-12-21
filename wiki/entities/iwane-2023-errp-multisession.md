---
title: Iwane 2023 cursor-rotation ErrP, 3 sessions on different days (Zenodo 6415455)
type: entity
tags: [dataset, eeg, eog, errp, error-detection, multi-session, session-shift, cursor, joystick, public, cc-by, licence-clean, ghost-layer]
sources: []
updated: 2026-12-21
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Iwane 2023 cursor-rotation ErrP (Zenodo 6415455)

- **Citation:** Iwane F., Sobolewski A., Chavarriaga R., Millán J. d. R. "EEG error-related potentials encode magnitude of errors and individual perceptual thresholds." *iScience* 26(9):107524, 2023 ([PMC10448161](https://pmc.ncbi.nlm.nih.gov/articles/PMC10448161/)). Data: Iwane F., Millán J. d. R., Zenodo 2022, doi:[10.5281/zenodo.6415455](https://doi.org/10.5281/zenodo.6415455).
- **Link:** https://zenodo.org/records/6415455 (no login).
- **Licence:** **CC BY 4.0** (Zenodo licence field `cc-by-4.0`, re-checked 2026-12-21 through the Zenodo records API). The *article* is CC BY-NC-ND 4.0. The data licence applies to the data.
- **Commercial use:** **yes**, with attribution (authors + DOI).
- **Size:** one zip, `data.zip`, 8,041,051,905 bytes, MD5 `324c99737a6758c6ed996627f22416e0` (Zenodo). Inside: 2,649 entries, 9,850,954,406 bytes unpacked. No README, no channel file, no event table.
- **People:** 16 able-bodied people (4 female, 23 ± 1 years, paper). Folder IDs: `a1`…`a9`, `b0`…`b6`.
- **Selection:** the zip also has a top-level `unused/` folder (73 GDF: test and pilot runs) and `unused/` sub-folders inside some sessions. We ignore them.

## Sessions and day gaps

Each person has **3 folders, each on a different day**. Folder names are `<id>_<YYYYDDMM>` (day before month: `a1_20192005` = 2019-05-20). The GDF header date confirms this for the files we read.

| Session | Runs × trials | Rotation sizes | Feedback | How we tell it apart |
|---|---|---|---|---|
| S1 (first date) | 10 × 40, offline | ±20°, ±40°, ±60° | none | `Asynchronous_*` runs (no `Online`) |
| S2 (second date) | 10 × 40, online | ±20°, ±40°, ±60° | cursor turns colour on ErrP detection; decoder recalibrated after each run (paper) | `AsynchronousOnline_*` |
| S3 (third date) | 10 × 40, online | ±3° to ±60° in 3° steps | same colour feedback; fixed decoder built from S1 + S2 (paper) | `AsynchronousOnline_*`, angles not in {20, 40, 60} |

- **Day gaps (our count from folder dates, all 16 people):** S1→S2 mean 46.1 d (24–63); S2→S3 mean 27.9 d (10–52). S1 dates are 2019-03-04 to 2019-03-27; S3 dates are 2019-05-13 to 2019-06-10.
- **Extra runs, not counted:** 15 people have a `systemCheck/` sub-folder in S1 with 2 online runs. Person a6 has an `11thBlock/` run in S2. Person b5 has an 11th S1 run with 0 trials.
- **Each session also has** one `*_calibration` GDF of about 100 s with no trials (`trigger:1` only 0 and 1 in a1 S1; probably the eye-movement calibration in the paper) and no `.txt`.

## Files per run

Each run is one folder with 3 files:

| File | Content |
|---|---|
| `*.gdf` | continuous EEG (GDF 2), **512 Hz**, 34 channels |
| `*.txt` | behaviour log, one row per screen frame (about 20 ms), 9 space-separated columns |
| `*.log` | one line: the original path of the GDF on the lab computer |

So the release holds **raw continuous data, not epochs**.

## Channels

- The GDF labels are only `eeg:1` … `eeg:32`, `trigger:1`, `trigger:2`. The physical-unit field is `?` for all channels.
- **Channels 1–16 = EEG.** The paper lists the sites: Fz, FC3, FC1, FCz, FC2, FC4, C3, C1, Cz, C2, C4, CP3, CP1, CPz, CP2, CP4. Reference left earlobe, ground AFz. Amplifier notch at 50 Hz. 2 × g.USBamp.
- **Channels 17–19 = EOG** (paper: 3 electrodes above the nasion and below the outer canthi). The files do not say which channel is which.
- **Channels 20–32:** not connected (very large, flat-spectrum noise).
- `trigger:2` is always 0.

> **Our take:** we assume the 16 EEG channels are in the paper's order. Check (person a1, 2 runs, 1–10 Hz, common average): the Spearman correlation between channel-pair correlation and scalp distance is 0.77 and 0.81. Under 2,000 random channel orders the maximum is 0.45. So the order is right up to a possible left-right mirror, which this test cannot see. The values look like µV (0.5–10 Hz standard deviation about 7–10 for EEG, 12–24 for EOG). MNE reads them as V, so multiply by 1e-6 if the scale matters.

## Event coding

`trigger:1` is a bit field. The `.txt` state column (column 2) holds the same value.

| Bit | Value | Meaning (our reading) |
|---|---|---|
| 1 | 1 | trial running: target shown, person moves the cursor with the joystick |
| 2 | 2 (state 1→3) | **cursor crosses the invisible boundary.** On rotated trials, the joystick-to-cursor map rotates here. |
| 4 | 4 (state 3→7) | cursor reaches the target; state 7 lasts about 0.42 s, then 0 |
| 8 | 8 | online ErrP decoder detection (colour feedback). S2 and S3 only. |

- **Error label:** `.txt` column 3 holds the rotation in radians (0 = correct trial). It is non-zero from the first frame of state 3. Other columns: 1 = ms since trial start, 4–5 = cursor x, y, 6–7 = target x, y, 8–9 = joystick x, y.
- **Marker for the ErrP:** the `trigger:1` step 1→3 (bit 2 rises). It exists on correct and rotated trials, so both classes get the same marker. Check (a1 S1, 400 trials): in the 160 ms after this step the cursor path turns by a median of −52.6°, −35.5°, −17.4°, 0.0°, 17.2°, 37.1°, 53.6° for rotations −60° … +60°.
- **Alignment:** the `.txt` clock restarts each trial. Match trials by order. Check (a1, 2 runs): state 3→7 durations in `.txt` and GDF agree within about 2 ms, and both files have 40 trials per run.
- **GDF annotations:** none in S1. In online runs: `10` = decoder detection (same time as bit 8), `20` = end of run (once). The S3 run we read also has one of `30`, `40`, `50` per trial. `50` falls mostly on rotated trials. The paper says people answered "Yes / Maybe / No" after each trial on whether they saw a rotation, so `30`/`40`/`50` are probably these answers (mapping not documented; not checked on all runs).

## Trial counts (from `.txt` labels only, all 16 people)

| Session | Trials | Rotated (error) | Error rate | Per person |
|---|---|---|---|---|
| S1 | 6,400 | 1,980 | 30.9 % | 400 trials; 100–147 errors |
| S2 | 6,400 | 1,915 | 29.9 % | 400 trials; 110–140 errors |
| S3 | 6,400 | 1,976 | 30.9 % | 400 trials; 112–139 errors, of which 70–108 are ≥ 20° (1,392 in all) and 584 are 3–17° |

- **Online feedback, S2:** the decoder flagged 1,091 of 1,915 rotated trials (57.0 %) and 210 of 4,485 correct trials (4.7 %) after the marker. **S3:** 1,148 of 1,976 (58.1 %) and 273 of 4,424 (6.2 %).
- **Feedback latency** (S2 + S3, flag after the marker): rotated trials median 837 ms (5–95 %: 759–922 ms); 18.7 % start before 800 ms. On correct trials it is spread out (median 1,020 ms; 36.7 % before 800 ms). 206 flags started before the marker.

## Caveats

- **S2 and S3 are not pure "watch" sessions.** A colour change follows about 57 % of errors and about 5 % of correct trials. It comes at about 0.76–0.92 s after the marker. A late epoch window will contain a response to the feedback, which carries the decoder's own label guess.
- **S2 decoder changes after each run;** S3 decoder is fixed. So the two online sessions differ in feedback quality, not only in day.
- **S3 small rotations** (3–17°, 584 trials) may be below a person's perception threshold (the paper's topic). They may give a small or no ErrP. Score S3 on ≥ 20° and report smaller rotations apart.
- **Interaction ErrP:** the person controls the cursor, so the error also changes motor control (the person corrects the joystick). BNCI 013-2015 is an observation task.
- **No channel names or units in the files;** the montage and order come from the paper and our correlation check.
- **Error rate about 30 %** (BNCI 013-2015: about 20 %).

## Used by

- Ghost science roadmap **G1.1.9** (this page) and **G1.1.10** (C2 recipe on the 16-channel layout): [science roadmap](../questions/ghost-science-roadmap.md). Picked in [multi-session ErrP candidates](../questions/ghost-errp-multisession-candidates.md).

## Local copy

- **Path:** `<bci-data>/raw/iwane2023/data.zip`; unpacked to `<bci-data>/raw/iwane2023/extracted/data/` after the MD5 check. Outside the repo, never committed.
- **Early copy:** `<bci-data>/raw/iwane2023-peek/` holds all 481 `.txt` files of the 48 main sessions, person a1's `.log` files, 4 a1 GDF files and one `sopen.mat` (a BioSig header dump). We read them from the remote zip by HTTP range requests; the size of each member matches the zip directory.
- **Download / resume:** `bash "${FIDETYPE_BCI_DATA:-$HOME/bci-data}/scripts/iwane2023-download.sh"` (`curl -C -`). Log: `<bci-data>/raw/iwane2023.download.log`; it ends with `md5 OK`, the SHA-256 and `DONE`. A second job, `iwane2023-extract.sh`, waits for `DONE` and unpacks only if the MD5 is OK (path checks, CRC per member, listing in `<bci-data>/raw/iwane2023.listing.tsv`); it logs `EXTRACT DONE`.
- **Status:** **local and verified** (2026-12-21 02:19). Size 8,041,051,905 bytes and MD5 match Zenodo; SHA-256 `6cb26343780c88a8af623fa86a961d85145b7eac14a5fe7ff98172a0850b15fd`. Unpacked 2026-12-21 02:20 (2,649 entries, CRC checked per member).
- **Smoke load:** the `Iwane` set in the [smoke script](../../experiments/2026-12-19-ghost-datasets/smoke_load.py) loads person a1: 3 sessions × 400 trials, errors 115 / 117 / 124, one S1 GDF (34 ch, 512 Hz, 217.0 s, 40 markers, 15 rotated).

> **Our take:** this is the best fresh test for the ErrP top-up work. S1→S2 has the same rotation sizes across 24–63 days with new people and a clean licence. All 8 C2 channels exist (Fz, FC1, FCz, FC2, C1, Cz, C2, CPz). The P9/P10 reference and the frontal EOG proxies (Fp1, Fp2, AF7, AF8) do not. The main risk is the online colour feedback in S2 and S3: keep the detector window before about 0.75 s, or the detector may learn the feedback response.

Related: [error-related potentials](../concepts/error-related-potentials.md) · [BNCI 013-2015](bnci-013-2015-errp-dataset.md) · [EEG](../concepts/eeg.md) · [multi-session inventory](../questions/ghost-multisession-inventory.md)
