> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../../README.md).

# P19-11 T15 control runner: independent code review (2026-12-13)

- Scope: `t15_control.py`, `config-t15-control.json`, `test_t15_control.py`, `results/t15-control-runbook.md` (new and unstaged). Ground truth: `p19-11-t15-control-preregistration.md`. Supporting code: cg2 (`cg2.py`), E2 `with_day`, `mpdlib.py`, `score.py`.
- The reviewer did not edit, stage or commit any file. No full run was started. Nothing was written under `<bci-data>/derived`.

## What I checked and ran

| Check | Result |
|---|---|
| Pre-registration SHA-256 (LF bytes) vs `.sha256` sidecar | `6c149820…eba60d`. Equal. Equal to the config pin and `CONTROL` in the runner. |
| `pytest test_t15_control.py` (CPU, OMP 1, HIP/CUDA -1) | 18 passed in 3.7 s. |
| Smoke `run --smoke --out %TEMP%\…\smoke1` | Exit 0 in 2 min 23 s. 15 input hashes ok. Both branch checks ok. Reproduction on the smoke subset ok. Summary: label `null`, `smoke_label_not_a_result` C-V. No sentence text and no item id in the summary (I searched it for the id pattern `t15.YYYY.MM.DD|…`). Timing: 5.81 s per item, projected 13.7 h (cap 24 h). |
| Read-only fact check of the branch states and HX0 logs (scratch script, `torch.load` on CPU) | See the table below. |

| Fact (read only) | Seed 2 | Seed 3 |
|---|---|---|
| live / last_good | `FB-U1-s2-S25-c` / same | `FB-U1-s3-S26-c` / same |
| `live.last_sess` | 26 | 26 |
| S9-S26 check-block items (prior labels) | 810 | 810 |
| … in the feedback pool (plan section 2 count) | **329** | **296** |
| … in the champion's `trained_on` | **297** | **284** |
| … in the pool but not in `trained_on` | 32 | 12 |
| max abs(`day_W[d]` − `day_W[26]`), d = S9 … S24 | 0.178 … 0.018 | 0.148 … 0.017 |
| HX0 log rows S27-S44 (A 24 + B 45 + C per session) | 3,433, ids in store order | 3,433, ids in store order |

## Findings

### HIGH

**H1. Choice 2: the prior gate labels are decoded with the S26 day layer, not with the champion's own S9-S25 day layers.**
- Where: `t15_control.py:427-430` (`Engine.decode` = `with_day(live, live.last_sess, d)` for every session) and `t15_control.py:544` (the prior-label loop calls it). Config key `prior_day_layer_choice`.
- Plan clauses: section 4, "Gate labels (primary): the 810 S9-S26 check-block items, **decoded by the branch champion**"; section 4 gate-label caveat ("Of the 810 prior labels, 329 / 296 trained the branch champion. On these items the decoder is probably better … So the gate can open on optimistic evidence. This is a risk for T-F"); section 1, the control is "a closer match to E-O12" with "prior labelled pool + each test session's check block".
- E-O12 (P19-05 `preregistration.md` line 121, O-full) states the matching rule explicitly: "Sessions 17-24 have no trained layer: they use the input layer of session 16 (the E2 rule `with_day`). **Gate label pool items (sessions 1-16) use their own session layers.**" E2 `with_day(v, src, dst)` copies the layer of `src` over `dst` (`e2.py:288`). So the runner replaces 16 (seed 2) or 17 (seed 3) trained day layers with the S26 layer. The layers differ (max abs difference up to 0.18).
- Why it matters: the champion trained on its 297 / 284 pool items through their own day layers (nightly fit trains only the layer of the current session; other layers stay exact). With the S26 layer, the prior labels are decoded by a decoder path that never existed during training, with a backward drift of up to 17 sessions. This removes the registered "optimistic evidence" risk. It lowers the chance that the gate opens, so it tilts the result toward the predicted C-V. The prior labels are 810 of at most 1,620 gate entries, so they dominate the primary gate.
- Failure scenario: the gate stays closed on the drifted prior labels, the run gives C-V as predicted, and a reader of P19-11 takes C-V as "the rule abstains on its own person" although the registered layout (own layers, in-sample-ish evidence) could have opened the gate and produced C-F or C-Q.
- Fix: decode a prior session d ≤ 26 with the champion's own layer: `with_day(live, d, d)` (a no-op copy) or `ctx.lps(live, items)` directly; keep `with_day(live, 26, d)` for S27-S44 (that is the HX0 path; check 3 covers it). Set `prior_day_layer_choice` to this reading. Add a unit test that records the `(src, dst)` of each decode (prior: src = dst = d; test: src = 26). If the author still prefers the S26 layer, that is a change of the registered layout: it needs a dated amendment committed before the run. Note: `score.py:57` refuses any `*amend*.md` file in this folder (`require(not list(HERE.rglob("*amend*.md")) …)`), so an amendment file here would break the P19-05 scorer; the code fix avoids this.

### MEDIUM

**M1. Choice 4: secondary (s2) removes 297 / 284 items, not the registered 329 / 296.**
- Where: `t15_control.py:547` (flag = `id in trained_on`), `:559` (s2 layout), `:621-622` (both counts reported). Config key `secondary_s2_choice`.
- Plan clauses: section 4 (s2) "the primary layout with **the 329 / 296 trained items** removed"; section 2 defines 329 / 296 as the S9-S26 check-block items in the pool; section 10.3.
- The plan's own statement "329 / 296 trained the champion" is factually wrong: the pool also holds the last session(s)' check blocks that only the not-live nightly version trained on (32 / 12 items). The runner's reading is the more accurate "trained" set. But the registered number is explicit, and a reader checks against it.
- Failure scenario: the result file shows s2 with 513 / 526 prior labels while the plan says 481 / 514. The reader cannot match the registered secondary layout and suspects a bug or a post-hoc change.
- Fix: keep the registered layout as s2 (remove the pool items: 329 / 296) and add `require(pool_prior == {2: 329, 3: 296}[seed])` in the full run (a free consistency check of section 2). Report the `trained_on` removal as an extra descriptive layout (for example `s2_trained_on`) with a one-line note that the plan's "trained" count includes 32 / 12 pool items outside `trained_on`. Both are descriptive and never change a label, so no amendment is needed.

### LOW

**L1. Seed-3 checks 1-2 run only after seed 2 has finished (about 6-7 h of decodes).**
`t15_control.py:518` calls `engine.branch(seed)` per seed. Plan section 6.1: "Every SHA-256 of section 3 matches before any decode. The branch `dir_hash` … matches `branch.json`." The file hashes are checked up front (`verify_inputs`), so the outcome cannot change, but the seed-3 `dir_hash`, live name and `last_sess` checks are formally after decodes. Fix: call `engine.branch(s)` for every seed (and check 4 on all S27-S44 ids) in `run()` before `timing()`.

**L2. No check that A3 cannot act.** Plan section 4: "A3 has no other version (last-good = the branch champion)". The runner has no A3 path (correct) but does not verify the premise. It holds today (last_good = live in both seeds, see table). Fix: in `Engine.branch`, `require(state["last_good"].name == live.name, …)`.

**L3. Checkpoint pair is not atomic as a pair.** `Checkpoint.save` (`t15_control.py:489-495`) replaces `state.pkl`, then `state.json`. A kill between the two leaves a hash mismatch; resume then refuses (exit 2) and needs a manual fix. Safe (never a wrong result), but a session of work is lost and a human must act. Fix: write `state-<n>.pkl` and let `state.json` name it, or keep the previous pkl until the json is replaced.

**L4. Some faults end without a marker or summary.** `score.ScoreFault` (from `S.calibration` / `S.guard_counts`), `KeyError` or `OSError` on an HX0 log escape `run()`; the process dies with no FAULT marker and a relaunch repeats the fault. Fix: catch `S.ScoreFault` (and `OSError` on a registered read) as `ControlFault` → C-X.

**L5. Launch survival depends on breakaway.** `launch()` (`t15_control.py:766-797`) is the same pattern as the cg2 and P19-05 launchers, which worked here. If the caller's job forbids breakaway, the fallback child stays in the job and can die when the tool's job closes. Fix (runbook): after `launch`, check `breakaway=True` in `launcher.log` and that `run.log` grows after the tool call returns; if not, use the Start-Process fallback or Task Scheduler. Also `old in r.stdout` (line 778) is a substring test; compare the PID column.

**L6. Cap clock details.** `Clock` (`:204-219`) loses the time since the last save when the process is killed (undercount ≤ 1 session), and the cap is tested only at session boundaries (overshoot ≤ 1 session, about 15 min). Both are small against a 13.7 h projection and a 24 h cap. Acceptable; state it in the runbook.

**L7. Runbook cost line is stale.** The runbook says 4.9 s per item, about 11.6 h. My smoke timing (3 items) gave 5.8 s per item, 13.7 h. Still under the cap. Fix: say "about 12-14 h; see `timing.json`".

**L8. Test gaps (tests are otherwise meaningful).** The fake engine replaces only decode, views and the store; the real cg2 loop, `strict_gate`, `commit_decision`, `condition_label` and the score helpers run. Tests cover label order and floor, C-P / C-V / C-F end to end, the s1 count (phase-C labels never enter the gate), C-X on hash, missing input, reproduction (2e-3 bound on both sides, 1 % budget, id order) and check 4, resume = uninterrupted, checkpoint tamper and cap. Missing: (a) a test that pins the decoder version and day layer per session (H1 would have been caught); (b) a test that the phase-C user stream index equals cg2's `spec.lo + nA + nB + j`; (c) a test of the s2 count against the registered numbers (M1).

## The 13 `_choice` keys (the brief says 12; the config has 13)

| # | Key | Verdict | Reason |
|---|---|---|---|
| 1 | `runner_name_choice` | Acceptable | Name only. Mention it in the result section next to the plan's `p19_11_t15_control.py`. |
| 2 | `prior_day_layer_choice` | **Should change** | H1. Use own day layers for S9-S26 (E-O12 rule, plan section 4 caveat). |
| 3 | `decode_batches_choice` | Acceptable | Per-phase batches equal cg2 `Run2.session`; the smoke reproduced the HX0 log. |
| 4 | `secondary_s2_choice` | **Should change** | M1. Registered s2 = 329 / 296 (pool); report `trained_on` as an extra layout. |
| 5 | `gate_first_open_choice` | Acceptable | Matches plan section 4 (check block added before phase C) and `score.replay`. |
| 6 | `user_stream_choice` | Acceptable | Equal to cg2 `rng_user(idx)`, idx = 0 + 24 + 45 + j, d = session index. Feeds only alarms. |
| 7 | `eligibility_choice` | Acceptable | Equal to `score.score_unit` and the plan's "labelled commit" definition. |
| 8 | `reproduction_choice` | Acceptable | All 3,433 S27-S44 items vs HX0; early stop once the 1 % budget (34 items) or the 2e-3 bound is exceeded is equivalent to the end-of-run test. |
| 9 | `decoder_wer_choice` | Acceptable | Same `word_errors` on the same top-1 as the HX0 log field. |
| 10 | `timing_choice` | Acceptable | The plan gives no stop rule for the projection; the cap governs. |
| 11 | `cap_clock_choice` | Acceptable | See L6. |
| 12 | `incomplete_choice` (C-N) | Acceptable | Section 7 has no label for a capped run. C-N follows the P19-05 precedent (G-N, "N is never fail", `mpdlib.guard_label`). C-F on an observed T-F matches "any seed has label T-F". Report C-N as "no control result", never as C-V. |
| 13 | `fault_choice` | Acceptable | Internal consistency faults (decision check, loss check, ACI identity) are mapped to C-X; this reads as T-X of the condition. |

## Items the brief asked about

| Item | Finding |
|---|---|
| Label logic | `control_label` (`:177-198`) applies C-X, C-F, (C-N), C-P, C-Q, C-V in the registered order. C-P = both seeds T-P; C-Q = no T-F and at least one seed ≥ 70 commits; C-V = both < 70. Floor = 70 phase-C commits per seed. Exactly as section 7. |
| Hash checks before any decode | Yes: plan digest, 15 input hashes and the label-order check run before the engine and before the timing decode. cg2 re-checks the bytes it loads. See L1 for seed 3. |
| Reproduction vs HX0 and its stop rule | Correct (ids and order, ≥ 99 % top-1, max abs Δ s_1 ≤ 2e-3 on finite logged `mono[0]`, a lost CPU score = infinite). Stops at the first breach with C-X. |
| Test items in training data | No fit anywhere. Check 4 tests every S27-S44 id against `trained_on`. Phase-C labels never enter the gate (code and test). |
| Resume determinism | Per-item RNG, loop and Repro state are pickled per session; the resume test shows equal results. See L3. |
| Cap accounting | Active wall time summed over restarts, checked before each session; CAP marker; finished seeds kept. See L6. |
| Summary | Aggregates only; verified on the real smoke output. |
| Detached launch | Same pattern as the working cg2 / P19-05 launchers. See L5. |

## Verdict

fix first (H1: decode the S9-S26 prior labels with the champion's own day layers; M1: keep the registered 329 / 296 s2 layout).
