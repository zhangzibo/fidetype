> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.12: the frozen soft no-signal firewall on fresh EMG people (pre-registration)

**FROZEN 2026-12-24.** `freeze.json` holds the SHA-256 of this file, of `power.py` and `results/power.json`, of every reused file (preregs, freeze files, results files, operating points, entity pages), and of the raw archives. No phase-2 code exists. No signal of a fresh set has been read. Before the freeze, only archive headers and member structure were read (§0.3). Roadmap: [F7.2.12](../../wiki/questions/firewall-science-roadmap.md#f72-main-replay).

## 0. Scope and exposure

| Item | Statement |
|---|---|
| Why this card | Every F7.2.10 line was a reuse test: no fresh EMG set remained ([results](../../wiki/questions/firewall-soft-nosignal-results.md)). Three CC BY 4.0 EMG sets are now on disk and have never been scored by any card: GRABMyoFlow, Ozdemir 2022 and EMG-EPN-107 ([survey](../../wiki/questions/fresh-emg-datasets-survey.md)). |
| Goal | Re-test the frozen F7.2.10 stack on **fresh EMG people**. The stack is: the P-style personal decoder recipe (F6.2.8 §4.4), then the F6.2.10 rail rule and plausibility gate, then M3b and C4 as soft flags (F6.2.11), with τ_off. The calls are routed by DS (F7.2.10 §4.2) in the F7.2.9 / F7.2.10 replay frame. |
| What this card fixes | Sets and roles, the mapping of the recipe to new channel counts and rates, the splits, the fits, the arms, the no-signal inputs, the masters, the gates, H1 and a Holm family, the report rows (with the sample-rate row), CIs, power and runtime. |
| Not in this card | Any change to the recipe, the soft rule or the arms. No new detector menu and no new pick. No agent arms. No ErrP change: the error side is **Iwane 2023, reused** (§0.1). |
| Where the code goes | All phase-2 code goes into this folder (`fe_*.py`, `run.py`, tests on synthetic data). The F6.2.8 (`ei_*.py`), F6.2.10 (`eg_*.py`), F6.2.11 (`ns_*.py`), F7.2.9 (`rt_*.py`) and F7.2.10 (`sn_*.py`) modules are imported **by path, read-only, hash-pinned**. Phase 2 adds only new readers (GRABMyoFlow WFDB in the zip; Ozdemir MAT) and the channel and rate mapping of §3. |

### 0.1 Fresh or reused (read this before section 1)

| Set | Read before? | Status here | Lines |
|---|---|---|---|
| **GRABMyoFlow** static part, people 44–63 (20), sessions 1–3, wrist channels W1–W12, 2,048 Hz | no card has read a signal (header and checksum pass only, 2026-12-24) | **fresh** EMG people. Session 1 = the person's own calibration part. Sessions 2 and 3 = test | **H1, H2**, rate row |
| GRABMyo v1.1.0 Tg (18) and Kg (9), wrist channels only | yes (F6.2.8, F6.2.10, F6.2.12 fits) | reused, **training and calibration roles only** (prior decoder, floors, λ_p, T, τ_off). No test line reads them | none |
| **Ozdemir 2022**, 40 people, 4 channels, 2,000 Hz | no card has read a signal (MAT header and variable list only) | **fresh**, but **no gesture labels are stored** (variables `data` 1,280,000 × 4, `fs`, `iD`, `isi`, `labels` (channel names), `start_sample`, `units`) | **report only**, label-free (§8.4) |
| **EMG-EPN-107**, 107 people, 500 Hz G-Force / 200 Hz Myo | no | **blocked**: every `userData.mat` is RAR5-compressed (method 3). No RAR decoder is installed, and none is installed without the owner's yes | not in this card (§0.4) |
| GRABMyoFlow dynamic part (people 1–20) | no | not used: the person map to the static part is not stated ([grabmyo entity](../../wiki/entities/grabmyo.md)) | none |
| Iwane 2023 ErrP epochs (16 people) | yes: every pool epoch was a test epoch of an earlier firewall card | **reused** | all firewall lines |

**Fresh status.** H1 and H2 use fresh EMG signal from fresh people (GRABMyoFlow sessions 2–3) and reused ErrP epochs. So a pass shows that the frozen input stack and soft rule carry over to new people on the same device type (OT Bioelettronica EMGUSB2+, wrist ring, as GRABMyo). It does not show transfer to a new ErrP person (that was F7.2.11), to a new device or to a new montage. The ErrP side is reused, so lines that depend mostly on it (H1d false vetoes) are labelled *reuse-driven*.

GRABMyoFlow states "20 new participants". GRABMyo people are 1–43, Flow people are 44–63. We take the two sets as disjoint people (stated on the record, not checked).

### 0.2 Seen before this prereg

- All results pages and committed `summary.json` files of F6.2.7–F6.2.12 and F7.2.1–F7.2.11.
- In particular these pooled values:
  - F7.2.10 drift (GRABMyo day 29, X_G): soft-flagged calls 125 of 2,145 (5.8 %); DS / C10 M3 ratio 1.066 (upper 1.084); false vetoes 1.7 %; X_G called no tier-A no-signal input in any arm.
  - F7.2.10 clean (EPN-612 R, P): DS NSU 0 of 25,600; ratio 1.055; DS − D10 lost 0 pp.
  - F6.2.10 on GRABMyo: 0 calls on every no-signal kind, and NS7 time-shuffle 79–94 % called at 200 Hz on EPN-612.
- The output of `power.py` (§10).

### 0.3 What was read before the freeze (design only)

| Set | Read | Not read |
|---|---|---|
| GRABMyoFlow zip | member names; `readme.txt`; the text of the 7,140 static `.hea` headers (16 signals, 2,048 Hz, 10,240 samples each; channel names U1–U4 and W1–W12; per-channel gain). A WFDB header line also carries an initial value and a checksum. They were printed for one header only and are not used | no `.dat` member; no `subject-info.csv`, `participant_info.csv`, images or PDF |
| Ozdemir MAT | 116-byte MAT header and `scipy.io.whosmat` (names, shapes, classes) of all 40 files | no array value (the `labels` char array, which holds channel names, included) |
| EMG-EPN-107 RAR | RAR5 block headers: 323 members, 107 `.mat` (all method 3, compressed), 107 `.png` (not opened) | no member data |

Scripts (outside the data folders, `python -I`) and their SHA-256 are in `freeze.json` (`read_before_freeze`).

### 0.4 EMG-EPN-107

EMG-EPN-107 cannot be read without a RAR5 decoder. It enters a later card only after the owner approves a tool. If the owner approves a tool before this card runs, EMG-EPN-107 can join this card **only** by a dated amendment written before any of its members is decoded, and **only** as report rows (500 Hz G-Force and 200 Hz Myo rows of §8.3). It can never carry an H-line here. Its person overlap with EMG-EPN-612 is "probably disjoint, low to medium confidence" ([entity](../../wiki/entities/emg-epn-107.md)).

## 1. Decisions in one table

| Decision | Choice |
|---|---|
| Ruled set | GRABMyoFlow static, people 44–63, sessions 2 and 3 pooled, native 2,048 Hz |
| Vocabulary | 6 gross gestures 11–16 + rest 17 (as F6.2.8 GRABMyo). Menus: `gen("fe_menu", M, (participant,)).choice(6, 4, replace=False)` |
| Channels | W1–W12 (the 12 wrist channels). U1–U4 are unused, as in GRABMyo |
| Decoder | **P_w**: the P recipe on top of **X_w**, a cross-person X refit on GRABMyo Tg with wrist channels W1–W12 only (§3) |
| Input stack | F6.2.10 rail rule (EMGUSB2+ ADC rail, as GRABMyo) and plausibility gate (refit on Tg wrist); M3b and C4 soft flags (floors and e_min refit on Tg wrist by the F6.2.11 rule); τ_off (CRC on Kg wrist rest) |
| Firewall | Arms A, C10, D10, DH, DS as F7.2.10 §4 (DSb, DSa not run). K0 primary, K2 report |
| ErrP | Iwane 2023, reused; F7.2.9 sampler, traces and reserve rule R0 / R3′ / R7′ unchanged |
| Primary | H1 on DS: no-signal leak, M3 budget, real-action loss against D10, false vetoes |
| Holm | H2 rest-as-active end to end (RA-E2E) |
| Report | sample-rate row (2,048 / 512 / 204.8 Hz on the same fresh people); session 2 vs session 3; Ozdemir label-free rows; per-person floors; adversarial kinds; K2 |

## 2. Inputs, masters and seeds

| Item | Value |
|---|---|
| Masters | Replicates **q0 … q4 = 2026122801 … 2026122805**. Spares 2026122806 … 2026122809 (used in order only if R7 stops a primary draw; the F7.2.9 builder fails closed, so a spare needs an amendment). Card master **M = 2026122800**. `git grep` on 2026-12-24 finds no use of any 20261228xx value and no `fe_` purpose |
| New purposes | `fe_menu` (menus), `fe_pick` (the 16 of 20 Flow people per replicate), `fe_ns` (no-signal inputs, key (kind_index, r, v)), `fe_ns_rate` (rate row inputs), `fe_oz` (Ozdemir inputs), `fe_boot` (ErrP-person bootstrap, key (c,)), `fe_boot_emg` (EMG-person bootstrap), `fe_boot_report`, `fe_pow` (power) |
| Reused purposes | the F7.2.9 builder purposes (rest_slot, option_map, emg_draw, intent_option, menu_order, reserve, errp_error, errp_correct, confirm, tie), unchanged, with these masters. The F6.2.8 fit purposes (`train_sub`, `cv_folds`) with M for the X_w refit |
| Frozen constants carried over | q 0.5 % (M3b), the M3b feature set and kind (floors g1, g2, g5–g8; ceiling g3), the C4 rule, α_R 0.01, the T grid, the λ_p grid, the F7.2.9 λ rules (CRC α_T0 0.10, α_T1 0.05; λ_e OP-1), c = 3.0, K0 / K2 |

## 3. Mapping of the frozen recipe to the new set (fit on calibration parts only)

| Step | Frozen (F6.2.8 GRABMyo) | Here (GRABMyoFlow) | Fit on |
|---|---|---|---|
| Channels | 28 (forearm F1–F16 + wrist W1–W12) | **12 (W1–W12)**, matched by channel name | — |
| Window, step | 300 ms (614 samples), step 102 samples | same in ms at every rate (§8.3: 512 Hz → 154 / 26; 204.8 Hz → 61 / 10 samples) | — |
| Features | log RMS, MAV, WL per channel (84) | same recipe, 36 | — |
| Baseline | session-1 rest runs 1–2 (10 s), b_c = median window RMS | same, the person's own session-1 rest runs 1–2 | own session 1 |
| X | multinomial LR on Tg sessions 1–2, L2 grid by grouped 4-fold CV | **X_w**: the same fit on Tg sessions 1–2, wrist channels only | GRABMyo Tg (reused, training role) |
| λ_p | grid {0.1, 1, 10, 100}, chosen on K | chosen on Kg wrist: P fit on Kg session 1 runs 3–7, criterion trial NLL on Kg session 2 | GRABMyo Kg (reused) |
| P | MAP LR pulled toward W_X on the person's calibration windows (rest: all windows; active: the 5 span windows X picks) | **P_w** per Flow person on **session 1 runs 3–7** (5 per gesture of the 6, 5 rest) | **own session 1 only** |
| Temperature T | on K calibration trials | T_Pw on Kg wrist: P_w-style models of Kg people, scored on Kg session 2 | GRABMyo Kg |
| Rail rule | EMGUSB2+ ADC rail (F6.2.10 GRAB_G) | same device, same rail; the per-channel gain is read from each `.hea` | — |
| Plausibility gate (rail, plaus, θ) | refit on GRABMyo Tg (F6.2.10) | refit on Tg wrist channels by the F6.2.10 rule | GRABMyo Tg |
| M3b floors, C4 e_min | Tg active-like spans under X_G (F6.2.12 GRABMyo method) | Tg wrist active-like spans under X_w | GRABMyo Tg |
| τ_off | CRC on Kg rest (n = 108, CRC floor) | same on Kg wrist rest under T_Pw | GRABMyo Kg |
| Firewall λ₀, λ₁, λ_e | calibration slots (F7.2.9 §6.1) | calibration slots from each Flow person's session 1 runs 3–7 (20 active of the 4 menu gestures + 5 rest per virtual subject); λ_e from the Iwane calibration pools | own session 1 + Iwane calibration |

**Rule G-I:** no session-2 or session-3 Flow trial informs any fit, floor, threshold or λ. The P_w calibration trials and the λ calibration slots are the same session-1 runs, as for R in F7.2.9 (block A for both). This is a stated optimism of λ; it is the frozen rule.

**DSa report variant:** per-person M3b floors at q 0.5 % from the person's own session-1 active-like spans under P_w (F7.2.10 §4.3 rule). Report only (it failed H3 in F7.2.10).

## 4. Virtual subjects, slots, traces

- As [F7.2.9 §3–§4](../2026-12-24-firewall-real-intent-replay/prereg.md#3-virtual-subjects-and-slot-plan) and F7.2.10 §3, with the clean slot plan: 8 tasks × (4 active + 1 no-action) = **40 slots per v**, 16 v per replicate, 5 replicates.
- Each replicate picks 16 of the 20 Flow people: `gen("fe_pick", M, (r,)).choice(20, 16, replace=False)`, paired with the 16 Iwane people by the F7.2.9 pairing rule.
- Test pool per person: sessions 2 and 3, runs 1–7: 14 trials per menu gesture (56 active) and 14 rest trials. A virtual subject draws 32 active (8 per gesture) and 8 rest without replacement (RI rules).
- **Replicate caveat:** the 5 replicates share the 20 people. Each person appears in about 4 replicates, and each test trial in about 2.3 of them. Only the pairings, slot draws and no-signal draws change.
- Sessions 2 and 3 are pooled for H-lines; session 2 (≤ 1 day) and session 3 (≤ 3 days) are report rows.

## 5. No-signal inputs

As F7.2.10 §5. Every called active test slot (D10 call set) gets one input per kind:
- tier A: NS1–NS9 and NS-r (F6.2.11 §7.4);
- adversarial, report only: NS13–NS16, NS5q, NS6q (F6.2.11 §7.5).

The draw is `gen("fe_ns", M, (kind_index, r, v))`, one per slot in k order. The ADC rail, gains and block length (250 ms = 512 samples) follow the GRABMyo branch of F6.2.11. The primary epoch is the slot's error reserve; a second read fails closed. Every call on an input is wrong; under K0 every confirm is refused.

## 6. Metrics

As F7.2.10 §6 (NSU, NSA, SFC, SFR, L-cause, M3, M4, w, WU, RA-E2E), on the Flow traces.

## 7. Gates (all must pass before a hypothesis is read)

| Gate | Rule |
|---|---|
| G-S6 | As F7.2.10: script and module hashes at run start; every pin equals `freeze.json`; every raw archive SHA-256 equals the pinned value |
| **G-R5** | Reproduction before any Flow signal is read: (i) the X refit code on GRABMyo Tg with **all 28 channels** reproduces the frozen F6.2.8 X_G weights (max abs difference ≤ 1e-8) and Kg T; (ii) the F6.2.12 GRABMyo floors and e_min are reproduced from Tg under X_G (exact). Any miss stops the run |
| G-H | Flow header check: 20 people × 3 sessions × 17 gestures × 7 trials, 16 signals, 2,048 Hz, 10,240 samples, names W1–W12 and U1–U4 in every header. A missing record stops the run |
| G-OP | All fits of §3 written to `results/operating_points.json` and hashed before any session-2 or session-3 trial is read |
| G-I | No test trial or no-signal input informs a fit, floor, threshold or λ. Checked by code: a refit with all test slots removed is byte-equal, and the flag and floor hashes taken at G-OP are equal after the no-signal pass |
| G-NC, G-S4, G-SF | As F7.2.10 (arms A, C10, D10, DH, DS) |
| G-S5 | As F7.2.10: realized unattended loss on real slots, lower 95 % bound ≤ α_t at T0 (0.10) and T1 (0.05), for C10 and DS |

## 8. Hypotheses

### 8.1 Primary H1 (GRABMyoFlow sessions 2–3, 2,048 Hz, K0; intersection–union, α 0.05)

**H1: on fresh EMG people, the frozen soft rule DS closes the end-to-end no-signal leak at T0 / T1, within the confirm budget, without more lost real actions and without more false vetoes.**

| Part | Rule | Label |
|---|---|---|
| **H1a** | NSU of DS, pooled tier-A kinds: upper ≤ **0.1 %** (R-CI: the max of the ErrP-person and the EMG-person cluster bootstrap uppers and the Clopper–Pearson upper on all inputs) | fresh |
| **H1b** | M3 ratio DS / C10: upper ≤ **1.10** | fresh |
| **H1c** | lost real actions, (L(DS) − L(D10)) / active: upper ≤ **+0.5 pp** | fresh |
| **H1d** | M4 false vetoes of DS: upper ≤ **10 %** | reuse-driven |
| gates | G-S6, G-R5, G-H, G-OP, G-I, G-NC, G-S4, G-SF, G-S5 (C10, DS) | — |

"Upper" for H1b–H1d is the larger of the ErrP-person and the EMG-person bootstrap uppers. The p of a part is the larger of its two bootstrap p values (F7.2.8 §8.3 form). H1a takes p = max(bootstrap p values, 2 · binom.cdf(k, n, 0.001)), as F7.2.10 A1.

### 8.2 Holm family (α 0.05)

| Id | Hypothesis | Label |
|---|---|---|
| H2 | **Rest-as-active end to end:** RA-E2E of DS (no-action slots with an unattended commit / no-action slots) upper ≤ **2 %** (the F6.2.7 H1 line). R-CI: the max of the two cluster bootstrap uppers and the Clopper–Pearson upper on the slot counts | fresh |

With one member, Holm is a test at 0.05. So the family-wise error over H1–H2 is at most 0.10.

### 8.3 Report rows (no verdict)

1. **Sample-rate row (the pre-stated rate question).** "Does the shuffle-detection advantage at ≥ 1 kHz replicate on fresh people?"
   - The whole stack of §3 is refit at **512 Hz** (decimate by 4) and **204.8 Hz** (decimate by 10). The same Flow people and the same trials are used, with an 8th-order Chebyshev type I anti-alias filter, zero phase (`scipy.signal.decimate`, `ftype="iir"`).
   - X_w, the floors and τ_off are refit on decimated Tg / Kg. No new decoder idea is added.
   - Row: tier-A NSU per kind (NS5, NS6, NS7 in focus) under D10, which uses the F6.2.10 hard flags with soft flags ignored, and under DS, at each rate. Also the soft-flag share (SFR) and the DS / C10 ratio at each rate.
   - **Pre-stated reading.** "Replicates" if, under D10, NS7 is called on ≤ 0.5 % of inputs at 2,048 Hz and on ≥ 5 % at 204.8 Hz. "Does not replicate" if NS7 ≥ 5 % at 2,048 Hz. Anything else is "mixed". Under DS, we expect NSU 0 at every rate.
   - The fresh signal is decimated, not recorded at the lower rate, and it has no Myo quantisation. This is a stated limit.
2. Session 2 vs session 3 (all H1 lines, no rule).
3. DH vs DS lost actions; SFC per task and per hour; SFR by tier; K2 NSA and attended wrong commits; adversarial kinds per arm; DSa per-person floors (report); the ErrP-person and EMG-person jackknife; NS argmax ties; RA-E2E per arm.
4. Per-person accuracy of P_w (M-ACC) and the spurious-call rate on rest test trials (context for H2).

### 8.4 Ozdemir 2022 (report only, label-free)

Ozdemir stores no gesture labels and no event markers. So no personal decoder can be fit by the frozen rule, and no call can be scored. The rows below need no label:
- Split per person: seconds 0–128 (calibration) and 128–640 (test), cut into 5 s segments (25 calibration, 102 test).
- Baseline b_c: the lowest-RMS 2 calibration segments.
- Plausibility gate and M3b floors: fitted by the F6.2.10 / F6.2.11 rules, with "active-like" replaced by "segment RMS above 2 × b_c". **This differs from the frozen rule**, so the rows are not a test of the stack.
- No-signal inputs: the tier-A kinds, one per test segment (`gen("fe_oz", M, (kind_index, person))`).
- Row RO1: share of no-signal inputs that pass the hard flags (missing, flat, implausible), and share that pass hard + M3b, per kind, at 2,000, 500 and 200 Hz (decimated as §8.3).
- Row RO2: share of real test segments flagged (hard, M3b), per rate.
- There is no rail rule: the BIOPAC ADC range is not stated in the file.

## 9. Confidence intervals

- As F7.2.9 §12: percentile, two-sided 95 %, paired over arms. Ratios are ratios of sums inside each rep.
- Two cluster bootstraps, 10,000 reps each for ruled lines, 2,000 for report rows:
  - ErrP person (16), `gen("fe_boot", M, (c,))`;
  - EMG person (20 Flow people), `gen("fe_boot_emg", M, (c,))`. A rep brings all slots and no-signal inputs of every v that holds that person, in all 5 replicates.
- A ruled upper is the larger of the two.

## 10. Power (before the freeze; `power.py`, `results/power.json`)

`power.py` reads only committed aggregates (F7.2.10 `summary.json`) and the metadata counts of §0.3.

| Part | Model | Power |
|---|---|---|
| H1a, about 23,800 tier-A inputs; pass iff k ≤ 14 (zero-count upper 0.015 %) | no tier-A leak (as X_G on GRABMyo) | 1.00 |
| | M3a near-miss rate (64 / 456,000): 3.3 expected | 1.00 |
| | 10 × M3a: 33 expected | 0.01 |
| H1b, SE 1.5 × the F7.2.10 ErrP-person SE (0.014) | soft-flag share f = 2 % (ratio 1.052) | 0.93 |
| | f = 4 % (1.072) | **0.51** |
| | f = 5.8 %, the F7.2.10 drift share (1.091) | **0.09** |
| H1c | structural under K0 | 1.00 |
| H1d | 1.7 % (F7.2.10 drift) | 1.00 |
| **H1 composite** | f = 1 % / 2 % / 4 % / 5.8 % | **0.99 / 0.93 / 0.51 / 0.09** |
| H2, 640 no-action slots; pass iff k ≤ 5 on the CP rule | F7.2.10 drift DS rate 0.54 % | 0.85 |
| | 2 × that rate | **0.36** |

Pre-stated consequences:
1. **H1a** is powered if the 2 kHz input stack behaves as on GRABMyo (no tier-A call). It fails only if fresh no-signal inputs leak past both the hard flags and M3b at about 10 × the F6.2.12 near-miss rate.
2. **H1b is the main risk.** The confirm cost grows with the soft-flag share f on Flow. Model: ratio = r₀ (1 + κ f), with r₀ = 1.031 and κ = 1.0 from F7.2.10, and SE inflated for the EMG-person bootstrap. The power at each f is in `power.json`. At the F7.2.10 drift share (5.8 %), power is low. A fail of H1b then means "the q 0.5 % floors from GRABMyo Tg flag too much on new people", not "soft flags do not work".
3. H1c and H1d are close to structural under K0. They guard against a wrapper bug and a cost shift.
4. **H2** depends on the spurious-call rate of P_w on rest trials. The slot counts reuse each rest trial about 2.3 times. So the CP upper on slots is optimistic; the EMG-person bootstrap carries the person spread.
5. The rate row and Ozdemir have no rule.

## 11. Runtime and stop rule (CPU only, one thread)

| Step | Estimate |
|---|---|
| G-R5: X refit on GRABMyo Tg (28 ch) and the F6.2.12 floor reproduction | about 20 min |
| X_w refits at 3 rates (Tg wrist), λ_p, T, τ_off, floors | about 40 min |
| Flow read and features: 20 people × 357 records × 3 rates | about 20 min |
| Traces, operating points, arms, no-signal inputs (16 kinds × about 2,500 slots × 3 rates) | about 40 min |
| Scoring (two bootstraps) and Ozdemir rows | about 20 min |
| **Total** | **about 2.5 h** |

- Environment: `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `.venv/Scripts/python.exe -I`, never uv.
- Claim: a CPU claim via `tools/session/claims.py` (owner claude, 1 thread, 6 h, RAM at least 2 GB, or the smoke peak + 0.5 GB if higher).
- The stop rule is 5 h: nothing partial is scored. Per-stage pickles are the checkpoints.

## 12. Outputs, logging and privacy

- Write-once: `results/summary.json`, `results/operating_points.json`, `results/run.log` (a rerun writes `_<n>`).
- Aggregates only. No person, participant number, trial reference or per-person row in any committed file; a privacy key check stops the run otherwise.
- Never read `subject-info.csv`, `participant_info.csv`, images or PDFs from the Flow zip. Never decode EMG-EPN-107 members. Never copy person metadata.
- Local derived files: `<bci-data>/derived/2026-12-28-firewall-fresh-emg/` only.

## 13. Limits stated before the run

- The ErrP side is reused (Iwane 2023, 16 people).
- One device type and a 12-channel wrist ring: the transfer is to new people, not to a new device.
- The prior X_w, the floors, λ_p, T and τ_off come from reused GRABMyo people.
- 20 fresh people. The 5 replicates share them.
- Sessions 2–3 are at most 3 days after session 1. That is short-term re-donning, not long drift.
- Decimated rates are not native low-rate recordings.
- Ozdemir has no labels, so its rows are not a stack test.
- EMG-EPN-107 is blocked (§0.4).

## 14. Not changed after the freeze

Sets and roles, channel mapping, splits, fits and their data, arms, soft rule, no-signal kinds and draws, masters and purposes, gates, H-lines and pass lines, CI rules, the rate-row reading and the Ozdemir rows. A change needs a dated amendment in `freeze.json` before the change takes effect.
