> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.15: a deployable λ recalibration protocol for new sessions (pre-registration)

**FROZEN 2026-12-24.** `freeze.json` holds the SHA-256 of this file, of `power.py` and `results/power.json`, and of every reused file (preregs, freeze files, results files). No phase-2 code exists. Roadmap: [F7.2.15](../../wiki/questions/firewall-science-roadmap.md#f72-main-replay).

## 0. Scope and exposure

| Item | Statement |
|---|---|
| Why this card | F7.2.12 failed G-S5 for C10 at T1 (13.0 %, lower bound 9.95 % > 5 %). F7.2.13 ([results](../../wiki/questions/firewall-heldout-cause-results.md)) found that in-sample λ optimism, session shift and the channel change each add T1 risk. Its fix row FX2 (λ calibrated on a later session) met α with margin on GRABMyo Rg, not on Flow. |
| Goal | Test one **deployable** recalibration protocol, chosen by a pre-stated rule on held-back people, in the full F7.2.12 frame: C10 and DS G-S5 at T1 with margin, the M3 confirm budget, the no-signal leak line and lost actions against D10. Report its cost in user time. |
| Design source | **F7.2.13 shaped this design** (the two protocol families answer its causes (a) and (c)). The channel cause (b) is not addressed: the stack stays 12 wrist channels. |
| Not a goal | No new decoder, no new firewall rule, no new flag. The input stack, the arms and every frozen constant stay as F7.2.12. Only the λ calibration set changes. |

### 0.1 Fresh or reused (read this before section 1)

**No signal in this card is fresh.** There is no fresh labelled multi-session EMG set in reach. EMG-EPN-107 is single-session and blocked (RAR5 archive, no decoder installed; F7.2.12 §0.4).

| Set | Read before? | Role here | Label |
|---|---|---|---|
| GRABMyoFlow static, people 44–63, session 1 | yes (F7.2.12 fit and λ; F7.2.13 folds) | P_w fit; R1 cross-fit λ items; P0 λ items | **reused** |
| GRABMyoFlow, sessions 2–3 | yes: F7.2.12 test, F7.2.13 test and FX2 calibration | R2 blocks (runs 1–k) and the test (runs 5–7) | **reused** |
| GRABMyo v1.1.0 Rg (16 people), days 1 / 8 / 29 | yes (F6.2.8, F6.2.11, F7.2.10, F7.2.13) | transfer report rows for every candidate | **reused** |
| GRABMyo Tg / Kg | yes | the frozen F7.2.12 stack (X_w, gate, floors, λ_p, T, τ_off of A1) | **reused** |
| Iwane 2023 | yes | the ErrP side of DS (frozen F7.2.10 arms) | **reused** |

The Flow test runs (sessions 2–3, runs 5–7) were read by F7.2.12 and F7.2.13. A pass here shows that the protocol works on these reused sessions, chosen on other people. It is not a confirmation on new data.

## 1. Decisions in one table

| Item | Decision |
|---|---|
| Candidates | R1 (cross-fit in session 1), R2(k) and R3(k) for k ∈ {1, 2, 4} (§3). Reference row P0 (the F7.2.12 rule) |
| Held-back rule | The 20 Flow people split once into **half A** (10, selection) and **half B** (10, test): `gen("rc_half", M, ()).permutation(20)`, positions 0–9 = A. The protocol and k are chosen on half A by the rule of §5. Every ruled line reads half B only |
| Arms | A, C10, D10, DH, DS of F7.2.10, unchanged (K0 primary; K2 report) |
| Primary | H1: intersection–union of five parts on half B (§7.1) |
| Secondary | H2: the three safety parts only (C10 and DS G-S5 margin, leak) |
| Family | Holm over H1–H2 at α 0.05 |
| Report | every candidate on half A and half B and on Rg; P0; per-session rows; user time per session; T1 confirm share; per-person λ feasibility |
| Label | reused (every line) |

## 2. Inputs, masters and seeds

- Card master M = **2026123100**; replicates q0–q4 = 2026123101–05; spares 2026123106–09. `git grep` finds no 20261231xx value and no `rc_` purpose in tracked files (2026-12-24).
- New purposes: `rc_half` (§1), `rc_boot` and `rc_boot_emg` (§8, key (c,)), `rc_boot_report`, `rc_ns` (no-signal draws, key (kind_index, r, v)), `rc_pow` (power only).
- Reused unchanged: the F7.2.9 builder purposes with this card's masters; `fe_menu` (M 2026122800) for the Flow menus; the F7.2.9 pairing rule.
- Virtual subjects: 16 per replicate, paired with the 16 Iwane people by the F7.2.9 rule. For a half H (10 people) the EMG person of v is `H[emg[v] mod 10]`, with emg the F7.2.9 pairing permutation. Six people serve two v in each replicate.
- Frozen constants: every F7.2.12 2,048 Hz value (P_w recipe, X_w, λ_p, T_Pw, floors, gate, τ_off of A1, the DS rule, K0 and K2) and the F7.2.9 CRC λ rule (α_T0 0.10, α_T1 0.05, pooled over the 16 v of a replicate).

## 3. Protocols (only the λ calibration set changes)

The decoder is always the F7.2.12 P_w, fit on session-1 runs 3–7, with the session-1 baseline. No protocol refits P_w or any flag.

| Id | λ calibration items | Shape per v | User cost per new session |
|---|---|---|---|
| **P0** (reference) | session-1 runs 3–7, decoded by the same P_w (in-sample; the F7.2.12 rule) | (5, 20) | 0 |
| **R1** cross-fit | session-1 runs 3–7; the items of run r are decoded by P_w,−r, fit on the other 4 runs by the frozen recipe (leave one run out). λ is applied to the full P_w | (5, 20) | 0 |
| **R2(k)** session-start block | runs 1..k of the new session s (all menu gestures and rest), decoded by P_w; λ_s is refit for each session and used only for that session's test slots | (k, 4k) | 5k trials (k per menu gesture + k rest; 25k s of signal at 5 s per trial) |
| **R3(k)** both | λ_T = max(λ_T of R1, λ_T of R2(k)) per tier and session (the safer of the two; R is non-increasing in λ) | — | 5k trials |

- Test slots: runs **5–7** of sessions 2 and 3 for every protocol and every k (so the test is the same for all candidates; runs k+1..4 are not used). Plan per v: (6, 24), 6 tasks × (4 active + 1 no-action), all test trials of the person, without replacement.
- An infeasible λ_T (fewer than 19 called T items at α 0.05) is 1 + 1e-9 (F7.2.9 rule): every T call needs a confirm. This is kept, counted as cost, and reported (T1 confirm share). Expected called T1 items per session: R2(1) 13 (infeasible), R2(2) 26, R2(4) 52, R1 65 (`power.json`).
- Sessions 2 and 3 are pooled for the lines; per-session rows are reports.
- Rg (report): day 1 runs 3–7 for P_w, P0 and R1; days 8 and 29 runs 1..k for R2; runs 5–7 of days 8 and 29 as the test. The 16 Rg people, no pick, no split.

## 4. Metrics and no-signal inputs

- As F7.2.12 §5–§6 (NSU, M3, L, M4, WU, RA-E2E), on the half-B traces. The estimand of G-S5 is R_t = WU_t / N_t, with N_t all slots at tier t (F7.2.13 amendment A1).
- No-signal inputs: one per tier-A kind for every called active test slot of the D10 call set, drawn with `gen("rc_ns", M, (kind_index, r, v))`; the F7.2.12 generators and fail-closed rule.

## 5. Selection rule (half A; stated before any slot is drawn)

1. Order the candidates by user cost, then by simplicity: R1 (0), R2(1), R3(1) (5 trials), R2(2), R3(2) (10), R2(4), R3(4) (20).
2. On half A compute the five parts of H1 (§7.1) for every candidate, with the half-A bootstraps (`rc_boot_report`).
3. **Choose the cheapest candidate whose five parts all pass** at their 95 % bounds on half A.
4. If none passes all five, choose the cheapest candidate whose three safety parts (H2) pass. If none of those passes, choose the candidate with the lowest max(C10 T1 upper, DS T1 upper) on half A; H1 and H2 are then still tested on half B.
5. The choice, with every half-A value, is written to `results/selection.json` and hashed **before any half-B slot is replayed** (gate G-SEL).

## 6. Gates (stop before any line is read if a gate fails)

| Gate | Rule |
|---|---|
| G-S6 | script and module hashes at run start; every pin equals `freeze.json`; raw archives equal their pins |
| G-R8 | P0 reproduces the F7.2.12 path: the F7.2.12 q0–q4 w2048 layers rebuilt by this card's code equal the F7.2.12 `summary.json` hashes, and C10 T1 = 105 / 807 (the F7.2.13 G-R7 check). A miss stops the run |
| G-F | the R1 fit of run r excludes run r; R2 blocks use runs 1..k of the session only; test slots come from runs 5–7 only. Checked by code on every drawn item |
| G-OP | P_w, every R1 fold model and every R1 / P0 λ written to `results/operating_points.json` and hashed before any session-2 / 3 trial is decoded by this card |
| G-SEL | §5 step 5 |
| G-I | no test slot or no-signal input informs a fit, flag or λ: the λ refit with the test slots removed is byte-equal (F7.2.12 rule) |
| G-NC, G-S4, G-SF | as F7.2.10, all arms |
| G-N | T1 slots on half B ≥ 300; otherwise the S5 parts are not read |

## 7. Hypotheses (half B, chosen protocol, 2,048 Hz, K0)

### 7.1 H1 (intersection–union; every part must pass)

| Part | Line | Rule |
|---|---|---|
| **H1-c** | C10 G-S5 at T1 with margin | R_T1(C10): upper 95 % ≤ **5 %** |
| **H1-d** | DS G-S5 at T1 with margin | R_T1(DS): upper 95 % ≤ **5 %** |
| **H1a** | no-signal leak | NSU of DS, pooled tier-A kinds: upper ≤ **0.1 %** (F7.2.12 R-CI: max of the two cluster uppers and the Clopper–Pearson upper) |
| **H1b** | confirm budget | M3 ratio DS / C10: upper ≤ **1.10** |
| **H1c** | lost real actions | (L(DS) − L(D10)) / active: upper ≤ **+0.5 pp** |

"Upper" is the larger of the ErrP-person and the EMG-person bootstrap uppers (F7.2.12 §8.1, §9). The p of H1 is the largest part p.

**The margin rule is stricter than the G-S5 gate rule.** The gate fails only when the lower bound exceeds α. Here the upper bound must be at or below α.

### 7.2 H2 (safety only)

H1-c, H1-d and H1a together (intersection–union). It is read even if H1b or H1c fails.

### 7.3 Holm

Sort p(H1), p(H2); test at 0.025 then 0.05. A non-rejection is "not shown", never "absent".

### 7.4 Report rows (no verdict)

- Every candidate on half A, half B and Rg, with all five parts and T0 versions.
- P0 on half B (the F7.2.12 rule on the same test slots).
- The cost row: recalibration trials and signal seconds per session; T1 confirm share and confirms per task (C10, DS); the λ feasibility count per session.
- Per-session rows (session 2, session 3); a per-person λ row (k trials of one person only: feasibility count, report only).

## 8. Confidence intervals

- As F7.2.12 §9: percentile; 10,000 reps for ruled parts, 2,000 for report rows; ErrP person (16) `gen("rc_boot", M, (c,))` and EMG person (10, half B) `gen("rc_boot_emg", M, (c,))`. A rep brings every slot and no-signal input of the persons drawn, in all 5 replicates.
- Ratios and rates are ratios of sums inside each rep.

## 9. Readings (pre-stated)

| Outcome | Reading |
|---|---|
| H1 rejects | the chosen protocol is supported as a deployable recalibration on reused Flow people held back from the choice, at its stated user cost |
| H2 rejects, H1 not | the protocol closes the G-S5 risk with margin; the confirm budget or lost actions are not shown |
| H2 not rejected | no protocol in the grid is shown to give G-S5 margin on held-back Flow people |
| chosen = R2(1) or R3(1) with an infeasible λ | the safety comes from confirming every T1 call; the cost row is the result |

## 10. Power (before the freeze; `power.py`, `results/power.json`)

From committed aggregates only (F7.2.12 and F7.2.13 `summary.json`). SE model: the F7.2.13 held-out R_1h EMG-person CI (20 clusters), scaled by √(r / 0.0196) and √(20 / 10).

| Part | Assumption | Power |
|---|---|---|
| H1-c at true R_T1 = 1.5 / 2.0 / 2.5 / 3.0 % | half B, 10 clusters | 0.99 / 0.88 / 0.64 / 0.40 |
| H1-d | DS rate = 0.47 × C10 rate (F7.2.12 ratio) | about 1.0 at these rates |
| H1a | no tier-A leak (F7.2.12: 0 of 21,670); about 8,100 inputs; pass iff k ≤ 3 | 1.00 |
| **H1b** at true ratio 1.03 / 1.05 / 1.127 | F7.2.12 EMG-person SE × √2 | **0.47 / 0.27 / 0.004** |
| H1c | structural under K0 | 1.00 |
| H2 | R_T1 = 2.0 % | 0.87 |
| H1 | R_T1 = 2.0 %, ratio 1.03 / 1.127 | 0.41 / 0.003 |

1. **H1b is the main risk.** No protocol changes the soft-flag share, and F7.2.12 measured a ratio of 1.127 (upper 1.187). At that ratio H1 has no power. H1 can pass only if the recalibrated λ moves the DS / C10 confirm balance; that is not predicted.
2. H2 is powered if the chosen protocol brings the held-back T1 risk near the F7.2.13 within-session value (1.96 %).
3. R2(1) is infeasible by count (13 expected called T1 items < 19), so it can only pass by confirming every T1 call.

## 11. Runtime and stop rule (CPU only, one thread)

- Expected under 30 min (F7.2.12 816 s; F7.2.13 166 s). Stop rule 3 h; nothing partial is scored.
- Claim: `tools/session/claims.py` (owner claude, 1 thread, 4 h, RAM max(2 GB, smoke peak + 0.5 GB)). The launcher chains the claim and the run (`claim && run`): a refused claim never starts the job.
- Smoke: reused data only; it prints gate booleans and counts, never a rate, risk or contrast.

## 12. Outputs, logging and privacy

- Write-once: `results/summary.json`, `results/operating_points.json`, `results/selection.json`, `results/run.log` (a rerun writes `_<n>`).
- Aggregates only. No participant number, trial reference or per-person row in a committed file; stage names in the log hide the participant number. A privacy key check stops the run otherwise.
- Derived folder `<bci-data>/derived/2026-12-31-firewall-recalibration/`. Earlier derived folders are read only and SHA-256 pinned.

## 13. Limits stated before the run

- Every signal is reused, and F7.2.13 chose the design. The half-B test is held back from the choice, not from earlier cards.
- Half B has 10 people; six of them serve two virtual subjects per replicate. The 5 replicates share the same test trials.
- λ is pooled over the 16 virtual subjects of a replicate (F7.2.9 rule). A single user has only their own k trials; the per-person λ row reports how often that is feasible. A fleet-level reading (λ refreshed from many users' session blocks) is the one this card tests.
- The channel cause (b) of F7.2.13 is not addressed.
- GRABMyo runs are fixed in order; runs 1..k are the earliest of a session. A real session-start block has the same position, but the user may adapt within a session.

## 14. Not changed after the freeze

The candidates, k grid, held-back split, selection rule, H-lines, thresholds, bootstraps, gates, masters and purposes. A change needs a dated amendment in `freeze.json` before the affected step runs.
