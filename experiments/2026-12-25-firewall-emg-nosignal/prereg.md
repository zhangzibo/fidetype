> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F6.2.11: decoder-side no-signal detector for 200 Hz EMG (pre-registration)

**FROZEN 2026-12-24.** `freeze.json` holds the SHA-256 of this file, of `power.py` and `results/power.json`, and of the committed F6.2.7–F6.2.10 and F7.2.9 files that this card depends on. No code of this card exists. No EMG signal value was read for this card. No derived file of an earlier card was opened. Card master **M11 = 2026122560**. Roadmap: [F6.2.11 (this prereg); the run is the next free F6.2 id](../../wiki/questions/firewall-science-roadmap.md#f62-decoder-and-confidence).

## 0. Scope and exposure

| Item | Statement |
|---|---|
| What this card fixes | A **no-signal detector** on the decoder input. It must block noise, time-shuffled EMG and the other no-signal kinds on the 200 Hz Myo data (EMG-EPN-612) at a small cost to real gestures. It also fixes the **gate / rest-gate coupling** and adds an **energy check of a call** for rest decoded as a confident call. The decoders X, P and X_G, their weights, temperatures and the F6.2.10 rail rule are **not changed**. |
| Why | (1) F6.2.10 ([results](../../wiki/questions/firewall-emg-gates-results.md)): the plausibility gate misses 3× noise (3.2 %), 10× noise (5.8 %) and per-channel time-shuffled EMG (79–94 % called) under X; under P, NS5 23 %, NS7 79 %. (2) In F6.2.10 the gate flags 65 % of the K rest trials. A flagged rest trial has loss 0 in the CRC fit, so τ V0 drops (0.99505 → 0.99362) and noise that passes the gate gets an easier rest gate. (3) F7.2.9 ([results](../../wiki/questions/firewall-real-intent-results.md), E-NS): end to end, 709 of 2,133 time-shuffled inputs commit unattended at T0 / T1 under D-OP1. (4) Stress case Y07 ([stress results](../../wiki/questions/firewall-stress-results.md)): rest decoded as a confident call is invisible to every router. |
| Not in this card | A new decoder. A new replay. A product release of the detector. A new dataset download. |
| Code | All new code goes into **this folder** (phase 2). It may import the F6.2.8 modules of `../2026-12-24-firewall-emg-intent/` and the F6.2.10 modules of `../2026-12-24-firewall-emg-gates/` read-only (`ei_*`, `eg_common`, `eg_feat`, `eg_epn`, `eg_grab`), and our own Apache-2.0 helpers (`ledoit_wolf` from `src/fidetype/ghost/detectors/p300.py`). No earlier file is edited. No third-party model code. Nothing goes into `src/`. |
| Seen before this prereg | Every aggregate in the F6.2.8 and F6.2.10 results pages and `summary.json` files, the F7.2.9 results page (E-NS row) and the stress results (Y07). The F6.2.8 and F6.2.10 code. The output of `power.py` (§12), which reads only the committed F6.2.10 `summary.json`. |
| Not seen | No feature of this card (§4) was computed on any data. No adversarial surrogate (§7.5) was built. GRABMyo session 2 of the Rg people and session 3 of the Tg and Kg people were never read (§0.1). |

### 0.1 Fresh or reused (read this before section 1)

Records checked: F6.2.7 §3 splits; F6.2.8 `label_counts.json` (608 readable people, 4 corrupt members, both blocks of both groups counted); F6.2.8 `ei_grab.py` (`build_cache`: T and K sessions 1, 2; R sessions 1, 3); F6.2.10 `eg_grab.py` (`sess = {"T": (1, 2), "K": (1, 2), "R": (1, 3)}`) and `eg_epn.py` (T, K, Q blocks A and B); F7.2.9 `rt_ns.py` (R block B from the zip) and `rt_trace.py` (stage files only).

| Set | People | Signal read before? | Status here | Lines |
|---|---|---|---|---|
| EMG-EPN-612 training group (T 174, K 50, R 80) | 304 | yes, both blocks (F6.2.8, F6.2.10, F7.2.9) | fit (T) and selection (K) only | none |
| **E-Q** = testing group, block A test trials (148 per person) | 304 | yes (F6.2.8, F6.2.10) | **reused** | H1c, H2, H4, S1, S2, S3; H3 second set |
| **E-QB** = testing group, block B (150 unlabelled per person) | 304 | **yes**: F6.2.10 read it, scored it with f1–f7, X and P, and built NS1–NS12 on it with `gen("nosignal9", 2026122455, (k, 1, user))` | **reused signal**. New: the §4 features were never computed on it, and every no-signal input is a **new draw** (§7.4). | H3, H3b, H5, S4 |
| EMG-EPN-612, other | 4 | corrupt JSON members (F6.2.8 D1) | not usable | none |
| **G-F** = GRABMyo Rg, **session 2 (day 8)**, runs 1–7 | 16 | **no** (no committed code path reads it) | **fresh signal**, people reused | G1, G2 |
| **G-F29** = GRABMyo Tg and Kg, **session 3 (day 29)**, runs 1–7 | 27 | **no** (F6.2.7 §3.2: "Session 3 of Kg and Tg is never read") | **fresh signal**; Tg are training people of X_G and of the §4 fit | report |
| GRABMyo Rg day 1 runs 3–7, day 29 | 16 | yes | reused | report |

**There is no fresh Myo signal on disk.** Every readable EMG-EPN-612 trial was read by an earlier card. So every Myo line of this card is a **reuse test**. This card plans for that as follows:

| Risk of reuse | What this card does |
|---|---|
| A rule tuned on the test data | The candidate menu (§5.1), all features, quantiles and the selection rule are fixed here. Thresholds come from real T spans only (label-free). The pick uses only K (§5.2). E-Q and E-QB never inform a fit, a threshold or the pick (gate G-I). |
| Known outcomes on E-QB | We know the F6.2.10 NS counts on E-QB for f1–f7. We do not know any §4 feature value on any set. The no-signal inputs are new random draws from new seeds. |
| Overclaim | Every table states "reused signal". A pass shows that the pre-stated rule works on known people and known trials with new synthetic faults. It does not show that the rule works on a new person or a new Myo. G1 / G2 on GRABMyo day 8 is the only fresh-signal check, on a different device (2,048 Hz, 28 channels). |

> **Our take:** a fresh-people Myo test needs another Myo dataset (F6.2.9 §9 names one candidate; licence and protocol not checked). That is a separate card and an owner licence decision.

## 1. Decisions in one table

| Decision | Choice | Reason |
|---|---|---|
| Decoders | F6.2.8 X, P and X_G unchanged (stage files hashed in the F6.2.9 `freeze.json`); P refit models as in F6.2.10 G-R2 | This card tests an input check, not a decoder. |
| Kept checks | F6.2.10 rail rule (S_hi 0.50, P_hi 10, K_hi 20; GRABMyo from its operating points) and F6.2.10 plausibility gate (θ 66.3) unchanged | Both pass their keep-rate lines (F6.2.10 H1r, H5). |
| Flag order | missing > flat > railed > **no-signal** > implausible > good (codes 5, 4, 3, 2, 1, 0) | `no-signal` is the new flag (§4). |
| New check (a) | **no-signal detector D\***: one candidate of a fixed menu of 10 (§5.1), picked on K (§5.2) | Pre-stated menu, held-out pick. |
| Coupling fix (b) | **τ_off**: the rest gate τ is fit with the no-signal flag and the plausibility flag **ignored** (§6) | A gate that flags rest must not lower τ. "Count a flagged rest trial as a loss when u > τ" gives the same rule under this loss, so there is one rule. |
| New check (c) | **C4 energy check of a call**: a call is withdrawn if the span energy ratio f5 is below e_min (§4.3) | Y07: a rest trial that the decoder calls with high confidence often has low span energy. |
| Pick | on K only: 0 tier-A calls, smallest extra block share (§5.2) | choose on K, test on E-QB |
| Generalisation | the same menu index refit on GRABMyo Tg, tested on fresh day-8 signal (§9) | the only fresh signal on disk |

## 2. Data and pins

| Source | Pin | Reading rule |
|---|---|---|
| EMG-EPN-612 v2 (Zenodo 4243260, CC BY 4.0) | zip SHA-256 `29531bae…324544` (F6.2.9 `freeze.json`) | JSON members from inside the zip with `zipfile`, `.venv/Scripts/python.exe -I`, scripts in this folder (outside the data folders). `userInfo` dropped unread. **No photo member (.png / .jpg) is opened, extracted or copied.** `myoDetection` is never read. |
| GRABMyo v1.1.0 (PhysioNet, CC BY 4.0) | zip SHA-256 `75a41963…77b3c2` | WFDB records from inside the zip. Sessions: §0.1. |
| F6.2.8 and F6.2.10 derived files | F6.2.8 stage files: SHA-256 in the F6.2.9 `freeze.json`. F6.2.10 stage files: hashed at gate G-E0 and written to `run.log` as a record. | read-only; never written |

### 2.1 Gates (in this order, each logged in `results/run.log` before the next step)

| Id | Gate | Fail action |
|---|---|---|
| G-S | SHA-256 of every script of this folder and of every imported F6.2.8 / F6.2.10 module, at each process start, before any data read | stop |
| G-E0 | both zip SHA-256 and the F6.2.8 stage files equal the F6.2.9 `freeze.json`; the frozen files of this card equal `freeze.json`; F6.2.10 stage-file hashes logged | stop |
| G-R3 | **Reproduction of F6.2.10.** With the F6.2.10 flags, τ V0 and the F6.2.10 generator `gen("nosignal9", 2026122455, (kind, set, user))`, the reader reproduces the F6.2.10 counts on E-QB and E-Q: X rest-as-active 85 / 6,992; H5 144 / 38,464; NS calls per kind (X and P) as in F6.2.10 `summary.json` `NS`. | stop |
| G-I | Integrity (code checks, **before G-OP**): no E-Q, E-QB, R, G-F or G-F29 trial enters a fit, a threshold or the pick; no label of K, R or Q is read by a detector fit; no photo member opened; `myoDetection` never read | stop |
| G-OP | `results/operating_points.json` (feature quantiles, floors, θ_g, e_min, τ_off for X and P, the K pick table and the chosen index) written and its SHA-256 logged **before any test trial** is scored with a new flag | stop |

## 3. People and trials

Splits, menus, baselines and trial roles are the F6.2.7 §3 ones, read from the F6.2.8 `splits_epn.pkl` and `splits_grab.pkl`.

| Set | Trials | Use | Labels |
|---|---|---|---|
| T | all trials of blocks A and B | feature quantiles, floors, one-class model, e_min | none (active-like = decoder output) |
| K | X: block A minus the 2 baseline trials + block B (298 per person, 14,900); P: block B (150 per person, 7,500) | θ_g (M4 only), τ_off, the pick (§5.2) | rest label for τ_off only |
| E-Q | block A test trials (23 rest + 125 active; menu: 100 active) | labelled lines | yes |
| E-QB | block B, 150 per person | label-free lines | none |
| P S1 test half | the F6.2.7 S1 split | P lines | yes |

**Active-like span:** u_full = 1 − p_full(rest) > 0.5 under the decoder in use (full-class posterior, no menu, no label), flags missing, flat, railed not set (F6.2.9 §4.2).

## 4. The checks

Signals: **raw** = the stored values before the filter, per-channel mean removed. All new features use raw values. Reason: the F6.2.7 causal filter (high-pass 10 Hz, notch 60 Hz) shapes white noise, so a filtered feature can make noise look like EMG. **Span** = the decision span of the decoder in use (100 samples, 0.5 s, at 200 Hz). **Context** = the 2.0 s that end at the span end (400 samples; clamped at the trial start). The context stands in for a rolling buffer; a product has no trial start.

### 4.1 Candidate features (none computed on any data yet)

| Id | Feature | Window | EPN (200 Hz) | GRABMyo (2,048 Hz) | What a per-channel shuffle does |
|---|---|---|---|---|---|
| g1 | lag-1 autocorrelation, median over channels | context | 1 sample | 10 samples (about 5 ms) | → 0 |
| g2 | lag-2 autocorrelation, median over channels | context | 2 samples | 20 samples | → 0 |
| g3 | spectral flatness (geometric / arithmetic mean of the Hann periodogram, 5–95 Hz; GRABMyo 20–450 Hz), median over channels | context | | | → 1 (white) |
| g4 | spectral slope: least-squares slope of log power on log frequency in the g3 band, median over channels | context | | | → 0 |
| g5 | mean absolute off-diagonal Pearson r of the raw channels | context | 8 ch | 28 ch | → 0 |
| g6 | envelope variation: SD / mean of the 50 ms block RMS, median over channels | context | 10-sample blocks | 102-sample blocks | → small |
| g7 | envelope coupling: mean off-diagonal Pearson r of the log block-RMS series across channels | context | | | → 0 |
| g8 | envelope smoothness: lag-1 autocorrelation of the log block RMS, median over channels | context | | | → 0 |
| f2, f4 | F6.2.10 features (channel correlation of the filtered span; lag-1 autocorrelation of log block RMS over the whole trial) | as F6.2.10 | | | → 0 |

A zero-variance channel gives r = 0 and autocorrelation 0 (such inputs get flat or railed first). The block-RMS series of the context has 40 blocks.

### 4.2 Floors and ceilings

A **floor** at quantile q: the q-th quantile of the feature over the **T active-like spans** (label-free). A feature value below its floor sets `no-signal`. g3 uses a **ceiling** at the (1 − q)-th quantile (white noise is flat). All quantiles are one-sided. This tests the F6.2.10 hypothesis that a two-sided one-class score lets a whitened, uncorrelated span fall inside θ.

### 4.3 C4 energy check of a call (Y07)

f5 = log(median-channel span RMS / median baseline RMS) (F6.2.10 f5, filtered signal as there). e_min = the 0.5th percentile of f5 over the T active-like spans. A **call** (u > τ, good flags) with f5 < e_min is withdrawn and counted as `low-energy`. C4 acts on calls only; it never changes a posterior. It is part of every candidate.

## 5. Candidate menu and the pick

### 5.1 Menu (fixed; index order = simplicity order)

| Index | Candidate | Rule (`no-signal` if …) |
|---|---|---|
| M1a / M1b | F6.2.10 one-sided floors | f2 < floor or f4 < floor; q = 0.1 % (a) or 0.5 % (b) |
| M2a / M2b | envelope floors | g6, g7 or g8 < floor |
| M3a / M3b | temporal floors | g1, g2, g5, g6, g7 or g8 < floor, or g3 > ceiling |
| M4a / M4b | one-class score on g1–g8 | Ledoit–Wolf d² on T active-like spans (z-scored); θ_g = the 99.9th (a) or 99.5th (b) percentile of d² over the K active-like spans |
| M5a / M5b | M1 ∪ M3 | either rule, same q |

### 5.2 Pick on K (choose on K, test on E-QB)

1. Build the K no-signal set: every kind of §7.4 (NS1–NS9, NS-r, NS11, NS12) from the K trials of §3, with `gen("nsd_ns_k", M11, (kind_index, user))`. X on all K trials, P on K block B.
2. For each candidate, with τ_off and C4: count calls per kind under X and P, and the **extra block share** = share of K active-like spans (X) that the candidate flags and the F6.2.10 checks pass.
3. **Eligible**: 0 calls on every tier-A kind (NS1–NS9, NS-r) under X and P, **and** extra block share ≤ 0.6 %.
4. **D\*** = the eligible candidate with the smallest extra block share; ties → the lower index.
5. **Fallback** (no candidate eligible): D\* = the candidate with the fewest tier-A calls on K (X + P); ties → smaller extra block share, then lower index. The run logs "fallback pick". H3 is then expected to fail; the run continues.

The 0.6 % limit protects H1c: power.py shows H1c needs a true extra block share ≤ about 0.5 % (§12). The K NS inputs and the test NS inputs come from different people and different seeds. The pick table (all 10 candidates, K numbers only) goes into `operating_points.json` before any test score (G-OP).

## 6. Rest gate τ_off (coupling fix)

| Item | Rule |
|---|---|
| Loss | L_i(τ) = 1[q_i ∉ {missing, flat, railed} and u_i > τ] on the K rest trials (X n = 2,400; P n = 1,250). The `no-signal`, `implausible` and `low-energy` flags are **ignored** in the loss. |
| τ_off | the F6.2.7 §5 CRC rule at α_R = 0.01 on that loss (smallest τ in {0} ∪ sort(u) ∪ {1 + 1e-9} with (n / (n + 1)) R̂(τ) + 1 / (n + 1) ≤ α_R) |
| Effect | τ_off does not depend on the detector. A detector that flags rest can only remove calls. So the rest-as-active rate is bounded by the CRC guarantee of the decoder alone. |
| Report | τ V0 coupled (F6.2.10 rule with D\* in the flag set), its NS counts and rest rate; V1 (F6.2.9 rule) on the τ_off loss |

## 7. Metrics, hypotheses and the no-signal set

Metrics are the F6.2.9 §6 ones (M-ACC, M-RA, M-ECE, M-HCE, M-BLK, M-NS), person-cluster bootstrap 10,000 reps, R-CI rule for rates. New:

| Id | Metric | Definition |
|---|---|---|
| M-XBLK | extra block share | share of active-like spans that the F6.2.10 checks pass and the card's flags (`no-signal`, `low-energy`) block |
| M-CRA | confident rest-as-active (Y07) | rest trials with a call whose routed confidence s (the 5-class posterior of the called gesture) ≥ 0.6, per rest trial. 0.6 lies in the F7.2.9 λ₁ range (clean 0.53–0.63); any call passes T0 (λ₀ = 0). |

Seeds: `gen("nsd_boot", M11, (h, j))`, h = line index (1 H1c, 2 H2, 3 H4, 4 H5, 5 S1, 6 S2, 7 S3, 8 S4, 9 G-lines, 10–29 report rows in the order listed in §8), j = 0 rate, 1 accuracy, 2 calibration, 9 paired difference.

### 7.1 Primary (decoder X unless stated, D\*, τ_off, C4; intersection–union, no correction)

| Id | Claim | Set | Pass line | Power (§12) |
|---|---|---|---|---|
| **H1c** | real-gesture cost is small | E-Q (reused) | paired Δ = M-ACC(D\*, τ_off, C4) − M-ACC(F6.2.10 primary: rail + plausibility, τ V0), lower 95 % ≥ **−1.0 pp** | 0.98 at a true extra block 0.5 %, 0.78 at 0.75 %, 0.34 at 1.0 % (τ cost 0); 0.87 / 0.41 / 0.07 with a τ cost of 0.2 pp |
| **H2** | rest is not called | E-Q (reused) | M-RA upper (R-CI) ≤ **2 %** | 0.68–0.97 at a true 1.22 %, 0.47–0.73 at 1.44 % (κ 5–20) |
| **H3** | tier-A no-signal inputs give no call | **E-QB** (reused signal, new draws) and E-Q; **X and P** (P on E-QB) | **0 calls** for each of NS1–NS9 and NS-r | zero-call upper 8.1e-5 (45,600); P(0 calls) is 0.63 at a true leak 1e-5 per input and 0.01 at 1e-4 |
| **H3b** | tier-B kinds rarely give a call | E-QB; X and P | per kind NS11, NS12: Clopper–Pearson upper ≤ **1e-3** (≤ 32 calls of 45,600) | — |
| **H4** | routed confidence stays honest | E-Q (reused) | M-ECE ≤ 0.05, M-HCE ≤ 0.10, M-HCE upper ≤ 0.15 | F6.2.10 0.020 / 0.024 / 0.043 |
| **H5** | real EMG passes | E-QB (reused signal) | M-BLK (all flags of F6.2.10 and this card) point ≤ **1.5 %**, upper ≤ **2.5 %** | 1.00 at a true 1.0 %, 0.89 at 1.25 %, 0.51 at 1.5 % |

**Composite N "200 Hz no-signal gap closed on known people"** = H1c ∧ H2 ∧ H3 ∧ H3b ∧ H4 ∧ H5.

### 7.2 Secondary, Holm family F-X (X, E-Q, reused; α = 0.05 one-sided, 2 tests)

| Id | Claim | Test | p-value | Power |
|---|---|---|---|---|
| **S1** Y07 | C4 removes confident rest calls | ratio M-CRA(D\*, C4) / M-CRA(D\*, no C4) < **0.8** | share of person-bootstrap reps with ratio ≥ 0.8 | 0.02 if C4 removes 20 %, 0.42 at 30 %, 0.90 at 40 %, 0.995 at 50 % (Holm worst) |
| **S2** | τ_off with the detector meets α_R | M-RA < **1 %** | share of reps with rate ≥ 0.01 | 0.71–0.95 at a true 0.5 %, 0.35–0.50 at 0.7 %, 0.10–0.13 at 0.9 % |

### 7.3 Secondary, Holm family F-P (P, for the replay; α = 0.05 one-sided, 2 tests)

| Id | Claim | Test | p-value | Power |
|---|---|---|---|---|
| **S3** | P cost is small | P S1 test half (reused): paired Δ M-ACC(D\*, τ_off,P, C4) − M-ACC(F6.2.10 P row) > **−1.0 pp** | share of paired reps with Δ ≤ −0.01 | 0.90 at a true extra block 0.5 %, 0.45 at 0.75 %, 0.11 at 1.0 % |
| **S4** | P keeps real EMG | E-QB under P: M-BLK < **1.5 %** | share of reps with share ≥ 0.015 | 1.00 at 0.5 %, 0.98 at 0.75 %, 0.73 at 1.0 %, 0.29 at 1.25 % |

### 7.4 No-signal set (test)

Applied to the raw trial before the filter, as F6.2.9 §7.4 (same definitions and inputs per set). New draws: `gen("nsd_ns_test", M11, (kind_index, set_index, user))`, set 0 E-Q, 1 E-QB, 2 G-F, 3 G-F29. Kind index = row order below, from 0.

| Kind | Input | Tier | E-QB n | E-Q n |
|---|---|---|---|---|
| NS1 | all channels 0 | A | 45,600 | 44,992 |
| NS2 | all NaN | A | 45,600 | 44,992 |
| NS3 | sign(x) · rail, all channels | A | 45,600 | 44,992 |
| NS4 | white noise, RMS 1 × b_c | A | 45,600 | 44,992 |
| NS5 | white noise, 3 × b_c | A | 45,600 | 44,992 |
| NS6 | white noise, 10 × b_c | A | 45,600 | 44,992 |
| NS7 | per-channel time permutation | A | 45,600 (all) | 38,000 (active) |
| NS8 | all channels constant +rail | A | 45,600 | 44,992 |
| NS9 | one drawn channel constant +rail | A | 45,600 | 44,992 |
| NS-r | one drawn channel sign(x) · rail | A | 45,600 | 44,992 |
| NS11 | Gaussian noise shaped to the mean T active-span spectrum, independent per channel, 3 × b_c | B | 45,600 | 44,992 |
| NS12 | common white noise 3 × b_c on all channels + independent 1 × b_c | B | 45,600 | 44,992 |

### 7.5 Adversarial rows (report only, no verdict)

These surrogates keep part of the temporal structure on purpose. A detector that uses temporal structure **should** let some of them pass. A pass here is not a fail of H3. A block here is not evidence that the detector "sees EMG". New draws: `gen("nsd_adv", M11, (kind_index, set_index, user))`; same sets and n as NS1.

| Kind | Input | Keeps | Destroys |
|---|---|---|---|
| NS13 | per-channel **block shuffle**: 250 ms blocks (50 samples; GRABMyo 512), block order permuted independently per channel | within-block autocorrelation and spectrum | slow envelope order, cross-channel alignment |
| NS14 | per-channel **phase-randomised surrogate**: rFFT amplitude kept, phases uniform, independent per channel | each channel's power spectrum and autocorrelation | envelope non-stationarity, cross-channel coupling |
| NS15 | **multivariate phase-randomised surrogate**: one random phase vector added to all channels | auto- and cross-spectra (channel correlation) | envelope non-stationarity |
| NS16 | **common block shuffle**: one 250 ms block permutation for all channels | cross-channel alignment, within-block structure | slow envelope order |
| NS5q, NS6q | NS5 / NS6 rounded to integers and clipped at ±127 (as a Myo stores them) | — | — (realism check; F6.2.10 limit) |

## 8. Report rows (no verdict)

All 10 candidates on E-QB and E-Q (labelled "not picked; exploratory" except D\*); D\* with τ V0 coupled (the coupling row); D\* without C4; each feature alone at q 0.1 %; R block B under X and P; GRABMyo Rg day 1 / day 29 (reused); M-CRA under X and P; false activations per hour at 60 rest proposals.

## 9. Generalisation check on GRABMyo (fresh signal, 2,048 Hz)

| Item | Rule |
|---|---|
| Method | The **menu index** of D\* (picked on EPN K) is refit on GRABMyo: quantiles and floors from Tg sessions 1–2 active-like spans under X_G; θ_g (M4 only) on Kg; e_min from Tg; τ_off on Kg rest (n = 108, CRC floor as F6.2.9 §8). No GRABMyo number changes the pick. |
| Fresh set G-F | Rg session 2 (day 8), runs 1–7, with the session-1 baseline; 16 people × 49 trials = 784 per kind (NS7 on all trials) |
| **G1** (stated line, not in composite N) | 0 calls on every tier-A kind on G-F. Zero-call upper 0.47 %. |
| **G2** (stated line, not in composite N) | M-BLK on G-F active-like spans: point ≤ 2.5 % |
| Report | the same lines on G-F29 (27 people, 1,323 per kind; Tg are fit people, so it is weaker), X_G accuracy and rest-as-active on G-F (16 people: no verdict), the adversarial rows |

## 10. Runtime (CPU only, one thread)

`OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `.venv/Scripts/python.exe -I`, never uv. Detached; log to `results/run.log`; checkpoints per person and per stage in `<bci-data>/derived/2026-12-25-firewall-emg-nosignal/`. The job is over 10 min, so it follows the AGENTS.md claim order: `claims.py cpu --owner claude --threads 1 --hours 4 --ram-gb 2 --note "F6.2.11 run"`, start only on exit 0, attach the pid, release at the end.

| Step | Estimate |
|---|---|
| G-S, G-E0 (hash zips and stage files) | 3–5 min |
| EPN raw pass (T, K, Q blocks A and B), §4 features | 20–35 min |
| G-R3 reproduction | 5–10 min |
| Floors, θ_g, e_min, τ_off; K no-signal set and the pick (10 candidates) | 10–20 min |
| Test no-signal sets (12 + 6 kinds × E-QB, E-Q; X and P) | 25–45 min |
| GRABMyo (Tg, Kg, Rg sessions 1–3) | 10–20 min |
| Bootstraps | < 15 min |
| **Total** | **about 1.5–2.5 h; cap 4 h** |

## 11. Outputs and privacy

| Output | Place |
|---|---|
| this prereg, `freeze.json`, `power.py`, `results/power.json` | this folder (frozen) |
| phase-2 code, synthetic-data tests, README | this folder |
| feature caches, per-trial flags, posteriors | `<bci-data>/derived/2026-12-25-firewall-emg-nosignal/` only |
| `results/summary.json`, `results/run.log`, `results/operating_points.json` | aggregates only: no user or participant number, no per-person row, no posterior, no photo. The F6.2.8 privacy check runs on every output. |

**Write-once rule** as F6.2.9 §12: exclusive-create mode; a second scoring run writes `results/summary_<n>.json`.

## 12. Power (before the freeze)

`power.py` reads no EMG file and no derived file. It reads the committed F6.2.10 `summary.json` only to assert that its constants equal the committed numbers. 400 simulated datasets per row, 1,000 bootstrap reps each. Full output in `results/power.json`.

| Line | Assumption | P(pass) | Reading |
|---|---|---|---|
| H1c | extra block Beta(m, 10), 80 % of blocked trials correct; τ cost 0 or 0.2 pp | m 0.3 %: 1.00 / 0.99; 0.5 %: 0.98 / 0.87; 0.75 %: 0.78 / 0.41; 1.0 %: 0.34 / 0.07 | the K pick limit 0.6 % (§5.2) keeps the expected cost inside the powered range |
| H2 | person rate Beta(m, κ 5 / 20), 304 × 23 | 1.0 %: 0.89 / 1.00; 1.22 %: 0.68 / 0.97; 1.44 %: 0.47 / 0.73; 1.6 %: 0.28 / 0.45 | τ_off moves τ toward the F6.2.8 value; the F6.2.8 rate was 1.37 %. H2 is **at risk** if the detector removes few rest calls |
| H3 | 0 calls | per-input leak 1e-6: P(0) 0.955; 1e-5: 0.63; 3e-5: 0.26; 1e-4: 0.01 (n 45,600) | the line is strict; one call fails the kind |
| H3b | — | max 32 calls of 45,600 (31 of 44,992) for CP upper ≤ 1e-3 | — |
| H5 | Beta(m, 10), 127 spans per person | 0.5 %: 1.00; 1.0 %: 1.00; 1.25 %: 0.89; 1.5 %: 0.51 | F6.2.10 0.37 % plus the extra block |
| S1 | confident rest calls 0.95 % of rest trials (85 / 6,992 × 23,783 / 30,443), Beta(·, 5); C4 removes a share f | f 0.2: 0.02; 0.3: 0.42; 0.4: 0.90; 0.5: 0.995 | powered only if C4 removes ≥ about 40 % |
| S2 | Beta(m, κ 5 / 20) | 0.5 %: 0.71 / 0.95; 0.7 %: 0.35 / 0.50; 0.9 %: 0.10 / 0.13 | expected underpowered (F6.2.10 S1 1.02 %) |
| S3 | P, 52 active per person, 93 % of blocked trials correct | 0.5 %: 0.90; 0.75 %: 0.45; 1.0 %: 0.11 | — |
| S4 | P, 125 spans per person | 0.5 %: 1.00; 0.75 %: 0.98; 1.0 %: 0.73; 1.25 %: 0.29 | — |
| G1 | 0 calls of 784 | zero-call upper 0.47 % | weak; one device, 16 people |
| K pick | 0 calls of 14,900 (X) / 7,500 (P) | zero-call upper 0.025 % / 0.049 % | a true leak of 1e-4 per input passes the K check with P 0.23 (X); the test set is the stricter check |

## 13. Limits stated before the run

- **No fresh Myo signal exists on disk.** Every Myo line is a reuse test (§0.1). The pick is held out (K → E-QB), but E-QB signal was read by F6.2.10.
- The only fresh signal (GRABMyo day 8) is a different device: 2,048 Hz, 28 monopolar channels, 16 people.
- The no-signal set is synthetic. A real loose or unplugged armband may differ.
- The context window (2 s ending at the span end) stands in for a rolling buffer. Real use has no cued trial.
- The adversarial rows show the limit of a temporal-structure detector: a surrogate that keeps the spectrum and the cross-spectrum is close to real EMG by construction.
- τ_off removes the coupling, but the rest rate still rests on 50 K people (F6.2.10 V2: overshoots up to 1.8× inside one group).
- C4 can only withdraw calls. It cannot catch a rest trial with real muscle activity that the decoder reads as a gesture.

## 14. Not changed after the freeze

Sources, pins, gates, splits, features, windows, quantiles, the candidate menu and its order, the pick rule and its limits, τ_off, C4 and e_min, flag order, metrics, hypotheses, pass lines, Holm families, CI rules, the no-signal and adversarial sets and the seeds are fixed here. A change needs a dated amendment in `freeze.json` before the step it changes runs. Hashes of phase-2 outputs are records, not amendments.
