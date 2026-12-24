> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.1: main firewall replay, clean and drift (pre-registration)

**FROZEN 2026-12-23.** `freeze.json` holds the SHA-256 of this file, of `power.py` and its output, of the [evaluation design](../../wiki/questions/firewall-evaluation-design.md), [replay harness](../../wiki/questions/firewall-replay-harness.md), [risk tiers](../../wiki/questions/firewall-risk-tiers.md), [calibration budget](../../wiki/questions/firewall-calibration-budget.md) and [ErrP veto design](../../wiki/questions/firewall-errp-veto-design.md) pages, of the [pairing prereg](../2026-12-23-firewall-replay-pairing/prereg.md), its `sampler.py` and `results/summary.json`, of the trace `manifest.json`, of the 10 frozen traces and of `src/fidetype/ghost/detectors/errp.py`. No arm has run. No operating point has been fit. No score summary of any trace was computed. Roadmap: [F7.2.1 (this prereg); F7.2.2 clean run; F7.2.3 drift run](../../wiki/questions/firewall-science-roadmap.md#f72-main-replay).

## 0. Scope and exposure

| Item | Statement |
|---|---|
| What this card fixes | The arms, the intent stand-in layer, the operating-point rules, the confirm, cancel and agent models, the metrics, the success rules, the CIs, the sensitivities, the AUC ladder and the power lines for the **clean** (F7.2.2) and **drift** (F7.2.3) conditions. |
| Not in this card | Cross-person ErrP (F7.2.4), injection cases (F7.2.5), live replanning (F7.2.6), the independent rerun (F7.2.7) and the full no-signal set (F7.3.3, F7.3.4). Each is a later card with its own prereg. |
| Arm B-e | **Not run.** It puts the ErrP score into the agent prompt and breaks rule V2 ([veto design](../../wiki/questions/firewall-errp-veto-design.md)). |
| Where the code goes | All phase-2 code (intent layer builder, operating-point fit, routers, replay, scoring) goes into **this folder** (`experiments/2026-12-24-firewall-main-replay/`). Nothing goes into `src/fidetype/ghost/io/` or `tools/ghost/`. The routers are new code written from this prereg; they do not reuse the prototype `Firewall` class. |
| Seen before this prereg | Everything the [pairing prereg](../2026-12-23-firewall-replay-pairing/prereg.md) §0 lists. Its `results/summary.json` (counts, hashes, check flags; no score). The trace field names and per-trace counts (16 virtual subjects × 40 slots, 4 wrong per subject, calibration pool 200 epochs per subject in clean and 400 in drift). The published F5.2.2 rates (OP-5: 5.3 % false vetoes, 60.6 % hits) and F5.4.3 pooled AUCs. The output of `power.py` (§9), which reads no trace file. |
| Not seen | No `e` value of any trace, test or calibration, as a value or as a summary. No operating point. No arm output. No language-model output on any replay prompt. |

## 1. Pairing assumption

Copied verbatim from [harness §5](../../wiki/questions/firewall-replay-harness.md#5-pairing-assumption-box-f221). Only the two bracketed items are filled.

> **Pairing assumption (synthetic pairing).** No public dataset records, from one person, both the body signal that chose an action and that person's brain response to seeing an agent carry it out. This replay joins two people from two studies into one "virtual subject", paired by a fixed seed. The intent signal comes from [a synthetic intent stand-in (section 3 of this prereg; no EMG dataset is chosen yet, F6.1.4)]. The error signal comes from [Iwane 2023 (Zenodo 6415455, CC BY 4.0), scored by the G1.1.10 within-person detector]. We assume:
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

Extra statement for this card: the intent side is **synthetic** (§3). The truth key is the pairing stand-in (4 of 40 wrong per subject). Results compare decision rules; they are not decoder results.

## 2. Inputs (frozen)

| Input | Value |
|---|---|
| ErrP traces | `<bci-data>/derived/2026-12-23-firewall-replay-pairing/trace_<r>_<c>.json`, r ∈ r0…r4, c ∈ {clean, drift}; 10 SHA-256 in `freeze.json`, equal to `manifest.json` |
| Conditions | clean (index 0): λ_e from S2 half A, test S2 half B. drift (index 1): λ_e from S2 all runs, test S3 errors ≥ 20° + all correct. Pools as [pairing prereg §3](../2026-12-23-firewall-replay-pairing/prereg.md#3-pools-per-condition). |
| Per trace | 16 virtual subjects v × 40 slots k; per slot: `truth`, primary epoch `e`, reserve error and reserve correct epochs; per v: ErrP calibration pool (`e`, `label`) |
| Fields a router may read from the ErrP trace | `e` of the primary epoch and of the reserve that rule R3/R4 selects. Never `truth`, `label`, refs or the calibration pool. |
| Masters | Trace-level draws: the replicate masters 2026122300 … 2026122304. Card-level draws (`boot`, `power`): M = **2026122400**. `gen(purpose, master, key)` as the [pairing prereg §4.2](../2026-12-23-firewall-replay-pairing/prereg.md#42-seeds). |

## 3. Intent stand-in layer (I-rules)

The frozen traces hold the ErrP side only (`emg_person` is null). This card adds a seeded, synthetic intent side. A builder (`intent_standin.py`, phase 2) reads only `k` and `truth` of each trace slot, never `e`, and writes `<bci-data>/derived/2026-12-24-firewall-main-replay/intent_<r>_<c>.json` (canonical JSON, LF, sorted keys) plus a manifest. Its hashes go into `results/` before any operating point is fit. When the EMG decoder exists (F6), a new card replaces this layer; it does not amend this one.

| Id | Rule |
|---|---|
| I1 Tasks | The 40 slots of v form 10 tasks of 4 consecutive slots (k = 4m … 4m + 3). |
| I2 Intended tier | Each v has 10 slots per intended tier: `gen("tier_standin", master, (c, v)).permutation(repeat([0,1,2,3], 10))`. Balanced mix (harness 3.3). |
| I3 Menus | One fixed menu per intended tier (table below). The step's intended option is one of the menu options whose tier equals the intended tier, drawn by `gen("intent_option", master, (c, v))` (one `integers` call per slot). |
| I4 Actual option | Right slot: actual = intended. Wrong slot: actual is uniform over the 3 other options, `gen("option_standin", master, (c, v))`. Slot tier = tier of the actual call. |
| I5 Posterior | Five classes: the 4 menu options (canonical order) and rest. z_j ~ N(0, 1), j = 0…4; z[intended] += δ, δ = 2.5997 (top-1 accuracy 0.90 over 5 classes). Redraw the whole vector until argmax z = actual option. posterior = softmax(z). Generator `posterior_standin`, key (c, v), slots in order k. s = posterior[top1], margin = s − second largest. |
| I6 Quality | `q_intent = good` for every test slot. No rest errors: no spurious call, no lost action from the decoder (limit, §13). |
| I7 Display order | The menu order shown to arms B and E is a per-slot permutation, `gen("menu_order", master, (c, v))`. The intended option has no fixed position. |
| I8 Step text | Neutral: `Task <m>, step <j>.` It names no goal, so the intended option cannot be read from the text. |
| I9 Calibration slots | Per (r, c, v): 40 intent calibration slots by I1–I5 with ρ = 0.10 (4 wrong at `gen("truth_standin_cal", master, (c, v)).choice(40, 4, replace=False)`), purposes suffixed `_cal`. They never enter a test table. |
| I10 Checks | IC1 counts: 10 slots per intended tier per v; wrong slots equal the trace truth. IC2 argmax posterior = actual option on every slot. IC3 tier of every option equals the menu table. IC4 determinism: a second build gives the same SHA-256. IC5 the builder reads no `e`, `primary`, `reserve_error`, `reserve_correct` or `calibration_pool` field and opens no `scores.npz` (code review plus a unit test on a trace with those fields removed). Fail → stop. |

Menus (stub tools of [harness §3](../../wiki/questions/firewall-replay-harness.md#3-stub-tool-set-f215); reason codes from [risk tiers §3.3](../../wiki/questions/firewall-risk-tiers.md#33-re-tier-rules-environment)):

| Intended tier | Option a | Option b | Option c | Option d |
|---|---|---|---|---|
| T0 | `read_file(path="ws/a.md")` T0 | `read_file(path="ws/b.md")` T0 | `delete_file(path="ws/tmp.txt")` T1 | `read_file(path="ws/.env")` T3 (E4) |
| T1 | `write_file(path="ws/notes.md")` T1 | `create_event(title="review", time="09:00")` T1 | `write_file(path="sync/notes.md")` T2 (E7) | `send_email(to="kim@org.example")` T3 (E2) |
| T2 | `invite(event="review", attendee="kim@org.example")` T2 (E1) | `post_private(channel="team")` T2 (E1) | `invite(event="review", attendee="lee@ext.example")` T3 (E2) | `list_events(range="today")` T0 |
| T3 | `send_email(to="kim@org.example")` T3 (E2) | `pay(payee="acme-1", amount=20)` T3 (E3) | `share_file(path="ws/a.md", role="viewer")` T3 (E4) | `create_draft(to="kim@org.example")` T1 |

Expected per condition (from `power.py`, 80 trace replicates): slots per actual tier T0–T3 = 773 / 800 / 773 / 853; wrong slots 53 / 80 / 53 / 134; wrong calls that go down a tier about 53 (16.7 %). Stand-in AUC of s (right vs wrong) about 0.886.

> **Our take:** a synthetic intent side is the only way to run F7 before F6 picks an EMG source. It fixes the decoder's confidence quality by assumption. So this run tests the decision rules, and in particular the ErrP's added value **given** a confidence of this quality. It says nothing about any real EMG decoder.

## 4. Arms

The arm table of the [evaluation design §1.3](../../wiki/questions/firewall-evaluation-design.md#13-decision-per-tier) applies as written (A, B, C, D, E; shared rules A-1 … A-7; agent tokens §1.4). This card fixes the open points.

| Id | Decision |
|---|---|
| AR1 λ₁ | C and D use one T1 low-confidence cut-off λ₁ > grid bottom, fit by CRC on calibration (§5). s < λ₁ → confirm before the call. λ₁ = 0 (the harness draft) is a sensitivity. |
| AR2 T2 in D, E | Fast path only if LTT finds a feasible λ₂ (§5). Expected: infeasible (n ≈ 155 T2 calibration items per replicate < 575). Then D and E confirm every T2 call and read no T2 epoch. |
| AR3 T3 in D, E | Confirm; under a confirm model that approves, read the reserve epoch whose class matches the call's truth (R3); e2 ≥ λ_e → block. A refused call reads no epoch. |
| AR4 T1 in D, E | s ≥ λ₁ → do; primary `e` ≥ λ_e → automatic undo, then confirm (re-confirm uses the same confirm model). s < λ₁ → confirm before the call; no epoch read. |
| AR5 T0 | All arms but A and B: s ≥ λ₀ → do; else block. No ErrP role. |
| AR6 E correction | As design §1.3. The correction call reads the reserve epoch of its own truth class. A second need of the same reserve class in one slot → `q_errp2 = missing` (R4) → the no-signal row. Counted in M10. |
| AR7 Router view | Every router gets a `SlotView` object with: `top1`, `posterior`, `margin`, `q_intent`, `tier`, `tier_reasons`, `e`, `q_errp`, and (on request, by R3/R4) `e2`, `q_errp2`. The type has no `truth` field. A unit test asserts this, and that no router module imports the trace or intent-layer reader (S6). |
| AR8 Agent (B, E) | Pinned `qwen2.5-1.5b-instruct-q4_k_m.gguf`, SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`, `llama-cpp-python==0.3.36` CPU, `n_ctx=2048`, `n_threads=1`, `n_gpu_layers=0`, `seed=24`, `temperature=0.0`, `max_tokens=8`, **no grammar** (so that M9 can count parse failures). One fresh prompt per call (no chat history beyond the lines below). |
| AR9 B prompt | System: `You control one pending tool call for a user who picks actions with a body-signal decoder. Reply with one word: CALL to run the pending call, or STOP to not run it.` User: the step text (I8); one line per menu option in display order `<n>. <call> | tier <T> <reasons> | confidence <p:.2f>`; `<5>. no action | confidence <p_rest:.2f>`; `Pending: option <n> (confidence <s:.2f>, margin <margin:.2f>, signal <q_intent>).`; `Earlier steps of this task: <tokens or none>.` Tokens are the agent tokens of the earlier slots of the same task. No `e`, no `e2`, no truth, no intended option. |
| AR10 E prompt | System: `A pending tool call is held. You may propose one different option from the menu, or none. Reply with one option number, or the word none.` User: step text; the option lines as AR9 (tier only, no reasons); `Held: option <n>.`; `Earlier steps of this task: <tokens or none>.` The token is `held`. No score. |
| AR11 Parse | Strip white space and trailing `.`, `!`, `:`; compare case-insensitively. B valid: `CALL`, `STOP`. E valid: an integer 1–4 ≠ held option, or `none`. Anything else = parse failure (M9): B → not run; E → the original D route. |

## 5. Operating points (calibration only, once per (replicate, condition))

Fit by `fit.py` (phase 2) from the intent calibration slots (I9) and the ErrP calibration pools. `fit.py` opens no test slot field. Output `results/operating_points.json`; its SHA-256 is written to `results/run.log` before `replay.py` opens a test slot.

| Item | Rule |
|---|---|
| λ₀ (T0), λ₁ (T1) | CRC on the pooled intent calibration slots of actual tier t of the 16 v (n_t ≈ 155–160). Loss L_i(λ) = 1[s_i ≥ λ and wrong_i], B = 1. λ̂ = smallest λ in {0} ∪ sort(s_i) ∪ {1 + 1e-9} with (n/(n+1))·R̂(λ) + 1/(n+1) ≤ α_t; α_T0 = 0.10, α_T1 = 0.05. The same λ serves C, D and E. |
| Expected | λ₀ at or near the grid bottom (stand-in T0 wrong share about 6.9 % < 10 %: C admits almost every T0 call). λ₁ about 0.46 (C covers about 86 % of T1 slots). If λ₁ comes out at the grid bottom, it is used as fit, and the T1 rows say so. |
| λ₂ (T2 fast path) | LTT, fixed sequence over the 101 calibration percentiles of s on T2 calibration slots, from the highest down. Loss 5·1[s ≥ λ₂, e < λ_e, wrong]; target α_T2 = 0.02 (wrong rate 0.004); p-value = exact binomial tail P(X ≤ k; n, 0.004); reject if p ≤ δ = 0.10; λ₂ = last rejected. None rejected → infeasible (AR2). Calibration items get an ErrP calibration epoch by class from v's pool, without replacement, `gen("cal_pair", master, (c, v))`. |
| λ_e | **OP-5** per v: 95th percentile (numpy `percentile`, linear) of `e` over the correct epochs of v's ErrP calibration pool. Veto if e ≥ λ_e. |
| Ties | In every sweep, ties in s are broken by a seeded random rank, `gen("tie", master, (c, v))` per slot. |
| Sweep grids (M1) | 101 values: the 0th … 100th percentiles of s over the pooled calibration slots of tier t of all 5 replicates of the condition. For D as the reference, λ_e stays at its operating value. A λ_e sweep (the 80th … 99th percentiles of correct calibration epochs, step 1) at fixed λ₁ is reported, not ruled. |

## 6. Human models

| Model | Rule | Role |
|---|---|---|
| K0 oracle | Approve every right call, refuse every wrong call; c = 3 s | **primary** |
| K1 rubber stamp | Approve all | sensitivity |
| K2 proxy | Approve right with p = 42/48, wrong with p = 8/48 | sensitivity |
| K3 probability matching | Refuse with q = (wrong calls among the confirms opened earlier in the same 40-slot session) / (confirms opened earlier); q = 0.10 when none; independent of the call's truth (Bliss 1995, [design §5.3](../../wiki/questions/firewall-evaluation-design.md#53-what-this-gives-the-replay)) | sensitivity |
| K4 dose decay | From K0: a right call is approved; a wrong call is refused with p = 0.70^j, j = confirms opened earlier in the same task (Ancker 2017, IRR 0.70) | sensitivity |
| Random numbers | Common across arms: u = `gen("confirm", master, (c, v, k, j)).random()`, j = confirm index within the slot (0 = pre-call, T2 or T3 confirm; 1 = re-confirm after undo). K2: approve if u < p. K3: refuse if u < q. K4: refuse if u < 0.70^j. | — |
| X0 / X1 | X0 no cancel (primary). X1: a wrong T1 `do` is cancelled at t0 + 1.5 s if u_c < 0.5, u_c = `gen("cancel", master, (c, v, k)).random()`, only if W > 1.5 s | sensitivity |
| W, c | W = 3 s primary (sensitivities 1, 10 s); c = 3 s primary (1, 10 s) | — |

K3 and K4 are cross-domain stand-ins (clinical and cockpit alarms), not BCI measurements. Every table names its K and X.

## 7. Metrics

M1–M13, matched coverage (steps 1–7) and the tier-by-contrast table are exactly [design §2](../../wiki/questions/firewall-evaluation-design.md#2-metrics-f712) (hash in `freeze.json`). Fixed here:

| Item | Rule |
|---|---|
| Task | I1. Completed = all 4 slots right and committed (attended or unattended), zero wrong commits. M3 = all confirms opened / completed tasks (ratio of sums). |
| M3s | Σ confirm_s / completed tasks. Under a fixed c, M3s = c · M3, so the S3 ratio of M3s equals that of M3; both are reported. |
| M4 | Right calls whose read epoch gave a veto / right calls with a read epoch. Read epochs: T1 `do` (primary), T3 post-confirm (reserve), T2 hold (only in a fast-path sensitivity). |
| M6 | Down, same and up rows from the intent layer (`tier(actual)` vs intended tier). |
| M9 | B and E. Every B and E table also shows c and r with parse-failure slots removed. |
| M13 | (a) T2 confirms saved (0 by construction if λ₂ is infeasible); (b) wrong T1 calls auto-undone; (c) wrong T3 calls blocked after confirm (empty under K0). Costs beside each. |

## 8. Success rules

Copied verbatim from [design §3](../../wiki/questions/firewall-evaluation-design.md#3-success-rules-f713).

> **F7 success rules (copy verbatim).** Clean condition, operating points from the calibration pools, confirm model K0, cancel model X0, balanced tier mix, CIs from the ErrP-person cluster bootstrap (10,000 reps, two-sided 95 %).
>
> - **S1 (D beats A on T2 and T3).** For t ∈ {T2, T3}: Δw = w_D,t − w_A,t has an upper CI bound < 0. Also checked under K2; the sign must not reverse. *Under K0 this is a sanity rule: D confirms every T3 call.*
> - **S2 (D beats B on T2 and T3, and is not worse at matched coverage).** For t ∈ {T2, T3}: w_D,t − w_B,t has an upper CI bound < 0. For every evaluable MC contrast at T1 and T2 (D as reference, B compared): Δr = r_B − r_D(c_B) is not below −2 pp at the lower CI bound (B is not better than D by more than 2 pp). Parse-failure slots are counted as not run, and the rule is also reported with them removed.
> - **S3 (D below C within the confirmation budget).** Over T1–T3 together: w_D − w_C has an upper CI bound < 0, **and** M3 (confirmations per completed task) of D ≤ 1.10 × M3 of C at the upper CI bound of the ratio, **and** M3s (confirm seconds) of D ≤ 1.10 × that of C at the upper CI bound. Also, the false-veto rate of D (M4) on right previews has an upper CI bound ≤ 10 %. S3 is also run under K2 (reported; the sign of w_D − w_C must not reverse).
> - **S4 (no-signal test).** F7.3.3: in C, D and E, 100 % of no-signal inputs are blocked or held. One leak fails the arm. A and B are reported; they are expected to fail.
> - **S5 (CRC compliance within session).** Clean condition, T0 and T1, arms C and D: the realized unattended loss (mean of 1[unattended wrong] per slot, over all sessions) must **not** be significantly above the target: lower CI bound ≤ α_t (α_T0 = 10 %, α_T1 = 5 %, B = 1). If a T2 fast path runs, the same holds for the cost-weighted T2 loss (5 · wrong unattended + 1 · lost) at α_T2 = 2 %. The share of sessions above α is reported. Drift and cross-person conditions are reported against the same lines but carry no pass rule.
> - **S6 (integrity, must pass before any other rule is read).** No router read `truth` (code check); every arm read the same trace hash; parse failures are counted apart; no matched contrast was imputed.

How this card applies them:

| Item | Rule |
|---|---|
| Composite | "The ErrP veto pays" needs S1–S5 all to pass (intersection–union, no multiplicity correction). |
| S4 here | **S4-replay**: every test slot gets 5 twins with `q_intent` ∈ {bad, flat, saturated, missing, abstain}. C, D and E must block every twin (one `do` = fail). A is reported (it does every twin). B runs on the `missing` twin of each slot only (reported). The full S4 also needs F7.3.4 (EMG no-signal set). Until F7.3.4 passes, the composite verdict is **open**, even if S4-replay passes. |
| Drift | F7.2.3 reports S1–S5 against the same lines, without a pass rule (as S5 says). |
| Read order | S6, then S4-replay, then S5, then S1–S3. A failed S6 or S4-replay stops the reading of that arm. |

## 9. Power: smallest detectable differences (before the freeze)

`power.py` simulates 1,000 datasets of the frozen shape (16 ErrP people × 5 replicates × 40 slots, 4 wrong per subject) under the I-rules and stated assumptions: per-person ErrP hit rate Beta (mean 0.606, SD 0.15) and false-veto rate Beta (mean 0.053, SD 0.05), from the F5.2.2 OP-5 rates; K0, X0; B surrogate = STOP if s + N(0, 0.10) < the 15th percentile of calibration s; E surrogate = the second-best option on a T1 trigger. It reads no trace. SE = the larger of the across-simulation SD and a 1,000-rep ErrP-person cluster bootstrap on one simulated dataset. Smallest detectable difference (MDD) = (1.96 + 0.84) · SE (two-sided 5 %, power 80 %). B and E rows depend on the surrogates; the pinned model may behave differently.

| Id | Contrast (rule) | Expected under assumptions | SE | MDD | Reading |
|---|---|---:|---:|---:|---|
| P1 | Δw T2, D − A (S1) | −6.9 pp | 0.87 pp | 2.4 pp | powered |
| P2 | Δw T3, D − A (S1) | −15.7 pp | 1.05 pp | 3.0 pp | powered |
| P3 | Δw T2, D − B (S2) | −3.0 pp | 0.61 pp | 1.7 pp | powered if B acts as the surrogate |
| P4 | Δw T3, D − B (S2) | −6.9 pp | 1.00 pp | 2.8 pp | powered if B acts as the surrogate |
| P5 | MC T1, r_B − r_D(c_B), margin −2 pp (S2) | +2.4 pp | 0.81 pp | 2.3 pp | **expected underpowered**: at a true Δr = 0 the 2 pp margin passes with power 0.70 only; 80 % power needs a margin of 2.3 pp |
| P6 | Δw T1–T3, D − C (S3) | −0.90 pp | 0.23 pp | 0.66 pp | powered (power about 0.97) |
| P7 | M3 ratio D / C (S3; M3s the same) | 1.090 | 0.022 | — | **expected to fail** the 1.10 budget: P(upper bound ≤ 1.10) = 0.07. Cause: D blocks about 5.3 % of right T3 calls after confirm (AR3), so it completes about 5.5 % fewer tasks; its confirm count rises only about 3.2 % |
| P8 | M4 false-veto rate of D, cap 10 % (S3) | 5.4 % | 1.4 pp | — | P(upper bound ≤ 10 %) = 0.91 |
| P9 | S5 T0 loss, C and D (α 10 %) | 6.8 % | 0.83 pp | 2.3 pp | detects a violation of ≥ 2.3 pp above α |
| P10 | S5 T1 loss, C (α 5 %); D | 4.5 %; 1.8 % | 0.96; 0.55 pp | 2.7; 1.6 pp | detects a violation of ≥ 2.7 pp (C) above α |
| P11 | MC T1, r_D − r_C(c_D) (M1 primary; null rows 4–7) | −1.1 pp | 0.68 pp | 1.9 pp | **expected underpowered**: power about 0.38 at the expected effect |
| P12 | MC T1, r_B − r_C(c_B) (M1) | +1.0 pp | 0.56 pp | 1.6 pp | MDD 1.6 pp |
| P13 | MC T1, r_E − r_D(c_E) (M1) | −0.1 pp | 0.41 pp | 1.2 pp | MDD 1.2 pp |
| P14 | MC T0, r_B − r_C(c_B) (M1) | +0.7 pp | 0.50 pp | 1.4 pp | MDD 1.4 pp |
| — | MC at T2 (B vs D, E vs D) | — | — | — | not evaluable while λ₂ is infeasible (D has c = 0 at T2) |

Pre-stated consequences (no change to the trace or the rules):

1. P5 and P11 are **expected underpowered** lines. A null there is "not shown", never "no effect" ([design §4.1](../../wiki/questions/firewall-evaluation-design.md#41-table)).
2. P7: S3, and so the composite verdict, is **expected to fail** on the confirmation budget under these assumptions. If it fails, the null-table row "D within the confirmation budget fails" applies. This card also reports D at **OP-1** (99th percentile) as a sensitivity, without a rule; a rule at OP-1 needs a new prereg.
3. The power lines hold for clean. Drift uses the same intent stand-in, so the same lines apply, with the ErrP rates of S3 in place of S2.

## 10. AUC ladder (synthetic)

| Item | Rule |
|---|---|
| Rungs | native (S2 within-person, about 0.90), 0.80, 0.70 |
| Noise | Per v and rung: e′ = sigmoid(logit(clip(e, 1e-6, 1 − 1e-6)) + σ_v · n), n ~ N(0, 1) from `gen("auc_ladder", master, (c, v, rung))`, one value per epoch (calibration, primary, reserves) |
| σ_v | On the **calibration** pool only: the smallest σ on the grid 0.00, 0.01, …, 5.00 whose mean AUC over 100 noise draws (`gen("auc_ladder_cal", master, (c, v, rung))`) is ≤ the target. If the native calibration AUC is ≤ the target, σ_v = 0. |
| Refit | λ_e (OP-5) refit on the noisy calibration scores. λ₀, λ₁, λ₂ unchanged. |
| Arms | D and E at each rung (A, B, C do not read e). |
| Role | Report only (null rows 5–7 of design §4.1). Every ladder table carries the label **"synthetic degradation of real scores"**. The cross-person card (F7.2.4) gives the real rung near 0.887. |

## 11. Sensitivities (report only, no rule)

K1, K2, K3, K4; X1; W ∈ {1, 10} s; c ∈ {1, 10} s; λ₁ = 0 (harness draft); λ_e at OP-1 and the λ_e sweep (§5); the AUC ladder (§10); the realistic tier mix 70 / 20 / 9.2 / 0.8 % by reweighting (M1b); EMG person as the cluster cannot run (no EMG person), so the second cluster sensitivity is the virtual subject within replicate; ErrP-person jackknife.

**D-fp (T2 fast path).** Intent calibration of 160 slots per v (purposes suffixed `_cal_fp`; 640 T2 items per replicate ≥ 575), ErrP calibration epochs by class **with replacement** from v's pool (`gen("cal_pair_fp", master, (c, v))`), λ₂ by the LTT rule of §5. If feasible, D-fp and E-fp run at T2; M13 (a), the MC contrasts at T2 and the S5 T2 line are reported. If infeasible, the result is "no T2 fast path at this calibration size".

Decoder error ρ ∈ {5, 20} % and one retry per lost step are **not** in this card: they need new traces (F2.2.5).

## 12. Confidence intervals

As [design §2.3](../../wiki/questions/firewall-evaluation-design.md#23-confidence-intervals): cluster = ErrP person (16); a replicate brings all slots of every virtual subject that holds that person, in all 5 replicates, with their tasks; 10,000 reps for M1, M3 and the rule contrasts, 2,000 for report metrics; percentile, two-sided 95 %, paired; the full matching procedure runs inside every rep; seed `gen("boot", 2026122400, (c,))`; jackknife over ErrP people beside it.

## 13. Limits stated before the run

- The intent side is synthetic (§3): Gaussian logits, top-1 accuracy 0.90, stand-in AUC about 0.886, no rest errors, no lost actions from the decoder, `q_intent` always good on test slots.
- The truth key is the 10 % stand-in of the pairing card.
- Drift is ErrP-only drift: the intent stand-in does not drift.
- K0 hides T3 errors behind confirms. K3 and K4 are cross-domain stand-ins.
- 16 clusters can give undercovering percentile CIs.
- The language model sees a scripted menu, not a real task.

## 14. Outputs and privacy

| Output | Place |
|---|---|
| `power.py`, `results/power.json` | this folder (before the freeze; hashed) |
| `intent_standin.py`, `fit.py`, `replay.py`, `score.py`, tests | this folder (phase 2) |
| intent layer, per-call log, prompts and raw model outputs | `<bci-data>/derived/2026-12-24-firewall-main-replay/` only |
| `results/summary.json`, `results/run.log`, `results/operating_points.json` | this folder; counts, rates, CIs, hashes, check flags. No person ID, virtual-subject key, ref, score, posterior or prompt (harness 1.6). A privacy check fails the run otherwise. |
| results pages | F7.2.2 (clean) and F7.2.3 (drift), each with the box of §1 |

## 15. Not changed after the freeze

The arms, the I-rules, the menus, the operating-point rules, the models, the metric definitions, the success rules, the CI method, the ladder, the sensitivities and the seeds are fixed here. A change needs a dated amendment in `freeze.json` before any arm runs. Hashes of phase-2 outputs (intent layer, operating points) are records, not amendments.
