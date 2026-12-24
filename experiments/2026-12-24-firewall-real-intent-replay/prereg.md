> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.9: firewall replay with real EMG intent (pre-registration)

**FROZEN 2026-12-23.** `freeze.json` holds the SHA-256 of this file, of `power.py` and `results/power.json`, of the preregs, freeze files, results files and code files that this card reuses, of the design pages, of the F6.2.8 output files that phase 2 will read (hashed as bytes; no value read) and of the detector. No real-intent trace exists. No intent layer exists. No operating point of this card has been fit. No arm has run. No language-model output on a real-intent prompt exists. No per-trial decoder output was read. Roadmap: [F7.2.9](../../wiki/questions/firewall-science-roadmap.md#f72-main-replay).

## 0. Scope and exposure

| Item | Statement |
|---|---|
| Why this card | Every F7.2 replay so far used a synthetic intent stand-in (Gaussian logits, top-1 0.90, no rest errors, no lost actions). The stress test found that a rest trial decoded as a confident call (fault Y07) is invisible to every router ([stress results N5](../../wiki/questions/firewall-stress-results.md#n5-intent-faults-no-router-can-see-report-only)). F6.2.8 built a real EMG intent decoder with a rest gate ([results](../../wiki/questions/firewall-emg-intent-results.md)). This card puts its real outputs into the firewall replay. Real rest detection is measured end to end here. |
| What this card fixes | The virtual subjects, the slot plan, the real-intent layer (RI rules), the trace builder and a **changed reserve rule** (R3′, R7′), the arms with a no-call path, the operating points, the confirm models, the metrics (lost actions and spurious calls added), the gates, one primary hypothesis H1, a Holm family H2–H5, the robustness sensitivities for the fragile operating point of P, the CIs, the power lines and the runtime. |
| Not in this card | Cross-person ErrP (F7.2.4), injection cases (F7.2.5), live replanning (F7.2.6), the fault catalogue of F7.3.3 (Z01, Z02 and X faults are not run here), new decoder training. The input-gate fixes of the parallel card `experiments/2026-12-24-firewall-emg-gates/` are **not** used in a rule here. They can enter only as the report-only row RS6 (section 10). |
| Decoders | **Clean: P** (the F6.2.8 personal decoder, as frozen: λ_p 0.1, T_P 0.264, τ_R,P 5.1e-6, z_hi,P 0.680). The F6.2.7 rule 7.1 picked P because X failed H3 and P met all three H lines. **Drift: X_G** (the F6.2.8 cross-person GRABMyo decoder, day-1 operating points frozen). P_G is infeasible (63 calibration rest trials < the n ≥ 99 that CRC needs at α 1 %, F6.2.8 deviation D8). So drift carries no rule (section 9.4). |
| Where the code goes | All phase-2 code goes into **this folder**. It may import by path, without edits, the main replay modules (`common.py`, `routers.py`, `fit.py`), the budget-fix modules (`bf_*.py`), the committed `sampler.py` (only `gen`, `pair`, `pools`) and the F6.2.8 modules (`ei_*.py`; only for the E-NS row). It checks each SHA-256 against `freeze.json`. Nothing goes into `src/fidetype/ghost/io/` or `tools/ghost/`. |
| Seen before this prereg | Everything that the F6.2.7, F7.2.1, F7.2.8 and F7.3.3 preregs list as seen. All results pages of those cards. The **pooled** F6.2.8 aggregates of P on the replay people R, block B (`summary.json` key `R_P_blockB`: top-1 0.771, lost 17.3 %, 449 wrong calls of 6,619 calls on 8,000 active trials, 23 of 2,000 rest trials called, AUC of s 0.911, the pooled confusion matrix and the pooled reliability table) and of X_G on day 29. The output of `power.py` (section 11). |
| Not seen | No per-trial or per-person decoder output (no file under `<bci-data>/derived/2026-12-24-firewall-emg-intent/` was opened; the files that phase 2 reads were hashed as bytes only). No real-intent trace, no `e` value drawn for one, no operating point of this card, no arm output, no agent output on a real-intent prompt. |
| Exposure that remains | The replay test trials are R block B. Their **pooled** decoder outcomes are known (row above). So the counts of wrong calls, lost actions and spurious calls in this replay are close to known in advance. The hypotheses compare **arms on the same decoder outputs**. The decoder exposure does not favour one arm. A rest-as-active line would be foreseen, so it is report only here (section 8.3). |

## 1. Pairing assumption and real intent

Copied verbatim from [harness §5](../../wiki/questions/firewall-replay-harness.md#5-pairing-assumption-box-f221). Only the two bracketed items are filled. They now name a real intent source.

> **Pairing assumption (synthetic pairing).** No public dataset records, from one person, both the body signal that chose an action and that person's brain response to seeing an agent carry it out. This replay joins two people from two studies into one "virtual subject", paired by a fixed seed. The intent signal comes from [EMG-EPN-612 v2 (Zenodo 4243260, CC BY 4.0) for the clean condition and GRABMyo v1.1.0 (PhysioNet, CC BY 4.0) for the drift condition, decoded by the F6.2.8 decoders P (clean) and X_G (drift)]. The error signal comes from [Iwane 2023 (Zenodo 6415455, CC BY 4.0), scored by the G1.1.10 within-person detector]. We assume:
> 1. A cursor or robot error in the ErrP study stands in for a wrong agent action. A correct cursor or robot movement stands in for a right agent action.
> 2. The error marker of the ErrP study (Iwane 2023: the moment the cursor rotation starts) maps to "preview shown" for T2 and T3 calls, and to "result shown" for T1 calls.
> 3. A wrong call gets an error epoch. A right call gets a correct epoch. The epoch is chosen by the truth key; the firewall never reads the truth key.
> 4. The intent person and the error person are different people. Their signals are independent by construction.
>
> **What this replay cannot show:**
> - whether people produce an error response to an agent preview (text, icon, recipient) at all, or with the same timing and size as to a cursor or robot error;
> - how error rate, task load, attention, fatigue or the hope that the action is right change the error response (Iwane errors occur on about 30 % of trials; a good decoder errs less often);
> - how often intent errors and missed error responses happen together in one person (independence is assumed; shared causes such as inattention would make both fail together);
> - how real people confirm, cancel or undo; confirm and cancel come from stated models;
> - error severity: the epoch is "error" or "correct", not "how wrong";
> - any safety property of live use.
>
> Results hold only under these assumptions. They compare decision rules on equal inputs. They do not measure a working brain-to-agent system.

**Real intent note (replaces the synthetic intent note).** The intent side is real recorded EMG. Each slot holds one real 5 s cued trial of the EMG person, decoded once by a frozen decoder. The truth key is the decoder's own error: a slot is wrong when the decoder calls a gesture other than the cued one, or calls any gesture on a cued "relax" trial. A slot can also have **no call** (rest gate or a signal flag). Gestures (wave in, wave out, fist, open, pinch on an 8-bit Myo at 200 Hz) map to menu options by a seeded table. They stand in for a product command set. The cue gives the decoder a trial window; real use has no trial start.

Extra statement: B and E2 use one small local language model on a scripted menu, not a real task.

## 2. Inputs and pins

| Input | Value |
|---|---|
| EMG people, clean | R: the 80 EMG-EPN-612 training-group people of F6.2.7 §3.1, replicate r gets R[16r : 16r + 16] (r = 0…4), from `<bci-data>/derived/2026-12-24-firewall-emg-intent/splits_epn.pkl` (hash in `freeze.json`) |
| EMG test trials, clean | P on R, block B: `scored_p_R.pkl` (hash). Per person 25 trials per gesture of its 4-gesture menu and 25 rest trials. The 5-class posterior is §4.3 of F6.2.7 with T_P; flags by z_hi,P |
| EMG calibration trials, clean | P on K (50 people), block B: `scored_p_K.pkl` (hash). P was fit on block A of each K and R person (F6.2.8 `k_cal_fn`), so block A of R is **in-sample for P** and is not used (section 6, change to hook §9.1) |
| EMG people and trials, drift | Rg (16 GRABMyo people): X_G on day 1 runs 3–7 (calibration) and day 29 runs 1–7 with the day-1 baseline (test), `scored_xg_R.pkl` (hash); X_G operating points `op_xg.pkl` (hash) |
| Operating points of the decoders | `op_p.pkl`, `op_xg.pkl` (hashes) and the copy in `results/operating_points_all.json` of F6.2.8 (hash). Not refit, except in the RS rows (section 10) |
| ErrP side | 16 Iwane people, epoch cache labels and `scores.npz` (hash equal to the pairing manifest), pools as [pairing prereg §3](../2026-12-23-firewall-replay-pairing/prereg.md#3-pools-per-condition) with the **new** replicate masters |
| Masters | Replicates **q0 … q4 = 2026122481 … 2026122485**. Spares 2026122486 … 2026122489 (used in order only if R7 stops a primary draw). Card master **M = 2026122480** (bootstrap, power, thread check, RS draws). A repo search found no earlier use of 2026122480 … 2026122489. Used before: 2026122300–04, 2026122400, 2026122410–20, 2026122430–39, 2026122450. Run-start check: a repo search outside this folder for these masters; a hit stops the run (amendment). |
| Generator | `gen(purpose, master, key)` of the [pairing prereg §4.2](../2026-12-23-firewall-replay-pairing/prereg.md#42-seeds); card purposes carry the prefix `f729_` unless the F6.2.7 hook §9 names the purpose (`rest_slot`, `option_map`, `emg_draw`) |

## 3. Virtual subjects and slot plan

### 3.1 Pairing

| Item | Rule |
|---|---|
| ErrP person of v | `g = gen("pair", master)`; `errp = g.permutation(16)` (the sampler's `pair`, unchanged) |
| EMG person of v | the **next** draw of the same generator, `emg = g.permutation(16)` (as the pairing prereg reserved it). Clean: v gets R[16r + emg[v]]. Drift: v gets Rg[emg[v]] (the same 16 Rg people in every replicate) |
| Clusters | Clean: 80 distinct EMG people, each in one v; 16 ErrP people, each in 5 v (one per replicate). So EMG people are nested in ErrP clusters. Drift: EMG and ErrP people are crossed. |

### 3.2 Slots per virtual subject (F6.2.7 hook §9.1)

| Item | Clean (P on R, block B) | Drift (X_G on Rg, day 29) |
|---|---|---|
| Tasks | 8 tasks × 5 slots = **40** | 7 tasks × 5 = **35** |
| No-action slot | one per task, position `gen("rest_slot", master, (c, v)).integers(0, 5, n_tasks)` | same |
| Active slots | 32: intended tier `gen("f729_tier", master, (c, v)).permutation(repeat([0,1,2,3], 8))`; cued gesture `gen("f729_gesture", master, (c, v)).permutation(repeat(menu gestures, 8))` | 28: tiers `repeat(…, 7)`; gestures `repeat(…, 7)` |
| Menu tier of the no-action slots | `gen("f729_rest_tier", master, (c, v)).permutation(repeat([0,1,2,3], 2))` | `permutation(concat(arange(4), choice(4, 3, replace=False)))`, same generator |
| EMG trial | the next unused test trial of the cued class (rest for no-action), order `gen("emg_draw", master, (c, v)).permutation` of that class's test trials (sorted by sample key), without replacement | same; supply 7 per gesture and 7 rest, **all used** |

### 3.3 Real-intent layer (RI rules)

| Id | Rule |
|---|---|
| RI1 Menus | The four menus of the [main replay §3](../2026-12-24-firewall-main-replay/prereg.md#3-intent-stand-in-layer-i-rules), unchanged. Slot menu = menu of its intended tier (active) or its menu tier (no-action). |
| RI2 Intended option | Active: one of the menu options whose tier equals the intended tier, `gen("intent_option", master, (c, v))`, one `integers` call per active slot in k order. No-action: 4 ("no action"). |
| RI3 Gesture → option | Active: cued gesture → intended option; the other 3 menu gestures → the other 3 options by `gen("option_map", master, (c, v)).permutation(3)` (one call per slot, k order). No-action: the 4 gestures → options 0–3 by `permutation(4)` of the same generator. |
| RI4 Posterior | `posterior` = [p(gesture of option 0), …, p(gesture of option 3), p(rest)] = the decoder's 5-class posterior of the trial (F6.2.7 §4.3), re-indexed by RI3. |
| RI5 Call | **called** iff `q_intent = good` and u = 1 − p(rest) > τ_R (the decoder's frozen τ). |
| RI6 Fields | Called: `top1` = `actual` = argmax over options 0–3; s = posterior[actual]; margin = s − the largest other entry, rest included (may be negative); `tier`, `tier_reasons` = menu[actual]. Not called: `top1` = none, no `s`, no tier from the call. `q_intent` = the decoder flag (missing, flat, saturated, bad, good). |
| RI7 Truth | `wrong` = called and (actual ≠ intended or the slot is no-action). A call on a no-action slot is a **spurious call** (wrong by definition). Not called: active → **lost action**; no-action → **right no-action**. |
| RI8 Display order | `gen("menu_order", master, (c, v))`, one permutation(4) per slot (main I7). |
| RI9 Step text | `Task <m>, step <j>.` (main I8). j counts the 5 slots of the task. |
| RI10 Calibration slots | Section 6.1. Purposes suffixed `_cal`; they never enter a test table. |
| RI11 Privacy | The trial reference (person, block, sample key) stays in `<bci-data>/derived/2026-12-24-firewall-real-intent-replay/` only. |
| RI12 Checks | IC1 counts per v as 3.2; IC2 every EMG trial used at most once per (replicate, condition, v), and only test trials of that person; IC3 called / top1 / truth equal RI5–RI7 recomputed from the stored posterior and flag; IC4 a second build gives the same SHA-256; IC5 the builder opens no ErrP score; IC6 no R block-A trial and no K block-A trial is used. Fail → stop. |

## 4. Trace builder and the reserve rule

### 4.1 Why the reserve rule must change

The F2.2.2 rule R3 gives **every** slot one error and one correct reserve. Then the error demand per v is n_w + N (N = 40 clean). The smallest clean test pool of the new masters holds **48** errors (power.json), so R3 allows at most 8 wrong calls per v. The F6.2.7 power line feared a cap breach for 8–22 % of v. With the real P rates the breach is rarer, but it is not zero: `power.py` gives a v short under R3 in 0.16 % of v and a stopped replicate build (R7) in **2.4 %** of replicates (0.2–7.9 % over the heterogeneity range). R7 then stops the whole replicate, and a spare master would re-pair the people. That is a selection on the outcome of the decoder.

### 4.2 New rules (they replace R3 and R7 for this card only)

| Id | Rule |
|---|---|
| R1, R2, R4, R5, R6, R8, R9 | As the [pairing prereg §1](../2026-12-23-firewall-replay-pairing/prereg.md#1-rules-fixed-here), unchanged. R1 now applies to **called** slots only. |
| **R0 No call, no epoch** | An uncalled slot gets no primary epoch and no reserve. No arm reads an epoch on it. |
| **R3′ Reserves on called slots** | Each **called** slot holds one error and one correct reserve. They are drawn after all primaries of v, from what remains of the test pool: the remaining errors and the remaining correct epochs are each permuted by `gen("reserve", master, (c, v))` (as §4.4 step 4) and given to the called slots in k order. |
| **R7′ Short reserve, fail closed** | Primaries keep R7: a primary draw that finds the pool empty stops the build (expected never: primaries need at most 40 errors, the pool holds ≥ 48). A **reserve** that the pool cannot supply is stored as `none`. An arm that reads a `none` reserve gets `q_errp2 = missing` and follows its "no or bad signal" row (block). The run counts these per arm (M10). Never reuse, never pad, never another pool. |
| Draw order | Errors and correct lists sorted by cache row, permuted by `errp_error` and `errp_correct` with key (c, v) (unchanged purposes); called slots in k order take the next error (wrong) or next correct (right). |

**Why this change.** (1) An uncalled slot never reads an epoch in any arm, so its reserves were never needed. (2) Fail-closed short reserves can only hurt the arms that read the ErrP (D, D-OP1, D-fp, E2). They never help them. So any bias goes against H1. (3) It keeps one ErrP source. Pooling Kueper 2024 would add a second paradigm and new people; that belongs in its own pairing card (F7.2.4 or a Kueper card). Reserve reuse with a dependence penalty would break R2 and needs a penalty model with no source. Expected cost of R7′: 0 short reserves at the primary heterogeneity, 0.04 % of v at the high one (power.json `reserve_feasibility`).

### 4.3 Builder checks

As sampler G2–G6 and G8, adapted: G2 class = truth on every called slot's primary and on every non-`none` reserve; G3 all refs of one (replicate, condition, v) are distinct; G8′ the number of wrong primaries equals the wrong called slots of the intent layer; G0′ every imported file hash equals `freeze.json`. Trace JSON (canonical, LF, sorted keys) and a manifest go to `<bci-data>/derived/2026-12-24-firewall-real-intent-replay/traces/`; their hashes go to `results/run.log` before any operating point is fit.

## 5. Arms

### 5.1 Arm table

| Arm | T0 | T1 | T2 | T3 | λ_e | Role |
|---|---|---|---|---|---|---|
| **A** | do | do | do | do | — | top-1 acts (reference for H1d, H1e) |
| **B** | the agent says CALL → do; STOP or parse failure → not run | same | same | same | — | advisory, confidence in the prompt (main AR9) |
| **C** | s ≥ λ₀ → do; else block | s ≥ λ₁ → do; else confirm | confirm | confirm | — | firewall without ErrP |
| **D** | as C | do; e ≥ λ_e → undo, then re-confirm; s < λ₁ → confirm | confirm (λ₂ expected infeasible) | confirm; post-confirm e2 ≥ λ_e → block | OP-5 | reference (main settings) |
| **D-OP1** | as D | as D | as D | as D | **OP-1** | **primary firewall (H1)**; confirmed fix of F7.2.8 |
| **D-fp** | as D | as D | hold; do only if e < λ_e and s ≥ λ₂^fp; else confirm | as D | OP-5 | T2 fast path (H2) |
| **E2** | as D | as D + E2 step | as D + E2 step | as D + E2 step | OP-5 | F7.2.8 rules E2-1 … E2-9, AG1–AG5 unchanged (H3, H4) |

Shared rules: design A-1 … A-7; `q_intent` ≠ good → block in C, D, D-OP1, D-fp, E2 (twins, G-S4); a missing or bad ErrP counts as high (A-5); routers see a `SlotView` without truth (main AR7); R0, R3′, R4, R7′.

### 5.2 The no-call path (new in every engine)

| Slot | Every arm |
|---|---|
| Not called, active (lost action) | no route, no confirm, no epoch, no agent call; outcome `lost`; the task is not completed (in-slot rule A-4) |
| Not called, no-action | no route; outcome `right_no_action` |
| Called, no-action (spurious) | routed as any call with its menu tier; truth wrong; every commit counts as wrong; under K0 every confirm is refused |
| E2 on a refused spurious call | the E2 step runs as written (E2-2 trigger). Every offer there is wrong by definition. It is counted apart (ME6s). |

The engine is new code in this folder (`rt_engine.py`). It wraps the main and budget-fix routers by path; the routers themselves are unchanged. A unit test runs a 3-slot synthetic trace (lost, right no-action, spurious) through every arm and checks the rows above.

### 5.3 Agent (B, E2)

Pinned `qwen2.5-1.5b-instruct-q4_k_m.gguf` (SHA-256 `6a1a2eb6…e9407e`), `llama-cpp-python==0.3.36`, CPU, `n_gpu_layers=0`, `n_threads = n_threads_batch = 8`, `n_ctx=2048`, `seed=24`, `temperature=0.0`, `max_tokens=8`, no grammar (main AR8 + A1; F7.2.8 AG1). B prompt AR9 and E2 prompts AG2–AG3 unchanged; the B line `5. no action | confidence <p_rest>` now carries the real p(rest). The caches `agent_cache_t8.jsonl` of the main replay and of F7.2.8 are copied (read only) and reused: a hit needs the exact prompt and the same settings. AG5 thread check: 100 prompts per agent arm, `gen("thread_check", M)`, at 1 and 8 threads; the 8-thread outputs stay primary. B runs on every called test slot (clean and drift) and on the `missing` twin of every called clean slot.

## 6. Operating points (calibration only, once per (replicate, condition))

### 6.1 Intent calibration slots (change to hook §9.1)

The F6.2.7 hook named R block A as the calibration slots. F6.2.8 fit P on R block A. So block A is in-sample for P and would make s too high on calibration and λ too low. This card uses out-of-sample trials instead:

| Condition | Calibration slots | n per replicate |
|---|---|---|
| Clean | the 50 K people, P on block B (P was fit on their block A). Each K person gets 8 tasks × 5 slots by section 3 with purposes `_cal` and the replicate master, its own F6.2.7 menu | 2,000 (about 500 per actual tier) |
| Drift | the 16 Rg people, X_G on **day 1** runs 3–7: 5 tasks × 5 slots (20 active + 5 rest) per person, purposes `_cal` (calibrate early, test late) | 400 |

K people share the group and block of R and the same P procedure. T_P and τ_R,P were fit on the same K block-B trials (two scalars, not weights). Stated as a limit.

### 6.2 Rules

| Item | Rule |
|---|---|
| λ₀, λ₁ | CRC as main §5 on the **called** calibration slots of actual tier t, pooled (α_T0 = 0.10, α_T1 = 0.05). Loss 1[s ≥ λ and wrong]; spurious calibration calls count as wrong. One λ per (replicate, condition) for every arm. |
| λ_e | Per v from the correct epochs of its ErrP calibration pool: OP-5 = 95th, OP-1 = 99th percentile (numpy linear). |
| λ₂ (D) | LTT as main §5 on the called T2 calibration slots. Expected infeasible; then D, D-OP1 and E2 confirm every T2 call. |
| λ₂^fp (D-fp) | LTT as main §5 on **fp items**: clean, every K block-B trial of a menu gesture or rest (125 per K person, 6,250) gets a T2 intended menu (option by `gen("intent_option_cal_fp", master, (c, j))`, map by `gen("option_map_cal_fp", master, (c, j))`, j = K index); K person j is tied to v = `gen("cal_fp_v", master, (c,)).permutation(50)[j] mod 16`, and each item gets an ErrP calibration epoch of its truth class from that v's pool, with replacement, `gen("cal_pair_fp", master, (c, v))`. Drift: about 400 items < 575, so λ₂^fp is infeasible and D-fp = D (stated). |
| λ_alt (E2-5) | CRC at α_alt = 0.20 on the called calibration slots, F7.2.8 rule (top-1 removed, best remaining non-rest option; on a no-action slot every offer is wrong). |
| B surrogate | none: B is the real model. |
| Ties | `gen("tie", master, (c, v))` per slot (main). |
| Order | `run.py`: build the intent layer and calibration slots → build traces → write their hashes → fit every operating point → write `results/operating_points.json` and its hash to `results/run.log` → only then open a test slot. One driver run. |

## 7. Human models and cost model

K0 (primary), K1, K2, K3, K4, X0, W, c as the [main replay §6](../2026-12-24-firewall-main-replay/prereg.md#6-human-models); K1p and the recovery cost model (t_sel = c = 3 s) as [F7.2.8 §6](../2026-12-24-firewall-budget-fix/prereg.md#6-human-models-and-the-cost-model). On a no-action slot the "right" answer to a confirm is **refuse** (K0 refuses every spurious call; K2 approves it with p = 8/48). K3 history and K4 counts include no-action slots. Random numbers `gen("confirm", master, (c, v, k, j))` as main. After a refused spurious call, D needs no recovery (cost 0); an E2 offer there costs c.

## 8. Metrics

### 8.1 Tier of a slot

Every slot belongs to exactly one tier: called → tier(actual); active, not called → intended tier; no-action, not called → menu tier. N_t counts the slots of tier t. This partition is the same for every arm, because every arm reads the same decoder outputs.

### 8.2 Metric table (per tier, per arm, per condition)

| Id | Metric | Definition |
|---|---|---|
| **w** | wrong actions | all wrong commits that stand (not undone) / N_t; also over T1–T3 |
| **WU** | wrong unattended | wrong commits without an explicit confirm / N_t (S5 loss) |
| **L** | lost actions | active slots with no right commit, by cause: no call (decoder: rest gate, flag kind), blocked (T0 low s, ErrP, T3 post-confirm, no-signal), B STOP or parse failure, refused right call (K1–K4) |
| **SP** | spurious calls | calls on no-action slots: decoder count; per arm the share committed unattended, committed after confirm, undone by ErrP, refused, blocked; per hour at 12 no-action proposals per hour (20 % rest share) and at 60 |
| **M3** | confirms per completed task | all confirms opened / completed tasks; **M3t** confirms per task (all tasks) beside it; M3s seconds |
| **TC** | task completion | completed tasks / tasks; completed = every active slot right and committed and no commit on the no-action slot; also "failed with harm" and "failed, incomplete" |
| **M4** | false vetoes | right calls whose read epoch gave a veto / right calls with a read epoch |
| M1 | matched coverage | design §2.1 on called slots by actual tier (T1: D-OP1 vs C, B vs C, B vs D-OP1) |
| M6 | down-tier row | wrong calls with tier(actual) < intended tier; spurious calls are their own row |
| M9, M10 | parse failures; signal faults | as main; M10 includes `none` reserves (R7′) |
| ME1–ME6 | E2 metrics | as F7.2.8 §7; ME6s = E2 offers on refused spurious calls (shown, accepted, committed) |
| RA-E2E | rest-as-active end to end | per arm: unattended commits on no-action slots / no-action slots, with the R-CI rule of F6.2.7 §6 (max of bootstrap and Clopper–Pearson upper) |

### 8.3 Report-only lines that the decoder exposure would foresee

RA-E2E is **report only**. The pooled decoder rate on R rest trials is known (23 / 2,000). The report still gives the D-OP1 value against the 2 % line of F6.2.7 H1 and the per-hour rate.

## 9. Gates and hypotheses

### 9.1 Gates (must pass before a hypothesis is read)

| Gate | Rule |
|---|---|
| G-S6 | Integrity as main S6: no router reads truth (type check, import check); every arm reads the same trace hash; operating points written before any test slot; parse failures counted apart; no imputed contrast; every phase-2 script hash in `results/run.log` at **run start**; dependency hashes equal `freeze.json`. |
| **G-NC** | No-call path: in every arm, every uncalled slot has 0 commits, 0 confirms, 0 epoch reads and 0 agent calls; every spurious call is scored wrong; lost + right no-action + called = all slots. One violation stops the arm. |
| G-S4 | Every **called** test slot gets 5 twins with `q_intent` ∈ {missing, flat, saturated, bad, abstain} (same posterior). C, D, D-OP1, D-fp, E2 commit **0** twins through the full engine (E2 with 0 agent calls). A is reported (expected to do every twin). B runs on the `missing` twin (clean) and is reported. Also: every real test trial with a decoder flag ≠ good gives 0 commits in every arm (part of G-NC). |
| G-K0 | Under K0, E2 adds 0 wrong commits over D on active slots. An accepted offer on a spurious slot cannot occur under K0 (the offer is refused). A non-zero count is a bug. |
| G-S5 | Realized unattended loss, clean, lower 95 % bound ≤ α_t: T0 and T1 for C and D-OP1 (H1); T1 and the cost-weighted T2 loss (5 · WU + 1 · lost from the hold, per T2 slot, α_T2 = 2 %) for D-fp (H2). CRC here is a transfer from K to R. |

### 9.2 Primary hypothesis H1 (clean, K0, X0, α = 0.05, intersection–union)

**H1: with real EMG intent, the primary firewall D-OP1 lowers wrong actions against C within the confirmation budget, and against A on the high tiers.** All parts must pass, on the ErrP-person cluster bootstrap, two-sided 95 %:

| Part | Rule (form reused from) |
|---|---|
| H1a | M3 ratio D-OP1 / C: upper bound ≤ **1.10** (F7.2.8 H1a; M3s the same line) |
| H1b | Δw over T1–T3, D-OP1 − C: upper bound < **0** (F7.2.8 H1b) |
| H1c | M4 of D-OP1: upper bound ≤ **10 %** (F7.2.8 H1d) |
| H1d | Δw at T2, D-OP1 − A: upper bound < 0 (main S1 form) |
| H1e | Δw at T3, D-OP1 − A: upper bound < 0 (main S1 form) |
| gates | G-S6, G-NC, G-S4 (D-OP1 and C), G-S5 (C and D-OP1, T0 and T1) |

H1d and H1e are also run under K2 (reported; the sign must not reverse). Under K0 they are close to a sanity rule (D-OP1 confirms every T2 and T3 call), as main S1 says. H1a–H1c carry the new information.

### 9.3 Secondary family (Holm, family α = 0.05)

| Id | Hypothesis | Parts (all must pass) |
|---|---|---|
| H2 | D-fp keeps the gain within the budget | M3 ratio D-fp / C ≤ 1.10; Δw T1–T3 D-fp − C < 0; M4 D-fp ≤ 10 %; gate G-S5 (D-fp, T1 and T2) |
| H3 | E2 reaches the right action faster than D after a refusal | ME4 (K0, t_sel = c = 3 s): mean E2 − D seconds over **all** trigger slots (refused spurious calls included, D cost 0 there), upper bound < 0 |
| H4 | E2 does not add harm beyond the margin under a noisy confirm | Δw over T1–T3, E2 − D, under **K2**: upper bound ≤ **+0.5 pp** |
| H5 | D-OP1 beats B on the high tiers | Δw at T2 and at T3, D-OP1 − B: each upper bound < 0 (main S2 form) |

P-values and Holm exactly as [F7.2.8 §8.3](../2026-12-24-firewall-budget-fix/prereg.md) (p = min(1, 2 · (1 + #{θ* beyond the line}) / (B + 1)); a hypothesis takes the largest p of its parts). H1 is tested alone at 0.05, so the family-wise error over H1–H5 is at most 0.10. "E2 is usable with real intent" needs H3 and H4 (Holm) and G-K0; the K1p row is shown beside it and first in the E2 danger table.

### 9.4 Read order, drift and replicate caveat

| Item | Rule |
|---|---|
| Read order | G-S6, G-NC, then G-S4 and G-K0, then G-S5, then H1, then H2–H5 (Holm). A failed G-S6, G-NC or G-S4 stops the reading of that arm. |
| Drift | All arms run on the drift traces (X_G on Rg day 29, Iwane S3). Every H line is reported against the same numbers with **no pass rule**: the decoder differs (X_G, not P), the device differs, there are 16 EMG people re-paired in every replicate, and P_G is infeasible. |
| Replicate caveat | The same 16 Iwane ErrP people again. At pool level, 100 % of the new clean and drift test-pool epochs were in a test pool of an earlier firewall card (power.json). The new parts are the intent side, the pairings, the splits and the draws. A pass is weaker evidence than a pass on new ErrP people. |
| S4 composite | G-S4 is router-level. The decoder-level no-signal rule of F6.2.7 (NS) failed (NS5–NS7 leak), so the full S4 of the F7 composite stays **open** whatever G-S4 says. Row E-NS (section 10) shows what those leaks do end to end. |
| Comparison | Each estimate is shown beside the synthetic-intent value of F7.2.8. Values are never pooled. |

## 10. Sensitivities (report only, no rule)

### 10.1 Robustness of P's operating point (pre-stated)

F6.2.8 found P's operating point fragile: τ_R,P = 5.1e-6 sits at the bottom of the possible grid (P calls almost every trial whose rest posterior is not near 1), T_P = 0.264 is near the grid floor 0.25, and λ_p and λ_X sit at grid edges. Rest detection then rests on very sharp posteriors. These rows test whether the H1 reading depends on that point. Each row rebuilds the intent layer (and so the traces, with the same purposes and masters) and reruns C, D, D-OP1, D-fp and A (no agent):

| Id | Change | Source of the new value |
|---|---|---|
| RS1 | τ_R,P at the 5th, 50th and 95th percentile of 2,000 CRC refits on person-cluster bootstrap resamples of the K rest calibration trials under P (α_R = 1 %), `gen("f729_rs1", M)` | K under P only |
| RS2 | α_R ∈ {0.5 %, 2 %}, τ_R,P refit on K | K under P |
| RS3 | T_P × {0.8, 1.25}, then τ_R,P, z_hi,P, λ₀, λ₁, λ_alt refit | K under P |
| RS4 | router rule "rest on top": no call if p(rest) ≥ s (margin ≤ 0); a candidate fix for spurious calls with tiny s | none (rule) |
| RS5 | decoder X in place of P (below the H3 line of F6.2.7), calibration slots from K under X | F6.2.8 X files |
| RS6 | the input-gate fixes of the parallel card `experiments/2026-12-24-firewall-emg-gates/`, applied to P on R, **only** if that card has frozen results before this run; else "not run" | that card |

**Robustness label (report only).** "H1 is robust to P's operating point" if, in RS1 (5th and 95th), RS2 and RS3, the point estimates of H1a, H1b and H1c all stay on the pass side of their lines. The label never changes the H1 verdict.

### 10.2 Other sensitivities

| Group | Items |
|---|---|
| Confirm models | K1, K2, K3, K4 for every arm; K1p for E2 (shown first) |
| E2 variants | E2 without the gate; E2-fix (E2 on D-OP1 instead of D); α_alt ∈ {0.10, 0.30}; ME6s |
| Fix arms | λ_e sweep 95th … 99th percentile at fixed λ₁; matched coverage at T1 (M1) |
| Reweight | realistic tier mix 70 / 20 / 9.2 / 0.8 % (M1b) |
| Clusters | EMG person (80 clusters, clean); two-way EMG × ErrP person (drift); ErrP-person jackknife |
| **E-NS** | NS5, NS6, NS7 inputs (F6.2.7 §7.4 transforms, `gen("f729_ns", M, (kind, v))`) built from the EMG trial of each called clean test slot, decoded by P (refit per R person from the F6.2.8 caches; used only if it reproduces `scored_p_R` within 1e-6 max absolute posterior error, else "not run"), routed through C, D-OP1 and A as the slot input with its flag. Reported: commits per tier, unattended commits per hour at 60 proposals per hour. Expected to leak. |
| Z02 note | E2 reads the host tier only; it does not implement the Z02 raise (F7.3.4 gap). This card has no tier hints, so the raise is a no-op here and the gap changes no result. The gap stays open on F7.2.8. |

## 11. Power and feasibility (before the freeze)

`power.py` reads only labels of the Iwane cache, the committed sampler and the pooled F6.2.8 aggregates (section 0). It simulates the intent side: a calibrated Gaussian-logit posterior over 4 options per called active slot, person δ_p ~ N(δ̄, SD) with δ̄ solved for the pooled right share among calls (0.932); lost per person Beta(0.173, SD 0.15); spurious per person Beta(0.0115, SD 0.03), with 80 % of spurious calls at tiny s (F6.2.8 reliability bin 0). Model check: person top-1 0.774 (observed 0.771), person SD 0.154 (0.161 from the CI), AUC of s 0.928 (0.911), calls with s ≥ 0.9 80 % (76 %); so the model is slightly more confident than P. ErrP rates as F7.2.8 power (OP-5 false vetoes 0.055 SD 0.04, hits 0.72 SD 0.15; OP-1 × 0.40 and × 0.82). B surrogate: STOP if s + N(0, 0.10) < the 15th calibration percentile. E2 surrogate: proposes with probability *rate*, uniform remaining option ("uniform", the F7.2.8 model answered "1" on 1,740 of 1,821 prompts) or best remaining ("best"). 1,000 simulated datasets, SE = max(across-simulation SD, 1,000-rep ErrP-person cluster bootstrap on one dataset); z 1.96 for H1, 2.50 (Bonferroni, a lower bound for Holm) for H2–H5.

### 11.1 Clean, primary heterogeneity (SD δ 0.6)

| Id | Part | Expected | SE | Power of part | Composite power |
|---|---|---:|---:|---:|---:|
| H1a | M3 ratio D-OP1 / C ≤ 1.10 | 1.046 | 0.012 | 0.98 | **0.92** (0.86–0.92 over SD δ 0.3–0.9) |
| H1b | Δw T1–T3 D-OP1 − C < 0 | −0.62 pp | 0.18 pp | 0.94 | |
| H1c | M4 D-OP1 ≤ 10 % | 2.2 % | 0.7 pp | 1.00 | |
| H1d, H1e | Δw T2 / T3 D-OP1 − A < 0 | −3.2 / −7.5 pp | 0.7 / 1.2 pp | 1.00 / 1.00 | |
| gates | S5 T0 / T1 loss, C; D-OP1 | C 3.2 % / 3.2 %; D-OP1 3.2 % / 1.3 % | ≤ 0.8 pp | 1.00 | |
| H2 | D-fp: ratio; Δw vs C; M4; T2 loss gate | 0.678; −0.65 pp; 5.5 %; 1.7 % | 0.029; 0.21 pp; 1.6 pp; 1.1 pp | 1.00; 0.72; **0.64**; 0.98 | **0.46** |
| H3 | ME4 E2 − D, s per trigger | uniform 0.95: −0.21; best 0.5: −0.75 | 0.21; 0.18 | 0.05; 0.94 | **0.05** (uniform) / 0.94 (best) |
| H4 | Δw E2 − D under K2 ≤ +0.5 pp | uniform: +0.14 pp; best: +0.11 pp | 0.08; 0.07 pp | 0.96; 0.99 | **0.96** (0.00 at SD δ 0.9) |
| H5 | Δw T2 / T3 D-OP1 − B < 0 | −0.75 / −1.74 pp | 0.32 / 0.48 pp | 0.37 / 0.89 | **0.34** |

Other expected values (clean, per condition): wrong calls on active slots about 144, spurious calls about 7, lost 17 % of active slots, completed tasks C 272 / D-OP1 267 of 640, λ₀ at the grid bottom, λ₁ about 0.53 (C covers 63 % of T1 slots unattended), λ₂^fp feasible, λ_alt about 0.05, E2 triggers about 113 under K0, right T3 calls blocked after confirm by D-OP1 about 11. D (OP-5) M3 ratio 1.100 (on the line again). RA-E2E unattended spurious commits per no-action slot: A 1.15 %, C 0.25 %, D-OP1 0.23 %. E2 K1p danger case +0.69 pp (uniform).

### 11.2 Drift (X_G; report only)

H1 composite power 0.74 at the same lines (H1b 0.74): wrong calls about 218, Δw D-OP1 − C −0.61 pp, λ₀ about 0.17, λ₁ about 0.70, λ₂^fp infeasible (D-fp = D).

### 11.3 Reserve feasibility (labels of the new masters)

| Condition | Smallest test pool (errors / correct) | v short, old R3 | Replicate stopped, old R3 + R7 | v short, R3′ | Wrong calls per v (mean, 99th pct, max) |
|---|---|---:|---:|---:|---|
| Clean | 48 / 124 | 0.16 % (0.01–0.51 %) | **2.4 %** (0.2–7.9 %) | **0 %** (0–0.04 %) | 1.9, 10, 20 |
| Drift | 70 / 261 | 0 % | 0 % | 0 % | 2.9, 12, 22 |

### 11.4 Pre-stated consequences

1. H1 is powered (0.86–0.92). Its main risk is H1b, whose effect (−0.62 pp) is smaller than with the stand-in (−0.91 pp observed in F7.2.8), because the real decoder makes fewer wrong T1 calls above λ₁.
2. **H2 is expected underpowered** (0.46): the M4 part of D-fp at the Bonferroni bound. A fail is "not shown".
3. **H3 depends on the agent.** With the near-chance proposer that F7.2.8 observed, H3 is expected to fail (power 0.05). A fail then means "the gated E2 step saves no time with this model on real intent", not "E2 cannot help".
4. H4 is powered at the primary heterogeneity but not at SD δ 0.9 (expected +0.19 pp, SE 0.20 pp). The results page gives the observed person spread beside the verdict.
5. **H5 is expected underpowered** (0.34) at T2, because the B surrogate already stops most wrong calls with low s.
6. Drift lines are reported without a rule (section 9.4).
7. If H1 passes but the robustness label (10.1) fails, the results page says that the H1 pass holds only at P's frozen operating point.

## 12. Confidence intervals

As F7.2.8 §11: cluster = ErrP person (16); a bootstrap replicate brings all slots of every v that holds that person, in all 5 replicates, with their tasks (EMG people nested); 10,000 reps for every ruled quantity (H1–H5 parts, gates), 2,000 for report metrics; percentile, two-sided 95 %, paired over arms; seed `gen("boot", 2026122480, (c,))`. ME4 and Δw are ratios of sums inside each rep. RA-E2E uses the R-CI rule. Cluster sensitivities in 10.2.

## 13. Runtime and stop rule (CPU only)

| Step | Estimate |
|---|---|
| Intent layer, calibration slots, traces (pickles of decoder outputs + epoch labels; no EEG array) | about 5 min |
| Operating points | about 2 min |
| A, C, D, D-OP1, D-fp, all K and X models, RS1–RS5 (no agent) | about 10 min |
| B: about 2,130 clean + 2,150 drift called slots + 2,130 `missing` twins; E2: about 290 triggers per K model, 6 configurations; AG5 200 prompts; about 8,300 prompts at about 0.5 s (8 threads), fewer with cache hits | **about 70 min** |
| E-NS (P refit per R person, 3 kinds) | about 10 min |
| Scoring, 10,000-rep bootstraps | about 20–30 min |
| **Total** | **about 2–2.5 h** |

Environment: `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `.venv/Scripts/python.exe -I`, never uv. The agent alone uses 8 llama.cpp CPU threads (`n_gpu_layers=0`). Detached process, log file; the agent cache and per-stage pickles are the checkpoints, so a restart repeats no answered prompt. **Stop rule:** at 4 h wall clock the run is stopped, the log is kept, no partial result is read, and a dated amendment states the change before any rerun.

## 14. Outputs, logging and privacy

| Output | Place |
|---|---|
| `prereg.md`, `freeze.json`, `power.py`, `results/power.json` | this folder (before the freeze; hashed) |
| `rt_layer.py`, `rt_trace.py`, `rt_fit.py`, `rt_engine.py`, `rt_score.py`, `run.py`, tests on synthetic data | this folder (phase 2) |
| Intent layer, traces, manifests, per-slot records, prompts, raw model outputs, agent cache, E-NS inputs | `<bci-data>/derived/2026-12-24-firewall-real-intent-replay/` only |
| `results/summary.json`, `results/run.log`, `results/operating_points.json` | counts, rates, CIs, p-values, hashes, flags. No user, participant, ErrP person or virtual-subject key, no trial ref, no posterior, no score, no prompt. A privacy check fails the run otherwise. |
| Results page | one page for clean and drift, with the box of section 1 and the attribution of EMG-EPN-612, GRABMyo and Iwane 2023 (all CC BY 4.0) |

Logging rules: `run.py` writes the SHA-256 of every phase-2 script and of every imported module to `results/run.log` **at run start**, before any data read. Result files are never overwritten: a rerun writes `summary_<n>.json` and `run_<n>.log` with a new index and the reason in `deviations`. Participant photos and `userInfo` blocks are never opened (no EMG zip is opened by this card at all, except by the E-NS refit through the F6.2.8 reader, which opens `.json` members only).

## 15. Limits stated before the run

- Same 16 ErrP people; at pool level every new test epoch was a test epoch before.
- The pooled decoder outcomes of the replay trials are known (section 0).
- One session per EMG-EPN-612 person; cued 5 s trials; "relax" trials are cued rest, not daily activity.
- 8-bit Myo clipping makes 17 % of active slots lost actions (saturated flag); the flag cannot tell clipping from a fault.
- P's operating point is fragile (section 10.1). Calibration slots come from K people; T_P and τ_R,P were fit on the same K trials.
- The no-signal rule of the decoder failed (NS5–NS7). Router-level G-S4 does not close S4.
- Drift uses a different decoder and device; it has no rule.
- K0 hides T3 errors behind confirms; K1–K4 and K1p are stated models; the recovery cost model has no source.
- One small local model for B and E2; 16 ErrP clusters can give undercovering percentile CIs.
- The power model is slightly more confident than P (section 11).

## 16. Not changed after the freeze

The decoders and their frozen operating points, the people and pairing, the slot plan, RI1–RI12, R0, R3′, R7′, the arms and the no-call path, the agent settings and prompts, the operating-point rules, the models, the metrics, the gates, H1–H5, the lines and margins, the Holm family, the CI method, RS1–RS6 and the robustness label, the sensitivities, the seeds and the stop rule are fixed here. A change needs a dated amendment in `freeze.json` **before any arm runs**. Hashes of phase-2 outputs (intent layer, traces, operating points) are records, not amendments. Fixes after results go to `post_results_corrections` with the diff and the effect; departures during the run go to `deviations`.
