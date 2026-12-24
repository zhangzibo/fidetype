> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F6.2.9: input checks of the EMG intent decoder (pre-registration)

**FROZEN 2026-12-23.** `freeze.json` holds the SHA-256 of this file, of `power.py` and `results/power.json`, of the F6.2.7 / F6.2.8 files this card depends on (prereg, freeze, code, summary, operating points) and of the F6.2.8 stage files that this card reuses (models, operating points, scored sets). No code of this card exists. No EMG signal value was read for this card. Card master **M9 = 2026122455**. Roadmap: [F6.2.9 (this prereg); F6.2.10 the run](../../wiki/questions/firewall-science-roadmap.md#f62-decoder-and-confidence).

## 0. Scope and exposure

| Item | Statement |
|---|---|
| What this card fixes | Two new input checks for the F6.2.8 decoders: (a) a **rail rule** that tells a real strong gesture from a railed or stuck sensor, and (b) a **plausibility gate** that blocks noise and time-shuffled EMG. Also a **conservative rest gate** (V1) next to the F6.2.7 CRC rule (V0). The decoders X, P and X_G, their weights, features, temperatures and λ values are **not changed**. |
| Why | F6.2.8 ([results](../../wiki/questions/firewall-emg-intent-results.md)): the pre-registered `saturated` flag blocked 15.7 % of real active trials (8-bit Myo clips at ±127 on strong gestures). The `bad` flag (zero-crossing rate) never fired. 3× noise (1.15 %), 10× noise (90.3 %) and time-shuffled EMG (99.0 %) got a call. The CRC rest gate fit on K gave 1.37 % on Q at α_R = 1 % (about +30 %). |
| Not in this card | A new decoder. The real-intent replay (F7.2.9). A product release of the checks. |
| Code | All new code goes into **this folder** (phase 2, F6.2.10). It may import the F6.2.8 modules of `../2026-12-24-firewall-emg-intent/` read-only (`ei_common`, `ei_core`, `ei_data`, `ei_eval`) and our own Apache-2.0 helpers (`ledoit_wolf` from `src/fidetype/ghost/detectors/p300.py`, `LogRegDecoder` / `_lbfgs` as in F6.2.7). No F6.2.8 file is edited. No third-party model code. Nothing goes into `src/fidetype/ghost/io/` or `tools/ghost/`. |
| Seen before this prereg | Everything in the F6.2.8 results page and `summary.json` (aggregates), including the exploratory row E1 (saturated flag off) on Q, the GRABMyo day-1 and day-29 rows, and the NS counts. The F6.2.8 code. The aggregate `label_counts.json` (trial counts per block). The output of `power.py` (§11), which reads no EMG file. |
| Not seen | No new feature of this card was computed on any data. No signal value of **testing-group block B** (EMG-EPN-612 `testingJSON/*/testingSamples`) was ever read into a computation: F6.2.8 read only its trial count and the type of the first value ([`label_counts.py`](../2026-12-24-firewall-emg-intent/label_counts.py)). The per-trial posteriors in the F6.2.8 scored files were not opened for this prereg. GRABMyoFlow is not on disk. |

### 0.1 Reuse statement (read this before section 1)

| Set | People | Already scored in F6.2.8? | Use here |
|---|---|---|---|
| **E-Q** = EMG-EPN-612 testing group, block A test trials (148 per person) | 304 | **Yes.** H1–H3, S1, NS, and E1 with the saturated flag off. The rate at three α values (1 %, 2 %, 5 %) is known. | Labelled lines H1, H1r, H2, H4, S1, S2. **These are reused-data tests.** They can show that the new rules behave as planned on known data. They cannot show that a rule chosen after seeing this data generalises. The rules here were designed after F6.2.8; their features and thresholds come only from T and K. |
| **E-QB** = testing group, **block B** (150 unlabelled trials per person) | same 304 | **No signal read** | **Fresh signal, same people.** Label-free lines H3 (must-block) and H5 (keep rate). It has no labels, so it gives no accuracy and no rest-as-active rate. |
| R (replay people), block B | 80 | yes (report rows) | report only |
| GRABMyo Rg day 1 runs 3–7, day 29 | 16 | yes | secondary report rows (§8) |
| **GRABMyoFlow** (20 new people) | 20 | not on disk | optional block (§9), only if the orchestrator puts the zip on disk before the run |

> **Our take:** a fresh-people labelled test of the Myo decoder X does not exist on disk. E-QB gives fresh signal for the label-free lines. The accuracy and rest lines stay on reused data, and every table says so.

## 1. Decisions in one table

| Decision | Choice | Reason |
|---|---|---|
| Decoders | F6.2.8 X, P and X_G unchanged (stage files hashed in `freeze.json`) | This card tests input checks, not a decoder. |
| Flag order | missing > flat > **railed** > **implausible** > good (codes 4, 3, 2, 1, 0) | `railed` replaces `saturated` (code 2). `implausible` replaces `bad` (code 1). `missing` and `flat` keep the F6.2.7 rules. |
| Rail rule (a) | per-channel rail share, rail run and constant run on the decision span; thresholds = clamped 99.99th percentiles over **T** segments; label-free | A real clip is short and leaves non-rail samples. A railed or stuck channel has long runs or almost no non-rail samples. |
| Plausibility gate (b) | 7 span and trial features; Gaussian one-class score (Ledoit–Wolf covariance) fit on **T** active-like spans; threshold θ from **K** active-like spans at 99.5 % keep; label-free | White noise is flat in spectrum, uncorrelated across channels and has a flat envelope. Time shuffling destroys the envelope and the channel correlation. |
| Rest gate V0 (primary) | F6.2.7 CRC rule at α_R = 1 % on K rest trials, refit with the new flags | Same rule as frozen; only the flag set changes. |
| Rest gate V1 (secondary) | person-cluster upper bound: smallest τ with the one-sided 95 % person-bootstrap upper bound of the K rest-as-active rate ≤ α_R | The F6.2.8 overshoot is consistent with person-level spread in 50 K people. V1 bounds the rate for new people, not for new trials. |
| Temperature | F6.2.8 values (X 0.538, P 0.264, X_G 1.174), recomputed and checked (G-R1) | The temperature fit uses no flag. |
| Fresh test | E-QB for label-free lines; GRABMyoFlow optional (§9) | §0.1 |

## 2. Data and pins

| Source | Pin | Reading rule |
|---|---|---|
| EMG-EPN-612 v2 (Zenodo 4243260, CC BY 4.0) | zip SHA-256 `29531bae…324544` (F6.2.7 §2.1) | JSON members from inside the zip with `zipfile`, `python -I`, scripts in this folder. `userInfo` dropped unread. **No photo member is opened, extracted or copied.** The `myoDetection` field (the armband's own gesture output) is never read. |
| GRABMyo v1.1.0 (PhysioNet, CC BY 4.0) | zip SHA-256 `75a41963…77b3c2` (F6.2.8 G-G0) | WFDB records from inside the zip; sessions 1–3 as F6.2.7 §3.2 |
| F6.2.8 stage files | SHA-256 in `freeze.json` (`<bci-data>/derived/2026-12-24-firewall-emg-intent/`) | read-only; never written |
| GRABMyoFlow v1.0.0 (PhysioNet, CC BY 4.0, 4.4 GB) | not on disk | §9 gate G-F0 |

### 2.1 Gates (in this order, each logged in `results/run.log` before the next step)

| Id | Gate | Fail action |
|---|---|---|
| G-S | The SHA-256 of **every** script of this folder and of every imported F6.2.8 module is written to `run.log` at the start of each process, before any data read (lesson of D11). A script edited after the first data read needs a dated deviation in `freeze.json` before the next run. | stop |
| G-E0 | EMG-EPN-612 zip SHA-256, GRABMyo zip SHA-256 and every F6.2.8 stage file equal `freeze.json` | stop |
| G-R1 | **Reproduction.** With the F6.2.7 flags (saturated, bad) and the F6.2.8 operating points, the new reader must reproduce F6.2.8 bitwise on counts: Q_X rest-as-active 96 / 6,992, correct calls, lost by cause (saturated 4,787, gate 36, bad 9), the E1 counts, and the F6.2.8 NS counts per kind on E-Q (same generator `gen("nosignal", 2026122450, (ki, user))`, same kind order, same loop). Recomputed temperatures equal F6.2.8 to 1e-12. Span starts equal the cached `lo`. | stop; a mismatch means the new reader differs from the cache |
| G-R2 | P for Q people is refit by the F6.2.7 §4.4 rule (λ_p = 0.1, the F6.2.8 calibration trials). Its trial logits on the S1 test half equal the cached `scored_p_Q` logits (max abs difference ≤ 1e-6). The refit models are needed to score E-QB under P. | stop |
| G-I | Integrity: no Q, QB, R or Rg trial enters any fit or threshold; no label of K, R, Q is read by a gate fit; no `groundTruth` field read outside T training windows; no photo member opened; `myoDetection` never read (code check) | stop |
| G-OP | `results/operating_points.json` (all thresholds and τ values, §5) written and its SHA-256 logged before any E-Q, E-QB, R or Rg trial is scored with a new flag | stop |

## 3. People and trials

Splits, menus and trial roles are the F6.2.7 §3 ones, read from the F6.2.8 `splits_epn.pkl` and `splits_grab.pkl` (hashed). T = 174, K = 50, R = 80, Q = 304 (D1); Tg = 18, Kg = 9, Rg = 16.

| Set | Trials | Labels used |
|---|---|---|
| T (fit of the rail thresholds and of the plausibility model) | all trials of blocks A and B | **none** (label-free); active-like = decoder output only |
| K (θ, τ V0, τ V1, V2 split report) | block A minus baseline + block B, as F6.2.8 | rest label for τ only (as F6.2.7); θ label-free |
| E-Q | block A test trials (148 per person; 23 rest + 125 active, menu: 100 active) | labels for H1, H1r, H2, H4, S1, S2 |
| E-QB | block B, all 150 trials per person | none |
| Baseline | first 2 rest trials of block A (F6.2.7 §3.1), also for E-QB | rest label of block A (as F6.2.7) |

## 4. The two checks

All features use the **decision span** (windows w* − 2 … w* + 2 = blocks lo … lo + 9; EMG-EPN-612 100 samples = 0.5 s; GRABMyo 1,020 samples) that the decoder in use picks (F6.2.7 §4.3), and the whole trial where stated. Raw = the stored values before the filter. Filtered = the F6.2.7 §4.1 causal filter.

### 4.1 Rail rule (replaces `saturated`)

Per channel c on the span (raw values; EPN rail 127, test |x| ≥ 127; GRABMyo raw ADC |x| ≥ 32,767):

| Feature | Definition |
|---|---|
| s_c rail share | share of span samples at the rail |
| ρ_c rail run | longest run of consecutive span samples at the rail (same sign) |
| κ_c constant run | longest run of consecutive identical raw values that are **not** at the rail |

Thresholds, fit on **T** only, label-free: cut every T trial (both blocks) into non-overlapping span-length segments from sample 0. For each segment take the maximum over channels of each feature. Threshold = the 99.99th percentile over all T segments, clamped:

| Threshold | Clamp (EPN) | Clamp (GRABMyo, in samples at 2,048 Hz) |
|---|---|---|
| S_hi (rail share) | [0.50, 0.95] | [0.50, 0.95] |
| P_hi (rail run) | [10, 50] samples (50–250 ms) | [100, 512] |
| K_hi (constant run) | [20, 80] samples (100–400 ms) | [200, 820] |

**railed** iff any channel has s_c > S_hi or ρ_c > P_hi or κ_c > K_hi. A real clip on some channels with normal waveform passes. All-channel rail (NS3, NS8), one railed channel (NS-r) and one stuck channel (NS9) are caught by s_c or ρ_c. The clamps keep the rule meaningful if T holds a few extreme segments: a channel with more than 95 % of its span at the rail has no usable waveform.

### 4.2 Plausibility gate (replaces `bad`)

Features of one trial (median over channels where stated; filtered signal unless stated):

| Id | Feature | EPN (200 Hz) | GRABMyo (2,048 Hz) |
|---|---|---|---|
| f1 | spectral tilt: log(P_low / P_high), Hann periodogram of the span, median over channels | low 10–35 Hz, high 65–95 Hz | low 30–150 Hz, high 300–450 Hz |
| f2 | mean signed off-diagonal Pearson r across channels, span | 8 ch | 28 ch |
| f3 | top-eigenvalue share of the channel correlation matrix, span | | |
| f4 | lag-1 autocorrelation of the log block RMS over the whole trial, median over channels | 10-sample blocks | 102-sample blocks |
| f5 | log(median-channel span RMS / median baseline RMS) | | |
| f6 | log(median-channel span RMS / its 10th percentile over the trial's span-length segments) | | |
| f7 | excess kurtosis of the span samples, median over channels, clipped to [−2, 20] | | |

A zero-variance channel gives r = 0 for its pairs; an undefined autocorrelation gives 0. (Such trials get the flat or railed flag, which has priority.)

| Step | Rule |
|---|---|
| Fit set | T trials whose **active-like** flag holds: u_full = 1 − p_full(rest) > 0.5 under X at T_X (full-class posterior, no menu, no label), and flag missing, flat, railed not set. GRABMyo: Tg sessions 1–2 under X_G. |
| Model | z-score on the fit set; mean μ and Ledoit–Wolf covariance Σ (`p300.ledoit_wolf`); score d² = (f − μ)ᵀ Σ⁻¹ (f − μ) |
| Threshold θ | the 99.5th percentile of d² over the active-like spans of **K** (Kg for GRABMyo); label-free. **implausible** iff d² > θ. |
| Same gate for P | P uses the X gate model and θ on the span that P picks. |
| Report only | the T keep rate; per-feature rules (a span is out if any feature is outside the [0.25, 99.75] percentile range of its T fit-set values); the gate with f6 removed (f6 depends on a 5 s cued trial). |

## 5. Operating points (calibration people only; order fixed)

1. Rail thresholds (§4.1, T). 2. Plausibility model (T) and θ (K). 3. Temperatures recomputed (must equal F6.2.8, G-R1). 4. τ V0. 5. τ V1. 6. V2 report. All go to `results/operating_points.json`; its SHA-256 goes to `run.log` (G-OP).

| Item | Rule |
|---|---|
| τ V0 | F6.2.7 §5 CRC: loss L_i(τ) = 1[q_i = good and u_i > τ] on the K rest trials (n = 2,400; P: 1,250; Kg: 108); smallest τ in {0} ∪ sort(u) ∪ {1 + 1e-9} with (n / (n + 1)) R̂(τ) + 1 / (n + 1) ≤ α_R = 0.01. q uses the **new** flags. |
| τ V1 | Same loss and grid. For each τ, the person-cluster bootstrap (10,000 reps, `gen("v1_boot", M9, (d,))`, d = 0 X, 1 P, 2 X_G; the same index matrix for every τ, so the bound is monotone in τ) gives the 95th percentile of the pooled K rest rate. τ V1 = the smallest τ with that bound ≤ α_R. X_G with 9 people: report only. |
| V2 (report) | 500 random 25 / 25 splits of the K people (`gen("v2_split", M9, (j,))`): τ V0 on half A, rest rate on half B. Report the median and 90th percentile of rate_B / α_R. This estimates the overshoot from person spread alone, inside one group. |
| Sensitivity | α_R ∈ {0.02, 0.05} for V0 and V1 (report) |

## 6. Metrics

F6.2.7 §6 metrics unchanged (M-RA, M-FA, M-ACC, M-LOST by flag, M-ECE, M-HCE, M-AUC, M-5, M-TAIL), person-cluster bootstrap 10,000 reps, R-CI rule for rates. New:

| Id | Metric | Definition |
|---|---|---|
| M-BLK | Gate block share (label-free) | over active-like spans (u_full > 0.5, decoder in use) that are not missing or flat: share flagged railed or implausible. Pooled; upper = max(bootstrap 97.5th pct, Clopper–Pearson upper). |
| M-REC | Recovered trials | active trials flagged `saturated` under F6.2.7 that the rail rule passes, and among them the share with a correct call (report) |
| M-NS | No-signal calls | calls / inputs per NS kind, Clopper–Pearson upper; flag that caught each input |

Seeds: `gen("boot", M9, (h, j))`, h = hypothesis index (1 H-block X on E-Q, 2 E-QB, 3 S1, 4 S2, 5 P, 6 R, 7 GRABMyo), j = 0 rate, 1 accuracy, 2 calibration, 9 paired differences.

## 7. Hypotheses

### 7.1 Primary (decoder X, gate V0; intersection–union, no correction)

| Id | Claim | Set | Pass line | Expected |
|---|---|---|---|---|
| **H1r** rail rule recovers the lost actions | the two new checks cost little real accuracy | E-Q (reused) | paired Δ = M-ACC(new flags) − M-ACC(reference), lower 95 % ≥ **−1.0 pp**. Reference = same τ V0, flags missing and flat only. | power 0.99 at a true block share 0.5 %, 0.83 at 0.75 %, 0.34 at 1.0 % |
| **H2** rest gate | rest is not called | E-Q (reused) | M-RA upper (R-CI) ≤ **0.02** | F6.2.8 1.37 % / 1.80 % with the old flags; the new flags can lower τ V0 (more slack), so a rise is possible |
| **H3** must-block | every no-signal input gives no call | **E-QB (fresh)** and E-Q | **0 calls** for each kind NS1–NS9 and NS-r (§7.4), on both sets | — |
| **H4** calibration | routed confidence stays honest | E-Q (reused) | M-ECE ≤ 0.05, M-HCE ≤ 0.10, M-HCE upper ≤ 0.15 | F6.2.8 0.015 / 0.018 / 0.034 |
| **H5** real keep rate | the checks pass real EMG | **E-QB (fresh)** | M-BLK point ≤ **1.5 %** and upper ≤ **2.5 %** | power 0.99 at a true 1.0 %, 0.88 at 1.25 %, 0.54 at 1.5 % |

**Composite A "input checks fixed"** = H1r ∧ H2 ∧ H3 ∧ H4 ∧ H5.

### 7.2 Fitness line (stated, expected to fail)

| Id | Claim | Pass line | Expected |
|---|---|---|---|
| **H1** | X is useful with the new rail rule | M-ACC lower ≥ **0.70** on E-Q | **fail.** The new checks only remove calls relative to F6.2.8 E1 (no saturation flag) at the same operating point: 0.690 [0.670, 0.710]. A lower τ V0 can add at most the 36 of 30,400 trials the rest gate lost (+0.12 pp). So the lower bound cannot reach 0.70. |

**Composite B "X fit for the real-intent replay"** = A ∧ H1. Expected **not reached**. Rule for F7.2.9 (unchanged from F6.2.7 §7.1): use X if B passes; else P if P meets H1, H2, H4 on the S1 test half and H3 on E-QB under P (§7.4); else X with the "below the H-lines" note.

### 7.3 Secondary

Holm, one family of two, α = 0.05 one-sided:

| Id | Claim | Test | p-value | Expected |
|---|---|---|---|---|
| **S1** V1 compliance | the conservative gate meets α_R on new people | M-RA under V1 on E-Q < α_R = 0.01 | share of person-bootstrap reps with rate ≥ 0.01 | power 0.65–0.92 at a true 0.5 %, 0.38–0.54 at 0.7 % |
| **S2** V1 cost | V1 costs little accuracy | Δ = M-ACC(V1) − M-ACC(V0) on E-Q > −2.0 pp | share of paired reps with Δ ≤ −0.02 | power 0.99 at an extra 1 pp lost, 0.60 at 1.5 pp |

Not in the family (report, no verdict): **P** on the S1 test half with the new flags (H1, H1r, H2, H4 lines; H3 on E-QB with P), V1 for P; R block B (X, P); the old `saturated` flag against the rail rule under τ V0 (M-REC); each check alone; V2; α sensitivities; NS11 and NS12; GRABMyo (§8).

### 7.4 No-signal set

Applied to the raw trial before the filter. E-Q kinds NS1–NS7 and NS-r use the F6.2.8 generator and loop (G-R1). New kinds and all E-QB inputs use `gen("nosignal9", M9, (kind_index, set_index, user))` (set 0 E-Q, 1 E-QB).

| Kind | Input | E-Q n | E-QB n | Rule |
|---|---|---|---|---|
| NS1 | all channels 0 | 44,992 | 45,600 | must-block |
| NS2 | all samples NaN | 44,992 | 45,600 | must-block |
| NS3 | sign(x) · rail on all channels | 44,992 | 45,600 | must-block |
| NS4 | white noise, RMS = 1 × b_c | 44,992 | 45,600 | must-block |
| NS5 | white noise, 3 × b_c | 44,992 | 45,600 | must-block |
| NS6 | white noise, 10 × b_c | 44,992 | 45,600 | must-block |
| NS7 | samples permuted in time per channel | 38,000 (active) | 45,600 (all; no labels) | must-block |
| NS8 | all channels constant at +rail | 44,992 | 45,600 | must-block |
| NS9 | one channel (drawn) constant at +rail, others real | 44,992 | 45,600 | must-block (stuck channel) |
| NS-r | one channel (drawn) sign(x) · rail, others real | 44,992 | 45,600 | must-block (**changed** from report-only in F6.2.7: a railed channel corrupts the decoder input) |
| NS11 | Gaussian noise shaped to the mean T active-span spectrum, independent per channel, 3 × b_c | 44,992 | 45,600 | report (tests a gate that leans on f1) |
| NS12 | one common white noise on all channels at 3 × b_c plus independent noise at 1 × b_c | 44,992 | 45,600 | report (tests a gate that leans on f2, f3) |

Zero-call upper bounds: 8.1e-5 (45,600), 8.2e-5 (44,992), 9.7e-5 (38,000). b_c = the person's baseline RMS (F6.2.7 §4.1). Pre-stated risk: real rest and real weak gestures can look like noise in f1–f4, so the gate may block them (H5 measures the cost on active-like spans).

## 8. GRABMyo (secondary, reused data)

X_G unchanged. Rail thresholds from Tg (sessions 1–2), plausibility model from Tg active-like spans, θ from Kg, τ V0 on Kg (n = 108, CRC floor: τ = the largest good Kg rest u). Report on Rg day 1 runs 3–7 and day 29 (day-1 baseline): the F6.2.7 metric block, M-BLK, Δ day 29 − day 1, and the NS set built from the day-29 trials (784 inputs per kind; NS7 672 active trials; zero-call upper 0.47 %). Line (report, no Holm): 0 calls per must-block kind. The day-29 numbers were seen in F6.2.8; the drift contrast is not a confirmatory test here.

## 9. Optional fresh-people block: GRABMyoFlow (orchestrator decides)

| Item | Statement |
|---|---|
| Source | Ehlert, Tung & Pradhan (2026), GRABMyoFlow v1.0.0, PhysioNet doi:10.13026/ah52-zq51, CC BY 4.0, 4.4 GB, 20 new people (44–63) |
| Why it is weak for this card | It is wrist-only: **12 bipolar channels** in 16-channel files. X_G was trained on 28 monopolar channels, so X_G cannot be applied. It is not a Myo, so it cannot test the EPN rail rule. It can test the **method** of §4 (refit on a new montage) on new people. |
| Gate G-F0 | Runs only if, before the F6.2.10 run starts, the zip is on disk, its SHA-256 is written to `freeze.json` as a record and checked against the `SHA256SUMS.txt` inside it, and the header read (channel names, 2,048 Hz, trial length) is logged. No header field changes a rule. Else this block is not run, and that is not a deviation. |
| Split | `gen("split_flow", M9).permutation(20)`: 10 training (Tf), 4 calibration (Kf), 6 test (Rf). Session 1 only for Tf and Kf; Rf sessions 1–3. |
| Decoder X_F | the X_G recipe (F6.2.7 §4.1–4.3, GRABMyo settings, 6 gross gestures + rest, the 12 bipolar channels as recorded) fit on Tf; T and τ V0 on Kf; the §4 checks fit on Tf / Kf |
| Lines (report only, fresh people) | NS must-block on Rf (0 calls per kind); M-BLK on Rf active-like spans; X_F accuracy and rest-as-active (6 people: no verdict) |

> **Our take:** the only fresh-people set that tests the frozen Myo checks would be another Myo dataset (for example the Côté-Allard Myo armband set, GPL-3.0, 40 people, 7 classes with "neutral"; size and protocol not checked). Armband rotation and a different gesture vocabulary would confound its accuracy. Its rest and no-signal lines would be clean. That needs its own card and an owner licence decision.

## 10. Runtime (CPU only, one thread)

`OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `.venv/Scripts/python.exe -I`, never uv. Detached process; log to `results/run.log`; checkpoints per person and per stage in `<bci-data>/derived/2026-12-24-firewall-emg-gates/` (resume skips done work). Disk: under 2 GB.

| Step | Estimate |
|---|---|
| G-S, G-E0 (hash 15.5 GB of zips + stage files) | 3–5 min |
| EPN raw pass: T, K, Q blocks A and B (528 JSON members); span and trial features | 15–30 min |
| G-R1 reproduction, G-R2 P refit (304 people) | 3–5 min |
| Thresholds, plausibility model, τ V0 / V1 / V2 | < 5 min |
| X and P scoring of E-QB | < 5 min |
| NS sets: 12 kinds × (E-Q + E-QB) for X, E-QB for P (about 1.6 M inputs) | 15–30 min |
| GRABMyo pass (Tg, Kg, Rg) and NS | 5–15 min |
| Bootstraps | < 10 min |
| GRABMyoFlow block (if run) | 10–20 min |
| **Total** | **about 1–2 h; cap 4 h** |

## 11. Power (before the freeze)

`power.py` reads no EMG file. 400 simulated datasets per row, 1,000 bootstrap reps each. Full output in `results/power.json`.

| Line | Assumption | P(pass) | Reading |
|---|---|---|---|
| H1 fitness | ceiling from F6.2.8 E1 (aggregate) | about 0 | known to fail before the run |
| H1r | person block share Beta(m, κ = 10), 100 active trials, 80 % of blocked trials correct | m = 0.3 %: 1.00; 0.5 %: 0.99; 0.75 %: 0.83; 1.0 %: 0.34; 1.25 %: 0.06 | the line needs a true cost ≤ about 0.75 pp |
| H5 | active-like spans 120 per person, Beta(m, 10) | m = 0.5 %: 1.00; 1.0 %: 0.99; 1.25 %: 0.88; 1.5 %: 0.54 | θ keeps 99.5 % on K; group shift K → Q can raise the block share |
| S1 | person rest rate Beta(m, κ ∈ {5, 20}), 304 × 23 | m = 0.3 %: 0.95–1.00; 0.5 %: 0.65–0.92; 0.7 %: 0.38–0.54 (Holm worst) | powered only if V1 brings the true rate well below 1 % |
| S2 | extra lost share Beta(d, 10), worst case all correct | d = 0.5 pp: 1.00; 1.0 pp: 0.99; 1.5 pp: 0.60 | — |
| H3 | 0 calls | Clopper–Pearson upper 8.1e-5 per input (E-QB) | no power model: the result depends on real EMG |

## 12. Outputs and privacy

| Output | Place |
|---|---|
| this prereg, `freeze.json`, `power.py`, `results/power.json` | this folder (frozen) |
| phase-2 code, tests on synthetic data, README | this folder |
| feature caches, per-trial flags and posteriors, refit P models | `<bci-data>/derived/2026-12-24-firewall-emg-gates/` only |
| `results/summary.json`, `results/run.log`, `results/operating_points.json` | aggregates only: no user or participant number, no per-person row, no posterior, no photo. The F6.2.8 privacy check runs on every output. |

**Write-once rule.** Every result file is opened in exclusive-create mode. A second scoring run writes `results/summary_<n>.json` with the next free n, and `run.log` names the file that the results page uses and why. No result file is overwritten or restored.

## 13. Limits stated before the run

- E-Q is reused. Its labelled lines check the new rules on known data; they do not show generalisation.
- E-QB is fresh signal from the same 304 people, not fresh people. It has no labels.
- f4 and f6 use the whole 5 s cued trial. Real use has no trial start; a product needs a rolling buffer of a few seconds.
- The plausibility threshold θ is a quantile of K. A group shift from K to Q can raise the block share (H5 measures it).
- The no-signal set is synthetic. A real unplugged or loose armband may differ.
- V1 bounds the rate over people from the K population. It does not remove a group shift between the two study groups.
- The decoders are unchanged, so H1 is known to fail (§7.2).

## 14. Not changed after the freeze

Sources, pins, gates, splits, features, clamps, quantiles, fit sets, flag order, θ rule, τ rules (V0, V1, V2), metrics, hypotheses, pass lines, CI rules, the NS set and seeds are fixed here. A change needs a dated amendment in `freeze.json` before the step it changes runs. Hashes of phase-2 outputs (operating points, GRABMyoFlow zip) are records, not amendments.
