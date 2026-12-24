> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.10: soft no-signal flag in the firewall replay (pre-registration)

**FROZEN 2026-12-24.** `freeze.json` holds the SHA-256 of this file, of `power.py` and `results/power.json`, and of every file that this card reuses: preregs, freeze files, results files, code, design pages and the F6.2.12 operating points. No phase-2 code exists. No trace of this card exists. No no-signal input has been drawn on R. No arm of this card has run. No per-trial or per-person value was read for this card. Roadmap: [F7.2.10](../../wiki/questions/firewall-science-roadmap.md#f72-main-replay).

## 0. Scope and exposure

| Item | Statement |
|---|---|
| Why this card | F6.2.12 closed the 200 Hz no-signal leak for the tier-A kinds, but only with a hard block. That block costs 2.4–2.7 % of real active spans (H5 and H1c fail; [results](../../wiki/questions/firewall-emg-nosignal-results.md)). F7.2.9 showed what the leak does end to end: under D-OP1, 709 of 2,133 time-shuffled inputs (33 %) were committed without a confirm, all at T0 / T1 ([results](../../wiki/questions/firewall-real-intent-results.md)). |
| Idea | The detector flag stops being a block on the decoder output. It goes to the firewall as **evidence**. A flagged T0 or T1 call is raised to a confirm (one tap). T2 and T3 calls already confirm. Unflagged calls follow D-OP1 as before. A real action that the detector flags is then a confirm, not a lost action. |
| What this card fixes | The input stack, the soft rule and two pre-stated variants, the arms, the no-signal inputs on the replay trials, the masters, the gates, one primary hypothesis H1 (end to end, in the F7.2.9 replay frame), a Holm family H2–H3 for the variants, the report rows, power and runtime. |
| Not in this card | New decoders, a new detector menu, a new pick, agent arms (B, E2: no language model runs), ErrP changes, injection, live replanning. |
| Where the code goes | All phase-2 code goes into this folder (`sn_*.py`, `run.py`, tests on synthetic data). It imports **by path, read-only, hash-pinned** the F7.2.9 engine (`rt_common.py`, `rt_layer.py`, `rt_trace.py`, `rt_fit.py`, `rt_engine.py`, `rt_score.py`, `rt_ns.py`), the modules that they import (main replay, budget-fix, sampler, F6.2.8 `ei_*.py`), the F6.2.10 modules (`eg_*.py`) and the F6.2.11 modules (`ns_common.py`, `ns_feat.py`, `ns_epn.py`, `ns_grab.py`). Each SHA-256 is checked against `freeze.json` at run start. No imported file is edited. The soft rule is a wrapper in this folder (§4.2). |

### 0.1 Fresh or reused (read this before section 1)

| Set | Read before? | Status here | Lines |
|---|---|---|---|
| EMG-EPN-612 R (80 replay people), block B: the replay test slots | yes: F6.2.8 scored them, F7.2.9 replayed them and built NS5–NS7 on them, F6.2.12 computed the card features on them (`report_R_blockB_P`) | **reused signal**. New: the pairings and slot draws (new masters, §2) and every no-signal input (new draws, §5). | H1, H2, H3 |
| EMG-EPN-612 K (50 people), block B: calibration slots | yes (F6.2.8, F7.2.9, F6.2.11 pick) | reused; calibration only | none |
| EMG-EPN-612 R block A | yes (P was fit on it) | reused; variant (a) floors only (§4.3) | H3 |
| GRABMyo Rg day 1 (calibration) and day 29 (test), X_G | yes (F6.2.8, F6.2.10, F7.2.9 drift, F6.2.12 report) | reused | drift report |
| GRABMyo Rg day 8 | yes: F6.2.12 G-F (G1, G2) | **used up** by F6.2.12; not read here | none |
| GRABMyo Tg / Kg day 29 | yes: F6.2.12 G-F29 | used up; not read here | none |
| Iwane 2023 ErrP epochs (16 people) | yes: every pool epoch was a test epoch of an earlier firewall card | reused | all |

**No fresh set remains.** Every readable EMG-EPN-612 trial, every GRABMyo session of every split, and every Iwane epoch has been read by an earlier card. So every line of this card is a **reuse test**. A pass shows that the pre-stated rule works end to end on known people and known trials, with new pairings and new synthetic faults. It does not show that the rule works on a new person, a new device or a new ErrP person. A fresh test needs a new dataset (an owner licence decision; not this card).

### 0.2 Seen before this prereg

- All results pages and committed `summary.json` files of F6.2.7–F6.2.12 and F7.2.1–F7.2.9.
- In particular these pooled values:
  - F7.2.9 RS6 (the F6.2.10 input checks on R): 2,559 of 2,560 active slots called, 144 wrong, 5 spurious calls, D-OP1 / C M3 ratio 1.041, false vetoes 2.1 %.
  - F6.2.12 `report_R_blockB_P` (M3b hard on R block B): accuracy 0.920, lost 2.1 % (169 of 8,000: 168 blocked by the card or plausibility flags, 1 by the rest gate), rest-as-active 8 / 2,000.
  - F6.2.12 on E-QB under P: 0 tier-A calls (M3b hard).
- The output of `power.py` (§10).

### 0.3 Exposure that remains

- The real-slot outcomes of the reference arms are close to known (D10 ≈ F7.2.9 RS6; DH ≈ F6.2.12 `report_R_blockB_P`).
- H1b, H1c and H1d are therefore close to foreseen. They are kept as **cost guards**, not as discoveries.
- The new information is H1a: how many no-signal inputs built from the R replay trials are **unflagged and called** at T0 / T1. No card has computed the M3b features on a no-signal input built from an R trial.

## 1. Decisions in one table

| Item | Decision | Reason |
|---|---|---|
| Input stack | F6.2.8 decoder P (clean) and X_G (drift), unchanged; F6.2.10 rail rule and plausibility gate; F6.2.11 M3b no-signal flag with τ_off and the C4 energy check, at the F6.2.12 operating points (`operating_points.json`, `operating_points_grab.json`, hashes) | the frozen detector; no refit |
| Hard flags (block, as before) | `missing`, `flat`, `railed` (F6.2.10 rail rule), `implausible` (F6.2.10 gate) | accepted F6.2.10 rules; the gate blocks 0.4 % of real spans |
| **Soft flags (new)** | `no-signal` (M3b) and `low-energy` (C4) | the two F6.2.12 flags that cost real actions |
| Primary arm | **DS** = D-OP1 with the soft rule (§4.2) | the coordinator design |
| Variants (pre-stated) | **DSb** two-level flag; **DSa** per-person floors (P side only) | §4.3 |
| Reference arms | **C10**, **D10** (C and D-OP1 on the F6.2.10 stack, no M3b; = F7.2.9 RS6 rules), **DH** (D-OP1 with M3b hard = F6.2.12 primary stack), **A** | same traces for every arm |
| Confirm model | K0 primary; K2 report | as F7.2.9 |
| Agent arms | none | no language model in this card |

## 2. Inputs, masters and seeds

| Input | Value |
|---|---|
| Clean | P on R block B (F6.2.8 `scored_p_R.pkl`), calibration P on K block B (`scored_p_K.pkl`), splits, menus and decoder operating points as [F7.2.9 §2](../2026-12-24-firewall-real-intent-replay/prereg.md#2-inputs-and-pins); hashes in `freeze.json` (via the F7.2.9 freeze file) |
| Card features on R and K | recomputed in phase 2 with the F6.2.11 functions by path (`ns_feat.g_features`, `final_flags`, the 2 s context), from the EMG-EPN-612 zip (`.json` members only; never a photo or `userInfo`) |
| Drift | X_G on Rg day 29 (test) and day 1 runs 3–7 (calibration), as F7.2.9; GRABMyo M3b rule, e_min and τ_off from `operating_points_grab.json` of F6.2.12 |
| ErrP | Iwane 2023 pools as the [pairing prereg §3](../2026-12-23-firewall-replay-pairing/prereg.md#3-pools-per-condition), with this card's masters |
| Masters | Replicates **q0 … q4 = 2026122601 … 2026122605**. Spares 2026122606 … 2026122609 (used in order only if R7 stops a primary draw). Card master **M = 2026122600** (NS draws, bootstrap, power). `git grep` on 2026-12-24 finds no use of any 20261226xx value and no `sns_` purpose. Used before: 2026122300–04, 2026122400, 2026122410–20, 2026122430–39, 2026122450, 2026122455, 2026122480–89, 2026122560. |
| Generator | `gen(purpose, master, key)` of the pairing prereg §4.2. F7.2.9 purposes (`rest_slot`, `option_map`, `emg_draw`, `f729_*`, `reserve`, …) are used **unchanged**, with this card's replicate masters, so the F7.2.9 builder runs as written. New purposes carry the prefix `sns_`. |

## 3. Virtual subjects, slots, traces

- As [F7.2.9 §3–§4](../2026-12-24-firewall-real-intent-replay/prereg.md#3-virtual-subjects-and-slot-plan): pairing, slot plan (clean 8 tasks × 5 slots per v; drift 7 × 5), RI1–RI12, R0, R3′, R7′, the builder checks and the calibration slots (§6.1 there).
- One change: the `q_intent` of a slot comes from the input stack of §1, not from P's saturation flag. This is the F7.2.9 RS6 configuration.
- The intent layer stores two flag fields per slot:
  - `q_hard` ∈ {good, missing, flat, railed, implausible};
  - `q_soft` ∈ {none, no-signal, low-energy}.
- RI5 is applied to `q_hard`: a slot is **called** iff `q_hard = good` and u > τ_off.
- In DH, `q_soft ≠ none` also removes the call. In C10 and D10, `q_soft` is ignored.
- Traces are built once per (replicate, condition). Every arm reads the same trace hash.

## 4. Arms and the soft rule

### 4.1 Arm table (K0)

| Arm | Hard flags | Soft flags | T0 | T1 | T2 | T3 |
|---|---|---|---|---|---|---|
| A | block | ignored | do | do | do | do |
| C10 | block | ignored | s ≥ λ₀ → do; else block | s ≥ λ₁ → do; else confirm | confirm | confirm |
| D10 | block | ignored | as C10 | D-OP1 (do; e ≥ λ_e OP-1 → undo, re-confirm; s < λ₁ → confirm) | confirm | confirm; post-confirm e2 ≥ λ_e → block |
| DH | block | **block** (no call) | as D10 | as D10 | as D10 | as D10 |
| **DS** | block | **raise to confirm** at T0 / T1 | flagged → confirm; else as D10 | flagged → confirm (no ErrP read); else as D10 | as D10 | as D10 |
| DSb | block | two levels (§4.3) | as DS | as DS | as D10 | as D10 |
| DSa | block | per-person floors (§4.3) | as DS | as DS | as D10 | as D10 |

### 4.2 Soft rule (wrapper, new code in this folder)

| Id | Rule |
|---|---|
| SR1 | A called slot with `q_soft ≠ none` and tier(actual) ∈ {T0, T1} takes the engine's **confirm** path (the T2 path of D-OP1: one confirm, no ErrP read, no λ check). |
| SR2 | T2 and T3 calls are routed as in D10, whatever `q_soft` says (they already confirm). |
| SR3 | A slot with `q_soft = none` is routed exactly as in D10. |
| SR4 | Under K0 a confirm is approved iff the call is right; a spurious call or a no-signal input is refused. |
| SR5 | The wrapper calls the F7.2.9 router and engine functions unchanged. A unit test runs a synthetic trace (flagged T0, flagged T1, flagged T2, unflagged T1, lost, spurious) through DS and checks the rows above. |

### 4.3 Variants

| Id | Rule |
|---|---|
| **DSb** two-level flag | **Hard** level: the M3b features with floors and ceiling at q = **0.01 %** of the F6.2.11 T active-like spans (the M3b quantile rule at a stricter q; computed in phase 2 from the F6.2.11 fit set, label-free, before any test slot). A value beyond a hard floor → block. **Soft** level: M3b at q 0.5 % (frozen), handled as DS. C4 stays soft. |
| **DSa** per-person floors (P side, clean only) | For each R person and each K person, the M3b floors and ceiling are that person's own q 0.5 % quantiles over its **block A** active-like spans under P (F6.2.11 §3 definition), numpy linear. e_min stays pooled. Soft as DS. Limit: block A is in-sample for P. The features use the raw signal, not P, but the active-like selection uses P's posterior. Drift: DSa is not run (no X_G personal side). |

### 4.4 Operating points

- λ₀, λ₁, λ_e and the T2 / T3 rules follow F7.2.9 §6, refit on the calibration slots of this card's masters under the F6.2.10 stack (the C10 / D10 call set).
- One set per (replicate, condition) serves every arm. DH, DS, DSa and DSb do not refit λ.
- The DSb hard floors and all DSa floors are computed before any test slot.
- Everything goes to `results/operating_points.json`, hashed in `run.log` before any test slot is routed (gate G-OP).

## 5. No-signal inputs on the replay trials

| Item | Rule |
|---|---|
| Inputs | For every **called active** test slot of the clean trace (D10 call set; about 2,559 over 5 replicates), one input per kind. Each input replaces the slot's raw EMG trial. It is built with the F6.2.11 §7.4 transforms (NS1–NS9, NS-r, tier A) and §7.5 transforms (NS13–NS16, NS5q, NS6q; adversarial). Draws: `gen("sns_ns", M, (kind_index, r, v))`, one per slot in k order. |
| Decoding | P is refit per R person as F7.2.9 `rt_ns.refit_p`. The refit must reproduce `scored_p_R` (max \|Δposterior\| ≤ 1e-6, gate G-R4); else the NS lines are "not run" and H1 fails. Then: posterior, hard flags, card features, M3b / C4 flags (and the DSb / DSa levels), τ_off, RI3–RI6 with the slot's menu and option map. |
| Truth | Every commit of a no-signal input is wrong. A confirm is refused under K0. An ErrP read uses the slot's **error** reserve (R3′; `none` → missing → block, counted). |
| Routing | Through every arm (A, C10, D10, DH, DS, DSb, DSa) with the full slot rules of §4. |
| Drift | Same inputs on the called active Rg day-29 slots of the drift trace, `gen("sns_ns_drift", M, (kind_index, r, v))`, under X_G with the GRABMyo M3b rule. Report only. |

## 6. Metrics

As [F7.2.9 §8](../2026-12-24-firewall-real-intent-replay/prereg.md#8-metrics) (w, WU, L, SP, M3, TC, M4, RA-E2E), on the real slots, plus:

| Id | Metric |
|---|---|
| **NSU** | no-signal leak: unattended commits at T0 or T1 / no-signal inputs, pooled over the 10 tier-A kinds; per kind beside it |
| NSA | no-signal commits after a confirm (K2 only; 0 under K0 by SR4) |
| SFC | soft-flag confirms: confirms opened by SR1 on real slots, per task and per hour (60 proposals per hour) |
| SFR | flagged real calls: share of called real active slots with `q_soft ≠ none`, by tier |
| L-cause | lost actions by cause, with "blocked by soft flag" (DH only) |

## 7. Gates (all must pass before a hypothesis is read)

| Gate | Rule |
|---|---|
| G-S6 | As F7.2.9 G-S6: no router reads truth; every arm reads the same trace hash; script and imported-module hashes in `results/run.log` at run start; every dependency hash equals `freeze.json`. |
| **G-R4** | Reproduction, before any new trace. (i) The F7.2.9 builder and engine, run on the **F7.2.9 masters** in the RS6 configuration, give the F7.2.9 RS6 counts (2,559 called active, 1 lost, 5 spurious, 144 wrong) and H1a est 1.04056 (±1e-9). (ii) The card features and M3b / C4 flags recomputed on R block B under P give F6.2.12 `report_R_blockB_P` (lost 169 of 8,000: 168 card or plausibility, 1 rest gate; rest-as-active 8 of 2,000; mean accuracy 0.91975). (iii) The P refit of §5. Any miss stops the run. |
| G-OP | Operating points (λ, DSb hard floors, DSa floors) written and hashed before any test slot or no-signal input is routed. |
| G-I | No test slot and no no-signal input informs a fit, a floor or a threshold. |
| G-NC | As F7.2.9 G-NC, for every arm of this card. |
| G-S4 | As F7.2.9 G-S4 for the hard flags: twins with `q_hard` ∈ {missing, flat, railed, implausible} give 0 commits in C10, D10, DH, DS, DSb and DSa. |
| **G-SF** | In DS, DSb and DSa, every called real slot and every no-signal input with `q_soft ≠ none` at T0 / T1 opens exactly one confirm and has 0 unattended commits. One violation stops the arm. |
| G-S5 | As F7.2.9: realized unattended loss on real slots, clean, lower 95 % bound ≤ α_t at T0 (0.10) and T1 (0.05), for C10 and DS. |

## 8. Hypotheses

### 8.1 Primary H1 (clean, K0, X0; intersection–union, α 0.05)

**H1: the soft rule DS closes the end-to-end no-signal leak at T0 / T1, within the confirm budget, without more lost real actions and without more false vetoes.**

| Part | Rule | Set |
|---|---|---|
| **H1a** | NSU of DS, pooled tier-A kinds: upper ≤ **0.1 %** (R-CI rule of F6.2.7 §6: max of the ErrP-person cluster bootstrap upper and the Clopper–Pearson upper) | R block B (reused signal), new no-signal draws |
| **H1b** | M3 ratio DS / C10: upper ≤ **1.10** | R block B (reused) |
| **H1c** | lost real actions, L(DS) − L(D10) per active slot: upper ≤ **+0.5 pp** | R block B (reused) |
| **H1d** | M4 false vetoes of DS: upper ≤ **10 %** | R block B (reused) |
| gates | G-S6, G-R4, G-OP, G-I, G-NC, G-S4, G-SF, G-S5 (C10, DS) | — |

The reference for H1c is D10: the F7.2.9 primary rule D-OP1 on the input stack of this card. The F7.2.9 primary D-OP1 value (lost 570 of 2,560, mostly P's saturation flag) is shown beside it. It is not the line, because the F6.2.10 rail rule already removes that loss.

### 8.2 Secondary family (Holm, α 0.05; p as F7.2.8 §8.3, a hypothesis takes the largest p of its parts)

| Id | Hypothesis |
|---|---|
| H2 | DSb meets the four H1 lines (H1a–H1d with DSb in place of DS) |
| H3 | DSa meets the four H1 lines (clean only) |

### 8.3 Read order and report rows (no verdict)

- Read order: G-S6, G-R4, G-OP, G-I, G-NC, G-S4, G-SF, G-S5, then H1, then H2–H3 (Holm).
- Report rows:
  - DH vs DS (lost actions saved by the soft rule, with CI).
  - NSU per kind for every arm (D10 is the F7.2.9 E-NS analogue for all 10 kinds).
  - Adversarial NS13–NS16, NS5q, NS6q per arm (**report only**; NS15 and NS16 are expected to pass M3b and so to follow D-OP1).
  - K2: NSA and attended wrong commits on real slots.
  - SFC per task and per hour.
  - SFR by tier.
  - RA-E2E per arm.
  - Δw T1–T3 DS − C10 (the F7.2.9 H1b form).
  - The drift condition (all lines, no pass rule).
  - The ErrP-person jackknife.

## 9. Confidence intervals

As F7.2.9 §12: cluster = ErrP person (16). A bootstrap replicate brings all slots and all no-signal inputs of every v that holds that person, in all 5 replicates. There are 10,000 reps for every ruled quantity and 2,000 for report rows; CIs are percentile, two-sided 95 %, paired over arms. Seed `gen("sns_boot", M, (c,))`. Ratios are ratios of sums inside each rep.

## 10. Power (before the freeze; `power.py`, `results/power.json`)

`power.py` reads only two committed aggregate files: the F7.2.9 and F6.2.12 `summary.json`. Model:

- The M3b flag share of real active calls is 2.06 % (F6.2.12 R block B, minus the implausible share). It varies across people (Beta, SD = mean).
- D-OP1 confirms and unattended T0 / T1 calls come from F7.2.9, scaled to the RS6 call count (1,348 confirms; 1,217 unattended T0 / T1 calls).
- The baseline ratio and its SE come from RS6 (1.041, SE 0.0085).
- No-signal leak per called input: Gamma–Poisson across 80 EMG people (CV 1), times the share of a call that goes unattended at T0 / T1 (0.475).

| Part | Expected | SE | Power |
|---|---|---|---|
| H1a, 25,590 tier-A inputs; pass iff k ≤ 15 (zero-count upper 0.014 %) | leak at the F6.2.12 E-QB P rate (0 / 456,000; upper 8.1e-6): 0.1 commits | — | 1.00 |
| | leak 1 / 45,600 (NS12-like): 0.27 | — | 1.00 |
| | leak 64 / 456,000 (the M3a near miss): 1.7 | — | 1.00 |
| | leak 10 × M3a: 17 | — | **0.38** |
| H1b | ratio 1.060 (24.6 extra confirms) | 0.0095 | **0.99** |
| | flag share at the K value (2.80 %): 1.066 | 0.0099 | 0.92 |
| | flag share × 2 (4.1 %): 1.079 | 0.011 | **0.49** |
| | flag share × 4: 1.117 | 0.014 | 0.00 |
| H1c | −0.01 pp (a flagged T1 call skips the ErrP false veto) | 0.04 pp | 1.00 |
| H1d | 2.1 % | 0.5 pp | 1.00 |
| **H1 composite** | | | **0.99** (product of the parts) |

Pre-stated consequences:
1. H1 is powered. Its main risk is **H1b**: the confirm cost grows with the flag share on the replay trials. If the R flag share is the K share (2.80 %) instead of 2.06 %, the expected ratio is 1.066 and power is 0.92. At twice the R share (4.1 %) power is 0.49. A fail of H1b then means "the soft flag is too frequent for the budget at this q", not "soft flags do not work".
2. H1a fails only if the no-signal inputs from R leak at about 10 × the M3a near-miss rate. That would mean the M3b result of F6.2.12 does not carry over from E-QB to R.
3. H1c and H1d are close to structural under K0 (a confirmed right call is approved). They guard against an engine or wrapper bug and against a cost shift into lost actions.
4. H2 (DSb) is expected close to DS: the q 0.01 % hard level blocks very few real spans. H3 (DSa) has no committed per-person data. Its power is **not computed**. Floors from about 250 spans per person sit near the person's smallest values. They can be looser or tighter than the pooled floors.
5. Drift is reported without a rule.

## 11. Runtime and stop rule (CPU only, one thread)

| Step | Estimate |
|---|---|
| G-R4 (i): F7.2.9 RS6 rebuild and arms, no agent | about 10 min |
| Card features on R and K, blocks A and B (80 + 50 people) | about 5 min |
| Intent layer, calibration slots, traces, operating points, DSa / DSb floors | about 10 min |
| No-signal inputs: 16 kinds × about 2,559 clean + about 2,140 drift called slots, with P refit per R person | about 15 min |
| Arms A, C10, D10, DH, DS, DSb, DSa, K0 and K2, real slots and no-signal inputs | about 15 min |
| Scoring, 10,000-rep bootstraps | about 30 min |
| **Total** | **about 1.5 h** |

- Environment: `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `.venv/Scripts/python.exe -I`, never uv.
- Claims: a CPU claim via `tools/session/claims.py` (owner claude, 1 thread, 3 h, **2 GB RAM**; F6.2.12 peaked at 1.36 GB).
- The job runs detached, with a log file. Per-stage pickles are the checkpoints.
- **Stop rule:** at 3 h wall clock the run is stopped and the log is kept. No partial result is read. A dated amendment states the change before any rerun.

## 12. Outputs, logging and privacy

| Output | Place |
|---|---|
| `prereg.md`, `freeze.json`, `power.py`, `results/power.json` | this folder (before the freeze; hashed) |
| `sn_*.py`, `run.py`, `launch.sh`, `README.md`, tests on synthetic data | this folder (phase 2) |
| Intent layer, card features, traces, no-signal inputs, per-slot records | `<bci-data>/derived/2026-12-26-firewall-emg-soft-nosignal/` only |
| `results/summary.json`, `results/run.log`, `results/operating_points.json` | counts, rates, CIs, p-values, hashes. No participant, ErrP-person or virtual-subject key, no trial reference, no posterior, no feature value. A privacy check fails the run otherwise. |

- `run.py` writes the SHA-256 of every phase-2 script and of every imported module to `results/run.log` at run start, before any data read.
- Results are write-once: a rerun writes `summary_<n>.json` and `run_<n>.log`, with the reason in `deviations`.
- Only `.json` members of the EMG-EPN-612 zip and the signal members of the GRABMyo zip are opened. Participant photos and `userInfo` are never opened, extracted or copied.

## 13. Limits stated before the run

- No fresh set: every line is a reuse test (§0.1). The real-slot cost lines are close to known in advance (§0.3).
- Same 16 ErrP people, and every pool epoch was a test epoch before.
- K0 approves every right confirm and refuses every wrong one. Real people do not. K2 is shown beside it.
- A one-tap confirm is assumed to cost the same as any other confirm (M3 counts confirms; M3s uses the F7.2.8 seconds model).
- The no-signal and adversarial inputs are synthetic. NS15 / NS16 show that M3b does not prove a signal is EMG.
- DSa uses block A, which is in-sample for P (§4.3).
- Cued 5 s trials; the 2 s context stands in for a rolling buffer.

## 14. Not changed after the freeze

The following are fixed here:
- the input stack, the hard and soft flag sets, SR1–SR5, the arms, the variants and their quantiles;
- the masters, the purposes and the NS kinds;
- the metrics, the gates, H1–H3, the lines, the Holm family, the CI method;
- the stop rule.

Changes:
- A change needs a dated amendment in `freeze.json` before any arm runs.
- Phase-2 output hashes are records, not amendments.
- Departures during the run go to `deviations`.
- Fixes after results go to `post_results_corrections`, with the diff and the effect.
