# Amendment 2026-12-20 (2): Stage 3 time base (label-free alignment rule)

Written 2026-12-20, after the first Stage 3 run (`aggregate.json`, labelled "not a valid test") and after the post-hoc, label-using check in `diagnostics_stage3.py`. It is written **before** any rerun of the Stage 3 models. It must be committed before that rerun. `run.py` will record its SHA-256 (LF line ends) in `results/aggregate.json` next to the SHA-256 of amendment 1, as for amendment 1.

**It does not change** `prereg.md`, the question, the models, the features, the metrics, the thresholds, the folds, the interval rule or the pass rules. It replaces only the time base of amendment 1 section 3 ("EEG sample index = round(`Time` × 1000) − 1" for the cue times) and the eye alignment of amendment 1 section 5. Everything else in amendment 1 stays.

## 1. Why a new time base

The post-hoc check found the P300 about 3.9 s before the cue times in `_sync.csv` (pooled t = 31.4 at −3.925 s, 1.15 at 0 s, 63 sessions). The cue times agree with the BDF `Trig` channel. So both are on one timeline, and that timeline does not match the EEG samples.

## 2. What the documents say (checked 2026-12-20, no login)

| Source | Timing facts |
|---|---|
| Paper, Sci Data 12:587 (PMC11978869, "Multimodal Acquisition") | E-Prime sends a trigger every 6.6 ms to an Arduino that drives the high-speed camera; "the same triggers from E-Prime are also relayed to the Neuroscan software". The Tobii TX300 (300 Hz) gets a trigger from a light sensor (Cedrus StimTracker) on a white screen rectangle; "the Tobii TX300's internal clock is used". |
| Paper ("Data structure organization") | The `Trig` and `Cues` columns "summarizing data from E-Prime", and the camera columns, "have been aggregated into the EEG files". `Trig` = trial number 1–40. `Blinks` marks a blink peak (1). |
| Paper ("Paradigm #4: P3004L") | Trial: word with the target in a green ellipse for 1 s, a short black screen, then one "3-complete sequence" of flashes "lasting 4 seconds". No flash duration or ISI is given. |
| Paper ("Missing data") | No time-shift correction. P3004L101: no synchronisation for its trials (approximate camera frames only). About 6.5 % of eye-tracking trials have no common time reference with EEG or video. |
| Zenodo record and its `convert_guttmann_csv_to_bdf.py` (read, not run) | The script copies the metadata columns (Time, Cues, PhanFrame, PhanTime, RelTime, RecordingTimestamp, LocalTimeStamp, Blinks) unchanged to `_sync.csv` and writes `Trig` from the CSV. It applies no time shift. |
| Files in the zips (questionnaire `.xlsx`, `_phantom.xml` camera header, E-Prime log) | No offset or latency value. |

**Result: no document gives an offset.** The paper says that `Trig` and `Cues` are E-Prime data merged into the EEG file. So a merge offset between the E-Prime timeline and the EEG samples is possible. No source confirms or sizes it. So the time base must come from a label-free rule.

## 3. The −3.9 s value must not be used

The lag found by `diagnostics_stage3.py` comes from the target vs non-target difference, so it uses the labels. If we used it, the labels would set the event times of the EEG block. The lag was also picked as the maximum over 641 candidate lags on the same data. Both make the EEG block look better than it is. So the rerun must not use this value: not as the lag, not as a prior, and not as the centre of a search range. The search range below is symmetric and fixed in advance.

## 4. Label-free EEG time base (per session)

**Idea.** The `Blinks` column is on the same merged timeline as `Cues` (both are `_sync.csv` columns). A blink makes a large positive wave at Fp1 / Fp2. So the lag that best lines up the `Blinks` markers with the frontal EEG gives the offset of the merged timeline. It does not use flash labels, flash times or the target.

**Rule (fixed before the rerun):**
1. Signal v = mean of Fp1 and Fp2 (µV, as recorded), zero-phase Butterworth band-pass 0.5–5 Hz (order 2), then decimated to 100 Hz.
2. Markers = rising edges of `Blinks` (0 → 1); marker time = `Time` of that row (s).
3. For each lag L from −10.00 to +10.00 s in 0.01 s steps: m(L) = mean of v at (marker times + L); z(L) = (m(L) − mean(v)) / (sd(v) / √n_markers). A marker counts only if its time + L lies inside the recording.
4. L\* = the L with the largest z(L).
5. **Accept** the session only if all of these hold:
   - n_markers ≥ 20;
   - z(L\*) ≥ 10;
   - the largest z(L) with |L − L\*| > 0.5 s is ≤ 0.5 × z(L\*);
   - L\* from the first half and from the second half of the markers (split by time) agree within 0.05 s.
6. **Fallback:** if a rule fails, the session is **excluded** from the primary Stage 3 analysis and listed with the failed rule. No other lag is tried.
7. **Apply:** EEG time of any `_sync.csv` time t = t + L\*. EEG sample index = round((t + L\*) × 1000) − 1. This applies to flash onsets and to the `Blinks` feature window of model B.

**Group guard (fixed before the rerun).** If the median L\* over accepted sessions is within ±0.05 s of 0, the blink markers are on the EEG timeline already, possibly because they were computed from the EEG. Then this rule cannot find the cue offset. In that case Stage 3 stays "not a valid test", the models are not rerun, and we report this outcome. Likewise if fewer than 10 people with ≥ 2 accepted sessions remain.

## 5. Eye stream alignment

1. Tobii time → merged timeline: as amendment 1 section 5 (the per-trial `RecordingTimestamp` anchors in `_sync.csv`; linear interpolation, least-squares line outside the anchors).
2. Merged timeline → EEG: add the same L\* (the anchors are rows of the same merged file).
3. **Check:** the pre-registered Stage 2 sync check (prereg section 5) on the result. Cross-correlate HEO (zero-phase low-pass 3 Hz) with mean horizontal gaze (60 Hz grid, gaps linearly interpolated). The residual lag is searched from −1 to +1 s in 1/60 s steps, on the whole run and on each half. Pass if the two half-run lags agree within 0.1 s and the whole-run |r| ≥ 0.10. Then the whole-run residual lag is applied to the eye stream.
4. **Fallback:** a session that fails the eye check is excluded from the primary Stage 3 analysis and listed.

## 6. Reporting

`aggregate.json` will list, per rule, the number of sessions accepted and excluded, the median and range of L\* and of the eye residual lag, and the SHA-256 of both amendments. The verdict rules do not change. The label-based diagnostic of section 1 stays post hoc and is not used by the rerun.
