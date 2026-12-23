> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F5.2.1: false "that was wrong" vetoes per hour of the Iwane ErrP detector (pre-registration)

**FROZEN 2026-12-23.** `freeze.json` holds the SHA-256 of this file, of `stretch_counts.py` and its output, of the parent prereg, the parent `label_counts.py` and `run.py`, and of `src/fidetype/ghost/detectors/errp.py`. This file was written before any EEG or EOG sample was read for this card, before any detector was fitted for this card, and before any detector score was computed on a window that is not marker-locked. Roadmap tasks: [F5.2.1, F5.2.2, F5.2.3](../../wiki/questions/firewall-science-roadmap.md#f52-false-alarms). Parent: [G1.1.10 / G1.1.11](../2026-12-21-ghost-iwane-fresh/prereg.md) ([results](../../wiki/questions/ghost-iwane-fresh-results.md)). Dataset: [Iwane 2023](../../wiki/entities/iwane-2023-errp-multisession.md), Zenodo 6415455, **CC BY 4.0**, read only from `<bci-data>/raw/iwane2023/extracted/data/`. No weights are saved. Derived outputs go only to `<bci-data>/derived/2026-12-23-firewall-errp-false-alarms/`.

## 0. Motivation and exposure (dated statement, 2026-12-23)

| Item | Statement |
|---|---|
| Why this card exists | The firewall ([risk tiers](../../wiki/questions/firewall-risk-tiers.md), [replay harness](../../wiki/questions/firewall-replay-harness.md)) uses an ErrP score `e` as a veto after a preview (T2) or after a result (T1). A false veto costs one right action (`right_lost`): an extra confirm, or an undo and a confirm. No paper reports false alarms per hour for a continuously running ErrP detector ([roadmap F5](../../wiki/questions/firewall-science-roadmap.md#f5-the-errp-veto)). This card measures that rate on stretches with no error event. |
| Earlier verdicts | G1.1.10 / G1.1.11 stand. This card changes none of their numbers or rules. |
| Already seen (G1.1.9) | File format, channel layout, trigger coding, label counts; for person a1 only, per-channel spread and label-free channel correlations of 4 GDF files; the authors' online decoder flag rates (S2: 4.7 % of correct trials, S3: 6.2 %; this is their decoder, not ours). |
| Already seen (G1.1.10 / G1.1.11, 2026-12-21) | Marker-locked results of this exact detector: mean per-person AUC on all trials S2 0.898 [0.888, 0.907], S3 0.920 [0.911, 0.929]; nulls N1 0.522, N2 0.638, N3 0.500 (S2). On the scoring set R (last 60 % of S2 and S3): M0 reliability bins, ECE (S2 0.031, S3 0.054), G_0.3, \|H\| (p ≥ 0.5: S2 918 of 3,840 trials, S3 757 of 3,483), balanced accuracy at τ (S2 0.818, S3 0.811), abstain rate (S2 0.157, S3 0.163). So the marker-locked false-positive rate at τ and at p = 0.5 on R can be partly derived from numbers we know. |
| **Not seen** | Any detector score on a window that does not start at a marker (inter-trial time, a shifted window, any sliding window). Any score on a `*_calibration` GDF. Any per-person quantile of p. Any threshold at a fixed false-positive rate, or any false-positive count at such a threshold. Any score of the shuffled-label null N1 outside marker-locked trials. |
| Counts before the freeze | Section 2c, from `stretch_counts.py`. It reads the `.txt` labels (through the frozen parent `label_counts.py`), the GDF header and the GDF `trigger:1` channel only. It requests no EEG or EOG channel and computes nothing from one. Its SHA-256 and the SHA-256 of its output are in `freeze.json`. |

## 1. Question

**Main question.** How often does the G1.1.10 ErrP detector raise a false "that was wrong" veto per hour when it runs continuously on stretches with no error event, at the operating points the firewall would use?

- **Primary (F5.2.2).** False vetoes per hour on S2 continuous non-error stretches (sliding), at the 5 % operating point (OP-5), with a person-level CI.
- **Secondary.** The same on S3; on the `*_calibration` recordings (eye-movement recordings with no trials); at the other operating points; marker-locked (one check per preview) against sliding (always on).
- **Comparison (F5.2.3).** Smart-speaker misactivation rate (section 7).

A negative result is a complete result.

## 2. Data

### 2a. Sessions, runs, trials

Exactly as the parent prereg §2a: 16 people; S1, S2, S3 by real folder date (`YYYYDDMM`); runs = run folders directly in a session folder that hold a `.txt`; `systemCheck/`, `11thBlock/` and every `unused/` folder are not used; a run with 0 trials is dropped (b5 S1). Trial, label (rotation ≠ 0 = error), marker (rise of `trigger:1` bit 2) and channel names as the parent. Stored GDF values are used unchanged (parent amendment A1).

| Use | Runs |
|---|---|
| Detector fit | S1 runs 1–8 (parent) |
| Calibration and all thresholds | S1 runs 9–10 ("S1 cal") only |
| Primary test | **S2, all 10 runs** (not only R: the firewall uses the session-1 map with no top-up) |
| Secondary test | S3, all 10 runs; the `*_calibration` GDF of S1, S2 and S3 (one per session, about 101 s each) |

Small S3 rotations (3–17°) are errors (rotation ≠ 0). So their trials fall inside error zones and are excluded from no-error time. There is no rest recording in the release. The `*_calibration` files are the only recordings with no trials; they hold eye movements (entity page), so they are a stress test, not rest.

### 2b. No-error stretches (fixed)

All rules are in samples at 512 Hz. Window length L = 358 samples (0.70 s, the parent primary window). Step = **32 samples (62.5 ms)**, a multiple of the decimation factor 8. Window starts on a run are s = 0, 32, 64, … with s + 358 ≤ n_samples. A window covers [s, s + 358).

| Zone (excluded) | Rule |
|---|---|
| Error zone (primary, "strict") | for each error trial: [marker − 512, trial end + 512). Trial end = the earliest sample at or after the marker where `trigger:1` bit 1 is 0. The rotation stays on until the trial ends, so the whole rest of an error trial is not "no error". |
| Error zone ("loose", sensitivity) | for each error trial: [marker − 512, marker + 512), i.e. error marker ± 1 s only |
| Online feedback zone (S2, S3) | for each run of samples with `trigger:1` bit 8 set: [rise, fall + 512). It covers flags on correct trials and flags that start before a marker. A deployed firewall has no such colour change. |
| `*_calibration` files | feedback zones only (bit 8 never occurs, section 2c); no trials, so no error zones |

A window is **eligible** if it lies inside its run and overlaps no zone. Windows never cross a run boundary. **Hours** of a set = (number of eligible windows) × 32 / 512 / 3600. Eligible time includes inter-trial intervals, run starts and ends, correct trials (also their post-marker 0–0.70 s) and S3 answer periods.

**Marker-locked correct epochs** = [marker, marker + 358) of a correct trial that overlaps no strict zone (so a correct trial with feedback before 0.70 s, or one close to a neighbouring error zone, is out).

**Marker-locked error epochs** (positive control) = [marker, marker + 358) of an error trial with \|rotation\| ≥ 20° and no feedback interval that overlaps the epoch.

### 2c. Counts before the freeze (from `stretch_counts.py`, trigger channel and labels only)

I2 (markers = `.txt` trials) holds in every run.

| Set | Recorded h | Eligible windows (strict) | **Eligible h (strict)** | Eligible h (loose) | Eligible h (feedback not excluded) | Correct epochs (eligible / all) | Error epochs ≥ 20°, no feedback < 0.70 s |
|---|---|---|---|---|---|---|---|
| S1 cal (thresholds) | 1.908 | 79,881 | 1.387 | 1.596 | 1.387 | 871 / 871 | 409 |
| **S2 (primary)** | 9.724 | 407,195 | **7.069** | 7.510 | 7.237 | 4,370 / 4,485 | 1,881 |
| S3 | 9.667 | 400,006 | **6.945** | 7.357 | 7.158 | 4,278 / 4,424 | 1,353 |
| `*_calibration` (48 files) | 1.353 | 77,376 | **1.343** | — | — | — | — |

Per person: S2 eligible time 24.3–31.2 min, S3 23.1–29.6 min, S1 cal 4.5–6.5 min; S2 eligible correct epochs 257–287 per person, S1 cal 44–66 (871 in all). S2 has 1,301 feedback intervals (1,454 s), S3 1,421 (1,501 s). Every `*_calibration` file has `trigger:1` values {0, 1} only; length 101–121 s.

**Resolution.** On S2 (7.069 h) the exact Poisson 95 % upper bound is 0.522 per hour for 0 events, 0.788 for 1 event and 1.022 for 2 events. So the primary PASS (section 8b) needs at most 1 false veto in 7 h over all 16 people.

## 3. Detector (the G1.1.10 primary recipe, unchanged)

| Item | Rule |
|---|---|
| Code | `ErrPDetector` from `src/fidetype/ghost/detectors/errp.py` (hash frozen) with `channels = (Fz, FC1, FCz, FC2, C1, Cz, C2, CPz)`, `reference = ()` (left earlobe as recorded), `window = (0.0, 358 / 512)`, `features = "xdawn-ts"`, `calibration = "platt"`, all other arguments default (2 filters per class, shrinkage 0.01, L2 logistic λ = 1.0 class-balanced, low-pass 10 Hz order 4 zero-phase, every 8th sample, abstain fraction 0.20) |
| Fit | per person, `fit_classifier_arrays` on S1 runs 1–8 marker-locked epochs (all labels), exactly as parent `run.py` (`run_window`, key `primary`) |
| Calibration | `calibrate_arrays` on S1 runs 9–10 marker-locked epochs: Platt map M0, τ (error base rate of fit + cal), δ (20th percentile rule) |
| Score of a window | `det.preprocess(x[:19, s:s + 358], 512, NAMES)` then `det.predict_arrays` → p (M0) and abstain flag. Preprocessing is per window (detrend, filter, decimate inside the window), the same as for a marker-locked epoch. So a window that starts at a marker gives the marker-locked p exactly. |
| Map | M0 only. Quantile operating points are the same for any increasing map; the shipped beta map B is not run (section 10). |

Each window is scored as if it were a preview epoch. This is the "always on" use. It is not the firewall design (one epoch per preview); section 5 reports both.

## 4. Veto events (sliding)

| Item | Rule |
|---|---|
| Window fires | the veto condition of the operating point (section 5) holds for that window's p (and abstain flag, where the rule uses it) |
| Event | scan the eligible windows of one run in time order. A firing window is an **event** if its start is ≥ 538 samples (round(1.05 · 512): the 0.8 s event window + 0.25 s dispatch limit of the [event clock](../../wiki/questions/firewall-replay-harness.md#11-event-clock)) after the start of the previous event of that run, or if no event came before it in the run. Other firing windows are not counted (dead time). Ineligible gaps do not reset the dead time. |
| Rate | events / eligible hours |
| Also logged | fraction of eligible windows that fire; where each event lies: (a) inside a correct trial between its marker − 1 s and marker + 1.05 s, (b) elsewhere inside a correct trial, (c) between trials |

## 5. Operating points (from S1 cal only, per person, M0 p)

| Id | Role | Veto condition | Threshold source |
|---|---|---|---|
| **OP-5** | **primary** | p ≥ λ5 | λ5 = `numpy.quantile(p, 0.95, method="linear")` over that person's S1 cal **marker-locked correct epochs** (44–66 per person) |
| OP-1 | secondary | p ≥ λ1 | same, quantile 0.99 |
| OP-τ | secondary (the detector's `decide`) | p ≥ τ | τ from `calibrate_arrays` |
| OP-τδ | secondary (abstain band) | p ≥ τ **and** not abstain (\|logit p − logit τ\| ≥ δ) | τ, δ from `calibrate_arrays` |
| OP-5s, OP-1s | secondary (sliding-calibrated) | p ≥ λ5s, p ≥ λ1s | quantile 0.95, 0.99 over that person's S1 cal **eligible sliding windows** (strict rule) |
| OP-fix-0.25 / 0.50 / 0.75 | secondary (prototype action gate) | p ≥ 0.25 / 0.50 / 0.75 | the prototype block cut-offs for `irreversible`, `undoable`, `safe` ([risk tiers §5](../../wiki/questions/firewall-risk-tiers.md#5-map-from-the-prototype-tiers-f312)); fixed, no fit |
| OP-par | reported | p > λpar | λpar = max p over that person's S1 cal eligible sliding windows (the lowest threshold with 0 events on S1 cal; about 5 min per person cannot resolve 0.95 per hour) |

No threshold uses S2, S3 or a `*_calibration` file.

## 6. Metrics

| Id | Metric |
|---|---|
| **M1 (primary)** | S2, strict zones, sliding, OP-5: pooled false vetoes per hour = Σ events / Σ eligible hours over the 16 people |
| M2 | M1 on S3; on the 48 `*_calibration` files; at every other operating point; with loose zones; with feedback zones not excluded |
| M3 (marker-locked) | per session and operating point: false-positive rate on eligible marker-locked correct epochs (pooled Σ FP / Σ epochs), and the implied false vetoes per hour at one check per preview, FPR × 60 previews per hour and FPR × the Iwane pace (all trials / recorded hours of the session, about 660 per hour) |
| M4 (positive control) | per session and operating point: true-positive rate on marker-locked error epochs (section 2b) |
| M5 | M1 to M4 for the null N1 (section 8c) |
| M6 | fraction of firing windows; event positions (section 4) |
| Per person | rates per person are written to the derived folder only. The results page gives pooled values, the median, minimum and maximum over people and the number of people above 0.95 per hour. No per-person row is published. |

**CI.** Person-level bootstrap: resample the 16 people with replacement, recompute Σ events / Σ hours (or Σ FP / Σ epochs); 2,000 reps; `numpy.random.default_rng(0)`; 95 % percentile CI. Each session and operating point uses its own generator, seeded 0. For rates we also give the exact Poisson (Garwood) 95 % interval on Σ events / Σ hours (ignores clustering; used because the bootstrap gives [0, 0] when there are no events).

## 7. Comparison line (F5.2.3, verified 2026-12-23)

Dubois D. J., Kolcun R., Mandalari A. M., Paracha M. T., Choffnes D., Haddadi H. "When Speakers Are All Ears: Characterizing Misactivations of IoT Smart Speakers." *Proceedings on Privacy Enhancing Technologies* 2020(4):255–276, doi:[10.2478/popets-2020-0072](https://doi.org/10.2478/popets-2020-0072). Abstract (PoPETs page, checked): "we observed cases of 0.95 misactivations per hour, or 1.43 times for every 10,000 words spoken". The 0.95 per hour is the highest case (a device playing one dialogue-dense TV show), not an average. Device averages in the paper are lower (up to about 0.4 per hour; from a search summary, not checked in the full text before the run; the results page checks it or drops it). The setting is TV audio near a speaker, not a person at a desk. So the line is a scale reference for "an always-on trigger that people accept at home", not a safety limit.

## 8. Rules

### 8a. Integrity rules (fail = stop and report a bug, not a verdict)

| Id | Rule |
|---|---|
| I0 | `freeze.json` hashes match (working-tree bytes). |
| I1 | The data come from the extracted zip with MD5 `324c99737a6758c6ed996627f22416e0` (download log shows `md5 OK` and `EXTRACT DONE`), as the parent. |
| I2 | In every used run, markers = `.txt` trials. |
| I3 | Per person, session and rule, the eligible window counts, eligible correct and error epoch counts recomputed by `run.py` equal `stretch_counts.txt` exactly. |
| I4 | Recipe reproduction: per person, the M0 p on the parent's R trials of S2 and S3 equals `M0__p` in the parent `per_trial_primary_S2.npz` / `_S3.npz` (max \|Δp\| ≤ 1e-9); the S2 all-trial mean per-person AUC equals the parent `primary.S2.gate_auc_all_trials.mean_auc` (\|Δ\| ≤ 1e-9). |
| I5 | Sliding path = marker-locked path: for every S1 cal correct epoch, scoring the window at s = marker through the sliding code gives the same p (max \|Δp\| ≤ 1e-12). No eligible window overlaps a zone (assert on every window). |

### 8b. Primary pass rule (stated before any score)

Let U = max(bootstrap upper 95 % bound, Garwood upper 95 % bound) of M1, and Lo = min(bootstrap lower bound, Garwood lower bound).

| Verdict | Rule |
|---|---|
| **PASS** | U < 0.95 false vetoes per hour |
| **FAIL** | Lo > 0.95 |
| **INCONCLUSIVE** | otherwise |

Why 0.95: it is the published misactivation rate of an always-on consumer trigger that people accept in their homes (section 7). PASS means "at the 5 % point, running the detector always on gives no more false triggers than a smart speaker in its worst published case". It does not mean "safe": a false veto in the firewall never causes an action; it only costs a confirm or an undo. A stricter limit would be a choice with no published anchor; a looser one would not be parity.

**Pre-stated expectation (not a rule).** At OP-5, about 5 % of marker-locked correct epochs fire by construction. With 16 windows per second and a 1.05 s dead time, even a much smaller firing fraction gives tens of events per hour. We expect **FAIL by a wide margin**. The card is still useful: it puts the number on the record, it gives the trade-off between hit rate and false vetoes per hour (OP-par), and it tests the design choice that the firewall reads the ErrP only at previews, never as an always-on trigger, and never as the only veto (rule D2, [risk tiers](../../wiki/questions/firewall-risk-tiers.md)).

### 8c. Nulls (reported against M1 and M3, no verdict)

| Id | Null | Reading |
|---|---|---|
| N1 | Labels shuffled within S1 fit + cal per person (`numpy.random.default_rng(1)`, one permutation per person in person order, as the parent), the same fit, calibration, thresholds and sliding evaluation | the false-veto rate of a detector with no error signal at the same nominal false-positive rate. If the real detector's rate is close to N1, false vetoes come from the threshold quantile, not from error-like brain activity in no-error time. |
| N-pace | M3 at the Iwane pace | the rate of the firewall design (one check per preview) against always on |

### 8d. Secondary lines (each stated now; none changes the primary verdict)

| Id | Line | Rule |
|---|---|---|
| S-T5 | Threshold transfers across days (OP-5) | S2 marker-locked FPR upper bound (bootstrap) ≤ 0.10 → "transfers", else "does not transfer" |
| S-T1 | same, OP-1 | upper bound ≤ 0.03 |
| S-S3 | Primary rule on S3 | PASS / FAIL / INCONCLUSIVE as 8b, reported as "holds on S3" |
| S-CAL | Primary rule on the `*_calibration` files | PASS / FAIL / INCONCLUSIVE as 8b (1.343 h: 0 events gives an upper bound of 2.75 per hour, so PASS is not reachable; the line is reported as a rate) |
| S-SL | Sliding against marker-locked | ratio of the M1 rate to the M3 rate at the Iwane pace, with a bootstrap CI |

Data check: person a4 was flagged by the parent channel-order check (ρ 0.36). Everyone stays in. A sensitivity without a4 is reported.

## 9. Reported only

- M1–M6 for every operating point on S2, S3, `*_calibration`, and S1 cal (in-sample, as a sanity check).
- Loose zones; feedback zones not excluded (shows what the authors' colour feedback adds).
- OP-par: S2 and S3 rate and the hit rate (M4) it keeps.
- Event positions (section 4).
- Without a4.

## 10. Not run

Beta map B; top-up maps (U20, W, P); windows other than 0–0.70 s; any artefact rejection (a deployed firewall cannot reject windows by hand; the planned no-signal gate is a later card); other step sizes; cross-person detectors (F5.4); the replay arms (F7).

## 11. Outputs

| Output | Place |
|---|---|
| `stretch_counts.py` | this folder (before the freeze; hashed) |
| `stretch_counts.txt` | `<bci-data>/derived/2026-12-23-firewall-errp-false-alarms/` (hashed) |
| `run.py` | this folder; written after the freeze (phase 2); its SHA-256 goes into `results/summary.json`. It reuses the parent `run.py` functions by import where they apply. |
| `results/summary.json`, `results/run.log` | this folder; aggregate numbers only (no per-person rows) |
| per-window p, per-person thresholds, rates and event lists | `<bci-data>/derived/2026-12-23-firewall-errp-false-alarms/` (outside the repo) |
| results page | `wiki/questions/firewall-errp-false-alarms-results.md` (F5.2.2, with the F5.2.3 line) |

Phase 2 reads full continuous GDF files (the parent epoch cache holds only ±0.80 s around markers). It must checkpoint per person and session in the derived folder and resume from there.

## 12. Not changed after results

The detector recipe, the splits, the window, the step, the zones, the event rule and dead time, the operating points and their quantile method, the metrics, the CI method and seeds, the comparison value 0.95, the pass rule, the nulls, the secondary lines and the integrity rules are fixed here. Any change needs a dated amendment in `freeze.json` before a re-run, and the earlier numbers stay in the results.
