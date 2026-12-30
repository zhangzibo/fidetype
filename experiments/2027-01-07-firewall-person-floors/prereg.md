> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.21: loosen-only person floors for the soft no-signal flag on non-Myo devices (pre-registration)

**Written 2026-12-30. Pre-registration only: no phase-2 code exists and nothing is run.** `freeze.json` holds the SHA-256 of this file, `power.py`, `results/power.json`, `results/structure.json`, the shape script, every reused file, the F7.2.16 fit files that G-R10 compares, and the raw manifest. **No EMG value, ground-truth value or outcome of the EMG-EPN-107 `testing` part was read.** The only read was the shape check of §0.3. Roadmap: [F7.2.21](../../wiki/questions/firewall-science-roadmap.md#f72-main-replay).

**Label of every line: "fresh repetitions, seen people, same session".** This card is **not a fresh-device result**. The people are the EMG-EPN-107 training-group people. F7.2.16 read their aggregate outcomes on other repetitions of the same session. The fresh-device read is the 3DC section (§15), which is externally blocked.

## 0. Scope and exposure

| Item | Statement |
|---|---|
| Problem | In F7.2.16, the frozen Myo stack flagged 512 of 2,556 real G-Force calls (20.0 %) as soft no-signal, against 30 of 2,560 Myo calls (1.2 %). DS made 266 soft confirms. M3 was 1.196 (upper 1.249), so H3 was not shown. putEMG (F7.2.17) showed the same pattern (13.8–25.2 %). The M3b rule caused it: DH lost 504 calls to no-signal and 8 to low energy. The rail rule is not the cause; it is in effect off on G-Force. |
| Likely cause | The M3b floors are 0.5th percentiles fitted on Myo people (EMG-EPN-612). The 500 → 200 Hz resampling changes the temporal and spectral features g1, g2, g3 and g8. The G-Force montage changes the channel-coupling features g5 and g7. This is a feature-distribution shift, not a channel-count effect (both devices have 8 channels). |
| Why not own floors | Committed evidence says that pure per-person floors (the DSa rule) flag **more** calls. In F7.2.10 (Myo, one session), DSa made 86 soft confirms against 32 for DS (M3 1.094, upper 1.115; H3 failed). In F7.2.12 (GRABMyoFlow, across sessions), DSa flagged 21.5 % of calls against 5.5 %. |
| Fix (primary, PF) | **Loosen-only person floor.** For each M3b feature f, floor_p(f) = min(pooled floor(f), the person's own q 0.5 % floor(f)). The g3 ceiling is ceil_p = max(pooled ceiling, the person's own q 99.5 % ceiling). So a PF flag is always a pooled flag (G-SUB). A person keeps PF only if PF flags every no-signal input of a synthetic admission battery that the pooled rule flags (§4.4). Otherwise the person **falls back** to the pooled floors. |
| Comparison (G1) | Group refit: the M3b floors and ceiling at q 0.5 % over the span pools of the **other** training-group people of the same device (leave one person out). It is a pure refit, not loosen-only. Report arm with all parts. |
| Report arm (R3) | Fewer rate-sensitive features: M3b with only g5, g6 and g7 floors, at the pooled Myo values (g1, g2, g8 and the g3 ceiling are dropped). It is a report arm only, because it removes the features that catch time-shuffled inputs. |
| What is frozen | The decoder (prior X, P, T_P, τ_R,P, z_hi,P, λ_p), the F6.2.10 rail rule and plausibility gate, C4 (e_min), τ_off, the arms and the F7.2.16 recipe. **Only the M3b floors and ceiling change.** |
| Data | EMG-EPN-107 **training-group** people (folder `training/`). F7.2.16 used the `training` part (180 repetitions). This card tests on the `testing` part (180 repetitions, labelled for the training group). No card has read the `testing` part. |
| What it cannot test | A new device, new people, or the session shift. It also cannot test new ErrP people (Iwane 2023 is reused). |
| Where the code goes | Phase-2 code goes into this folder only (`pfl_*.py`, `run.py`, synthetic tests). The F7.2.16 modules (`e7_*`) and through them F7.2.10, F7.2.9, F6.2.11, F6.2.10 and F6.2.8 are imported by path, read only, hash-pinned. Phase 2 adds a `testing`-part reader (training group only), the PF, G1 and R3 rules, the two batteries and the new rows. |

### 0.1 Fresh or reused

| Set | Read before? | Status here | Lines |
|---|---|---|---|
| EMG-EPN-107 G-Force training group: 35 people, 34 eligible (one excluded by F7.2.16 A3: no G-E2 scale), `testing` part | shape only (§0.3) | **fresh repetitions, seen people, same session**. F7.2.16 read these people's aggregate outcomes on their `training` part (training-group M3 1.146, upper 1.197) | **H1, H2** |
| EMG-EPN-107 Myo training group: 19 people, `testing` part | shape only | **fresh repetitions, seen people, same session** (F7.2.16 training-group M3 1.040, upper 1.059) | **H3**, G-SUB |
| Same people, `training` part | yes (F7.2.16 run) | calibration only: baseline, P, λ (as F7.2.16), PF and G1 span pools, admission battery. No line reads it | none |
| EMG-EPN-107 testing group (34 G-Force, 19 Myo) | yes (F7.2.16) | not used: their `testing` gesture labels are hidden | none |
| EMG-EPN-612 (T, K) | yes | frozen operating points only (pooled floors, e_min, τ_off, X) | none |
| Iwane 2023 ErrP epochs (16 people) | yes | reused | all lines |

### 0.2 Seen before this prereg

- All results pages and committed `summary.json` files up to F7.2.20, in particular F7.2.16 (both sets, per group), F7.2.17 (putEMG SFR), F7.2.12 (DSa on GRABMyoFlow) and F7.2.10 (DSa on EMG-EPN-612).
- The person-level effect of PF on any EMG-EPN-107 data is **not** known. No floor, feature or flag of any person was computed for this card.
- The output of `power.py` (§10).

### 0.3 What was read before the freeze (shape only)

| Item | Read | Not read |
|---|---|---|
| 54 training-group `userData.mat` files | `deviceInfo.DeviceType`, `deviceInfo.emgSamplingRate`, `userGroup`; `testing`-part EMG array shapes and dtypes; `groundTruth` presence; `gestureName` categories (the F7.2.16 `structure/meta.py` label reader, read only) | no EMG, IMU or `groundTruth` value; never `userInfo`, `deviceInfo.deviceName`, `extraInfo.date` or `extraInfo.softwareVersion`; no image (none was ever extracted; the script checks) |

Script: `structure/testing_shape.py` (`python -I`, run from outside the data folder). Output: `results/structure.json` (aggregates only, no per-person row). Facts:
- 54 files: 35 G-Force (500 Hz), 19 Myo (200 Hz), all in the training group. 8 EMG channels, float64.
- `testing` part, every person: 180 repetitions, 15 per class for 12 classes, in blocks of 15, in the same order as the `training` part (relax, waveIn, waveOut, fist, open, pinch, up, down, left, right, forward, backward). `groundTruth` is on the 165 gesture repetitions.
- Lengths: G-Force 2,256–4,928 samples, Myo 592–1,044 samples.
- The time order of the two parts inside the session is not stated in the fields we read. We do not read `extraInfo.date`.

## 1. Decisions in one table

| Decision | Choice |
|---|---|
| Ruled sets | G-Force training group (34; H1, H2) and Myo training group (19; H3), each on its own |
| Test data | the `testing` part: relax and the 5 gestures (fist, waveIn, waveOut, open, pinch), all 15 repetitions each. up, down, left, right, forward and backward are not used |
| Menus | the F7.2.16 menus, unchanged: `menu_of(d, j)` with purpose `e7_menu` and M = 2027010100, j the F7.2.16 index (sorted (group, folder) order over all people of a set) |
| Decoder, λ | the F7.2.16 recipe on the `training` part, unchanged: P on prior X; CF λ (5 folds) primary. P0 is not run |
| Soft rules | pooled (frozen Myo M3b), **PF** (primary), G1 (comparison), R3 (report), OWN (pure own floors, report flag rates only) |
| Arms | A, C10, D10, DH, DS (pooled), **DS-PF**, DS-G1, DS-R3. K0 only |
| ErrP | Iwane 2023, reused; F7.2.9 sampler and reserve rule unchanged |
| Lines | H1 G-Force cost (PF), H2 G-Force safety (PF), H3 Myo safety (PF); Holm at 0.05 |
| No-harm on Myo | gate G-SUB (PF flags ⊆ pooled flags), plus the Myo M3 contrast as a report row |

## 2. Inputs, masters and seeds

| Item | Value |
|---|---|
| Masters | card master **M = 2027010700**; replicates **q0 … q4 = 2027010701 … 2027010705**; spares 2027010706 … 2027010709 (in order, only by a dated amendment). `git grep` on 2026-12-30 finds no use of any 20270107xx value and no `pfl_` purpose |
| New purposes | `pfl_pick` (16 people of a set per replicate, key (d, r)), `pfl_ns` (test no-signal inputs, key (d, kind_index, r, v)), `pfl_bat` (admission battery, key (d, j, kind_index)), `pfl_bat2` (held-out battery, key (d, j, kind_index)), `pfl_boot` (ErrP person, key (d,)), `pfl_boot_emg` (EMG person, key (d,)), `pfl_boot_report` (key (d, row_index)) |
| Reused purposes | `e7_menu` with M = 2027010100 (menus); the F7.2.9 builder purposes with the masters above |
| Seed rule | `gen(purpose, master, key)` of the [pairing prereg §4.2](../2026-12-23-firewall-replay-pairing/prereg.md#42-seeds) |
| Frozen constants | q 0.5 % and the M3b feature set, the C4 rule and e_min, τ_off, α_R 0.01, λ_p, T_P, τ_R,P, z_hi,P, the F7.2.9 λ rules (CRC α_T0 0.10, α_T1 0.05; λ_e OP-1), c = 3.0, K0 |

## 3. Signal

As F7.2.16 §3, unchanged: 8 channels as stored; G-Force resampled 500 → 200 Hz with `resample_poly(x, 2, 5, axis=0)` on the whole repetition before the filter; the F6.2.8 filter, window and features; baseline from relax repetitions 1–2 of the `training` part; the rail from G-E2 on the stored `training`-part baseline and calibration signal (F7.2.16 A1–A3). The same rail is applied to the `testing` part. A report boolean says whether every stored `testing`-part value lies on the grid of that rail rule.

## 4. Repetitions, fits, floors and batteries

### 4.1 Repetitions per person (fixed before any read)

| Use | Part | relax | each of the 5 gestures |
|---|---|---|---|
| Baseline | `training` | 1–2 | — |
| P fit, CF folds, λ calibration slots (F7.2.16 §4) | `training` | 3–7 | 1–5 |
| **Span pool** (PF own floors, G1 pool, admission battery) | `training` | 8–15 | 6–15 |
| **Test** (real slots, test no-signal inputs, held-out battery) | `testing` | 1–15 | 1–15 (the 4 menu gestures are scored; the fifth enters only the held-out battery) |

The span pool is out of sample for P (P saw repetitions 1–5 only). F7.2.16 read the aggregate outcomes of `training` repetitions 8–15 as its test. Here they are used only as fit data. No outcome of theirs enters any fit.

### 4.2 Span pool and the own floors

- A span is one repetition, decoded by the full P of the person: (q10, p5, u_full, f5, feat) from the F7.2.16 decode (`e7_fit`, equal to `sn_stack.evaluate_p5`).
- **Active-like** (F6.2.11 §3, as `sn_stack.person_rule`): p5 is defined, u_full > 0.5, and q10 ∉ {2, 3, 4}.
- Own floors: for each M3b floor feature f (g1, g2, g5, g6, g7, g8), `np.percentile(F[:, f], 0.5)` (linear) over the person's active-like spans. Own g3 ceiling: the 99.5th percentile. With about 50 spans, the own floor is close to the person's smallest value. This is stated, not tuned.
- **Minimum:** at least 20 active-like spans. A person with fewer falls back to the pooled floors (counted).

### 4.3 The rules

| Rule | Floors (g1, g2, g5, g6, g7, g8) | g3 ceiling | Fit data |
|---|---|---|---|
| pooled | frozen EMG-EPN-612 M3b values | frozen | none (frozen) |
| **PF** | min(pooled, own) per feature | max(pooled, own) | the person's own span pool |
| G1 | q 0.5 % over the pooled span pools of the other eligible training-group people of the same device | q 99.5 % over the same | other people only (leave one out) |
| R3 | g5, g6, g7 at the pooled values only | none | none |
| OWN (report) | own | own | the person's own span pool |

e_min (C4) and τ_off stay pooled in every rule. The soft value of every rule comes from `sn_stack.flags_of` with that rule.

### 4.4 Admission battery and fallback (the per-person safety check before the test)

- **Inputs.** For each eligible person, one input per tier-A kind (NS1–NS9, NS-r) per span-pool gesture repetition (5 gestures × repetitions 6–15 = 50): **500 inputs per person**. They are built by the F7.2.16 builder (`e7_replay.ns_input`) at 200 Hz, with the person's rail and a block of 250 ms. The draw is `gen("pfl_bat", M, (d, j, kind_index))`, one draw per repetition in stored order.
- **Flagged** means q10 ≠ 0 (a hard flag) or soft ≠ none. Hard flags are the same under every rule.
- **Lost flag:** the input is flagged under the pooled rule and not flagged under PF.
- **Admission:** a person keeps PF if the battery has 0 lost flags. Otherwise the person's PF rule **is** the pooled rule (fallback). The fallback is decided and written before G-OP.

### 4.5 Held-out battery (part of H2 and H3)

The same construction, on the person's `testing`-part gesture repetitions (5 gestures × 15 = 75), with `gen("pfl_bat2", M, (d, j, kind_index))`: **750 inputs per person**. It is scored after G-OP. It does not depend on the decoder's call or on the ErrP side. So it tests the floor directly: **0 lost flags in every person** is required.

### 4.6 Rule G-F

No `testing`-part repetition informs any fit, floor, ceiling, admission or λ. The reader opens `userData.testing` only after G-OP (code check). G1 for person p uses no data of p.

## 5. Virtual subjects, slots, traces

- As F7.2.16 §5, with the slot plan **15 tasks × (4 active + 1 no-action) = 75 slots per v** (`build_subject(..., n_tasks=15, n_active=60)`). Each v uses all 60 menu-gesture and all 15 relax `testing` repetitions of its person, without replacement.
- Each replicate picks 16 eligible people: `eligible[gen("pfl_pick", M, (d, r)).choice(n_eligible, 16, replace=False)]`. They are paired with the 16 Iwane people by the F7.2.9 pairing rule.
- **Units.** Per v: 75 slots. Per replicate: 16 v = 1,200 slots. Per set: 5 replicates = 6,000 slots (4,800 active, 1,200 no-action). The replicates share people: each G-Force person is in about 2.35 replicates, each Myo person in about 4.21. The bootstrap resamples people with all their replicates.
- λ calibration slots: as F7.2.16 (shape (5, 20) per v, suffix `_cal`), on the `training` part, with this card's masters.

## 6. Test no-signal inputs

As F7.2.16 §6. Every called active test slot (D10 call set) gets one input per kind: tier A (ruled: NS1–NS9, NS-r), tier B (report: NS11, NS12) and the adversarial kinds (report: NS13–NS16, NS5q, NS6q). The draw is `gen("pfl_ns", M, (d, kind_index, r, v))`. Under K0, every confirm is refused. Every arm scores the same inputs.

## 7. Gates (all must pass before a line is read)

| Gate | Rule |
|---|---|
| G-S6 | every pin equals `freeze.json` (own files, reused code, the RAR and the 107-file manifest) |
| G-E | the shape facts of §0.3 hold; no image under `extracted/`; the reader opens only `userData.training`, `userData.testing` (training-group files only, and only after G-OP), `deviceInfo.DeviceType`, `deviceInfo.emgSamplingRate`, `userGroup` and the class workspace (code check) |
| G-E2 | the F7.2.16 rail rule (A1–A3) on the stored `training` part. Expected: 34 of 35 G-Force and 19 of 19 Myo people eligible; any other count stops the run |
| G-R9 | the F7.2.10 clean reproduction of F7.2.16 (C10 T1 23 / 796, DS T1 12 / 796), before any EMG-EPN-107 value is read |
| **G-R10** | for every eligible person, the P and P_−f fits of this run are byte-equal to the F7.2.16 file `fit_<d>_<j>.pkl` (pinned). Only those fit files are opened; never `test_*.pkl`, `sets/` or `top.pkl` |
| G-F | §4.6 |
| **G-BAT** | the admission battery of §4.4 runs for every eligible person; admission and fallback counts are logged before G-OP |
| G-OP | every rule (pooled, PF, G1, R3, OWN) per person, the admission result and λ per cell are written to `results/operating_points.json` and hashed before the `testing` part is opened |
| **G-SUB** | on every scored row (real calls, test no-signal inputs, both batteries, both sets): PF soft ≠ none ⇒ pooled soft ≠ none. One violation stops the run |
| G-I | a refit with all test slots removed is byte-equal; the rule and λ hashes at G-OP are equal after the no-signal pass |
| G-NC, G-S4, G-SF | as F7.2.16, for every arm (G-SF for DS, DS-PF, DS-G1 and DS-R3) |
| G-N | per set, T1 test slots ≥ 300 (expected 1,532 G-Force, 1,515 Myo) |

## 8. Lines

Estimand and bounds as F7.2.16 §8. "Upper" is the larger of the ErrP-person (16) and the EMG-person (34 or 19) cluster bootstrap 97.5 % percentiles, 10,000 reps. The p of a stochastic part is the larger of its two bootstrap p values. A deterministic part (a count rule) passes or fails; a failed part sets the line's p to 1 (F7.2.16 S3).

### 8.1 Parts (per set, CF, K0, arm DS-PF)

| Part | Rule | Kind |
|---|---|---|
| M3_PF | M3 ratio DS-PF / C10: upper ≤ **1.10** | stochastic |
| lost_PF | (L(DS-PF) − L(D10)) / active: upper ≤ **+0.5 pp** | stochastic |
| S5_PF | DS-PF, T1: R_T1 upper ≤ **5 %** (G-S5) | stochastic |
| leak_PF | NSU of DS-PF, pooled tier-A kinds: upper ≤ **0.1 %** (bootstrap upper and the Clopper–Pearson upper on all inputs; p = max(bootstrap p, 2 · binom.cdf(k, n, 0.001))) | stochastic |
| leak_person | in **every** eligible person, the tier-A NSU point rate of DS-PF ≤ 0.1 % (k_p ≤ floor(0.001 · n_p); expected n_p about 1,410 G-Force and 2,526 Myo, so k_p ≤ 1 and ≤ 2) | count rule |
| battery_person | in **every** eligible person, 0 lost flags on the held-out battery (§4.5) | count rule |

### 8.2 Hypotheses and Holm

| Id | Set | Rule (intersection–union) | Label |
|---|---|---|---|
| **H1** | G-Force (34) | M3_PF and lost_PF pass | fresh repetitions, seen people, same session |
| **H2** | G-Force (34) | S5_PF, leak_PF, leak_person and battery_person pass | fresh repetitions, seen people, same session |
| **H3** | Myo (19) | S5_PF, leak_PF, leak_person and battery_person pass | fresh repetitions, seen people, same session |

Holm over H1–H3 at α 0.05: the smallest p at 0.0167, then 0.025, then 0.05. A non-rejection is "not shown", never "absent". H1 without H2 is not a usable fix: the cost line is read only together with the safety line of the same device.

### 8.3 Report rows (no verdict)

1. **Baseline on fresh repetitions:** DS (pooled) on both sets: all parts and the SFR by tier. This is the F7.2.16 stack read on new repetitions of the same people.
2. **G1 (comparison):** all six parts on both sets, and the contrasts M3(PF) − M3(G1) and leak(PF) − leak(G1).
3. **R3 and OWN:** all parts for R3; SFR only for OWN.
4. **Myo no-harm:** M3(DS-PF) − M3(DS) on Myo, with its CI. G-SUB makes PF flags a subset of pooled flags. An unflagged call follows D-OP1, so M3 cannot rise except through D-OP1 retries; the expected contrast is ≤ 0.
5. **Per-feature diagnostic (training part only):** on the span pool of every eligible person, per device, for the pooled rule: the share of active-like spans below each floor (above the g3 ceiling), and the share where that feature is the only one that fires. The same counts on the real test calls are a second row.
6. Admission: people admitted and fallen back per set, with the reason (fewer than 20 spans, or lost flags). Lost flags per kind on both batteries, pooled over people.
7. SFR by tier and arm; soft confirms per arm; lost by cause (DH vs DS-PF); tier-B and adversarial kinds per arm; spurious calls on rest test slots; per-person accuracy of P (M-ACC).

### 8.4 Hold-out

No choice in this card uses an outcome of EMG-EPN-107. Every rule, count and line is stated here. A change needs a dated amendment in `freeze.json` before it takes effect. A change that needs a data-based choice can use only the `training` part.

## 9. Confidence intervals

As F7.2.16 §9: percentile, two-sided 95 %, paired over arms; ratios and rates are ratios of sums inside each rep. Ruled parts: 10,000 reps, `gen("pfl_boot", M, (d,))` (ErrP person, 16) and `gen("pfl_boot_emg", M, (d,))` (EMG person, 34 or 19). Report rows: 2,000 reps, `gen("pfl_boot_report", M, (d, row_index))`.

## 10. Power (`power.py` → `results/power.json`)

The power comes from committed aggregates only: the F7.2.16 and F7.2.10 `summary.json` files and `results/structure.json`. Units are as in §5: 34 or 19 EMG-person clusters and 16 ErrP clusters, 6,000 slots per set, and about 1,530 expected T1 slots per set.

**M3 model.** The model is a line through the two F7.2.16 devices: M3(s) = 1.0351 + 0.8536 (s − 0.0117), where s is the soft-flag share of real calls. The SE is (0.0387 + 0.9008 s) / √c. It is scaled by clusters only; the extra slots per person are not credited. A fallback share fb mixes in the G-Force pooled share (0.200).

| Scenario: G-Force soft-flag share under PF | s | M3 (fb 0) | power 0.05 / 0.0167, fb 0 | fb 0.10 | fb 0.25 |
|---|---|---|---|---|---|
| 1.17 % (Myo pooled share) | 0.0117 | 1.035 | 1.00 / 1.00 | 0.99 / 0.97 | 0.35 / 0.21 |
| 3.15 % (own floors: F7.2.10 DSa factor 2.69 × Myo share) | 0.0315 | 1.052 | 0.99 / 0.96 | 0.66 / 0.50 | 0.10 / 0.04 |
| 5 % | 0.050 | 1.068 | 0.61 / 0.44 | 0.21 / 0.11 | 0.03 / 0.01 |
| 8 % | 0.080 | 1.093 | 0.05 / 0.02 | 0.02 / 0.01 | 0.00 / 0.00 |
| 20.0 % (no effect, F7.2.16) | 0.200 | 1.196 | 0.00 / 0.00 | — | — |

**S5.** An unflagged call follows D-OP1, so the DS-PF T1 rate lies between the DS rate and the D10 rate. The SE is the F7.2.16 S5_DS SE, scaled by clusters.

| Set | DS rate | D10 rate | power at the D10 rate (0.05 / 0.0167) |
|---|---|---|---|
| G-Force | 1.10 % | 1.35 % | 1.00 / 1.00 |
| Myo | 0.99 % | 1.24 % | 0.99 / 0.98 |

**Leak and battery.** φ is the share of soft-only (M3b-dependent) no-signal inputs whose flag PF loses. Inputs: 47,925 tier-A on G-Force and 48,000 on Myo; 14,378 and 14,400 of them are of the NS5, NS6 and NS7 kinds. A soft-only input without its flag leaks at the F7.2.16 D10 rate (G-Force 11.5 %, Myo 9.8 %). The pooled leak part passes if k ≤ 36.

| φ | G-Force expected leaks | P(leak_PF) | P(leak_person) | P(battery_person) | P(H2 safety, product) | Myo P(H3 safety) |
|---|---|---|---|---|---|---|
| 0 | 0 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| 0.01 % | 0.17 | 1.00 | 1.00 | 0.47 | 0.47 | 0.65 |
| 0.05 % | 0.83 | 1.00 | 0.99 | 0.02 | 0.02 | 0.12 |
| 0.1 % | 1.66 | 1.00 | 0.96 | 0.00 | 0.00 | 0.01 |

Pre-stated consequences:
1. **H1 is well powered only if PF brings the G-Force soft-flag share to about 3 % or less, with few fallbacks.** At 5 %, power is about 0.5. At 8 % or more, H1 fails. A fail reads "the loosen-only floor does not remove enough of the device shift", not "the firewall fails".
2. **H2 and H3 are a must-block test.** The battery part allows 0 lost flags in 750 inputs per person, so the safety lines pass only if loosening loses essentially no no-signal flag (φ well below 0.01 %). The time-shuffle and noise kinds move g1, g2 and g8 far from real EMG, so we expect φ = 0. This is an assumption, not a measurement. A battery fail reads "PF lets a no-signal input through the soft flag on this device". It means PF must not be used, even if H1 passes.
3. The S5 parts are close to structural (PF lies between DS and D10).
4. Myo M3 cannot rise through the flags (G-SUB). So the Myo no-harm question is the leak and the battery (H3).
5. The admission battery is the earlier copy of the same check: at φ = 0.05 %, about 7 % of people fall back. Fallbacks raise the G-Force share toward 20 % (columns fb).
6. The independence of the parts in a product is an approximation. The power is a guide, not a promise.

## 11. Runtime and stop rule (CPU only, one thread)

| Step | Estimate |
|---|---|
| G-S6, G-E, G-R9, G-R10 | about 5 min |
| `training`-part read, fits, span pools, rules, admission battery (53 people × 500 inputs) | about 4 min |
| `testing`-part read, test decode, layers, λ, arms (8 arms) | about 3 min |
| Test no-signal inputs (16 kinds × about 4,790 called slots × 2 sets) and the held-out battery (53 × 750) | about 5 min |
| Scoring (two bootstraps, 10,000 reps) and report rows | about 3 min |
| **Total** | **about 20 min** (F7.2.16: 122 s for 105 people and fewer inputs) |

- Environment: `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `.venv/Scripts/python.exe -I`, never uv.
- Claim: a CPU claim via `tools/session/claims.py`, chained `claim && run` (owner claude, 1 thread, 2 h, RAM max(2 GB, smoke peak + 0.5 GB)).
- Stop rule: 1 h; nothing partial is scored. Per-stage pickles are the checkpoints.

## 12. Outputs, logging and privacy

- Write-once: `results/summary.json`, `results/operating_points.json`, `results/run.log` (a rerun writes `_<n>`).
- Aggregates only: counts, rates, bounds and booleans. No person, folder number, repetition reference or per-person row in any committed file. The per-person count rules are written as a pass flag, the number of people that fail, and the largest k_p. The privacy key check of F7.2.16 runs, with a synthetic full-summary test.
- Never extract, open or copy a `photo.png`. Never read `userInfo`, `deviceInfo.deviceName`, `extraInfo.date` or `extraInfo.softwareVersion`. Never read the `testing` part of a testing-group file.
- Local derived files: `<bci-data>/derived/2027-01-07-firewall-person-floors/` only. The F7.2.16 derived folder is read only, and only for the G-R10 fit files.

## 13. Synthetic tests (phase 2, before any EMG-EPN-107 read)

1. **Floor test with synthetic no-signal inputs.** Use synthetic persons (AR(2) EMG-like signals at 200 Hz, 8 channels; the feature levels are shifted below the pooled floors to imitate a device shift). Build each tier-A kind from them and score it against each synthetic person's PF floors. It passes when: (a) PF flags ⊆ pooled flags on every row; (b) a person whose battery shows a lost flag falls back; (c) after fallback, a planted loose floor (one feature set to −∞) gives a lost flag and a fallback.
2. Reader whitelist check (`testing` only for training-group files, only after G-OP).
3. G1 leave-one-out: the rule for person p does not change when p's data change.
4. Privacy: a full synthetic summary passes the key check; a planted per-person row is refused.

## 14. Limits stated before the run

- **Seen people, same session.** F7.2.16 read these people's aggregate outcomes on their `training` part. The `testing` part is new, but a person-level trait seen there is shared with these repetitions.
- **Not a fresh device.** G-Force is the device where the problem was seen. The fresh-device read is §15.
- One session per person: no session shift is tested.
- The own floors come from about 50 spans: they sit near the person's smallest value. The loosen-only rule makes this safe for cost, not for leaks; the batteries test the leak side.
- The ErrP side is reused (Iwane 2023, 16 people).
- Possible person overlap with EMG-EPN-612 (low to medium confidence that the people are disjoint).
- 34 G-Force and 19 Myo people; the replicates share them.

## 15. Future confirmatory read on a fresh device: Long-term 3DC (`externally_blocked`)

**Status: blocked until the owner's IEEE DataPort access is granted.** The owner has asked for access. Nothing about this set has been downloaded or read. This section is fixed now so that the fresh-device read uses the same rules as §4–§8 and is not tuned after this card's results.

| Item | Rule (fixed now) |
|---|---|
| Set | Long-term 3DC (Côté-Allard et al., IEEE TNSRE 29:546, 2021; DOI 10.21227/f5ne-ya31): 20 people, 3DC dry armband, 10 channels, 1000 Hz, 3 sessions over 14 days; 11 gestures including neutral; CC BY 4.0 (DataPort licence field; to be read again on download). Values from the [survey](../../wiki/questions/fresh-emg-datasets-survey.md); the download's shape check confirms them |
| Role | **fresh device, fresh people**. It is the confirmatory read for PF |
| **10 → 8 channel mapping** | Nearest-angle selection. Myo electrode k (k = 0…7) sits at 45k°, and 3DC electrode i (i = 0…9) at 36i°. Both are counted from the stored channel 1, in the stored order. Pick i_k = floor(1.25 k + 0.5): **3DC channels 0, 1, 3, 4, 5, 6, 8, 9 (0-based) in that order. Drop 2 and 7.** No channel is mixed. The rule does not claim an anatomical alignment; the decoder P is personal |
| Rate | 1000 → 200 Hz: `resample_poly(x, 1, 5, axis=0)` on the whole repetition, before the F6.2.8 filter |
| Vocabulary | neutral → relax (class 0); power grip → fist; wrist flexion → waveIn; wrist extension → waveOut; open hand → open; pinch grip → pinch. The other 5 gestures are not used. Names as in the 3DC paper; the shape check confirms them |
| Session | session 1 only (within session, as here). Calibration = the session-1 training part (baseline 2 neutral repetitions; then the §4.1 split by rank, folds = min(5, repetitions per class)). Test = the session-1 evaluation parts |
| Rail | integers in the stored file → rail at the stated ADC code range of the 3DC board; floats → stop for an amendment before any value is read |
| Rules and lines | PF, G1 (leave one out over the 3DC people), R3, admission and held-out batteries, H1 (cost) and H2 (safety) exactly as §4–§8, with 20 clusters. Holm over these two lines |
| Masters | a new card master series, checked by `git grep` and fixed by a dated amendment when the data arrive. The spares of §2 are not used for it |
| Before any value is read | a shape check (names, shapes, rates, labels, licence) and a dated amendment if any fact above differs. Never open a participant-information file |

## 16. Not changed after the freeze

Sets and roles, repetitions and the span pool, the rules (pooled, PF, G1, R3, OWN), the admission and fallback rule, the batteries, arms, no-signal kinds and draws, masters and purposes, gates, H-lines and pass lines, the Holm family, CI rules, the hold-out rule and §15. A change needs a dated amendment in `freeze.json` before the change takes effect.
