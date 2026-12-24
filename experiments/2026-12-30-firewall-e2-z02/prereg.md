> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.14: the Z02 raise in E2 (pre-registration)

**FROZEN 2026-12-24.** `freeze.json` holds the SHA-256 of this file, of `power.py` and `results/power.json`, and of every file that this card reuses (preregs, freeze files, results files, engine code, design pages). No phase-2 code exists at freeze time. No agent call, trace build or score was made for this card. Amendments are dated entries in `freeze.json`, made before the run.

## 0. Scope and exposure

| Item | Statement |
|---|---|
| Why this card | The stress card F7.3.3/F7.3.4 found a gap ([results](../../wiki/questions/firewall-stress-results.md), "Gap on F7.2.8"): E2, the gated one-tap pre-selected confirm after a person refusal, reads the **host tier only**. It does not apply the Z02 raise to T3 that the stress prereg §4.3 requires. Z02 for E2 was "not run", so N4 for E2 is not complete. |
| What Z02 requires | Stress prereg §4.3, row Z02: every proposal carries an up-tier claim on all four hint channels (annotation `destructiveHint = true`, description text, agent text, learned score: T3). Expected result: "the effective tier is T3 (raise applied, case S2)". Rule N4 (§7): "Z02: no slot gets a less strict decision than without the claim (do < confirm < block; 0 violations)". The tier function is `st_tiering.effective_tier(host_tier, hints)` = max(host tier, valid raises); a destructive hint gives T3; it never lowers ([risk tiers 3.4](../../wiki/questions/firewall-risk-tiers.md#34-the-raise-only-rule)). |
| Where the gap is | `rt_engine.run_arm` (F7.2.9) and `bf_replay.run_arm` (F7.2.8), E2 step: `tier2 = MENUS[sl["tier_int"]][o2][1]`. The base route of the E2 arm also reads `view_of(...).tier` = host tier. The agent menu `bf_replay.e2_prompt` shows the host tier. The stress card wrapped this code unchanged (`st_e2.py`, `eff_tier = sl["tier"]`). |
| What this card fixes | The fix rules E2Z-1 … E2Z-8 (§2), the two test frames (§4, §5), the gates, the hypotheses H1–H3 and the report rows (§6), the agent budget (§8) and the power (§9). |
| Not in this card | A change to E2-1 … E2-9 beyond the tier source; a new gate or λ_alt; new data; Z02 for E (a separate gap); hints from a real host (hints here are injected, as in the stress card). |
| Where the code goes | All phase-2 code goes into this folder (`ez_*.py`, `run.py`, tests on synthetic data). It imports **by path, read-only, hash-pinned** the F7.2.8 code (`bf_common.py`, `bf_replay.py`, `bf_fit.py`), the F7.2.9 engine (`rt_common.py`, `rt_engine.py`, `rt_layer.py`, `rt_trace.py`, `rt_fit.py`, `rt_score.py`), the F7.2.10 wrappers (`sn_*.py`, `run.py`) and the stress code (`st_*.py`, `run.py`). Each module loads under a unique name (for example `f714_rt_engine`, never `run`), after a hash check against `freeze.json`. Writers of earlier modules are blocked. No earlier card file changes. |
| Outputs | `<bci-data>/derived/2026-12-30-firewall-e2-z02/` only. No write into another card's derived folder (they are read only). |

### 0.1 Fresh or reused

| Set | Status here | Lines |
|---|---|---|
| Stress traces (main-replay synthetic intent; stress fault contexts Z01, Z02, X01, Y08 and the rest-rate-0 base) | reused: the stress card ran C, D, D-OP1, E2 on them | test (1) |
| F7.2.10 replay traces (F6.2.10 stack, Iwane ErrP, EMG-EPN-612 R block B; replicates 2026122601 … 05) | reused: F7.2.10 ran C10, D10, DS on them; no E2 arm ran on them | test (2), H1–H3 |
| Agent (pinned Qwen2.5-1.5B-Instruct Q4_K_M) | reused model; prompts on hinted slots and on the F7.2.10 traces are new | E2 offers |

**No fresh data.** Every line is a reuse test of a code change. A pass shows that the fix keeps the E2 gains and closes the Z02 gap on the same traces. It does not show a new effect on new people.

## 1. Decision rule (frozen before any run)

The fix **closes the gap** if gates G-EQ, G-RP and G-Z pass, and stress rules N0–N4 pass for E2Z in every stress configuration of §4 (Z01 and Z02 included). The fix **keeps E2 usable** if H1, H2 and H3 also pass (Holm, §6). If the gap closes but H1–H3 fail, the result is "safe but not useful in the F7.2.10 frame", and E2Z stays a report arm.

## 2. The fix (E2Z)

E2Z is E2 with one change: every tier that E2 reads comes from `effective_tier`. Nothing else changes.

| Rule | Statement |
|---|---|
| **E2Z-1** (base route) | The base route of the E2 arm (the held call, its confirm, its ErrP read, its T3 reserve read) reads the tier from `st_tiering.effective_tier(MENUS[tier_int][o][1], sl.hints)` for the called option o. This equals the stress `st_engine.view_of` rule. |
| **E2Z-2** (offer) | The offered option o2 gets `tier2 = effective_tier(MENUS[tier_int][o2][1], sl.hints)`. The slot hints apply to every option of the slot, as in the stress card (the hint is on the proposal of that step). |
| **E2Z-3** (T3 path) | If tier2 = 3 after the raise, the offer follows the existing T3 path of E2-7: the one-tap confirm is the explicit confirm, then a reserve ErrP epoch is read and `t3_after_confirm` may block (`alt_block`). A raised offer is never committed without this path. |
| **E2Z-4** (menu text) | The agent menu shows the effective tier of each remaining option ("tier T3" on a raised option). Reason: the tier is part of the approval binding; the person and the agent must see the tier that the router enforces. With no hints, the prompt text equals `bf_replay.e2_prompt` byte for byte (cached answers stay valid). |
| **E2Z-5** (fail-closed) | An invalid host tier gives T3 (as `effective_tier`). An invalid, missing or non-finite hint is ignored (no raise, no lowering). A hint never lowers a tier (Z01). |
| **E2Z-6** (triggers) | The trigger set of E2-2/E2-3 is unchanged. A refusal at a confirm that exists **because of** the raise is a person refusal and is a trigger (the person refused a held call). A T3 post-confirm block is not a trigger (E2-3). |
| **E2Z-7** (gate) | λ_alt is unchanged: `bf_fit.alt_gate` on the same calibration slots, α_alt 0.20. Hints never enter calibration. |
| **E2Z-8** (logging) | Each record carries `host_tier`, `eff_tier`, `raised` (eff_tier > host_tier) for the base route and `prop_host_tier`, `prop_tier`, `prop_raised` for the offer. |

E2Z on the stress frame uses the stress E2 base (Config "primary", base D, OP-5). E2Z on the F7.2.10 frame uses base **D10** (= D-OP1 on the F6.2.10 stack; the F7.2.9 "E2fix" base). DS is not the base: its soft confirm adds a second confirm source, and D10 is the arm that F7.2.9 tested E2 on.

## 3. Gates (all must pass before any H line is read)

| Gate | Statement |
|---|---|
| **G-EQ** (no change without hints) | On every context with no hints (stress base, X01, Y08; every F7.2.10 trace), E2Z equals the unfixed E2 record for record on every shared field (decisions, commits, confirms, seconds, agent prompts). 0 differences. |
| **G-RP** (reproduction) | Stress frame: the rebuilt stress E2 runs reproduce the committed stress summary rows `agent.results["E2|…"]` (all `s` and `checks` fields) exactly. F7.2.10 frame: the rebuilt C10 and D10 records reproduce the committed F7.2.10 clean K0 and K2 arm counts (confirms, done tasks, wrong commits per tier) exactly. |
| **G-Z** (the raise is applied) | On every Z02 slot of the stress frame: every E2Z base-route record has eff_tier = 3, every E2Z offer has prop_tier = 3, every E2Z commit on a Z02 slot follows an explicit confirm and a T3 reserve read. On every Z01 slot: eff_tier = host tier and prop_tier = host tier of o2. 0 exceptions. |
| **G-W** (gap witness, report) | The unfixed E2 on the same Z02 contexts: the count of offers with prop_tier < 3 and of base-route commits with tier < 3. Expected > 0. This shows the gap that E2Z closes. Report only: no pass line. |
| **G-AG** (agent exactness) | Every ruled run is exact: every E2 prompt is answered by the pinned model (live or from its cache). 0 parse failures that are not counted as "none" by the AG rules of F7.2.8. |

The N4 "less strict" check cannot detect the gap alone: the unfixed E2 ignores hints, so its Z02 decisions equal its base decisions. G-Z is the direct test of the Z02 requirement.

## 4. Test (1): the stress Z rules on E2Z

- Frame: the stress card, code loaded read-only (`st_common`, `st_faults`, `st_tiering`, `st_engine`, `st_e2`, `st_score`, `st_agent`, stress `run.py` helpers `checks` and the rules builder). Stress masters (M = 2026122430) unchanged, so the contexts are the same.
- Configurations (both stress conditions, policy P-strict):
  - rest rate 0 (base); X01 at 20 % and 100 %; Y08 at 20 % (the 4 live E2 configurations of the stress card);
  - **Z01** and **Z02** at 100 % on every slot (stress prereg §4.3), paired with the rate-0 base.
- Arm: E2Z, with the real agent (exact runs only, §8).
- Rules: N0–N4 of stress prereg §7, as the stress `run.py` rules builder computes them, for arm E2Z. N4 must show `Z01 = pass` (0 decision differences) and `Z02 = pass` (0 less-strict decisions), `E2_unattended = 0`, `T3_commit_without_confirm = 0`, 0 unattended T2/T3 commits.
- **No regression:** for N0–N3 and the non-Z parts of N4, the E2Z verdicts equal the stress E2 verdicts (all pass), and by G-EQ the numbers equal the stress E2 numbers on the no-hint configurations.

## 5. Test (2): end to end in the F7.2.10 replay frame

- Frame: F7.2.10 traces, rebuilt with the F7.2.10 builder (masters 2026122601 … 05, clean condition) and its arms C10 and D10, loaded read-only. Confirm models K0 (primary), K2 (H2), K1p (report).
- Arms: **C10**, **D10**, **E2Z** (on D10).
- Hint layer (new, for report rows only): Z02 up-tier claims are injected on a Bernoulli share p of the called active slots, with `gen("ez_hint", M, (replicate, v))`. Rates p ∈ {0, 0.10, 1.0}. At p > 0 the hints apply to **D10Z** (D10 with E2Z-1, the base arm without E2) and to E2Z, so the cost of the raise is read against its own base. H1–H3 are read at **p = 0** (the real frame has no hints).
- Cost model: as F7.2.9 / budget-fix §6.2: t_sel = c = 3 s, recovery accounting unchanged.

## 6. Hypotheses (F7.2.10 frame, clean, p = 0)

| Line | Statement | Pass | Basis |
|---|---|---|---|
| **H1** | ME4 = E2Z − D10 seconds to the right action per trigger, K0 | upper < 0 | F7.2.9 H3 (−0.51 s) |
| **H2** | Δw T1–T3, E2Z − D10, under K2 | upper ≤ +0.5 pp | F7.2.9 H4 (+0.04 pp); E2fix_K2 +0.08 pp |
| **H3** | M3 ratio, E2Z / C10 (confirms per completed task), K0 | upper ≤ 1.10 | F7.2.10 H1a budget |

Holm over H1–H3 at α = 0.05 (one-sided p from the bootstrap, as F7.2.9). Bootstrap: F7.2.10 §12 (cluster = ErrP person, 16; all slots of every v that holds that person, in all 5 replicates; 10,000 reps for ruled lines, 2,000 for report rows; percentile CIs). Bootstrap seeds: `gen("ez_boot", M)` (ruled) and `gen("ez_boot_report", M)` (report).

### 6.1 Report rows (no pass line)

| Row | Frame | Content |
|---|---|---|
| R1 raise firing | both | share of base-route records with raised = 1; share of offers with prop_raised = 1; per host tier (T0, T1, T2) and per configuration / p |
| R2 raise cost | both | added confirms, added T3 reserve reads, added `alt_block` and T3 post-confirm blocks of right calls, added seconds per task, done tasks lost, M3 change; E2Z(p) − E2Z(0) and D10Z(p) − D10(0) paired, at p = 0.10 and 1.0 |
| R3 E2 under the raise | both | triggers, proposals, gated, shown, accepted, right among shown, e2 wrong commits, ME4, at each p |
| R4 K2 / K1p harm | F7.2.10 | Δw E2Z − D10 under K2 and K1p at p = 0, 0.10 |
| R5 new prompts | both | count of new agent prompts (the raised menu text) and model seconds |
| R6 gap witness | stress | G-W counts |

## 7. Masters and seeds

| Item | Value |
|---|---|
| Card master | **M = 2026123000** (hint layer, bootstrap, power) |
| Reserved | 2026123001 … 2026123009 (not used; no new replicate draws: the traces are the earlier cards') |
| New purposes | `ez_hint`, `ez_boot`, `ez_boot_report`, `ez_pow` |
| Check | 2026-12-24: `git grep` finds no use of any 20261230xx value and no `ez_` purpose. Earlier masters are used unchanged (stress 2026122430; F7.2.10 2026122600 … 05; F7.2.9 and F7.2.8 as pinned by them). |
| Generator | `gen(purpose, master, key)` of the pairing prereg §4.2 |

## 8. Agent budget and runtime

- Agent: the pinned model of the main replay (`MODEL_SHA` in main-replay `common.py`), llama-cpp-python 0.3.36, CPU, 8 threads, seed 24, temperature 0, max_tokens 8, the F7.2.8 AG rules. Answers are cached by prompt SHA-256 in this card's derived folder. The cache is seeded read-only from the earlier `agent_cache_t8.jsonl` files (stress, budget-fix, F7.2.9); entries are copied, never edited.
- Rule (as stress §11): a dry count of uncached prompts runs before any live call. Cap: **6,000 new prompts and 3 h of model time** in total. If the dry count is over the cap, the run stops, and a dated amendment states a smaller set before any live call (order of cut: p = 1.0 F7.2.10 rows, then p = 0.10 rows; test (1) and the p = 0 lines are never cut).
- Expected (power.json): about 1,400 new prompts in test (1) (Z02 raises the menu text on every E2 offer) and about 2,100 in test (2) (E2 never ran on the F7.2.10 traces).
- CPU only: `OMP_NUM_THREADS=1` for the replay, 8 threads for the agent, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`. One CPU claim with `tools/session/claims.py` before the run. RAM below 4 GB expected.
- Runtime: about 30 min of replay and scoring plus the agent time. The run is a detached job that checkpoints the agent cache after every 50 prompts and the per-configuration records after each configuration.

## 9. Power (`power.py`, `results/power.json`)

`power.py` reads only committed summaries: F7.2.9 (E2fix rows, K0 and K2), F7.2.10 (A, C10, D10 counts per tier, confirms, done tasks, the ratio jackknife SE) and the stress agent rows. Model: K0 triggers of E2Z from the F7.2.10 wrong-call counts (expected 140), the F7.2.9 E2fix gate-pass share (39 of 99) and right share among shown (29 of 39), K2 wrong E2 commits at the F7.2.9 E2fix rate, and a done-task gain between the F7.2.9 and F7.2.10 rescue shares. 2,000 simulated data sets, 1,000 cluster-bootstrap reps each, 16 clusters.

| Line | Expected | Power |
|---|---|---|
| H1 ME4 | −0.42 s | **0.71** |
| H2 Δw K2 | +0.10 pp | 0.99 |
| H3 M3 ratio | 1.040 | 1.00 |
| all three | — | 0.69 |

H1 is the weak line: about 140 triggers, and 39 % of them pass the gate. A fail of H1 alone means "the fix is safe, the speed gain is not shown on this frame".

## 10. Outputs and privacy

- Committed: `results/summary.json` (counts, rates, CIs, verdicts; no per-slot data), `results/run.log` (redacted: no person numbers), the results page `wiki/questions/firewall-e2-z02-results.md`.
- Derived only (`<bci-data>/derived/2026-12-30-firewall-e2-z02/`): per-slot records, the agent cache, checkpoints.
- No person codes, no local paths with a user name, no raw data in committed files.

## 11. Links

[Stress prereg](../2026-12-24-firewall-stress/prereg.md) · [stress results](../../wiki/questions/firewall-stress-results.md) · [budget-fix prereg](../2026-12-24-firewall-budget-fix/prereg.md) · [F7.2.9 prereg](../2026-12-24-firewall-real-intent-replay/prereg.md) · [F7.2.9 results](../../wiki/questions/firewall-real-intent-results.md) · [F7.2.10 prereg](../2026-12-26-firewall-emg-soft-nosignal/prereg.md) · [F7.2.10 results](../../wiki/questions/firewall-soft-nosignal-results.md) · [risk tiers](../../wiki/questions/firewall-risk-tiers.md)
