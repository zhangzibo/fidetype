> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.13: why did λ fail on fresh EMG people? A held-out cause test (pre-registration)

**FROZEN 2026-12-24.** `freeze.json` holds the SHA-256 of this file, of `power.py` and `results/power.json`, and of every reused file (preregs, freeze files, results files, operating points). No phase-2 code exists. Roadmap: [F7.2.13](../../wiki/questions/firewall-science-roadmap.md#f72-main-replay).

## 0. Scope and exposure

| Item | Statement |
|---|---|
| Why this card | In F7.2.12 ([results](../../wiki/questions/firewall-fresh-emg-results.md)), G-S5 failed for C10 at T1: the realized unattended wrong rate was 13.0 % (105 of 807) against α 0.05. The results page names three candidate causes and states that F7.2.12 measured nothing that separates them. |
| Goal | Separate the three candidates with paired contrasts on the same people, the same decoders and the same slots: **(a)** in-sample optimism of λ (P_w is fit on the same session-1 runs that give the λ slots); **(b)** the decoder and channel change (P_w on 12 wrist channels); **(c)** session shift (session 1 → sessions 2–3). |
| Arm | **C10 only** (ruled), with A as a report row. C10 reads no ErrP epoch, so the ErrP side plays no part in any ruled line. D10, DH and DS (the H1b decomposition) are out of scope. |
| Not a goal | No new firewall rule is tested for a pass. The fix candidates (§8.3) are report rows only. |

### 0.1 Fresh or reused (read this before section 1)

**No signal in this card is fresh.** Every line is a reuse diagnostic. Only the splits, the slot draws and the contrasts are new.

| Set | Read before? | Role here | Label |
|---|---|---|---|
| GRABMyoFlow static, people 44–63, **session 1** (runs 1–7) | yes: F7.2.12 fit P_w on runs 3–7, built λ slots from them, and scored all 49 records for the DSa rule | fold fits, λ calibration and held-out session-1 test (§3) | **reused** |
| GRABMyoFlow static, **sessions 2–3** | yes: read once, as the F7.2.12 test set | later-session test | **reused** |
| GRABMyo v1.1.0 **Rg** (16 people), sessions 1–3 (days 1, 8, 29) | yes: F6.2.8 (R people), F6.2.11 (session 2 as G-F), F7.2.10 (drift, day 29), F7.2.12 (3 smoke stand-ins) | channel contrast C3 (§3) | **reused** |
| GRABMyo Tg (18) and Kg (9) | yes | prior X_w and X_G, floors, gate, λ_p, T, τ_off: the frozen F7.2.12 and F6.2.8 values, not refit | **reused** |
| Iwane 2023 | yes | only the virtual-subject frame of the F7.2.9 builder (pairing, reserves); no C10 decision reads an epoch | **reused** (no line) |

The F7.2.12 result is known. The causes and contrasts were chosen after it. So this card cannot confirm F7.2.12 on new data. It can only test, with pre-stated contrasts and readings, which candidate the reused data support.

## 1. Decisions in one table

| Decision | Choice |
|---|---|
| Ruled set | GRABMyoFlow people 44–63 (C1), GRABMyo Rg (C3) |
| Ruled arm | C10 at **T1** (α_T1 0.05). T0 (α_T0 0.10) is a report row |
| Estimand | **R** = realized unattended wrong commits at the tier / called slots at the tier (the G-S5 estimand of F7.2.10) |
| Conditions | C0 (reproduction), **C1** (Flow, P_w, fold cross-fit), **C2** (Flow, X_w prior only), **C3** (Rg: wrist P_w and 28-channel P, fold cross-fit) |
| H-lines | H1 shift, H2 optimism, H3 channels; one-sided; Holm at 0.05 over the three |
| Report | the cause-reading table (§8.2), C2, T0, fix candidates FX1 and FX2, the Flow-vs-Rg people row, A |

## 2. Inputs, masters and seeds

| Item | Value |
|---|---|
| Masters | Replicates **q0 … q4 = 2026122901 … 2026122905**. Spares 2026122906 … 2026122909 (an R7 stop needs an amendment). Card master **M = 2026122900**. `git grep` on 2026-12-24 finds no use of any 20261229xx value and no `ho_` purpose |
| Reproduction masters | C0 uses the F7.2.12 masters 2026122801 … 05 and its purposes, unchanged |
| New purposes | `ho_pick` (the 16 of 20 Flow people per replicate, `gen("ho_pick", M, (r,)).choice(20, 16, replace=False)`), `ho_boot` (EMG-person bootstrap, key (h, c)), `ho_boot_report`, `ho_pow` |
| Reused purposes | the F7.2.9 builder purposes with this card's masters; the F7.2.12 menus (`fe_menu`, M 2026122800) so each Flow person keeps the F7.2.12 menu; for Rg the F6.2.8 GRABMyo menus |
| Frozen constants | the F7.2.9 λ rule (CRC, α_T0 0.10, α_T1 0.05) and every F7.2.12 stack value at 2,048 Hz (X_w, λ_p, T_Pw, floors, gate, τ_off of A1); for 28 channels the F6.2.8 X_G, λ_p (`lam_p_grab`), T (`op_pg`) and the F6.2.10 / F6.2.12 GRABMyo gate and floors |

## 3. Folds and conditions

Session 1 of each person has 7 runs of each class. Runs 1–2 of rest give the baseline (unchanged). The usable runs are **3–7** (5 per class: 6 menu-candidate gestures and rest).

**Fold rotation (5 folds, no seed).** Order the runs R = (3, 4, 5, 6, 7). Fold j = 0 … 4:
- **H_j** = R[j]: the held-out session-1 test run;
- **L_j** = {R[j+1], R[j+2]} (indices mod 5): the λ calibration runs;
- **F_j** = {R[j+3], R[j+4]}: the P_w fit runs.

F_j, L_j and H_j are disjoint and cover runs 3–7. Each run is a held-out test run once.

| Condition | Decoder | λ calibrated on | Tested on | Set | Label |
|---|---|---|---|---|---|
| **C0** reproduction | P_w on runs 3–7 (F7.2.12) | runs 3–7 slots, shape (5, 20) (F7.2.12) | sessions 2–3 (F7.2.12 plan) | Flow | reused |
| **C1-out** | P_w,j fit on F_j | **λ_out,j**: slots from L_j | H_j and sessions 2–3 | Flow | reused |
| **C1-in** | P_w,j fit on F_j | **λ_in,j**: slots from F_j (in-sample, the F7.2.12 rule at the fold size) | H_j and sessions 2–3 | Flow | reused |
| **C2** | X_w (prior only; never fit on Flow) | slots from L_j | H_j and sessions 2–3 | Flow | reused |
| **C3-w** | P_w,j on F_j, 12 wrist channels (the F7.2.12 GRABMyo-fitted stack) | λ_out,j from L_j | H_j and Rg sessions 2–3 | Rg | reused |
| **C3-28** | P_j on F_j, 28 channels (the F6.2.8 recipe on X_G) | λ_out,j from L_j | H_j and Rg sessions 2–3 | Rg | reused |

- P_w,j and P_j follow the frozen P recipe (MAP pull toward the prior, the frozen λ_p, the frozen T) on the F_j windows only.
- λ slots: shape **(2, 8)** per virtual subject (2 tasks × 4 active + 1 no-action each), built from the 2 runs of L_j (or F_j for C1-in) by the F7.2.9 builder without replacement. λ_T is the F7.2.9 CRC on the T-tier called slots pooled over the 16 virtual subjects of a replicate. λ_in,j and λ_out,j use the same shape, so they rest on equal counts.
- Held-out test slots: shape (1, 4) per virtual subject per fold from H_j (1 task × 4 active + 1 no-action). Over 5 folds: 5 tasks per virtual subject.
- Sessions 2–3 test slots: the F7.2.12 clean plan (8 tasks × 4 active + 1 no-action per virtual subject), drawn once per replicate with this card's masters. Every fold model scores the same slots; R on sessions 2–3 is pooled over the 5 folds.
- Rg: the 16 virtual subjects are the 16 Rg people (no pick); Rg session 2 (day 8) and session 3 (day 29) are pooled.
- The input stack (rail rule, gate, soft flags, τ_off) is the frozen one for each decoder and set. C10 ignores soft flags (as F7.2.10).

**Rule G-I:** no test slot (H_j, sessions 2–3) informs a fit or a λ of its fold. λ_in,j is in-sample by design (it is the contrast).

## 4. What each contrast means

| Contrast | Definition (C10, T1) | Isolates | Held fixed |
|---|---|---|---|
| **Δ_S** (shift) | R_23(C1-out) − R_1h(C1-out) | session shift | decoder, λ, people |
| **Δ_O** (optimism) | R_23(C1-in) − R_23(C1-out) | in-sample optimism of λ | decoder, test slots, people, calibration count |
| **Δ_C** (channels) | R_23(C3-w) − R_23(C3-28) on Rg | 12 wrist channels against 28 channels | people, folds, test slots |
| Δ_P (personal fit; report) | R_23(C1-out) − R_23(C2) | personal fit against the prior only | λ calibration runs, test slots |
| Δ_people (report) | R_23(C1-out, Flow) − R_23(C3-w, Rg) | Flow people and device sessions against Rg | stack (not paired) |

R_1h is pooled over the 5 held-out runs; R_23 over the 5 fold models.

## 5. Gates (stop before any line is read if a gate fails)

| Gate | Rule |
|---|---|
| G-S6 | script and module hashes at run start; every pin equals `freeze.json` |
| **G-R7** | C0 reproduces F7.2.12 exactly: the q0–q4 w2048 layer SHA-256 equal the F7.2.12 `summary.json` values, and C10 T1 = 105 / 807, T0 = 60 / 752. A miss stops the run |
| G-F | per person and fold: F_j, L_j, H_j disjoint; the P_w,j fit-window hash covers F_j trials only; λ slots of C1-out / C2 / C3 come from L_j only; held-out slots from H_j only. Checked by code |
| G-OP | every fold model and every λ written to `results/operating_points.json` and hashed before any H_j or session-2 / 3 slot is scored |
| G-NC, G-SF | as F7.2.10, for arms A and C10 |
| G-N | T1 called slots: held-out session 1 ≥ 150 (Flow and Rg), sessions 2–3 ≥ 300. A miss means the line is not read (not a stop) |

## 6. Hypotheses (one-sided; Holm at α 0.05 over H1–H3)

| Id | Hypothesis | Rule | Label |
|---|---|---|---|
| **H1** | Session shift raises the C10 T1 risk on Flow | Δ_S > 0: the lower 95 % bound of the EMG-person (20) cluster bootstrap > 0; p = share of reps with Δ_S ≤ 0 | reused |
| **H2** | In-sample λ raises the C10 T1 risk on Flow sessions 2–3 | Δ_O > 0, same rule | reused |
| **H3** | 12 wrist channels raise the C10 T1 risk against 28 channels, on Rg sessions 2–3 | Δ_C > 0, same rule, Rg-person (16) clusters | reused |

Holm: sort the three p values; reject in order at 0.0167, 0.025, 0.05. The family-wise error is at most 0.05. A non-rejection is "not shown", never "absent".

## 7. Confidence intervals

- Percentile, 10,000 reps, one-sided 95 % lower bounds for H1–H3; two-sided 95 % CIs for every report row (2,000 reps).
- Cluster = EMG person. A rep brings every slot (all folds, all replicates) of the persons drawn. `gen("ho_boot", M, (h, 0))` with h = 1, 2, 3; report `gen("ho_boot_report", M, (0, i))`.
- Ratios and rates are ratios of sums inside each rep. Contrasts are paired inside each rep.

## 8. Readings (pre-stated)

### 8.1 Within-session check

**W:** R_1h(C1-out) against α_T1. "Holds within session" if the two-sided 95 % CI lower bound ≤ 0.05. "Fails within session" if the lower bound > 0.05.

### 8.2 Cause-reading table

Each row is read independently; more than one cause can be supported.

| Pattern | Reading |
|---|---|
| H1 rejects **and** W holds | **(c) session shift** is supported: λ holds on held-out runs of the same session and fails on later sessions |
| H1 rejects **and** W fails | shift is present, **and** λ fails even inside session 1: see the W-fail row |
| W fails (with or without H1) | **within-session miscalibration**: CRC fails on exchangeable-by-design held-out runs. This points to run-order drift inside session 1 or to a mismatch between the CRC loss and the G-S5 estimand; neither (a) nor (c) explains it. Report Δ_P to see whether it is tied to the personal fit |
| H2 rejects | **(a) in-sample optimism** is supported. Share of the excess: Δ_O / (R_23(C1-in) − 0.05) is reported |
| H3 rejects | **(b) the channel change** is supported (on Rg, reused). Δ_people is reported to judge transfer to Flow |
| Δ_P > 0 with the report CI above 0 (C2 safer than C1) | the personal fit, not the prior, carries the excess (a decoder cause, (b) in the wide sense) |
| R_23(C1-out) CI upper ≤ 0.05 | the cross-fit alone repairs G-S5 on Flow; with H2 not rejected, the reading is "optimism likely, not shown" |
| H1, H2, H3 all not rejected and W holds | **unresolved**: no candidate shown at this power (§9). State it plainly |

### 8.3 Fix candidates (report rows only; no rule)

| Id | Fix | Test |
|---|---|---|
| **FX1** shift margin | λ_out,j by CRC at α/2 (T1 0.025, T0 0.05) on L_j | R_23 against α_T1 0.05 |
| **FX2** later-session calibration | the F7.2.12 P_w (runs 3–7); λ by CRC on Flow **session-2** slots (shape (5, 20), runs 3–7 of session 2) | R on **session 3 only** (clean plan) against 0.05; Rg the same with day 8 → day 29 |

Session 2 has been read as a test set in F7.2.12. FX2 uses it as calibration here; the label is reused.

### 8.4 Other report rows

T0 versions of every row; arm A; the C10 lost actions and called counts per condition; Δ_people; per-fold R_1h (no person named); the C0 values.

## 9. Power (before the freeze; `power.py`, `results/power.json`)

`power.py` reads only the committed F7.2.12 and F7.2.10 `summary.json` files. It takes the F7.2.12 C10 T1 design effect (cluster SE 0.0305 against binomial SE 0.0118, ratio 2.58).

| Line | Model | Power at Holm 0.0167 / at 0.05 |
|---|---|---|
| H1 Δ_S | 0.08 (all of the F7.2.12 excess), ρ 0.3 | 0.61 / 0.78 |
| | 0.06, ρ 0.3 | 0.38 / 0.57 |
| | 0.04, ρ 0.3 | 0.18 / 0.33 |
| H2 Δ_O | 0.04, SE factor 0.5 | 0.69 / 0.84 |
| | 0.02, SE factor 0.5 | 0.21 / 0.37 |
| H3 Δ_C | 0.08, ρ 0.5 | 0.72 / 0.86 |
| | 0.05, ρ 0.5 | 0.33 / 0.52 |

Pre-stated consequences:
1. The card can show a cause that carries most of the 8-point excess. It is underpowered for a cause that carries a quarter of it.
2. "Not shown" is the likely reading for small causes. The cause table (§8.2) then reports "unresolved", not "absent".
3. The fold P_w uses 2 runs, not 5. So its accuracy is lower than in F7.2.12. Every ruled contrast is paired inside the fold models, so this lowers power but does not bias Δ_S, Δ_O or Δ_C.

## 10. Runtime and stop rule (CPU only, one thread)

| Step | Estimate |
|---|---|
| C0 reproduction (F7.2.12 derived features, cached) | about 5 min |
| Fold fits: (20 Flow + 16 Rg × 2 decoders) × 5 folds | about 10 min |
| Layers and C10 replays: 4 conditions × 5 replicates × (calibration + held-out + sessions 2–3) | about 20 min |
| FX1, FX2, bootstraps | about 15 min |
| **Total** | **about 50 min** |

- Environment: `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `.venv/Scripts/python.exe -I`, never uv.
- Claim: a CPU claim via `tools/session/claims.py` (owner claude, 1 thread, 4 h, RAM at least 2 GB, or the smoke peak + 0.5 GB if higher).
- The stop rule is 3 h: nothing partial is scored. Per-stage pickles are the checkpoints.

## 11. Outputs, logging and privacy

- Write-once: `results/summary.json`, `results/operating_points.json`, `results/run.log` (a rerun writes `_<n>`).
- Aggregates only. No person, participant number or per-person row in any committed file; a privacy key check stops the run otherwise.
- Never read `subject-info.csv`, `participant_info.csv`, images or PDFs. Never copy person metadata.
- Local derived files: `<bci-data>/derived/2026-12-29-firewall-heldout-cause/` only. The F7.2.12 derived folder is read only.

## 12. Limits stated before the run

- No fresh signal. The F7.2.12 result shaped the questions.
- The fold P_w uses 2 runs; λ uses 2 runs (32 or so T1 calibration slots per replicate). Both are smaller than in F7.2.12.
- Flow sessions 2–3 are at most 3 days after session 1; Rg sessions are 7 and 28 days after. So "shift" means different things on the two sets.
- H3 is on Rg people, not Flow people. The Flow channel contrast is impossible (Flow has no forearm channels).
- C10 only: the ErrP veto, the soft confirm and the H1b cost decomposition are not tested.
- Held-out runs inside session 1 are exchangeable by design only if run order does not matter; W tests that.

## 13. Not changed after the freeze

Sets and roles, folds, conditions, shapes, decoders and their frozen values, arms, masters and purposes, gates, H-lines, the Holm rule, CI rules, the readings of §8 and the fix candidates. A change needs a dated amendment in `freeze.json` before the change takes effect.
