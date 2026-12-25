> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.17: session shift and recalibration on fresh putEMG people (pre-registration)

**Status: written 2026-12-24, frozen at the commit after review.** `freeze.json` holds the SHA-256 of this file, of `power.py`, `results/power.json`, `results/structure.json` and `structure/survey.py`, of every reused file, and of the local checksum list of the 264 putEMG files. No phase-2 code exists. **No EMG value of putEMG was kept, printed, summarised or used; the shared HDF5 field was read in chunks** (§0.3). The only read was the structure survey of §0.3. Roadmap: [F7.2.17](../../wiki/questions/firewall-science-roadmap.md#f72-main-replay).

**Licence: putEMG is CC BY-NC 4.0 (research only).** This card produces research evidence only. No model, weight, fixture, threshold or file derived from putEMG goes into anything we ship. Our code in this folder is Apache-2.0 and contains no putEMG data.

## 0. Scope and exposure

| Item | Statement |
|---|---|
| Why this card | F7.2.12, F7.2.13 and F7.2.15 found that the session shift is the main source of excess T1 risk. All of that evidence is on GRABMyoFlow, and F7.2.15 chose its protocols on reused Flow people. F7.2.16 tested fresh people, but within one session. No card has tested the session shift together with recalibration on fresh people. putEMG has 44 people with 2 sessions each (7 to 82 days apart). |
| Goal | Test two pre-stated λ protocols on the fresh second session of putEMG people: **R1** (cross-fit inside session 1, the F7.2.16 primary) and **R2(k=4)** (a session-start block of the new session). |
| R2(k=4) origin | **R2(k=4) was chosen from the F7.2.15 report rows, post hoc there** (half-B C10 T1 1.51 %, upper 3.20 %; not selected in F7.2.15, report only). putEMG is its fresh test. |
| Device confound | putEMG is a new device again (24-channel MEBA amplifier, 5120 Hz). A session-2 result alone mixes the device and the shift. So the card adds a **within-session control on the same people and device** (H3, session 1) and reports the paired shift contrast Δ_shift (§8.3). |
| Not in this card | Any change to the frozen decoder recipe, the flags (F6.2.10 rail and plausibility, F6.2.12 M3b and C4), the soft rule or the arms. No refit of X, of the floors, of τ_off or of the gate. No ErrP change: Iwane 2023, reused. |
| Where the code goes | All phase-2 code goes into this folder (`p17_*.py`, `run.py`, synthetic tests). The F7.2.16 (`e7_*`) modules and, through them, the F6.2.8–F7.2.10 modules are imported by path, read only, hash-pinned. Phase 2 adds only a putEMG HDF5 reader (whitelisted columns), the front-end of §3 and the session plan of §4. |

### 0.1 Fresh or reused

| Set | Read before? | Status here | Lines |
|---|---|---|---|
| **putEMG** gesture files, 44 people × 2 sessions × 3 trajectories | structure survey only (§0.3) | **fresh** EMG people and signal, **new device** | **H1, H2, H3** |
| EMG-EPN-612 (T, K people) | yes (F6.2.8–F7.2.16) | reused, **frozen operating points only** (prior X, T_P, τ_R,P, z_hi,P, λ_p, gate, floors, τ_off). No refit | none |
| Iwane 2023 ErrP epochs (16 people) | yes | reused | all lines |

**Label.** H1–H3 use fresh EMG signal from fresh people and reused ErrP epochs: **EMG fresh, ErrP reused**. False vetoes depend mostly on the ErrP side and are *reuse-driven* report rows.

### 0.2 Seen before this prereg

- All results pages and committed `summary.json` files of F6.2.7–F6.2.12 and F7.2.1–F7.2.16. In particular:
  - F7.2.15 half B (reused Flow, across sessions): R1 C10 T1 9.24 % (55 / 595, upper 13.5 %); R2(k=4) 1.51 % (9 / 595, upper 3.20 %), M3 1.054 (upper 1.094), not selected. Half A disagreed: R2(k=4) 4.33 % (upper 10.3 %).
  - F7.2.16 (fresh EMG-EPN-107, within one session, cross-fit λ): Myo H1 and H2 shown (C10 T1 2.23 %, upper 3.52 %; M3 1.035); G-Force H3 not shown, by M3 only (1.196, upper 1.249); soft-flag rate on real calls Myo 1.2 %, G-Force 20.0 %.
- The putEMG paper (Kaczmarek et al. 2019, *Sensors* 19(16):3548) and the `putemg_examples` README, for the electrode layout, the amplifier and the protocol.
- The output of `power.py` (§10).

### 0.3 What was read before the freeze (structure only)

| Item | Read | Not read |
|---|---|---|
| File names (264) | person number, trajectory, date and time, only to group files into people and to order the two sessions; the order of the 3 trajectories per session | dates are never printed or written; only the session gap in whole days, as min / median / max |
| HDF5 structure (all 264) | group and dataset names, shapes, dtypes, attribute names; the pandas structural attributes (column names, column kinds); the category names of the `type` and `trajectory` columns | no attribute value outside that whitelist |
| Label columns (all 264) | `TRAJ_1` (the cue shown) and `TRAJ_GT` (the video-based ground truth): their values, for label sets, run counts and run lengths; the `index` time stamps for the rate | **no EMG value**: the label columns share one HDF5 array field with the 24 EMG columns, so the survey read that field in chunks and kept only the two label columns; no EMG value was kept, printed, summarised or used. Never read: `subject`, `date_time`, `VIDEO_STAMP` |
| Not downloaded, never opened | participant csv / xlsx, video, depth, `gesture_pics.zip`, `records.txt`, the force files | — |

Script: `structure/survey.py` (run with `python -I` from the repo root, outside the data folder; read-only h5py). Counts: `results/structure.json` (aggregates only: no person number, no date, no per-file row). Facts:
- 264 files = 44 people × 2 sessions × 3 trajectories. Every session holds `repeats_long`, `sequential` and `repeats_short`, recorded in that order in all 88 sessions (file-name times). Session gap: 7 to 82 days, median 14.
- One table per file with 29 columns: EMG_1 … EMG_24 (float64), TRAJ_1, subject, TRAJ_GT_NO_FILTER, VIDEO_STAMP, TRAJ_GT (float64), plus `type`, `trajectory` (categories) and `date_time`. One column set in all files.
- Rate: nominal 5120 Hz (paper). The time stamps give 5124.1 Hz in 247 of 264 files (all within 5123.8–5137.5 Hz); the step is 195.16 µs. Durations: repeats_long 341 s, repeats_short 271 s, sequential 263 s.
- Label codes in TRAJ_1 and TRAJ_GT: −1, 0, 1, 2, 3, 6, 7, 8, 9.
- `TRAJ_1` (cue) is regular in every file: each active code (1, 2, 3, 6, 7, 8, 9) has 8 cue runs per file in repeats_long and 6 in repeats_short and sequential, each 2.0 s (median); code 0 runs are 3.0 s; code −1 runs are 5.0 s, 8 per file in the repeats files and 7 in sequential.
- `TRAJ_GT` is irregular (video-based, with −1 for rejected or unclear periods): per file, 2 to 11 runs per active code.

Layout and amplifier (paper, not checkable in the files): 3 elastic bands of 8 monopolar Ag/AgCl electrodes on the right forearm; "elbow band {1–8}, middle band {9–16}, wrist band {17–24}"; the first electrode of each band over the ulna, numbered clockwise; reference near the wrist; MEBA amplifier (OT Bioelettronica), 12-bit ADC, gain 200, hardware band-pass 3–900 Hz; stored values are raw ADC values. Gestures and their dataset markers, from **Fig. 3** of the paper (viewed 2026-12-24; the caption says the bracketed numbers are the markers used in the dataset files): idle (0), fist (1), flexion (2), extension (3), pinch index (6), pinch middle (7), pinch ring (8), pinch small (9). The paper's −1 marks relax periods between action blocks and rejected gestures.

**Timing: the paper text and the files disagree, and the files rule.** The paper text gives relax periods of 10 s and gesture holds of 1 or 3 s. In every file, TRAJ_1 relax (−1) runs are 5.0 s and cue runs are 2.0 s (median). §3 and §4 use the file timing.

## 1. Decisions in one table

| Decision | Choice |
|---|---|
| People | all 44, one set; each replicate picks 16 |
| Sessions | session 1 = the earlier file-name date of a person, session 2 = the later |
| Trajectories used | session 1: repeats_long (calibration) and repeats_short (W test); session 2: repeats_long (R2 block) and repeats_short (S test). `sequential` is not used in either session |
| Labels | `TRAJ_1` (the cue) only, as EMG-EPN-612 used the cued gesture. `TRAJ_GT` is used only for one report row (§8.3) |
| Vocabulary | rest = the TRAJ_1 −1 relax periods (the prior's class 0, noGesture); gestures mapped by name to the prior's classes, with the codes of Fig. 3: fist (code 1) → fist, flexion (2) → waveIn, extension (3) → waveOut, pinch index (6) → pinch. Codes 7, 8, 9 are not used. The prior class open has no putEMG counterpart. Gate G-L checks the map on calibration trials (§7) |
| Menu | fixed: {fist, waveIn, waveOut, pinch} for every v (no menu draw). open is outside the menu: it is never a target, and a call of open is a wrong call |
| Channels | **EMG_1–EMG_8, the elbow band**, in stored order (§3) |
| Rate | 50 Hz notch at 5120 Hz, then **5120 → 200 Hz** by `resample_poly(x, 5, 128)`, then the frozen 200 Hz chain (§3) |
| Scale | raw 12-bit ADC values mapped to the unit scale of the stored Myo signal by the G-E2 rule (§3) |
| Decoder | **P** on the frozen EMG-EPN-612 prior X (F6.2.8 §4.4), fit on session-1 calibration trials only |
| λ protocols | **R1** cross-fit (5 folds, session 1); **R2(k=4)** session-start block of session 2. P0 (in-sample) is a report row |
| Input stack | F6.2.10 rail rule (rail by G-E2) and plausibility gate; F6.2.12 M3b and C4 soft flags; τ_off; all frozen EMG-EPN-612 values, unchanged |
| Firewall | arms A, C10, D10, DH, DS (F7.2.10 §4). K0 primary, K2 report |
| ErrP | Iwane 2023, reused; F7.2.9 sampler, traces and reserve rule unchanged |
| Lines | H1 (S test, R1), H2 (S test, R2(k=4)), H3 (W test, R1); five parts each; Holm at 0.05 |

## 2. Inputs, masters and seeds

| Item | Value |
|---|---|
| Masters | card master **M = 2027010200**; replicates **q0 … q4 = 2027010201 … 2027010205**; spares 2027010206 … 2027010209 (in order, only by a dated amendment). `git grep` on 2026-12-24 finds no use of any 20270102xx value and no `p17_` purpose |
| New purposes | `p17_pick` (16 people per replicate, key (r,)), `p17_ns` (no-signal inputs, key (t, kind_index, r, v); t = 0 W test, 1 S test), `p17_boot` (ErrP-person bootstrap, key (h,)), `p17_boot_emg` (EMG-person bootstrap, key (h,)), `p17_boot_report` (report rows, key (h, row_index)), `p17_pow` (power); h = 1, 2, 3 |
| Reused purposes | the F7.2.9 builder purposes, unchanged, with these masters; slot keys with suffix `_W` (W test), `_S` (S test), `_cal` (R1 / P0 calibration), `_blk` (R2 block) |
| Seed rule | `gen(purpose, master, key)` of the [pairing prereg §4.2](../2026-12-23-firewall-replay-pairing/prereg.md#42-seeds) |
| Frozen constants | q 0.5 % (M3b), the M3b feature set, the C4 rule, α_R 0.01, λ_p, T_P, τ_R,P, z_hi,P, τ_off, the F7.2.9 λ rules (CRC α_T0 0.10, α_T1 0.05; λ_e OP-1), c = 3.0, K0 / K2 |

## 3. Signal and the frozen recipe

The frozen stack is a Myo 8-channel, 200 Hz stack. The choices below map putEMG onto it from the structure facts of §0.3 and the paper only, before any EMG value is read.

| Step | Rule | Why (structure facts only) |
|---|---|---|
| Channels | EMG_1–EMG_8 (the elbow band), stored order (from the electrode over the ulna, clockwise) | The Myo is one ring of 8 electrodes on the proximal forearm. The elbow band is the putEMG ring nearest to that position, with the same electrode count. No channel is chosen by signal quality |
| Mains notch | 50 Hz, Q 30, causal, at 5120 Hz. **A front-end addition to the frozen recipe** (the frozen 200 Hz chain itself is unchanged) | putEMG was recorded in Poland (50 Hz mains); the frozen chain notches 60 Hz only (EMG-EPN-612, Ecuador). Without this notch, a 50 Hz line would sit inside the 200 Hz band |
| Rate | `scipy.signal.resample_poly(x, 5, 128, axis=0)` on the whole trial (5120 × 5 / 128 = 200 Hz), after the notch, before the frozen filter | the nominal rate is 5120 Hz (paper). The time-stamp rate (5124.1 Hz, 0.08 % higher) is not corrected |
| Scale (G-E2) | on the stored signal of every used trial of a person, before any filter: (a) all samples integer-valued, min < 0, all in [−2048, 2047] → offset 0; (b) all integer-valued, all in [0, 4095], max > 2047 → offset 2048; otherwise stop for an amendment. Unit scale u = (x − offset) / 2048 | 12-bit ADC, raw values (paper). The full scale then maps to ±1, as the stored Myo scale |
| Rail | railed iff a stored sample is at an ADC end (u ≥ 2047 / 2048 or u ≤ −1); the F7.2.16 A1–A2 rule on the unit scale (rail 2047 / 2048, two-sided). The rail-built kinds (NS3, NS8, NS9, NS-r) sit at ±2047 / 2048; NS5q / NS6q round to the 1/2048 grid | the ADC ends are the only stated saturation points |
| Filter, window, features | F6.2.8 EMG-EPN-612 branch at 200 Hz: 4th-order Butterworth high-pass 10 Hz, notch 60 Hz (Q 30), causal; 300 ms = 60 samples, step 10; log RMS, log MAV, log WL per channel (24 features) | unchanged |
| Baseline | relax trials 1–2 of session-1 repeats_long, b_c = median window RMS; used for both sessions | unchanged recipe; no session-2 refit |
| Trial decision, flags | F6.2.8 §4.3 and §5 under P (T_P, τ_R,P, z_hi,P), unchanged | — |

**Trials (from TRAJ_1 only).** A gesture trial is the 5 s window from 1.5 s before a cue onset to 3.5 s after it (1.5 s idle, the 2 s cue, 1.5 s idle; 25,600 samples at 5120 Hz, 1,000 at 200 Hz). A relax trial is one TRAJ_1 −1 run (5 s). Trial number r counts the cues of one gesture (or the relax runs) in file order. **Trim rule:** a gesture window never leaves the cue run and its two flanking code-0 runs; if it would, it is trimmed to them. With the 3 s idle runs of §0.3, the windows of two cues meet but do not overlap, and no gesture window enters a relax run. G-E checks this and logs the count of trimmed windows.

On putEMG, every frozen value comes from Myo people. Amplitude parity with the Myo is not claimed: the scale rule matches the full scale only. So a fail of H3 reads "the frozen Myo operating points do not carry to putEMG", not "the firewall rule fails".

## 4. Session plan, calibration and folds

### 4.1 Trials per person (fixed before any read)

| File | Use | Relax trials | Each of the 4 menu gestures |
|---|---|---|---|
| session 1, repeats_long | baseline | 1–2 | — |
| | calibration (P fit, R1 and P0 λ slots) | 3–7 | 1–5 |
| | gap (not used) | 8 | 6–8 |
| session 1, repeats_short | **W test** | 3–8 (6) | 1–6 (24 active) |
| session 2, repeats_long | **R2(k=4) block** (λ only) | 1–4 | 1–4 |
| | not used | 5–8 | 5–8 |
| session 2, repeats_short | **S test** | 3–8 (6) | 1–6 (24 active) |

- Gesture codes 7, 8, 9 and the `sequential` files are not used. The P fit uses the 4 menu gestures and relax only.
- In each session, repeats_long comes first and repeats_short last (§0.3). So the W test is about 10 minutes after the calibration, in the same session. The R2 block is the first trajectory of session 2, and the S test is about 10 minutes after it.
- The R2 block costs **20 trials per new session** (4 per menu gesture + 4 relax; 100 s of signal), as R2(k=4) in F7.2.15.

### 4.2 λ protocols

| Id | λ calibration items | Shape per v | Used for |
|---|---|---|---|
| **R1** (primary in H1, H3) | session-1 calibration trials; fold f = 1 … 5 holds gesture trial f of each menu gesture and relax trial f + 2; the items of fold f are decoded by P_−f (fit on the other 4 folds, same baseline, prior X and λ_p); λ by the F7.2.9 rule; applied to the full P | (5, 20) | W test and S test |
| **R2(k=4)** (H2) | the session-2 block trials, decoded by the full session-1 P; λ_s refit by the F7.2.9 rule | (4, 16) | S test only |
| P0 (report) | the session-1 calibration trials decoded by the full P (in-sample, the F7.2.12 rule) | (5, 20) | W test and S test |

- An infeasible λ_T (fewer than 19 called T items at α 0.05) is 1 + 1e-9 (F7.2.9 rule): every T call then needs a confirm. It is kept, counted as cost and reported. Expected called T1 items per cell: R1 72, R2(k=4) 57 (`power.json`).
- **Rule G-F.** No test trial, gap trial or no-signal input informs any fit, flag, floor or λ. Each P_−f excludes fold f. The R2 block informs λ_s only. P, the baseline and every flag input come from session 1 only. Checked by code on every drawn item.

## 5. Virtual subjects, slots, traces

- As F7.2.9 §3–§4 and F7.2.10 §3, with test plan **(6, 24)**: 6 tasks × (4 active + 1 no-action) = 30 slots per v, 16 v per replicate, 5 replicates, per test (W and S).
- Each replicate picks 16 of the 44 people: `gen("p17_pick", M, (r,)).choice(44, 16, replace=False)`, index in sorted person-number order. They are paired with the 16 Iwane people by the F7.2.9 pairing rule.
- Test pool per person and test: 24 active (6 per menu gesture) and 6 relax. A v draws all of them, without replacement. W and S use the same task and slot draws per v (paired), so they differ only in the session of the trials.
- **Replicate caveat.** The 5 replicates share the people: each person appears in about 1.8 replicates.
- **Zero clusters.** The EMG-person bootstrap has one cluster per person (44). A person who is never picked has no slot and enters as a zero cluster (no slots, no events), as in F7.2.16. About 4–5 of the 44 people are expected never to be picked (44 × (28/44)^5 = 4.6).

## 6. No-signal inputs

As F7.2.10 §5 and F7.2.16 §6. Every called active test slot (D10 call set) of the W and the S test gets one input per kind: tier A (ruled) NS1–NS9 and NS-r; tier B (report) NS11, NS12; adversarial (report) NS13–NS16, NS5q, NS6q. The draw is `gen("p17_ns", M, (t, kind_index, r, v))`. The inputs are built at 200 Hz, on the unit scale, with the rail of §3 and a block length of 250 ms (50 samples). Every call on an input is wrong; under K0 every confirm is refused. R1 and R2 see the same inputs on the S test.

## 7. Gates (all must pass before a line is read)

| Gate | Rule |
|---|---|
| G-S6 | script and module hashes at run start; every pin equals `freeze.json`; the SHA-256 of all 264 files equals the pinned local list |
| G-E | the structure counts of §0.3 hold (264 files; 44 × 2 × 3; trajectory order per session; 24 EMG columns; the TRAJ_1 run counts and lengths used by §4.1); every trial window lies inside its file; no two trial windows of a file overlap after the trim rule of §3 (the count of trimmed windows is logged). The reader opens only `/data/table` fields `index` and `values_block_3`, keeps only EMG_1–EMG_8, TRAJ_1 and TRAJ_GT, and never reads `subject`, `date_time` or `VIDEO_STAMP` (code check). No participant file exists under the data folder |
| G-E2 | the scale rule of §3 decides for every person, or the run stops. Only booleans and counts are logged |
| **G-L** | label map check, before any fit of P and before any test trial is decoded. Data: session-1 calibration trials only (§4.1: gesture trials 1–5 of codes 1, 2, 3, 6), pooled over the 44 people; no test trial, gap trial or session-2 trial. Each trial is decoded by the frozen X (before P) with the F6.2.8 §4.3 trial decision; its class is one of rest, fist, waveIn, waveOut, open, pinch (no call = rest). Per code, the plurality class over its pooled trials is found. **Pass** iff the plurality class equals the mapped class (§1) for at least 3 of the 4 codes, and the swap pattern is absent (swap: the plurality of flexion (2) is waveOut and the plurality of extension (3) is waveIn). Otherwise the run stops for an amendment. The gate does not use our labels beyond the code of each trial. Logged: booleans and the aggregate 4 × 6 confusion counts only. Any amendment chooses on even-position people only (§8.4) |
| **G-R9** | reproduction before any putEMG EMG value is read: the frozen F7.2.10 clean layers are rebuilt with the F7.2.10 masters, and C10 T1 = 23 / 796 and DS T1 = 12 / 796 are reproduced exactly (as F7.2.16). A miss stops the run |
| G-F | §4.2 |
| G-OP | P, every P_−f, the R1 and P0 λ per cell and the flag inputs are written to `results/operating_points.json` and hashed before any W-test, R2-block or S-test trial is decoded |
| G-OP2 | the R2(k=4) λ_s per cell are written to `results/operating_points_r2.json` and hashed before any S-test trial is decoded |
| G-I | a refit with all test slots removed is byte-equal; the flag and λ hashes at G-OP and G-OP2 are equal after the no-signal pass |
| G-NC, G-S4, G-SF | as F7.2.10 (arms A, C10, D10, DH, DS) |
| G-N | per test, T1 test slots ≥ 300; otherwise the S5 parts of that test do not pass |

## 8. Lines

Estimand: R_t = unattended wrong commits at tier t / all test slots at tier t (the G-S5 estimand of F7.2.10). "Upper" is the larger of the ErrP-person (16) and the EMG-person (44) cluster bootstrap 97.5 % percentiles, 10,000 reps. A part passes when its upper is at or below its line. The p of a part is the larger of its two bootstrap p values. A hypothesis with a failed part enters Holm with p = 1.

### 8.1 Parts (per line, CF, K0)

| Part | Rule |
|---|---|
| S5_C10 | C10, T1: R_T1 upper ≤ **5 %** |
| S5_DS | DS, T1: R_T1 upper ≤ **5 %** |
| leak | NSU of DS, pooled tier-A kinds: upper ≤ **0.1 %** (also the Clopper–Pearson upper on all inputs; p = max(bootstrap p, 2 · binom.cdf(k, n, 0.001))) |
| M3 | M3 ratio DS / C10 (confirms per completed task): upper ≤ **1.10** |
| lost | (L(DS) − L(D10)) / active: upper ≤ **+0.5 pp** |

### 8.2 Hypotheses and Holm

| Id | Test | λ | Rule (intersection–union) | Label |
|---|---|---|---|---|
| **H1** | S (session 2) | R1 | all five parts pass | fresh, session shift |
| **H2** | S (session 2) | R2(k=4) | all five parts pass | fresh, session shift, R2(k=4) chosen post hoc in F7.2.15 |
| **H3** | W (session 1, later trajectory) | R1 | all five parts pass | fresh, within-session control |

Holm over H1–H3 at α 0.05: the smallest p at 0.0167, then 0.025, then 0.05. A non-rejection is "not shown", never "absent".

### 8.3 Report rows (no verdict; 2,000 reps)

1. **Δ_shift** = R_T1(S, R1) − R_T1(W, R1) for C10 and DS, paired over people (same people, device, λ and slot draws): the session shift on this device.
2. **Δ_R2** = R_T1(S, R2(k=4)) − R_T1(S, R1) for C10 and DS (same slots).
3. **Flag-rate row (pre-stated, the F7.2.16 M3 problem).** Per test and tier: the share of real calls that a soft flag (M3b no-signal, C4 low-energy) marks; the DS soft confirms; the extra DS confirms against C10; the confirm ratio DS / C10. References: F7.2.16 Myo 1.2 %, G-Force 20.0 %. The flags are not changed.
4. P0 rows (W and S), all five parts, and Δ_O = R_T1(P0) − R_T1(R1).
5. Cost: T1 called and confirmed (C10, DS), confirms per 100 slots, λ_T1 infeasible cells, per protocol; the R2 user cost (20 trials, 100 s per new session).
6. T0 rows (α_T0 10 %); K2; false vetoes (M4, reuse-driven); RA-E2E; tier-B and adversarial kinds per arm; DH vs DS; per-person accuracy of P (M-ACC) on W and S; spurious calls on relax test trials.
7. Session-gap rows: the people with a gap ≤ 14 days (the median) against > 14 days, for H1 and H2 parts (aggregates only).
8. Cue–GT agreement: the share of gesture test trials whose TRAJ_GT equals the cued code on at least half of the cue samples, per test. No trial is excluded by it.
9. The rail row: whether any used stored sample sits at an ADC end (boolean per test, as F7.2.16 A2).
10. `leak_DS_without_rail_kinds` for W and S (and for R1 and R2 on S): the leak part recomputed on tier A without NS3, NS8, NS9 and NS-r, as F7.2.16 A3.

### 8.4 Hold-out

No choice in this card is made on putEMG EMG data: every value is frozen or pre-stated. If a change needs a data-based choice, it must be a dated amendment written before the change. The choice may then use only the people at even positions in sorted person-number order, and the affected line is then read only on the people at odd positions (22 each).

## 9. Readings (pre-stated)

| Outcome | Reading |
|---|---|
| H3 not shown | the frozen Myo stack does not carry to putEMG within one session; H1 and H2 are then not read as session-shift results |
| H3 shown, H1 not shown, H2 shown | the session shift breaks R1 on fresh people, and the session-start block repairs it, at 20 trials per new session |
| H3 shown, H1 and H2 not shown | neither protocol covers the session shift on fresh people |
| H1 shown | cross-fit inside session 1 covers the shift on these people (unlike F7.2.15 on reused Flow) |
| M3 the only failed part, and the flag rate ≥ 5 % of real calls | "the confirm budget is not shown", the F7.2.16 non-Myo pattern; not "the safety fails" |

## 10. Power (before the freeze; `power.py`, `results/power.json`)

From committed aggregates only (F7.2.13, F7.2.15 and F7.2.16 `summary.json`) and `results/structure.json`. SE models for R_T1: the EMG-person bootstrap rows of F7.2.15 half B (R1, R2(k=4); 10 clusters, 595 slots) and of F7.2.16 Myo (38 clusters, 808 slots), scaled by √(r / r_0), √(c_0 / 44) and √(n_0 / 576). Expected T1 test slots per test: 576. Expected called T1 calibration items per cell: R1 72, R2(k=4) 57 (both feasible; the CRC needs about 19).

| Part | Model | true value | power at 0.05 / 0.0167 |
|---|---|---|---|
| S5 (one arm), S test | F7.2.15 R1 half B | 9.24 % (F7.2.15 R1) | 0.00 / 0.00 |
| | F7.2.15 R2(k=4) half B | 1.51 % / 2.50 % / 3.50 % / 4.33 % | 1.00 / 1.00; 1.00 / 1.00; 0.75 / 0.59; 0.18 / 0.09 |
| S5 (one arm), W test | F7.2.16 Myo CF | 2.23 % (F7.2.16 Myo) / 2.50 % / 3.50 % | 0.97 / 0.92; 0.90 / 0.80; 0.38 / 0.23 |
| M3 ratio ≤ 1.10 | SE of F7.2.16 Myo (scaled to 44) | 1.035 / 1.054 / 1.070 / 1.090 | 1.00; 1.00; 0.99; 0.31 (at 0.05) |
| | SE of F7.2.16 G-Force (scaled to 44) | 1.035 / 1.054 / 1.090 / 1.196 | 0.50; 0.29; 0.05; 0.00 (at 0.05) |
| Leak (19,200 tier-A inputs; pass iff k ≤ 11) | no tier-A leak (F7.2.10, F7.2.16: 0) | — | 1.00 |

Pre-stated consequences:
1. **H1 is expected to fail on S5** if the session shift on putEMG is like Flow (R1 9.24 %). It is in the family to test that expectation on fresh people.
2. **H2's safety parts are well powered** if R2(k=4) behaves as on half B or Rg (1.5–2.0 %), and weak if it behaves as on half A (4.33 %).
3. **Every five-part line is limited by M3** if putEMG behaves like G-Force: with the G-Force spread, M3 power is at most 0.50 even at a ratio of 1.035, and the composite "all five" power is 0.16–0.29 at a ratio of 1.054 (`iut_power`). The flag-rate row (§8.3 row 3) is there to read such a fail.
4. The leak and lost-action parts are close to structural under K0. The independence of the parts in the composite is an approximation. The power is a guide, not a promise.

## 11. Runtime and stop rule (CPU only, one thread)

| Step | Estimate |
|---|---|
| G-S6 (SHA-256 of 10.5 GB), G-E, G-R9 | about 15 min |
| Read, notch, resample: 44 people × 4 files | about 15 min |
| P and 5 P_−f per person, λ (R1, P0, R2), operating points | about 10 min |
| Traces, arms, no-signal inputs (16 kinds, W and S tests) | about 30 min |
| Scoring (two bootstraps, 10,000 reps, 3 lines) and report rows | about 20 min |
| **Total** | **about 1.5 h** |

- Environment: `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `.venv/Scripts/python.exe -I`, never uv.
- Claim: a CPU claim via `tools/session/claims.py`, chained `claim && run` (owner claude, 1 thread, 4 h, RAM max(2 GB, smoke peak + 0.5 GB)).
- The stop rule is 3 h: nothing partial is scored. Per-stage pickles are the checkpoints.

## 12. Outputs, logging and privacy

- Write-once: `results/summary.json`, `results/operating_points.json`, `results/operating_points_r2.json`, `results/run.log` (a rerun writes `_<n>`).
- Aggregates only: counts, rates, bounds and booleans. No person number, date, trial reference or per-person row in any committed file. A privacy key check (the F7.2.16 rule, with a synthetic full-summary test) stops the run otherwise.
- Never download or open the participant csv / xlsx, the video, the depth data or `gesture_pics.zip`. Never read the `subject`, `date_time` or `VIDEO_STAMP` columns. Never copy putEMG data into the repo.
- Local derived files: `<bci-data>/derived/2027-01-02-firewall-putemg/` only. They stay local (NC licence).

## 13. Limits stated before the run

- **44 people, one dataset.** The 5 replicates share them.
- **A different device again** (MEBA, 24 monopolar channels, 5120 Hz, raw ADC scale). Device and shift are confounded in H1 and H2. The W control (H3) and Δ_shift isolate the shift on this device only; they do not show that the shift effect is the same on other devices. Comparisons with F7.2.15 (Flow) and F7.2.16 (EMG-EPN-107) differ in device, rate, people and protocol at once, so they are candidate explanations, not decompositions.
- The frozen operating points are Myo-fitted (EMG-EPN-612). The scale rule matches the full scale, not the amplitude. The M3b and C4 floors may fire on putEMG as on G-Force (F7.2.16: 20.0 % of real calls). The floors are absolute, so a low-amplitude signal on the unit scale can trigger them on real calls; the flag-rate row (§8.3 row 3) shows this.
- The trajectory order is long → sequential → short in every session. It is the same in both sessions, so it does not bias Δ_shift by itself. But it adds within-session drift (the tests are about 10 minutes after calibration or the block) and a protocol difference (repeats_short against repeats_long) to the absolute W and S risks.
- Only the elbow band (8 of 24 channels) is used. The electrode positions differ from the Myo; channel order is as stored.
- The gesture vocabulary differs: 4 putEMG gestures map by name to 4 of the 5 prior gestures; open has no counterpart. The code-to-name map (1 fist, 2 flexion, 3 extension, 6 pinch index) is taken from Fig. 3 of the paper; G-L checks it against the frozen X on calibration trials.
- The trial windows (1.5 s idle, 2 s cue, 1.5 s idle) and the relax trials (5 s) differ from the EMG-EPN-612 repetitions.
- The session gap varies from 7 to 82 days (median 14). The paper states that band placement could differ slightly between experiments; this is part of the shift.
- The ErrP side is reused (Iwane 2023, 16 people).
- R2(k=4) was chosen post hoc from F7.2.15 report rows. This card is its only fresh test so far, so one card cannot rule out chance.
- Research only (CC BY-NC 4.0).

## 14. Not changed after the freeze

People and sessions, trajectories, trials, channels, notch, resampling, the scale and rail rule, fits and their data, the λ protocols, arms, soft rule, no-signal kinds and draws, masters and purposes, gates, H-lines and pass lines, the Holm family, CI rules, report rows and the hold-out rule. A change needs a dated amendment in `freeze.json` before the change takes effect.
