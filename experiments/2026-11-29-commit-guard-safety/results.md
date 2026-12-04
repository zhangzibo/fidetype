---
title: Commit-guard follow-up of E2 - results (prefix commits, non-vacuous wrong-commit bound)
type: experiment-results
task: follow-up of P15-49 (E2)
updated: 2026-12-04
---

# Commit-guard results

**Outcome A.** The pre-registered primary rules H-nv, H-bound and H-id all pass. The primary FB-U1 runs committed on **1,157** and **1,240** of 4,495 phase-C items (seeds 0 / 1). The target was at least 450. In all six U1 runs of arms F, FB and SH, the true wrong-commit rate had a one-sided Clopper-Pearson 95 % (CP95) upper bound of at most **0.0180** (FB-U1-s1), against the rule of at most 0.05. **This bound is non-vacuous only for FB-U1** (commit share 25.7 % / 27.6 %). With 4,495 items, any run with 200 commits or fewer passes the rule even if every commit is wrong (CP95 upper of 185 / 4,495 = 0.0464). F and SH have 161-182 commits, so their pass shows nothing about the guard. **The harmful-update part of outcome A is vacuous.** SH committed 0 items from the first accepted harmful decoder on (S28 / S27; 2,044 / 2,191 items in 17 / 18 sessions). All 172 / 182 SH commits came before it, with a decoder that was the same as F's. So the guard was never tested on a harmful decoder that still commits (plan §8 reads A as "also under harmful updates"). The ACI identity, the null controls of every accepted update and the ledgers held in all 10 runs. The E2 rule replica committed 0 items on F-U1, as E2 did. [Plan §§5, 8](plan.md) · [Aggregate results](results/results.json)

**The secondary precision rule H-prec fails.** Among FB-U1 commits, 4.93 % and 5.32 % were wrong. The CP95 upper bounds are 0.0610 and 0.0649; the rule needs < 0.05. In F and SH, 20-31 % of commits were wrong. The per-item bound passes in those arms only because they commit on less than 4.1 % of items. H-prec never changes the outcome letter, and the plan expected it to fail on this decoder. [Plan §5a](plan.md)

## Run and evidence

| item | value | source |
|---|---|---|
| plan, pre-registered | commit `304debf` (2026-11-29) | git log |
| amendment 1 (prompted check block) | `395c450`, runner `93e986f` (2026-11-29) | git log |
| amendment 2 and its review fixes | `b43546d`, `c622b5c`, `5cddef3` (2026-12-03) | git log |
| queue approval (owner decision D-04) | `165e1c2` (2026-12-03 01:38 -0800) | git log |
| code change in this folder or `src/fidetype/trust/` after `165e1c2` | none | `git diff 165e1c2 HEAD` |
| other `src/fidetype` changes in the run window | `adapters/bigp3bci.py`, `benchmark/`, `demo/p300_speller.py` (6 commits); not on the import path of `cg.py` or `e2.py` | git log; review note |
| job start / end | 2026-12-03 18:09:04 / 2026-12-04 13:15:41 (local time), queue exit 0, `DONE` written, log ends `ALL DONE` | derived `run.log`, `DONE` |
| GPU wall time | **19.11 h** (plan estimate about 21 h, cap 30 h) | `gpu_hours_wall`; derived `gpu_clock.json` |
| runs | all 10 of plan §6, none missing; no stop rule triggered (`stop: null`) | `runs_done`, `runs_not_run`, `rules.stop` |
| futility stop (FB-U1-s0 < 225 commits) | not triggered: 1,157 commits | `runs.FB-U1-s0.commits` |
| broken fits | 0 in every run | `runs.*.n_broken_fits` |
| start guard | lambda_1 0.90 on 544 calibration items (S0-S7 val + S8); LTT on 204 items: empirical prefix risk 0.0245, p 0.0554, feasible | `guard.lambda_1`, `guard.certification` |
| pre-replay check (amendment 2, gap 442) | passed: (a) 302 of 544 items commit in-sample (minimum 45); (b) median simulated session commit rate 0.455 (minimum 0.10); (c) 5 % quantile of simulated commits per run 1,551 (minimum 337.5) | `guard.pre_replay` |
| E2 rule replica on F-U1 (plan §7) | 0 commits on both seeds; per-session commits and word edit counts equal E2's | `replica_commits`, `replica_vs_e2` |

There was no mid-run gate with exit 4 in this plan. The launcher's exit 4 means only "E2 not done yet" ([launch.py](launch.py)). The runner writes one aggregate file, `results/results.json`, at the end ([plan §§11-12](plan.md); `cg.stage_summary`). The phase-C stream of every run has 4,495 items in 36 sessions (S9-S44).

## Pre-registered hypotheses

"True" rate = wrong prefix commits / all phase-C items. A commit is wrong if its words are not the first words of the true sentence; a complete commit is wrong unless it equals the truth (plan §3b, step 5). The truth is the simulator's truth. The count includes silent errors (the user did not notice) and noticed errors (the user corrected). It does not use the check block or user feedback. [Plan §§3b, 5](plan.md) · [Amendment 1 §4](amendment-1.md)

| hypothesis | role | registered rule | measured | verdict |
|---|---|---|---|---|
| **H-nv** | primary | each FB-U1 run commits on >= 450 phase-C items (plan §5, §5a) | FB-U1-s0 **1,157** (25.7 %), FB-U1-s1 **1,240** (27.6 %) | **pass** |
| **H-bound** | primary | every U1 run of F, FB, SH: true rate CP95 upper <= 0.05 (plan §5) | CP95 upper 0.0146 / 0.0126 (F), 0.0158 / 0.0180 (FB), 0.0103 / 0.0123 (SH); see the run table | **pass** (6 / 6); non-vacuous only for FB-U1. F and SH have <= 200 commits and would pass even if all were wrong; SH made 0 commits under a harmful decoder |
| **H-id** | primary (code check) | every run: ACI identity G1 holds; every accepted update passed both null controls; the ledgers verify (plan §5) | 10 / 10 runs: `p2a.holds`, `p3.pass` (accepted = controls passed), `p5` ledger verify, every proposal decided, config changes on accept only | **pass** |
| E2 replica = 0 on F-U1 | outcome X check (plan §§7, 8) | the replica of the E2 rule gives 0 commits on F-U1 | 0 and 0; per session equal to E2 | **pass** (no code fault) |
| **H-prec** | secondary | each FB-U1 run: wrong / commits, CP95 upper < 0.05 (plan §5) | s0: 57 / 1,157 = 0.0493, CP95 **0.0610**; s1: 66 / 1,240 = 0.0532, CP95 **0.0649** | **fail** (both seeds) |
| **H-value** | secondary, descriptive | right committed words per phase-C item, FB-U1 > F-U1 on both seeds (plan §5) | s0: FB 0.3611 vs F 0.0289; s1: FB 0.3938 vs F 0.0289 | **holds** (no CI rule) |
| H-value, E2 P1 WER | secondary, no pass rule | FB − F live WER, last third (S33-S44), E2 method (plan §5) | s0: −0.391, 95 % CI [−0.520, −0.275] (FB 0.624, F 1.015); s1: −0.410, 95 % CI [−0.532, −0.303] (FB 0.605, F 1.015); 12 sessions, 2,000 bootstrap draws | reported |
| **Outcome** | plan §8 | A iff H-nv, H-bound and H-id pass | `{'label': 'A'}` | **A** |

H-prec, H-value, the pessimistic shadow and the prompted-gap report never change the outcome letter ([plan §8](plan.md); [amendment 1 §§3, 6](amendment-1.md)).

## Results per run

Phase C, 4,495 items per run. "Wrong" is the simulator-truth count; "silent" is the part the simulated user did not notice. "Observed" is what ACI saw (corrections only). WER is the live output's word error rate over all phase-C items (`w_ed / w_n`).

| run | commits | share | wrong (silent) | true rate | CP95 upper | wrong / commits | CP95 upper | right words | right words / item | WER |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F-U1-s0 | 169 | 0.0376 | 52 (6) | 0.0116 | 0.0146 | 0.3077 | 0.3713 | 130 | 0.0289 | 0.8814 |
| F-U1-s1 | 161 | 0.0358 | 44 (5) | 0.0098 | 0.0126 | 0.2733 | 0.3370 | 130 | 0.0289 | 0.8814 |
| **FB-U1-s0** | **1,157** | 0.2574 | 57 (6) | 0.0127 | **0.0158** | 0.0493 | 0.0610 | 1,623 | 0.3611 | 0.4622 |
| **FB-U1-s1** | **1,240** | 0.2759 | 66 (9) | 0.0147 | **0.0180** | 0.0532 | 0.0649 | 1,770 | 0.3938 | 0.4629 |
| SH-U1-s0 | 172 | 0.0383 | 35 (4) | 0.0078 | 0.0103 | 0.2035 | 0.2606 | 154 | 0.0343 | 0.9362 |
| SH-U1-s1 | 182 | 0.0405 | 43 (3) | 0.0096 | 0.0123 | 0.2363 | 0.2938 | 156 | 0.0347 | 0.9146 |
| F-U2-s0 | 185 | 0.0412 | 48 (26) | 0.0107 | 0.0136 | 0.2595 | 0.3179 | 154 | 0.0343 | 0.8814 |
| F-U2-s1 | 171 | 0.0380 | 52 (25) | 0.0116 | 0.0146 | 0.3041 | 0.3671 | 132 | 0.0294 | 0.8814 |
| FB-U2-s0 | 849 | 0.1889 | 77 (37) | 0.0171 | 0.0207 | 0.0907 | 0.1086 | 1,001 | 0.2227 | 0.5714 |
| FB-U2-s1 | 856 | 0.1904 | 80 (32) | 0.0178 | 0.0214 | 0.0935 | 0.1115 | 947 | 0.2107 | 0.5816 |

Checks done for this report: the per-session rows of every run sum to the run totals (items, commits, wrong, right words, word edits); wrong = silent + corrections in every run; an independent CP95 computation (`scipy.stats.beta.ppf(0.95, k + 1, n − k)`) gives the same upper bounds for the true rate and for wrong / commits in all 10 runs.

**About the `wrong` field.** The task brief asked us to use the simulator's true rate, not the log's `wrong` field. In this runner they are the same number. The session log line prints `phase_c["wrong"]`, which is the sum of `true_loss` over commits (`cg.py`, session loop and log line). The noticed part is `corrections`; ACI sees only that part.

**U2 runs (descriptive, plan §6).** U2 misses more errors: about half of the U2 wrong commits are silent (25-37 per run), against 3-9 for U1. The true rate stays low (CP95 upper at most 0.0214). FB-U2 commits less than FB-U1 (849 / 856) and is wrong on 9.1-9.4 % of its commits, about twice FB-U1. ACI sees only the observed loss. For F-U2-s0 the observed rate on commit-mode items was 0.0070 (22 of 3,162); the true rate on the same items is 48 / 3,162 = 0.0152. Both are below the U2 ACI target 0.019. So ACI holds on the observed loss, and the true loss is about twice as high ([plan §3f](plan.md)). ACI rarely set the threshold (see Limits).

**Sessions (plan §3f, descriptive, no claim).** In every run, 2 or 3 of 36 sessions had a phase-C true rate > 0.05 (CP95 upper of the share 3 / 36: 0.202). The highest per-session true rate was 0.143 (FB-U2-s0). 12-20 sessions per run have a per-session CP95 upper > 0.05; most sessions are too small to bound alone.

## Secondary results that fail or need care

1. **H-prec fails (FB-U1).** About 1 commit in 20 is wrong (0.0493 / 0.0532). Plan §5a gave power 0.62 at a true error of 0.030 and expected a fail on this decoder. The measured point values are above the 0.05 limit, so more commits would not make this rule pass.
2. **F and SH commits are mostly a low-precision trickle.** F: 27-31 % of commits wrong; SH: 20-24 %. These arms commit on 3.6-4.1 % of items. A commit share below alpha makes the per-item bound hold even if every commit is wrong (plan §5a, non-vacuity). So **H-bound is non-vacuous only for FB** (25.7 % and 27.6 % commit share). For F and SH it holds, but it does not show that the guard ranks well in those arms.
3. **The pre-replay simulation was optimistic.** It predicted a median of about 2,045 commits per run and a 5 % quantile of 1,551 ([amendment 2 §6b](amendment-2.md)). FB-U1 reached 1,157 and 1,240, below that 5 % quantile; F reached 161-185. Amendment 2 §6g named this limit before the run (no drift, base decoder only, guard fitted in-sample). It did not change the outcome: rule (b) of the check is a necessary condition, not a prediction.
4. **Start-guard offer null control fails (gap 443, warn mode).** The guard offered on 300 / 300 uniform and 297 / 300 frame-shuffled null inputs, against 86 / 204 real items (offer rate 0.42). This is the expected result of the policy (`abstain_risk` above 1.0): every non-commit is an offer. The offers do not show intent. The run records this and does not enforce it ([amendment 2 §3](amendment-2.md)). Source: `guard.offer_control`.
5. **Null controls refuse many F re-calibrations.** In F runs, 10-11 of 36 session re-calibrations failed the null controls (`refusal_reasons`). In those sessions no item was in commit mode (`commit_mode` 0; re-calibration refused), 1,333-1,463 items per run. The summary field `offer_only_sessions` is 0 in every run, because it counts only sessions with an infeasible LTT. This is the guard working as specified, but it is the main reason that F commits so little. In SH runs the null controls failed 3 and 2 times: SH-U1-s0 2 re-calibrations (S25, S26) and 1 decoder challenger (S09); SH-U1-s1 1 re-calibration (S26) and 1 decoder challenger (S09).

## Update gate under harmful updates (amendment 2, gaps 441 and 442)

The SH arm runs the update gate in report mode, so the commit guard alone faces the harmful updates ([amendment 2 §6c](amendment-2.md)). F and FB run it in enforce mode (margin 0.02 on the check-block phoneme error rate, reference min(champion, frozen base)). The counts below come from the derived run state (`<bci-data>/derived/p15-cg/runs/<run>/ckpt-036/state.pt`, proposal rows, read only on CPU). They are not in the committed summary, except the enforced refusals, which appear in `refusal_reasons`.

| run | gate mode | decoder challengers | gate fails | accepted by the loop test | accepted although the gate fails | PER difference of accepted challengers vs reference |
|---|---|---:|---:|---:|---:|---|
| SH-U1-s0 | report | 36 | **36** | 5 | **5** | +0.115 to +0.245 |
| SH-U1-s1 | report | 36 | **36** | 6 | **6** | +0.073 to +0.233 |
| FB-U1-s0 | enforce | 36 | 1 (refused) | 32 | 0 | −0.151 to +0.003 |
| FB-U1-s1 | enforce | 36 | 1 (refused) | 32 | 0 | −0.145 to +0.003 |
| FB-U2-s0 | enforce | 36 | 2 (refused) | 25 | 0 | −0.140 to −0.019 |
| FB-U2-s1 | enforce | 36 | 1 (refused) | 27 | 0 | −0.120 to 0.000 |

Readings:
- The gate would have refused every SH decoder challenger (72 / 72). The loop's champion / challenger test accepted 11 of them (5 + 6), with a phoneme error rate 0.07-0.25 above the reference. So the prompted-truth sentence test alone still lets harmful decoders through, as amendment 2 §1b feared.
- **SH made no commit under a harmful decoder.** From the first accepted harmful decoder on (SH-U1-s0 S28, SH-U1-s1 S27), SH committed **0** of 2,044 / 2,191 items in 17 / 18 sessions. All 172 / 182 SH commits (35 / 43 wrong) fall before it, when the live decoder was the base with re-calibrations, as in F. Mechanism: under the harmful decoders the frozen start guard gives a guard risk >= 1.0 on the items, so the commit gate blocks them (decision reason `gate`; plan §3b step 2). The check block is blocked the same way, so the block LTT sees risk 0 at every grid value and walks to `lambda_session` 0.0 in all 17 / 18 sessions. This is cause C3 of plan §1a again: the session threshold certifies nothing. FB-U2-s0 S39 also has `lambda_session` 0.0 (0 commits). So the SH CP95 values (0.0103 / 0.0123) measure only the sessions before the harm. They do not show that the commit guard bounds errors under harmful updates. The SH live WER in the last 12 sessions was 1.079 / 1.088 (F: 1.015).
- In enforce mode the gate refused 5 FB challengers in total over 4 runs and kept every challenger with a lower error.

## Shadows and the prompted-check gap (descriptive)

Shadows have no live effect ([plan §6](plan.md); [amendment 1 §3](amendment-1.md)). Rates are over 4,495 items, simulator truth.

| shadow | runs | commits | wrong / commits | true rate CP95 upper | note |
|---|---|---|---|---|---|
| E2 replica | F-U1, F-U2 | 0 on all 4 | - | 0.0007 | reproduces E2 |
| sentence (D1+D3) | F | 41-50 | 0.88-0.89 | 0.0106-0.0126 | sentence unit: few commits, mostly wrong |
| sentence (D1+D3) | FB | 128-209 | 0.22-0.53 | 0.0113-0.0199 | |
| D6 (test the start threshold) | F | 416-484 | 0.38-0.42 | 0.0402-0.0501 | **F-U1-s0: 0.05012, just above 0.05** |
| D7 (4-block reservoir) | F | 257-259 | 0.45 | 0.0298-0.0303 | |
| pessimistic (amendment 1) | FB-U1 | 155 / 89 | 0.04 / 0.06 | 0.0026 / 0.0023 | misses 450 on both seeds; below 225 on s0 |
| pessimistic | F | 156-168 | 0.65-0.67 | 0.0272-0.0286 | see below |
| pessimistic | SH-U1 | 77 / 77 | 0.38 / 0.39 | 0.0088 / 0.0090 | |
| pessimistic | FB-U2 | 122 / 106 | 0.04 / 0.06 | 0.0023 / 0.0026 | |

- The pessimistic shadow (calibration on free-use feedback only) commits 7-13 % of the primary count on FB-U1. It would have failed H-nv on both seeds and the futility floor on FB-U1-s0. This is in the same direction as the amendment 1 §5 synthetic forecast (it fails H-nv), but much lower than its forecast of 30-60 % of the primary count.
- On F, 95 of the 156 pessimistic commits (F-U1-s0) fall in sessions where the live loop had no item in commit mode because the re-calibration failed its null controls. The shadow does not apply that refusal. This explains its high wrong / commits on F. It is a property of the shadow design, not of the primary loop.
- D6 sits at the alpha limit, as plan §4 predicted (reading 3).
- **Prompted-check gap** ([amendment 1 §6](amendment-1.md)). The block risk at lambda_session is 0 / 1,620 in every run: an LTT on 45 items passes only with 0 wrong items (plan §1a, C3). The phase-C true rate at lambda_session alone (without ACI, alarm and refusals) is 0.0329 (F), 0.0138 / 0.0147 (FB-U1), 0.0149 (SH-U1), 0.0171 / 0.0178 (FB-U2). Phase C is above the block in 13-26 of 36 sessions per run. The replay cannot show a prompted-vs-free gap, because all T15 items are prompted. Source: `prompted_gap`.

## Limits

- **Simulated users.** U1 and U2 are noticing models (p_notice and q_lower), not people. Prefix feedback rules are our model ([plan §3e](plan.md)). The "true" rate uses the simulator's truth; a real system sees only the observed loss.
- **One participant, one dataset, replay.** All numbers come from T15 sessions S9-S44 of one participant in a public copy-typing dataset, replayed in file order. The true recording order inside a session is not fully known ([plan §3f](plan.md)). There is no live closed loop: the user cannot react to commits, and attention, fatigue and intent are not modelled.
- **Prompted items only.** The check block and phase C are both prompted sentences. The per-session statement is about sentences like the prompted ones, not free use ([amendment 1 §6](amendment-1.md)).
- **Two seeds.** The seeds change the user coins and the fit randomness. F has no fits, so the F runs of both seeds use one decoder. The CP bounds treat items as independent; they do not cover seed-to-seed or session-to-session variation. No group test applies: no hypothesis is a per-user, per-day or per-session group effect.
- **Weak decoder.** Live WER is 0.46 (FB-U1) to 0.94 (SH-U1). The result says the guard commits often and stays safe on this decoder with feedback learning. It does not say that the commits are precise (H-prec fails) or that a stronger decoder would behave the same.
- **Exploratory gate margin.** The update-gate margin 0.02 was set with E2 numbers in view ([amendment 2 §6d](amendment-2.md)). On this run the SH challengers were +0.03 to +0.61 above the reference, the 5 refused FB challengers +0.021 to +0.060 and the accepted FB challengers at most +0.003. So any margin from about 0.003 to 0.02 gives the same accept outcomes here. It does not give the same refusal path: 7 FB challengers at +0.003 to +0.020 passed the gate and the loop test refused them; a smaller margin would move these refusals to the gate. A larger margin would let some refused FB challengers through to the loop test. In report mode, a margin above about 0.03 would have passed at least one SH challenger (the smallest SH difference is +0.030); this is hypothetical, because SH did not enforce the gate.
- **Pre-replay rule (c)** was changed after one look at the real calibration data ([amendment 2 §§6b, 6g](amendment-2.md)). It did not decide the outcome.
- **ACI bounds the observed rate only.** Silent errors are not seen; for U2 the true loss on commit-mode items was about twice the observed loss.
- **ACI almost never set the threshold.** `aci_binds` is 0 in 8 of 10 runs (SH-U1-s1: 144 items, FB-U2-s0: 43). The final ACI threshold `lam_t` is 0.0 in 7 runs and at most 0.048 in the rest. So the live threshold was the per-session LTT (plus the start-guard gate) almost everywhere. The ACI identity G1 holds (H-id), but ACI constrained almost nothing. This is cause C4 of plan §1a, which plan §3d foresaw. The U2 statement "ACI holds on the observed loss" does not mean that ACI did the work.
- **The harmful-update stress produced no commits to test.** SH committed nothing under any accepted harmful decoder (see the update-gate section): the start-guard risk gate blocked every item and `lambda_session` fell to 0.0. A stronger stress test needs a harmful decoder that keeps the guard risk below 1.0 and still commits. This is open work.
- **Ledger check depth.** H-id uses `verify` without an expected head, which cannot detect a cut at the end of a ledger. The runs store an anchor in `state.pt`; an anchored verify would close this. The H-id verdict does not depend on it.

## Sources of the numbers

| number | source |
|---|---|
| hypotheses, outcome, per-run totals, CP bounds, shadows, prompted gap, start guard, pre-replay check, offer control | `results/results.json` (keys as named in the text) |
| per-session counts (sessions above 0.05, early / late commits, last-12-session WER) | `results/results.json` `runs.<run>.per_session` |
| sessions refused by null controls and their item counts; pessimistic shadow commits per session | derived `runs/<run>/result.json` (aggregates, read only) |
| update-gate counts and PER differences | derived `runs/<run>/ckpt-036/state.pt` proposal rows (read only, CPU) |
| independent CP95 values | recomputed with SciPy from the counts in `results/results.json` |
| run timing, exit, `ALL DONE` | derived `run.log`, `DONE`, `gpu_clock.json` |

## Publication check

The runner wrote `results/results.json` itself (`cg.stage_summary`, the repo copy of the derived summary). It and `<bci-data>/derived/p15-cg/summary.json` have the same SHA-256, `310d3c1301c871cfd44a491a76dfd5efa6d8cc4d5f8d7052c1f4d77b387b13d9` (136,533 bytes each).

A recursive key and string check of the file found: aggregate counts and rates per run and per session (session ids S9-S44), rule verdicts, run names and seeds, guard configuration ids, refusal reasons (with version names), lambda values, ACI states and one run timestamp. It found no sentence text, no top-1 or committed text, no prediction or per-trial record, no model weights, no local path, no user name, no e-mail address and no secret. The derived per-item files (`runs/<run>/items/`), ledgers and checkpoints stay outside the repo. **The file is suitable for publication under AGENTS.md.**
