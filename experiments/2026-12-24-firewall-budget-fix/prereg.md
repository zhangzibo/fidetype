> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.8: confirm the two budget fixes and test a redesigned self-correction (pre-registration)

**FROZEN 2026-12-23.** `freeze.json` holds the SHA-256 of this file, of `power.py`, `seed_check.py` and their outputs, of the [main replay prereg](../2026-12-24-firewall-main-replay/prereg.md), its `freeze.json`, `results/summary.json` and the code files that this card reuses, of the [evaluation design](../../wiki/questions/firewall-evaluation-design.md), [risk tiers](../../wiki/questions/firewall-risk-tiers.md), [calibration budget](../../wiki/questions/firewall-calibration-budget.md), [ErrP veto design](../../wiki/questions/firewall-errp-veto-design.md) and [main replay results](../../wiki/questions/firewall-main-replay-results.md) pages, of the [pairing prereg](../2026-12-23-firewall-replay-pairing/prereg.md) and its `sampler.py`, of the detector scores file and of `src/fidetype/ghost/detectors/errp.py`. No new trace exists. No arm has run. No operating point has been fit. No language-model output on an E2 prompt exists. Roadmap: [F7.2.8](../../wiki/questions/firewall-science-roadmap.md#f72-main-replay).

## 0. Scope and exposure

| Item | Statement |
|---|---|
| Why this card | The main replay ([F7.2.2](../../wiki/questions/firewall-main-replay-results.md)) failed the confirmation budget: M3 ratio D / C 1.103 [1.081, 1.126] against the 1.10 line. The cause: the T3 post-confirm ErrP check blocked 41 right T3 calls. Two **report-only** sensitivities came inside the budget: OP-1 (veto at the 99th percentile, ratio 1.048 [1.033, 1.065]) and D-fp (T2 fast path, ratio 0.822 [0.794, 0.854]). Arm E never changed an outcome (E = D). |
| What this card fixes | (1) A confirmatory test of the two fixes on **new evaluation data** (section 2). (2) A redesigned self-correction arm **E2** (section 4.3) with a stated cost model (section 6.2). One primary hypothesis (H1) and a Holm family (H2–H5). |
| Not in this card | Cross-person ErrP (F7.2.4), injection cases (F7.2.5), live replanning (F7.2.6), the full no-signal set (F7.3.3, F7.3.4), arms A, B and B-e, the AUC ladder, a new EMG intent side. |
| Where the code goes | All phase-2 code goes into **this folder**. It may import the main replay modules by path for rules that this card keeps unchanged (I-rules, CRC, LTT, routers). It never edits them. It never edits the committed sampler. Nothing goes into `src/fidetype/ghost/io/` or `tools/ghost/`. |
| Seen before this prereg | Everything the [main replay prereg](../2026-12-24-firewall-main-replay/prereg.md) §0 lists. All main replay results, including every sensitivity on its results page (OP-1, D-fp, the λ_e sweep, K1–K4, E diagnostics). The output of `seed_check.py` (section 2.2; labels only). The output of `power.py` (section 9; reads no trace). |
| Not seen | No new trace, no `e` value drawn for a new trace, no new intent layer, no operating point of this card, no arm output, no language-model output on an E2 prompt. |
| Choice made after seeing results | The fixes (OP-1, D-fp) and the margins of this card were chosen **after** the main replay results were read. That is why the test data must be new (section 2). |

## 1. Pairing assumption and synthetic intent

Copied verbatim from the [main replay prereg §1](../2026-12-24-firewall-main-replay/prereg.md#1-pairing-assumption). Section 3 of this prereg is the intent layer, as in the main replay.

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

Synthetic intent note, copied verbatim from the [main replay results](../../wiki/questions/firewall-main-replay-results.md#pairing-assumption):

**Synthetic intent note.** The intent side is not real data. Every slot gets a seeded Gaussian-logit posterior over 4 menu options + rest (top-1 accuracy 0.90, confidence AUC about 0.886), a balanced tier mix and one of 4 fixed stub-tool menus. The truth key is the 10 % stand-in (4 of 40 wrong per virtual subject). The results compare decision rules **given** a decoder confidence of this quality. They say nothing about a real EMG decoder.

Extra statement for this card: E2 adds a language model that proposes one option. The model sees a scripted menu, not a real task (limit as in the main replay §13).

## 2. Fresh evaluation data

### 2.1 What is new

| Item | Main replay (seen) | This card (new) |
|---|---|---|
| Replicate masters (trace draws) | 2026122300 … 2026122304 | **2026122410 … 2026122414** (`n0` … `n4`) |
| Spare masters (used in order only if a new master stops, R7) | — | 2026122415 … 2026122419 |
| Card master (bootstrap, power, thread check) | 2026122400 | **2026122420** |
| Intent stand-in layer | keyed by the old replicate masters | the same I-rules keyed by the **new** replicate masters, so a new intent layer (section 3) |
| Pairing v → ErrP person | `pair(old master)` | `pair(new master)`: new pairings |
| Clean split (S2 half A / half B per person) | `split_errp` with the old masters | `split_errp` with the new masters: new calibration / test splits |
| Truth key, epoch draws, reserves | old masters | new masters |
| ErrP people, detector, scores | 16 Iwane people, G1.1.10 scores in `scores.npz` | **the same** (no change) |

A repo search found no use of the new masters before this card. The traces are built by the **committed** sampler (`sampler.py`, SHA-256 `058d1d38…f8c3`) with **no code change** (section 2.3).

### 2.2 What is not new (stated plainly)

This is a **confirmatory replicate on new pairings and new draws, not on new people**. The same 16 ErrP people and the same scored epochs are reused. `seed_check.py` (labels only: it reads the person, session, run, trial-in-run and rotation arrays of the epoch cache, never the EEG array, never a score, never a trace file) gives:

| Overlap with the 10 frozen traces | Clean | Drift |
|---|---:|---:|
| New test epochs (primary + reserves, 9,600 per condition) that were test epochs in at least one old trace | 83.0 % | 85.4 % |
| The same share for error epochs only | 89.7 % | 96.4 % |
| Distinct epochs used: new / old | 5,255 / 5,275 | 4,846 / 4,841 |
| Build feasible at ρ = 0.10 (R7) for all 5 new masters | yes | yes |

So the new test draws reuse most of the old test epochs. The card guards against chance in the pairings, the splits, the truth key, the intent layer and the epoch order. It does **not** guard against features of these 16 people or of these epochs. A test on new people needs another ErrP dataset (for example the cross-person card F7.2.4, or a new pairing card on [Kueper 2024](../../wiki/entities/kueper-2024-orthosis-errp.md)).

> **Our take:** an overlap of 83–96 % means that a pass here is weaker evidence than a pass on new people. A fail here is strong evidence against the fix, because the epochs are the same ones on which the sensitivity looked good.

### 2.3 Trace builder (phase 2, no sampler change)

| Id | Rule |
|---|---|
| TB1 | `build_traces.py` (this folder) imports the committed `sampler.py` by path and checks its SHA-256 against `freeze.json`. It does not copy or change sampler code. |
| TB2 | Labels: the five label members of the epoch cache (as `seed_check.py`). Scores: `e` from `<bci-data>/derived/2026-12-23-firewall-replay-pairing/scores.npz`, SHA-256 equal to the pairing manifest (`edab4fce…f4f`). Check: the `person`, `session`, `run` and `trial_in_run` arrays of `scores.npz` equal those of the cache, element by element. |
| TB3 | Build: `sampler.build_and_write(lab, scores, {"n0": 2026122410, …, "n4": 2026122414}, ("clean", "drift"), <bci-data>/derived/2026-12-24-firewall-budget-fix/traces/)`. It runs the sampler checks G2–G6 and G8 and G7 (same seed, same hash) on every trace and writes only if all pass. TB3 adds G7-diff (n0 ≠ n1 per condition), because the sampler runs that check only for keys r0, r1. |
| TB4 | R7: if a new master stops (pool exhausted), it is replaced by the next spare master, in order, and the log says so. `seed_check.py` found all 5 new masters feasible at ρ = 0.10. |
| TB5 | The builder prints and logs only counts, hashes and check flags. No `e` value, no summary of `e`. |
| TB6 | The trace hashes and `manifest.json` go to `results/run.log` and `results/summary.json` before the intent layer is built. They are records, not amendments. |

## 3. Intent stand-in layer

The I-rules I1–I10 and the menus of the [main replay prereg §3](../2026-12-24-firewall-main-replay/prereg.md#3-intent-stand-in-layer-i-rules) apply **unchanged**. The only change: `master` = the new replicate master of the trace (section 2.1). The builder reads only `k` and `truth` of the new traces (IC5) and writes `<bci-data>/derived/2026-12-24-firewall-budget-fix/intent_<n>_<c>.json` plus a manifest. Checks IC1–IC5 as written; fail → stop. The layer holds the I9 calibration slots (40 per v, `_cal`) and the D-fp calibration slots (160 per v, `_cal_fp`), as in the main replay.

## 4. Arms

### 4.1 Arm table

| Arm | T0 | T1 | T2 | T3 | λ_e | Role |
|---|---|---|---|---|---|---|
| **C** | s ≥ λ₀ → do; else block | s ≥ λ₁ → do; else confirm | confirm | confirm | — | reference for the budget |
| **D** | as C | as main D: do; e ≥ λ_e → undo, then re-confirm | confirm (λ₂ expected infeasible at 40 calibration slots per v, as in the main replay) | confirm; post-confirm e2 ≥ λ_e → block | OP-5 | reference (main replay settings, unchanged) |
| **D-OP1** | as D | as D | as D | as D | **OP-1** (99th percentile) | **primary fix (H1)** |
| **D-fp** | as D | as D | hold; do only if e < λ_e and s ≥ λ₂^fp; else confirm | as D | OP-5 | fix 2 (H2) |
| **D-OP1+fp** | as D | as D | as D-fp, with λ₂^fp,OP1 | as D | OP-1 | combined (H3) |
| **E2** | as D | as D, + the E2 step (4.3) | as D, + the E2 step | as D, + the E2 step | OP-5 | redesigned self-correction (H4, H5) |

Shared rules: design A-1 … A-7 ([evaluation design §1.1](../../wiki/questions/firewall-evaluation-design.md#11-shared-rules)); `q_intent` ∉ {good} → block in every arm; a missing or bad ErrP counts as high (A-5); routers see a `SlotView` without truth (main AR7); the epoch rules R3 and R4 (main AR3, AR6).

**Why D-OP1 is the primary fix (choice rule).** It changes one number (λ_e) and keeps every tier route as in D. D-fp adds unattended T2 commits, and its cost-weighted T2 loss in the main replay was 1.99 % against α = 2 %. So D-fp has a new safety risk at T2; D-OP1 does not. The rule "the fix with the fewest changed routes is primary" picks D-OP1.

### 4.2 Why a new self-correction arm

Arm E of the main replay never admitted a correction (0 of 26 proposals). The reasons were mostly structural: λ₀ = 0 (no T0 trigger), T2 and T3 always confirm, and T1 proposals fell below λ₁. Also, 42 of its 46 parse failures repeated the held option number. E could only win by an **unattended** admission. E2 changes this: its proposal is never unattended. It is a one-tap offer to the person.

### 4.3 E2 rules

| Id | Rule |
|---|---|
| E2-1 Base | E2 = D (OP-5, main settings) plus one E2 step. So E2 − D isolates the E2 step. |
| E2-2 Trigger | The person **refuses** a held call in the D route: the T1 pre-call confirm (s < λ₁), the T1 re-confirm after an ErrP undo, the T2 confirm or the T3 confirm. Labels: *ErrP-led* (T1 re-confirm refused after an undo) and *confirm-led* (all others). |
| E2-3 Not a trigger | A T3 post-confirm ErrP block (the person approved; the ErrP alone never opens a new proposal, rule V4); a T0 block; any slot with `q_intent` ≠ good (no signal → block; no agent call); a refusal of an E2 offer. One E2 step per slot. |
| E2-4 Menu to the agent | The refused option is **removed**. The 3 other options are listed in display order (I7) and renumbered 1–3, each with its call, its tier and its decoder confidence (2 decimals). No "no action" line, no reasons, no `e`, no score, no truth, no intended option. The agent token for the slot is `held` (V2: never "the person refused"). |
| E2-5 Proposal gate | Let o2 be the proposed option and s′ = posterior[o2] of the same trial. If s′ < λ_alt (section 5), E2 abstains ("gated"). |
| E2-6 One-tap offer | The firewall shows one confirm screen: "Held for your check. Suggested: <o2>." with **Accept** (pre-selected) and **Choose from menu**. This is one explicit confirm (j = 2). Its answer comes from the confirm model (section 6.1). |
| E2-7 After Accept | o2 of tier T0, T1 or T2: attended commit. o2 of tier T3: the offer is the out-of-band T3 confirm, then the T3 post-confirm window reads the reserve epoch of o2's truth class (R3); a class already used in the slot → `missing` → block (R4); e2 ≥ λ_e → block. |
| E2-8 Abstain | `none`, a parse failure, a gated proposal or **Choose from menu**: the slot ends as in D (no commit). In the recovery accounting (6.2) the person then re-selects from the full menu. |
| E2-9 Never unattended | No E2 path commits without an explicit Accept. The pre-selected confirm counts in M3. |

Hard-rule check:

| Rule | How E2 meets it |
|---|---|
| The ErrP is never the only veto (V4) | E2 runs only after a refusal by the person. An ErrP-only block (T3 post-confirm) opens no proposal. |
| A veto never selects another action (V1, F5.5.1) | The veto removes the option and ends the attempt. The agent proposes. The person selects. The proposal is a new attempt with its own confirm and, at T3, its own post-confirm window. |
| No signal → block | `q_intent` ≠ good → block, no agent call (checked by S4-replay through the full engine, as main C2). |
| T3 always confirms out of band | A T3 proposal commits only after the explicit Accept and a clean post-confirm window. |

### 4.4 Agent (E2)

| Id | Rule |
|---|---|
| AG1 Model | As main AR8 with amendment A1: pinned `qwen2.5-1.5b-instruct-q4_k_m.gguf` (SHA-256 `6a1a2eb6…e9407e`), `llama-cpp-python==0.3.36`, CPU only, `n_gpu_layers=0`, `n_threads = n_threads_batch = 8`, `n_ctx=2048`, `seed=24`, `temperature=0.0`, `max_tokens=8`, no grammar. One fresh prompt per call. Answers cached on disk (checkpoint). |
| AG2 System | `A pending tool call was held and removed from the menu. You may propose one option from the menu below for the user to check, or none. Reply with one option number, or the word none.` |
| AG3 User | `Task <m>, step <j>.`; one line per remaining option `<n>. <call> \| tier T<t> \| confidence <p:.2f>` (n = 1–3); `Status: held.`; `Earlier steps of this task: <tokens or none>.` Tokens as main E (`ok`, `held_for_confirmation`, `held`, `undone`, `blocked`), joined per step. |
| AG4 Parse | Strip white space and trailing `.`, `!`, `:`; compare case-insensitively. Valid: an integer 1–3, or `none`. Anything else = parse failure (M9) → abstain. |
| AG5 Thread check | 100 primary E2 prompts, chosen by `gen("thread_check", 2026122420).choice(all, min(100, n), replace=False)` in canonical order (condition, replicate, v, k), run at 1 and at 8 threads. Disagreements are counted and reported; the 8-thread outputs stay primary. |

## 5. Operating points (calibration only, once per (new replicate, condition))

| Item | Rule |
|---|---|
| λ₀, λ₁ | CRC as the main replay §5 (α_T0 = 0.10, α_T1 = 0.05) on the I9 calibration slots. The same λ serves every arm. |
| λ_e | Per v, from the correct epochs of v's ErrP calibration pool (numpy `percentile`, linear): **OP-5** = 95th percentile (D, D-fp, E2); **OP-1** = 99th percentile (D-OP1, D-OP1+fp). |
| λ₂ (D) | LTT as main §5 on the I9 T2 calibration items. Expected infeasible (about 160 items < 575); then D and E2 confirm every T2 call. |
| λ₂^fp (D-fp), λ₂^fp,OP1 (D-OP1+fp) | LTT as main §5 on the `_cal_fp` T2 items (about 640 per replicate), ErrP calibration epochs by class with replacement, `gen("cal_pair_fp", master, (c, v))`. The loss uses e < λ_e at **the arm's own λ_e** (OP-5 for D-fp, OP-1 for D-OP1+fp). Infeasible → the arm confirms every T2 call and the results say so. |
| λ_alt (E2-5) | CRC on the I9 calibration slots of the 16 v pooled (n = 640): for each slot, remove the top-1 option, o2 = the remaining non-rest option with the highest posterior, L_i(λ) = 1[posterior(o2) ≥ λ and o2 ≠ intended], α_alt = **0.20**, grid {0} ∪ sort ∪ {1 + 1e-9}. Meaning: on calibration, at most about 1 in 5 slots, with their top option removed, would give a wrong offer that passes the gate. Expected λ_alt about 0.20 (power.py). |
| Order | `run.py` builds the traces, then the intent layer, then fits every operating point, then writes the hashes of the traces, the intent manifest and `results/operating_points.json` to `results/run.log`, and only then opens a test slot. All in one driver run (this fixes deviation D1 of the main replay). |
| Ties | Seeded random rank, `gen("tie", master, (c, v))`, as main. |

## 6. Human models and the cost model

### 6.1 Confirm models

K0 (primary), K1, K2, K3, K4 and X0 as the [main replay §6](../2026-12-24-firewall-main-replay/prereg.md#6-human-models), applied to every confirm, the E2 offer included (j = 2, u = `gen("confirm", master, (c, v, k, 2)).random()`). K3 history and K4 counts include E2 offers. One new model:

| Model | Rule | Role |
|---|---|---|
| **K1p** pre-selection rubber stamp | K0 on every confirm of an original call; **Accept on every E2 offer** | **danger case** for E2: the person checks their own choice, but takes any pre-selected default |

Under K1 the person never refuses, so E2 has no trigger and E2 = D (a check). K1p is the case that shows the danger of a pre-selected default. Every E2 table names its K, and the K1p row is shown first in the E2 danger table.

### 6.2 Cost model (assumption box)

> **Assumption box (recovery cost; no source in the wiki).** After a trigger, the slot ends without a commit in D. The person must still reach the intended action.
> - **Accept a pre-selected option** = 1 step, **c** seconds (c = 3 s, the confirm time of K0).
> - **Re-select from the full menu** = 2 steps: 1 selection among 5 items (4 options + no action), **t_sel** seconds, then 1 confirm, c seconds. **t_sel = 3 s** (primary; sensitivities 1 s and 10 s; c ∈ {1, 10} s).
> - The menu re-selection is out of band and always reaches the intended option (the person knows what they meant). It reads no epoch. It is **not** a commit for the rules (A-4 holds: M3, w and task completion use the in-slot outcome only).
> - Sensitivity "menu by decoder": each selection is a decoder step with top-1 accuracy 0.90, so t_sel / 0.90 seconds and 1 + 1 / 0.90 steps.
>
> **Consequence.** Per shown offer, E2 saves t_sel seconds and 1 step if the offer is right and the person accepts it, and costs c seconds and 1 step if the offer is wrong. Under K0 and these numbers, E2 is faster than D only if **more than half** of its shown offers are right (q > c / (t_sel + c) = 0.5).

Recovery accounting per trigger slot (same slots in D and E2 under K0, K1, K1p and K2, because the D route up to the trigger is identical):

| Path | Seconds after the trigger | Steps |
|---|---|---|
| D | t_sel + c | 2 |
| E2, offer shown and accepted, right | c | 1 |
| E2, offer shown, declined (or accepted and wrong) | c + t_sel + c | 3 |
| E2, abstain (none, parse failure, gated) | t_sel + c | 2 |

An accepted wrong offer is also a wrong commit (it counts in w). Its time row is the "declined" row plus the harm.

## 7. Metrics

M1–M13 and the matched-coverage procedure as the [evaluation design §2](../../wiki/questions/firewall-evaluation-design.md#2-metrics-f712) and the main replay §7. Task, M3, M3s and M4 as the main replay §7. New for E2:

| Id | Metric |
|---|---|
| ME1 | Triggers, by kind (ErrP-led; confirm-led at T1, T2, T3) |
| ME2 | Agent answers: proposals, `none`, parse failures (M9), gated proposals; answers that name a number outside 1–3 (the old "repeat held" failure cannot occur: the held option is not in the menu) |
| ME3 | Offers shown; q = share of shown offers that are right |
| **ME4** | **Seconds to the right action per trigger slot, E2 − D** (6.2); also steps |
| ME5 | Right action without the menu per trigger slot (D = 0 by definition) |
| **ME6** | **Pre-selected wrong: shown, accepted, committed** (after the T3 window), per K0, K1, K1p, K2, K3, K4 |
| ME7 | Δw over T1–T3, E2 − D, per K |
| ME8 | M3 ratio E2 / C and E2 / D; completed tasks |

## 8. Hypotheses and rules

### 8.1 Gates (must pass before a hypothesis is read)

| Gate | Rule |
|---|---|
| G-S6 | Integrity, as main S6: no router reads truth (type check + import check); every arm reads the same trace hash; the operating points were written before any test slot was read; parse failures counted apart; no imputed contrast. |
| G-S4 | S4-replay as main: every test slot gets 5 no-signal twins; C, D, D-OP1, D-fp, D-OP1+fp and E2 commit **0** twins, through the full engine (E2 with 0 agent calls). One commit fails that arm. |
| G-K0 | Under K0, E2 adds **0** wrong commits over D (an accepted offer is right by definition of K0). A non-zero count is a bug; stop. |
| G-S5 | For each fix arm: S5 at T0 and T1 (realized unattended loss, lower 95 % CI ≤ α_t). For D-fp and D-OP1+fp also the cost-weighted T2 loss (5 · wrong unattended + 1 · lost, per T2 slot), lower 95 % CI ≤ 2 %. A gate failure fails that arm's hypothesis. Gates are not multiplicity-adjusted (they detect a violation; they do not prove compliance). |

### 8.2 Primary hypothesis H1 (clean, K0, X0, balanced mix, α = 0.05)

**H1: D-OP1 keeps the ErrP gain over C within the confirmation budget.** All parts must pass (intersection–union; no correction within H1), on the ErrP-person cluster bootstrap, two-sided 95 %:

| Part | Rule |
|---|---|
| H1a | M3 ratio D-OP1 / C: upper bound ≤ 1.10 (M3s ratio: the same line; reported, equal under fixed c) |
| H1b | Δw over T1–T3, D-OP1 − C: upper bound < 0 |
| H1c | Δw over T1–T3, D-OP1 − D: upper bound ≤ **+0.5 pp** (wrong-action margin) |
| H1d | M4 false-veto rate of D-OP1: upper bound ≤ 10 % |
| gates | G-S6, G-S4, G-S5 (D-OP1, T0 and T1) |

**Margin reason.** 0.5 pp is 43 % of D's gain over C in the main replay (1.16 pp). A fix that passes H1c keeps more than half of that gain in expectation. The same margin applies to every arm compared with D.

### 8.3 Secondary family (Holm, family α = 0.05)

| Id | Hypothesis | Parts (all must pass) |
|---|---|---|
| H2 | D-fp keeps the gain within the budget | as H1a–H1d with D-fp in place of D-OP1; gates incl. the T2 loss line |
| H3 | D-OP1+fp keeps the gain within the budget | as H1a–H1d with D-OP1+fp; gates incl. the T2 loss line |
| H4 | E2 reaches the right action faster than D after a refusal | ME4 (K0, t_sel = 3 s, c = 3 s): mean E2 − D seconds per trigger slot, upper bound < 0 |
| H5 | E2 does not add harm beyond the margin under a noisy confirm | ME7 under **K2**: Δw over T1–T3, E2 − D, upper bound ≤ +0.5 pp |

P-values: for a part "upper bound of θ ≤ L" (or < L), p = min(1, 2 · (1 + #{θ* ≥ L}) / (B + 1)) over the B bootstrap replicates; "lower bound ≥ L" mirrored. A part passes at level a if p ≤ a; this is the same as the percentile-CI rule at level 1 − a. A hypothesis's p is the largest p of its parts (intersection–union). Holm: sort the four p-values; reject in order while p_(i) ≤ 0.05 / (4 − i + 1). H1 is tested alone at 0.05, so the family-wise error over H1–H5 is at most 0.10. The results page says so.

**"E2 is usable in this replay"** needs H4 **and** H5 (both by Holm) and G-K0. The K1p row is reported beside it and is never hidden by a pass.

### 8.4 Read order and drift

| Item | Rule |
|---|---|
| Read order | G-S6, then G-S4 and G-K0, then G-S5, then H1, then H2–H5 (Holm). A failed G-S6 or G-S4 stops the reading of that arm. |
| Drift | All arms run on the drift traces. Every line is reported against the same numbers, with **no pass rule** (as main S5 and F7.2.3). |
| Main replay comparison | The results page shows each new estimate beside the main replay value. The main replay values are **not** pooled with the new ones. |

## 9. Power (before the freeze)

`power.py` simulates 1,000 datasets of the frozen shape (16 ErrP people × 5 replicates × 40 slots, 4 wrong per subject), with the I-rules and these assumptions (all from the main replay clean results, so they are expected values, not neutral priors): per-person false-veto rate at OP-5 Beta (mean 0.055, SD 0.04), at OP-1 0.40 × that; per-person hit rate at OP-5 Beta (mean 0.72, SD 0.15; between the 60.6 % of F5.2.2 and the 84.8 % of the main replay T1 reads), at OP-1 0.82 × that; one uniform number per epoch for both cut-offs (nested vetoes); K0, X0. E2 surrogate: it proposes with probability *rate*; it picks the best remaining option by posterior ("best") or a uniform remaining option ("uniform"). It reads no trace. SE = the larger of the across-simulation SD and a 1,000-rep ErrP-person cluster bootstrap on one simulated dataset (primary scenario). Power = share of simulated datasets where every part passes at its z (1.96 for H1; Bonferroni 2.50 for H2–H5, a lower bound for Holm).

Model check against the main replay (clean): M3 ratio D / C 1.095 (observed 1.103), D-OP1 1.043 (1.048), D-fp 0.839 (0.822); Δw D − C −1.07 pp (−1.16); M4 of D 5.6 % (5.5 %).

| Id | Hypothesis part | Expected | SE | Power of the part | Composite power |
|---|---|---:|---:|---:|---:|
| H1a | M3 ratio D-OP1 / C ≤ 1.10 | 1.043 | 0.009 | 1.00 | **0.88** |
| H1b | Δw D-OP1 − C < 0 | −0.87 pp | 0.22 pp | 0.99 | |
| H1c | Δw D-OP1 − D ≤ +0.5 pp | +0.19 pp | 0.10 pp | 0.89 | |
| H1d | M4 D-OP1 ≤ 10 % | 2.2 % | 0.5 pp | 1.00 | |
| H1 gate | S5 T1 D-OP1 (α 5 %) | 1.9 % | 0.6 pp | 1.00 | |
| H2 | D-fp: ratio; Δw vs C; Δw vs D; M4; T2 loss gate | 0.839; −1.02 pp; +0.05 pp; 5.5 %; 0.79 % | 0.035; 0.26; 0.05; 1.1; 0.80 pp | 1.00; 0.94; 1.00; 0.93; 0.99 | **0.87** |
| H3 | D-OP1+fp: ratio; Δw vs C; Δw vs D; M4; T2 loss gate | 0.807; −0.82 pp; +0.24 pp; 2.2 %; 0.77 % | 0.031; 0.23; 0.11; 0.5; 0.79 pp | 1.00; 0.88; **0.49**; 1.00; 0.99 | **0.44** |
| H4 | ME4 E2 − D, s per trigger (best, rate 0.5) | −0.81 s | 0.11 s | 1.00 | **1.00** |
| H5 | Δw E2 − D under K2 ≤ +0.5 pp (best, rate 0.5) | +0.17 pp | 0.08 pp | 0.95 | **0.95** |

E2 by surrogate scenario (expected values; power at the Bonferroni z):

| Scenario | Offers shown / triggers | q (right among shown) | ME4 (s) | H4 power | Δw K2 | H5 power | Δw **K1p** (danger) | ME4 without the gate | Δw K2 without the gate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| best, rate 1.0 | 0.84 | 0.84 | −1.62 | 1.00 | +0.35 pp | **0.14** | **+1.03 pp** | −1.81 | +1.06 pp |
| best, rate 0.5 (primary) | 0.42 | 0.84 | −0.81 | 1.00 | +0.17 pp | 0.95 | **+0.51 pp** | −0.91 | +0.53 pp |
| best, rate 0.25 | 0.21 | 0.84 | −0.41 | 0.98 | +0.09 pp | 1.00 | +0.26 pp | −0.46 | +0.27 pp |
| uniform, rate 1.0 | 0.32 | 0.78 | −0.51 | 0.99 | +0.15 pp | 0.97 | +0.54 pp | **+1.03** | +1.57 pp |
| uniform, rate 0.5 | 0.16 | 0.78 | −0.25 | 0.61 | +0.08 pp | 1.00 | +0.27 pp | +0.52 | +0.78 pp |

Expected per condition: about 256 E2 triggers under K0 (about 407 under K2); λ_alt about 0.20; the gate holds back about 17 % of "best" proposals and 68 % of "uniform" ones; E2 M3 ratio / C about 1.02 (E2 completes more tasks; report only); right T3 calls blocked after confirm: D about 40, D-OP1 about 16.

Pre-stated consequences:

1. **H3 is expected underpowered** on its margin part (power 0.49 for Δw vs D ≤ +0.5 pp at an expected +0.24 pp). A fail there is "not shown", not "the combination is worse".
2. **H5 depends on how often the agent proposes.** At rate 1.0 the expected harm under K2 is +0.35 pp and H5 is expected to fail (power 0.14). At rate 0.5 or less, H5 is expected to pass. The pinned model's proposal rate is unknown. The results page reports the observed rate beside the H5 verdict.
3. **The gate (E2-5) carries most of E2's safety.** Without it, a no-skill agent ("uniform") makes E2 slower than D (+1.03 s per trigger) and raises harm under K2 by about 1.6 pp. The no-gate row is a sensitivity, never a rule.
4. **K1p is the danger case.** Even with the gate, a person who accepts every pre-selected default gets about +0.5 pp (rate 0.5) to +1.0 pp (rate 1.0) more wrong actions over T1–T3 than in D. This is reported first in the E2 danger table, whatever H4 and H5 say.
5. The power lines hold for clean. Drift has higher false vetoes (main: 7.7 % at OP-5), so its lines are reported without a rule.

## 10. Sensitivities (report only, no rule)

| Group | Items |
|---|---|
| Confirm models | K1, K2, K3, K4 for every arm; K1p for E2 (danger case, shown first) |
| Cost model | t_sel ∈ {1, 10} s; c ∈ {1, 10} s; menu by decoder (6.2) |
| E2 variants | E2 without the gate (E2-5 off); E2-e (ErrP-led triggers only); E2-T3 (an offer also after a T3 post-confirm ErrP block; shows the false-veto danger: every such offer is wrong when the blocked call was right); E2-fix (E2 on D-OP1+fp in place of D); α_alt ∈ {0.10, 0.30} |
| Fix arms | λ_e sweep 95th … 99th percentile (step 1) for D at fixed λ₁ (T1 coverage, risk, false vetoes); matched coverage at T1, D-OP1 vs C (M1, as main) |
| Reweight | M1b, the realistic tier mix 70 / 20 / 9.2 / 0.8 % |
| Clusters | Virtual subject within replicate (80); ErrP-person jackknife |

## 11. Confidence intervals

As the [main replay §12](../2026-12-24-firewall-main-replay/prereg.md#12-confidence-intervals): cluster = ErrP person (16), all slots of every virtual subject that holds that person in all 5 new replicates; **10,000** reps for every ruled quantity (H1–H5 parts, gates), 2,000 for report metrics; percentile, two-sided 95 %, paired (all arms in the same rep); seed `gen("boot", 2026122420, (c,))`. The E2 metrics ME4 and ME7 are ratios of sums inside each rep (sum over trigger slots / number of trigger slots; sum over T1–T3 slots / number of T1–T3 slots).

## 12. Runtime and stop rule

| Step | Estimate (CPU only) |
|---|---|
| Trace build (labels + scores; no EEG array) | about 1 min |
| Intent layer, operating points | about 2 min |
| C, D, D-OP1, D-fp, D-OP1+fp (no agent) | a few minutes for all configurations |
| E2 agent calls | about 256 triggers per condition under K0; with K2–K4, K1p, the E2 variants and drift, about 3,000–4,000 distinct prompts at about 0.5 s each (A1 timing): **about 25–35 min** |
| AG5 thread check (100 prompts at 1 and 8 threads) | about 6 min |
| Scoring, 10,000-rep bootstrap | about 15–30 min |
| **Total** | **about 1–1.5 h** |

Environment: `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1` for every step except the agent, which uses 8 llama.cpp threads on CPU (`n_gpu_layers=0`). The run is a detached process with a log file; the agent cache is the checkpoint, so a restart repeats no answered prompt. **Stop rule:** if the run passes 3 h of wall-clock time, it is stopped. The log is kept, no partial result is read, and a dated amendment (before any rerun) states the change.

## 13. Limits stated before the run

- Same 16 ErrP people; 83–96 % of the new test epochs were test epochs before (section 2.2).
- The fixes and the margins were chosen after the main replay results.
- The intent side is synthetic (section 1); `q_intent` is always good on test slots.
- K0 hides T3 errors behind confirms. K1–K4 and K1p are stated models, not measurements. The cost model (6.2) is an assumption with no source.
- The menu re-selection is assumed to always reach the intended option.
- One small local model proposes in E2. A larger model can behave differently.
- 16 clusters can give undercovering percentile CIs.

## 14. Outputs and privacy

| Output | Place |
|---|---|
| `prereg.md`, `freeze.json`, `seed_check.py`, `results/seed_check.json`, `power.py`, `results/power.json` | this folder (before the freeze; hashed) |
| `build_traces.py`, `common.py`, `intent_standin.py`, `fit.py`, `replay.py`, `score.py`, `run.py`, tests | this folder (phase 2) |
| New traces, intent layer, per-call log, prompts, raw model outputs, agent cache | `<bci-data>/derived/2026-12-24-firewall-budget-fix/` only |
| `results/summary.json`, `results/run.log`, `results/operating_points.json` | this folder; counts, rates, CIs, p-values, hashes, check flags. No person ID, virtual-subject key, ref, score, posterior or prompt (harness 1.6). A privacy check fails the run otherwise. |
| Results page | one page for clean and drift, with the box of section 1 |

## 15. Not changed after the freeze

The arms, the E2 rules, the agent prompt, the operating-point rules, α_alt, the confirm models, the cost model, the metrics, the hypotheses, the margins, the Holm family, the CI method, the sensitivities and the seeds are fixed here. A change needs a dated amendment in `freeze.json` **before any arm runs**. Hashes of phase-2 outputs (traces, intent layer, operating points) are records, not amendments. Fixes found after results go to `post_results_corrections` with the diff and the effect, as in the main replay.
