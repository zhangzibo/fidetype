# Amendment 2026-12-20: Stage 3 file parser (parse only)

Written 2026-12-20, after the Eye-BCI download finished (`DONE`, 31 zips, 0 MD5 mismatches) and before `run.py` fitted any Stage 3 model or computed any Stage 3 EEG or eye feature per class. `prereg.md` section 8 says the parser "will be added in a dated amendment that changes parsing only". This file is that amendment.

**It does not change** the question, the models A / B / C / A+EEG / N1 / N2 / N3, the shared method (section 6), the metrics, the thresholds, the folds rule ("within session by trial, 5-fold"), the interval rule ("bootstrap over people, sessions resampled inside each person"), the hypotheses, or the pass rules (sections 7 and 8). It only says how the files are read and how the section 8 words map to the columns of this data set. `run.py` records the SHA-256 of this file in `results/aggregate.json`.

## 1. Exploration done before this amendment (parse checks only)

On `S01/Sess01` only (the smoke-load copy): the file list of all 31 zips; the `Trig` channel codes; the `_sync.csv` `Cues` strings; the Tobii CSV header; the E-Prime log fields. One geometry check: the median gaze during each of the 40 trials of S01 against the E-Prime `xWidth` / `yLength` of that trial's target letter (to find the symbol layout). No flash label was used. No EEG or eye feature was compared between target and non-target flashes. No model was fitted.

Findings that force the mapping below:
- The `Trig` channel has **2 pulses per trial** (letter cue, then sequence start), codes 1–40 = trial number. It does **not** mark flashes.
- The flashes are in `_sync.csv` `Cues`. A flash row reads `SeqNN: s1, s2, s3, s4, s5, s6`: **each flash lights a group of 6 of the 36 symbols**, not a row or a column. One trial = 18 flashes in 3 blocks of 6. Flash about 109 ms, onset-to-onset about 218 ms.
- The trial target is in the cue `Letter <symbol> in <word>`.
- The BDF annotations (`fixation`, `left_hand`, `rest`) are a template of the conversion script and do not match this task. They are not used.

## 2. Files

- Per session, inside `<bci-data>/raw/eye-bci-p300-4letter/zips/Sxx.zip`: `[Sxx/]SessNN/<stem>.bdf`, `<stem>_sync.csv`, `<stem>_tobii.csv`, and the E-Prime log `<stem>_eprime.txt` or `<stem>.txt` (S05 and S09 use the second name and an extra top folder). `<stem>` may end in `bis` (a repeated recording; the zip holds only that one).
- `run.py` extracts only these 4 members to a temporary folder under `<bci-data>/derived/2026-12-20-ghost-deciding/`, reads them, and deletes them. The video is not read. Raw files never enter the repository.
- Session id = `Sxx/SessNN`. Person = `Sxx`.

## 3. Times and events

- EEG: `mne.io.read_raw_bdf`, 1000 Hz, values in µV. The **62 EEG channels** of section 8 = all channels except `M1`, `M2`, `HEO`, `Trig` (that is Fp1 … O2 plus CB1, CB2). Kept as recorded (no re-reference).
- "Decimated to 250 Hz first" = `scipy.signal.decimate(x, 4, ftype="fir", zero_phase=True)` on all channels, before any other filter.
- `_sync.csv` `Time` (s) is on the EEG sample grid: EEG sample index = round(`Time` × 1000) − 1. (Check in S01: every `Trig` onset equals the matching cue onset within 1 ms.) Rows with an empty `Time` (camera frames before the EEG starts, seen in `S08/Sess02`) are skipped. Two sessions (`S03/Sess01`, `S06/Sess01`) have no `RecordingTimestamp` column, so they have no anchors (section 5) and are skipped.
- **Flash onset** = the `Time` of the first row whose `Cues` text changes to a `SeqNN: …` group. Cue rows come once per camera frame (about 6.5 ms), so onsets have that resolution.
- **Trial** = the flashes after a `Letter <symbol> in <word>` cue and before the next `Letter` cue. **Label** = 1 if the trial's target symbol is in the flashed group.
- A flash is dropped if its window [−0.8, +1.0] s does not fit inside the recording or the eye data.

## 4. Model A ("flash position and row / column code")

This task has no rows or columns (section 1). The only stimulus code is the flash's place in the trial. So A = dummies for positions 2–18 in the trial plus flash time / recording length: the Stage 2 A definition, with 18 positions instead of 10.

## 5. Model B (eyes)

- **Symbol layout** (6 × 6, row-major): `A B C D E F / G H I J K L / M N O P Q R / S T U V W X / Y Z 1 2 3 4 / 5 6 7 8 9 _`. Cell centres: x = 22, 34, 46, 58, 69, 81 % of 1920 px; y = 22, 33, 44, 55, 65, 77 % of 1080 px (from E-Prime `xWidth` / `yLength`, which give the target cell of each trial). `run.py` checks this table against every session's E-Prime log and reports the share of trials that match.
- **Key units:** dx / 226.6 px and dy / 118.8 px (mean column and row steps: 11.8 % of 1920, 11.0 % of 1080).
- **Gaze:** Tobii `GazePointX (ADCSpx)`, `GazePointY (ADCSpx)`; an empty cell = invalid sample. **Pupil:** mean of `PupilLeft`, `PupilRight` over eyes with `Validity*` ≤ 1 and pupil > 0. Time: `RecordingTimestamp` (ms).
- **EEG–eye alignment:** `_sync.csv` rows with a `RecordingTimestamp` (one per trial, at the letter cue) give anchor pairs (EEG time, Tobii time). Tobii time of an EEG time = linear interpolation between anchors; outside the first / last anchor, the least-squares line through all anchors.
- **Gaze offset** per fold, as Stage 2: median (mean gaze in [0, 0.3] s − target symbol position) over fit-split target flashes; subtracted from all rows.
- **"Gaze distance to the flashed item"** = distance, in key units, to the **nearest of the 6 flashed symbols** (the group is the flashed item).
- Features: (1) that distance for mean gaze in [0, 0.3] s; (2) same in [0.3, 0.8] s; (3) pupil change, mean [0.3, 1.0] s − mean [−0.2, 0] s; (4) invalid-gaze fraction [0, 0.8] s; (5) mean gaze speed in [0, 0.5] s (key units / s, from the time stamps); (6) **blinks** = mean of `_sync.csv` `Blinks` (0/1, 1 kHz on the EEG grid) in [0, 0.8] s. Missing values become 0 after z-scoring (as Stage 2).

## 6. EEG blocks

- C: 62 channels, decimated, zero-phase Butterworth band-pass 0.5–15 Hz (order 4), window [0, 0.8] s, `bin_features` 16 bins (992 features).
- N1: Fp1, Fp2, F7, F8, HEO: bin features (same filter, window, bins) plus log 20–45 Hz power of these 5 channels on the decimated, unfiltered signal (as Stage 2).
- N3: 62 channels, [−0.8, 0] s. N2: shuffled labels within the fit split (section 6).

## 7. Folds and aggregation

- Folds: trial index (0-based, in recording order) mod 5. Calibration = fold (k + 1) mod 5; fit = the other 3; cross-fit groups = the fit folds (as Stage 2).
- Metrics per session. Person value = mean over that person's sessions. Group value = mean over people.
- Interval: 10,000 draws (seed 20261220). Each draw takes people with replacement, then, inside each drawn person, that person's sessions with replacement (same count); value = mean over drawn people of the mean over drawn sessions.
- Extra rule of section 8, computed literally: among people with ≥ 2 sessions, count the people who have at least 2 sessions with AUC(C) > AUC(B) **and** AUC(C) > AUC(N1). It holds if that count is more than half of those people. A PASS under section 7 becomes PASS only if it holds; otherwise the stage is reported as not PASS, with the section 7 label and the extra-rule count shown.
- A session is skipped (and listed) only if it cannot be parsed (no flash cues, no anchors, or no valid gaze).
