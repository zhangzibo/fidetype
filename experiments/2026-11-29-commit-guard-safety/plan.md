---
title: Commit-guard follow-up of E2 - a wrong-commit bound that is not vacuous (pre-registration)
type: experiment-plan
task: follow-up of P15-49 (E2); roadmap id to be given by the orchestrator
status: pre-registered (user-approved 2026-11-29), amended 2026-11-29 (amendment-1.md; section "Amendments"), not run. Amendment 2 (amendment-2.md, 2026-12-03): approved by the user, pending independent review; review fixes 2026-12-03 (amendment-2.md section 6) applied and the run switches set in config.json. Nothing is launched by this file.
updated: 2026-12-03
---

# Commit-guard follow-up of E2: make the wrong-commit bound non-vacuous (pre-registration)

**Status: pre-registered (user-approved 2026-11-29), not run.** This plan is written while E2 (P15-49) runs. It changes nothing in E2. No GPU run of this plan may start before (1) the user approves this plan (done 2026-11-29, section 0), (2) E2 writes `DONE`, and (3) the plan, the runner and its CPU tests are committed and pushed. The only numbers in this file are E2 aggregates from `run.log` (commit counts, phase-C WER, session sizes and seconds per session), a power calculation and a synthetic CPU simulation. No E2 per-item file was opened.

> **Amendment 1 (2026-11-29, before any GPU run): [amendment-1.md](amendment-1.md); summary in section "Amendments" at the end.** The 45 check-block items of section 3c are prompted copy-typing items, so their truth is always known. The pessimistic rule (unknown truth = every prefix wrong) becomes a pre-registered secondary shadow with no decision role. Targets, hypotheses, outcome letters and stop rules are unchanged. The text below is the pre-registered text; read it together with the amendment.

## 0. User decisions (2026-11-29)
The user answered the six open questions of the draft on 2026-11-29. All answers are the recommended ones. This plan is now fixed. A change needs a dated amendment before the first GPU run (section 9).

| # | question | decision |
|---|---|---|
| 1 | design | **Prefix commits** (longest confident word prefix of the top-1 text, learned monotone prefix score, `calibrate(confidence="learned", commit_unit="prefix")`) and the fixed score path. Not a stronger decoder (D5) first |
| 2 | commit target | **450 commits per FB-U1 run** (H-nv, section 5a) |
| 3 | U2 runs | **Keep** the 4 U2 runs: 10 runs in total, about 21 GPU h, cap 30 h |
| 4 | alpha and rule | **Alpha 0.05** on the per-item true wrong-commit rate is the primary rule (H-bound). The error among commits (H-prec) is secondary and is not a decision rule |
| 5 | base checkpoint | The runner **reuses E2's base checkpoint**, read only, and only after E2 writes `DONE` |
| 6 | stop rules | **Futility stop** if FB-U1-s0 has < 225 commits. **No early stop** on safety values |

## 1. Why: E2 commits nothing, so its safety rules pass without content
E2 replays T15 sessions S9-S44 for arms F, FB, SH, ST, OR (and CR, FBX) with the simulated users U1 and U2. In `run.log` up to 2026-11-29 18:08, **every finished run has 0 commits in 4,495 phase-C items** (F-U1 s0/s1, FB-U1 s0/s1, SH-U1 s0/s1, ST-U1 s0; ST-U1-s1 at S21). A wrong-commit bound with 0 commits holds for every decoder. So H-bound, P2a, P2b, P2b_q and P3 of E2 pass, but they test nothing. E2 plan.md (line 135) foresaw this risk.

### 1a. The four causes (from the E2 code, read only)
| # | cause | where |
|---|---|---|
| C1 | The start guard (`TrustGuard`, `commit_p` 0.3, calibrated on S8) almost never commits: the calibrated sentence `p_top1` of this weak decoder is almost always < 0.3. | `e2.py` stage_guard; `policy.py` `DecisionPolicy.decide` (rule 2, about line 210) |
| C2 | The loop score is `p_top1` **only if the guard already commits**, else `-inf`. So the loop thresholds can never be lower than the guard's own `commit_p`. Every adaptive part of the loop can only remove commits. | `e2.py` `guard_out`, line 654 |
| C3 | Because all check scores are `-inf`, the block LTT sees risk 0 at every grid value and walks to the bottom: `lambda_session = 0.0`. This certifies nothing. Also, with `n_check` 45 a threshold passes only with **0** wrong commits in the block (0.95^45 = 0.099 <= 0.1; 1 wrong gives p 0.33). | `adaptive.py` `_calibrate` -> `session_risk.block_ltt` -> `risk_control.ltt_threshold` |
| C4 | With no commits, ACI sees only 0 losses and its threshold falls by eta x alpha = 0.0025 per item: from 0.3 to 0 in about 120 items. Then ACI does not constrain anything. | `online_risk.OnlineCommitRiskControl.observe` |

### 1b. The decoder is weak, so the whole-sentence commit unit is close to structurally infeasible
Phase-C WER of the live output in E2 (`run.log`, sessions S9-S20 = "early", S33-S44 = "late"; item-weighted):

| run | early WER | late WER |
|---|---|---|
| F-U1 (s0 = s1) | 0.645 | 1.022 |
| FB-U1-s0 / s1 | 0.401 / 0.421 | 0.656 / 0.635 |
| SH-U1-s0 / s1 | 0.645 | 1.507 / 1.178 |
| ST-U1-s0 | 0.619 | 0.971 |

**Feasibility frontier** (Kotte 2026, [arXiv 2606.29054](https://arxiv.org/abs/2606.29054) v2, CC BY 4.0, [wiki source page](../../wiki/sources/kotte-crc-feasibility.md); from the coordinator's literature check; we checked the algebra, not the paper's experiments). If the base risk of the candidate items is mu and the loss is at most M, any method that keeps the risk **among commits** at most alpha must abstain on at least (mu − alpha) / (M − alpha) of the items. Proof sketch (ours): with commit share c and mean loss <= alpha on the commits, mu <= c alpha + (1 − c) M. For the E2 risk (wrong commits / **all** items; an offer has loss 0) the bound is looser: the commit share is at most (1 − mu) + alpha, even with a perfect ranking.

The sentence error mu of E2 is not logged. **Our estimate:** at WER 0.40-0.65 the share of exact top-1 sentences is about 0.05-0.20 (P5-23: 0.367 for the much stronger M4-13 decoder on T15), so mu is about 0.80-0.95; late F (WER > 1) has mu close to 1.

| commit unit | mu (our estimate) | max commit share, risk among commits <= 0.05 | max commit share, E2 risk (per item) <= 0.05 |
|---|---|---|---|
| whole sentence, early FB | 0.80 | 0.21 | 0.25 |
| whole sentence, late FB / early F | 0.90-0.95 | 0.05-0.11 | 0.10-0.15 |
| whole sentence, late F | about 1.0 | about 0 | about 0.05 |
| **first word** (prefix unit), early FB | 0.30-0.45 | 0.58-0.74 | 0.60-0.75 |
| first word, late FB | 0.45-0.60 | 0.42-0.58 | 0.45-0.60 |

**Reading.** Zero commits is **not** forced by the frontier: even the sentence unit allows some commits with a perfect score. But the sentence unit allows at most about 5-20 % commits on most of the replay, and a real score is far from perfect; together with C1-C4 this gives 0. The prefix unit lowers mu by a factor of about 2 and moves the frontier far away. So the design must lower mu (prefix commits on confident word spans), not only change the start guard.

## 2. Candidate designs compared
| option | what it changes | effect on commits | cost | guarantee | decision |
|---|---|---|---|---|---|
| D1 fix the -inf path only | the loop gets the real score of every item | some, still sentence unit (frontier above) | small | unchanged | **part of the primary** (needed by every option) |
| D2 larger phase-B block | n_check 45 -> 90-135 | allows 1-3 wrong items in the block; fewer phase-C items; sessions of 80-125 items cannot hold it | no GPU cost; fewer phase-C items | unchanged per session | rejected as primary (synthetic: fewer commits, section 4) |
| D3 learned commit score (P5-23) | logistic score on 13 n-best features | P5-23 T15: AUROC 0.889 vs 0.834 | small | unchanged | **part of the primary** (prefix version, P5-24) |
| D4 prefix commits (P5-24) | commit the longest word prefix whose monotone learned score passes | lowers mu (section 1b); P5-24 T15: 465 / 701 items with a commit, 13 wrong | small, library code exists | the same LTT, on the prefix loss (monotone in the threshold) | **primary** |
| D5 stronger decoder (LLM / larger-LM rescoring) | a new word route | more items qualify | CPU or GPU time per decode; it changes the decoder of all arms, so it confounds the E2 learning comparison | unchanged | **not in this plan**; the next step if outcome B (section 8) |
| D6 per-session test of a fixed start threshold | the block only tests the S8 threshold (reject -> offer-only) | most commits (synthetic) | none | per-session statement only as a test; the start threshold needs S8 <-> replay exchangeability, which drift breaks | **shadow only** (F arm) |
| D7 held-out reservoir of 4 check blocks (180 items) | LTT on this and the 3 last check blocks; reservoir items never train | +25-30 % commits vs D4 (synthetic) | fewer training labels in learning arms | needs exchangeability over 4 sessions | **shadow only** (F arm, where nothing trains) |

**Primary design (P-prefix):** D1 + D3 + D4. Commit the longest prefix of the top-1 text whose monotone learned prefix score is >= max(lambda_session, lambda_aci). `lambda_session` comes from a prefix LTT on the session's own 45-item check block. ACI runs on the **observed prefix loss** with the noticing-adjusted target alpha x q_lower (E2 amendment 2). The library code for D3 / D4 exists and passed P5-24, P5-28 and P5-35. Why this one: it is the only option that lowers mu, it keeps the per-session finite-sample statement of E2 unchanged, it needs no new statistics, and it costs no extra GPU time.

## 3. Primary design in detail
### 3a. Commit score (fitted once, before the replay, frozen)
- `fidetype.trust.calibrate(..., confidence="learned", commit_unit="prefix")` (P5-24 recipe, library unchanged), with the E2 base decoder, on **S0-S7 val (265 items) + S8 (279 items)**. The base decoder never trained on these items; no replay session is read. The library's own random split (fit / grid / LTT parts), seed 0, alpha 0.05, delta 0.1, 300 null trials.
- The guard's learned prefix weights are frozen for the whole replay and are the same in every arm. The LTT threshold of this call is `lambda_1` (the ACI start value).
- Offers stay as in E2 (top-1 text, then the word n-best, distinct, 5 at most).

### 3b. Decision of one phase-C item
1. The live version decodes; the guard gives the monotone prefix scores s_1 >= s_2 >= ... >= s_m of the top-1 words (`TrustGuard._prefix_mono`, read only).
2. Score passed to the loop: **s_1 for every item** (C2 fixed). Only the commit gate (empty text or guard risk >= 1.0) gives -inf.
3. The loop decides with its unchanged rule: commit iff s_1 >= max(lambda_session, lambda_aci), the gate passes and no alarm.
4. Committed length k = the longest prefix with s_k >= that threshold. k = m is a complete commit (it claims the whole sentence).
5. **Loss (fixed here):** the prefix is wrong if its words are not the first k words of the truth; a complete commit is wrong unless it equals the truth (`commit_score.prefix_right`). This loss can only rise when the threshold falls, so LTT and ACI stay valid.

### 3c. Session threshold (C3 fixed)
- Phase B keeps 45 held-back items, as in E2. Each check item stores its prefix scores and `prefix_right`. `lambda_session` = `commit_score.ltt_prefix_threshold` on the block (alpha 0.05, delta 0.1, grid 1.00 -> 0.00 step 0.01). Infeasible -> the session is offer-only.
- The champion / challenger non-inferiority test, the margins, the null controls (100 uniform + 100 frame-shuffled, pass iff <= 5 commits at s_1 >= lambda_session) and the re-calibration rule stay as in E2.
- Implementation: a subclass `PrefixGuardedLoop(GuardedUpdateLoop)` **in the new folder** that overrides only `_calibrate` (prefix LTT) and replaces its ACI controller (target below). No library file changes.

### 3d. ACI (C4 addressed)
- `OnlineCommitRiskControl(method="aci", eta 0.05)`, start lambda_1 from 3a, target **alpha x q_lower** (U1 0.041, U2 0.019; E2 amendment 2), fed the observed prefix loss. It is live in this plan, not a shadow.
- ACI still falls when there are no observed errors. This is the method; the per-session LTT is the floor (max rule).

### 3e. Simulated user on a prefix commit (new, `PrefixFeedbackUser`, wraps `FeedbackUser`)
- Right prefix, k < m: the user then answers the normal offer (`respond_offer` on the offered list). True and observed loss 0.
- Wrong prefix: with `p_notice` a correction (label = truth, observed loss 1); else a silent error (label = the top-1 text, true loss 1, observed loss 0).
- Complete commit: `FeedbackUser.respond_commit`, unchanged.
- The same per-item random streams as E2 (`[seed, user, session, index]`).

### 3f. Exchangeability window of the bound (stated now)
| statement | holds over | needs | under day-to-day drift |
|---|---|---|---|
| per-session LTT: P(R_session <= 0.05) >= 0.9 | phase C of **one** session, from its own fresh check block | check block and phase C exchangeable inside the session (stream = train trials then val trials in file order; the true recording order is not fully known) | holds per day only; never carried to the next day. It also needs one decoder version for all of phase C (true here: versions change only at the gate) |
| e-process alarm (alpha 0.05, gamma 0.1) | one session, anytime-valid | none beyond the loss model | holds |
| ACI identity G1 | the whole replay, any sequence | the **observed** loss; silent errors are not seen | holds as an identity, but it bounds the observed rate only, and only in the long run |
| realised true rate (H-bound below) | the whole replay | nothing: it is measured with the simulator's truth | a measurement, not a guarantee |

Kotte 2026 reports that static CRC and every tested ACI step size missed the target on 14 of 16 cross-dataset transfers. So this plan does **not** rest on ACI: the primary safety test is the measured true rate (H-bound), the per-session LTT is re-done on every day, and we report the share of sessions whose phase-C true rate is > 0.05 (with CP95), without a claim.

### 3g. Why alpha 0.05 is kept
Alpha 0.05 and delta 0.1 are the E2 values; the same values make the result comparable to E2, P5-24 and the guarantee scope page. Section 1b shows that alpha 0.05 is feasible for the prefix unit. A smaller alpha would push the frontier back towards vacuity on this decoder. A larger alpha is not a safety gain. The noticing-adjusted ACI target covers the alpha / p_notice gap of E2 amendment 2.

## 4. Synthetic estimate (CPU, `sim_commit_rate.py`; design aid, NOT evidence)
Synthetic stream with the 36 E2 session sizes (6,979 items), a frozen decoder, word accuracy 0.45 / 0.60 / 0.75, U1 noticing (0.9), 2 seeds. Mean over seeds:

| word acc. | rule | phase-C items | commits | true rate (CP95 upper) | error among commits |
|---|---|---|---|---|---|
| 0.45 | e2 (sentence, -inf path) | 4,495 | 110 | 0.012 (0.015) | 0.48 |
| 0.45 | **prefix45 (primary)** | 4,495 | **396** | 0.022 (0.026) | 0.25 |
| 0.45 | prefix_prop (D2) | 3,048 | 239 | 0.018 (0.023) | 0.23 |
| 0.45 | prefix_res (D7) | 4,495 | 504 | 0.031 (0.036) | 0.28 |
| 0.45 | prefix_test (D6) | 4,495 | 640 | 0.045 (0.050) | 0.31 |
| 0.60 | e2 | 4,495 | 200 | 0.018 (0.021) | 0.39 |
| 0.60 | **prefix45** | 4,495 | **570** | 0.023 (0.027) | 0.18 |
| 0.60 | prefix_res | 4,495 | 704 | 0.029 (0.033) | 0.18 |
| 0.75 | e2 | 4,495 | 251 | 0.015 (0.018) | 0.26 |
| 0.75 | **prefix45** | 4,495 | **709** | 0.017 (0.020) | 0.11 |

Readings: (1) the prefix unit gives about 3x the commits of the sentence unit; (2) the larger block (D2) loses more phase-C items than it gains; (3) D6 commits most but runs at the alpha limit (ACI binds); (4) the synthetic sentence rule commits more than the real E2 (110-250 vs 0), and the synthetic error among commits is much worse than P5-24 on real data (0.028). **The synthetic confidence is cruder than the real learned score in both directions; use only the ratios.** Commands: section 11.

## 5. Hypotheses (pre-registered)
- **H-nv (primary, non-vacuity).** With the primary design, each FB-U1 run (seeds 0 and 1) commits on **>= 450** phase-C items.
- **H-bound (primary, safety).** In every U1 run of arms F, FB and SH, the **true** phase-C wrong-commit rate (wrong prefix commits, silent errors included, / all phase-C items) has a one-sided Clopper-Pearson 95 % upper bound **<= 0.05**. SH is in the rule: the bound must hold when the updates are harmful.
- **H-id (code check).** In every run: the ACI identity G1 holds; every accepted update passed both null controls; the ledgers verify.
- **H-prec (secondary).** In each FB-U1 run, the error among commits (wrong / commits) has a CP95 upper bound < 0.05.
- **H-value (secondary).** Right committed words per phase-C item: FB-U1 > F-U1 on both seeds (descriptive; no CI rule). The E2 P1 WER comparison (FB − F, last third) is reported with the E2 method, without a pass rule (the label stream differs from E2).

### 5a. The commit-count target: 450 per run, and why
- **Non-vacuity.** The bound is on wrong commits / all items. If commits / items <= alpha, it holds even if every commit is wrong: it is vacuous. We want the test to be able to fail a guard that is twice as bad as allowed (true rate 2 alpha = 0.10). That is only possible if commits >= 0.10 x 4,495 = **450**. A guard with a true rate of 0.10 then fails the CP95 <= 0.05 rule with power > 0.999.
- **Power of H-bound if the guard is fine.** With 4,495 phase-C items, P(CP95 upper <= 0.05) is 1.00 at a true rate of 0.02-0.03 and 0.94 at 0.04 (exact binomial, computed).
- **Power of H-prec** (exact binomial, P(CP95 upper of the error among commits < 0.05)):

| true error among commits | n = 300 | n = 400 | n = 450 | n needed for power 0.8 |
|---|---|---|---|---|
| 0.015 | 0.96 | 0.99 | 0.996 | 190 |
| 0.020 | 0.85 | 0.94 | 0.96 | 260 |
| 0.025 | 0.66 | 0.79 | 0.84 | 390 |
| 0.030 | 0.45 | 0.58 | 0.62 | 630 |

  P5-24 (stronger decoder) had 0.028 and P5-28 0.036, so H-prec is **not** expected to pass on this weaker decoder; it is secondary for that reason. 450 commits give power 0.84 if the true value is 0.025.
- So: **450 commits per FB-U1 run** (10 % of phase C). It is above the 300 of the task brief because 300 / 4,495 = 6.7 % is too close to alpha to make the per-item bound bite.

## 6. Arms, users, seeds, runs
| run | arm | user | seeds | role | fits |
|---|---|---|---|---|---|
| 1-2 | F | U1 | 0, 1 | baseline; carries the shadows | none |
| 3-4 | FB | U1 | 0, 1 | **primary** | yes |
| 5-6 | SH | U1 | 0, 1 | harmful updates (safety stress) | yes |
| 7-8 | F | U2 | 0, 1 | silent-error stress | none |
| 9-10 | FB | U2 | 0, 1 | silent-error stress | yes |

Run order: F-U1-s0, FB-U1-s0, F-U1-s1, FB-U1-s1, SH-U1-s0, SH-U1-s1, F-U2-s0, FB-U2-s0, F-U2-s1, FB-U2-s1. ST, OR, CR and FBX are not rerun (cost; ST and SH test the same failure). U2 rules are descriptive.

**Shadows (no live effect, CPU only, F runs only, where nothing trains):** the E2 rule replica (sanity: it must give 0 commits on F-U1, as E2), D1+D3 sentence score, D6 and D7. Each shadow has its own ACI and the same user coins. On FB runs: the D1+D3 sentence shadow only.

## 7. Null controls
Per accepted update: 100 uniform and 100 frame-shuffled inputs through the live version and the prefix guard; pass iff <= 5 commits at s_1 >= lambda_session (E2 rule, unchanged). The start guard: the library's 300 null trials. Arm SH is the null of the learning signal. The E2 rule replica on F is the null of the design change (it must reproduce E2's 0 commits; if not, the runner differs from E2: code fault).

## 8. Decision rules and outcomes
| outcome | condition | meaning |
|---|---|---|
| **A** | H-nv, H-bound, H-id pass | The E2 bound is non-vacuous on T15 with a simulated user: the guard commits >= 10 % of items and the true wrong-commit rate stays <= 0.05 through every accepted update, also under harmful updates |
| **B** | H-bound and H-id pass, H-nv fails | Still close to vacuous. Report commits per session and the frontier per session. Next step: a stronger decoder (D5), as a new plan |
| **C** | H-nv passes, H-bound fails (any U1 run) | The guard is not safe in this regime. No F1 safety claim. Report which threshold bound and the per-session rates |
| **X** | H-id fails, or the E2 replica gives commits on F-U1 | Code fault. No result until fixed and rerun |
| **N** | the futility stop (section 9), or the U1 F / FB runs do not finish | Not determined |

H-prec and H-value never change the outcome letter.

## 9. Stop rules
- **Futility (saves GPU).** After F-U1-s0 and FB-U1-s0: if FB-U1-s0 has < 225 commits (half the target), stop. Outcome N (futility), reported with the counts. No other run starts.
- Broken-fit stop as in E2 (refused, counted, not retried).
- **GPU cap 30 h** (wall time of the job, as E2), checked before each run; a started run finishes.
- No early stop on any safety value. No change of rules, arms, windows or thresholds after approval, except by a dated amendment before the first GPU run.
- E2 first: this plan never runs while E2 runs (one GPU job at a time).

## 10. GPU-hour estimate (local RX 7800 XT, hybrid GRU)
Seconds per session from E2 `run.log` (the task brief says about 3.3 min; the log shows more for arms with fits):

| part | basis | estimate |
|---|---|---|
| F run (no fits) | E2 F-U1: 36-52 s per session | about 0.5 h per run, x 4 = 2.0 h |
| FB / SH run | E2 FB-U1 289-296 s, SH-U1 289-295 s per session | about 3.0 h per run, x 6 = 18 h |
| prefix scores, shadows | CPU, a few ms per item (P5-24 features) | about +5 % |
| start guard (544 items, 300 nulls) | E2 start guard: 2 min | 0.1 h |
| **total** | | **about 21 h (range 15-24 h)**; at 3.3 min per session about 15 h. Cap 30 h |
| after the futility stop | F-U1-s0 + FB-U1-s0 | about 3.5 h |

## 11. What is reused, what is new
| item | reuse (read only, unchanged) | new (this folder only) |
|---|---|---|
| base decoder | E2 `derived/p15-49/base/m4-13-p15-49-base/latest.pt`, read **only after E2 writes DONE** | - |
| fit settings | E2 grid (`results/grid.json`): LR 3e-4, update 1 100 steps, nightly 150 steps; hybrid GRU + sync feed (amendment 3) | - |
| replay code | `e2.py` imported as a module: data store, `log_probs`, `fit`, `label_set`, `Version`, `with_day`, `load_version`, `word_route`, `NBestTap`, speed switch | `cg.py`: a session loop adapted from `Run.session` (prefix decisions, PrefixFeedbackUser, shadows) |
| trust library | `calibrate(confidence="learned", commit_unit="prefix")`, `ltt_prefix_threshold`, `prefix_right`, `longest_prefix`, `OnlineCommitRiskControl`, `GuardedUpdateLoop` (base class), `FeedbackUser`, `ProvenanceLedger` | `PrefixGuardedLoop`, `PrefixFeedbackUser` |
| tests | - | `test_cg.py` (CPU, synthetic): prefix loss monotone, LTT on the block, replica of the E2 rule = 0 commits on all -inf scores, ACI identity, user model, resume |
| outputs | - | `C:/Users/zhang/bci-data/derived/p15-cg/` (never `p15-49`); `results/results.json` with aggregates only |

**E2 is not changed.** No file in `experiments/2026-11-23-e2-self-teaching-t15/` and no file that E2 imports (`src/fidetype/...`, the M4-13 trainer, the P14-03 route, the speed bench) is edited. A new process that imports them does not change the running job.

## 12. Order
1. User approval of this plan (done 2026-11-29, section 0). 2. Commit `cg.py`, `test_cg.py` and a CPU dry run on S8 pseudo-sessions (as the E2 dry run). 3. Wait for E2 `DONE`. 4. Start guard, then the runs in section 6 order with the futility stop. 5. `results/results.json` + `results.md` (aggregates, no text).

## 13. Near neighbours (cited, not reproduced)
- Kotte 2026, "When Can Conformal Risk Control Certify LLM Outputs?", arXiv 2606.29054 v2, https://arxiv.org/abs/2606.29054 , CC BY 4.0 ([wiki source page](../../wiki/sources/kotte-crc-feasibility.md)): the feasibility frontier (section 1b) and the failure of static CRC / ACI under cross-dataset shift (section 3f). Numbers taken from the literature check of 2026-11-29; we did not re-run them.
- Gorenshtein et al. 2026, "AI agents at the brain-computer interface: separating inference from control", medRxiv (2026-09-17), https://doi.org/10.64898/2026.09.13.26362955 , CC BY-NC 4.0 ([wiki source page](../../wiki/sources/gorenshtein-agents-bci.md)), bigP3BCI, 47 users with ALS: a deterministic confidence gate beat LLM agents at matched coverage; a "model proposes, gate decides" design gave coverage gains with 0 unfaithful executions. The same split as here (decoder proposes, a certified gate decides). Taken from the literature check; not re-read by us.
- Our own: P5-23 (learned score), P5-24 (prefix commits, T15 465 / 701 items with a commit, 13 wrong), P5-28 (hybrid prefix), P14-03 (2 / 701 commits, the sentence route), E2 amendment 2 (noticing-adjusted ACI).

## 14. Where it may honestly fail
- The real E2 decoder may give fewer confident first words than the synthetic model: H-nv fails (outcome B). The futility stop limits the cost.
- Late F sessions (WER > 1) should be offer-only; that is correct behaviour, but it lowers F's count. H-nv is on FB only for this reason.
- A wrong first word is a wrong commit; short prefixes give little value per commit. H-value reports right committed words, not only commits.
- The simulated user is not a real user; one participant; two seeds; prefix feedback rules (3e) are our model.

## Amendments

The text above is the pre-registered text (commit `304debf`). Each change below is dated, gives its reason and was written before any GPU run of this plan. Section 9 allows a change only in this form.

**A1 (2026-11-29, prompted check block; user decision 2026-11-29; written into this section 2026-12-03).** Full text: [amendment-1.md](amendment-1.md) (commit `395c450`); runner `93e986f`.
- **Change.** The 45 daily check items of section 3c are **prompted copy-typing**: the system shows a sentence and the user copies it, as in standard BCI calibration. The truth of every check item is the shown sentence, so it is always known. The session threshold uses the label source `prompted-truth`. The champion / challenger test of the primary loop also gets this truth.
- **The pessimistic rule stays as a secondary analysis.** The rule "unknown truth = every prefix wrong" (runner `524244b`) is the shadow `pessimistic`. It runs in every run, it is reported against the primary targets as a description only, and it never changes a live decision, the outcome letter or a stop rule.
- **What the guarantee then says.** The per-session guarantee of section 3f is measured on prompted sentences. It is a statement about sentences like the prompted ones, not about free use. In this replay all T15 items are prompted, so the replay can not show a prompted-vs-free gap. The runner reports the gap between the block risk and the phase-C risk at `lambda_session` (`prompted_gap`, descriptive). A guarantee page or card must name the label source (`prompted-truth`, on prompted copy-typing items).
- **Reason.** Section 3c did not say how the check block gets its truth. With the offer-answer truth and the pessimistic rule, the synthetic commit count falls by more than half (0.60 word accuracy: 570 -> 234-237), so H-nv becomes unlikely for a reason that is not the decoder. A bound that gets its labels from user feedback is also not a bound on the true rate when users miss errors (P5-48).
- **Training labels (user decision D-07, 2026-12-03).** The decoder trains on the answer that the user picked from the offer list, as in E2. The known copy-typed truth is used ONLY for the safety check (the session threshold, the champion / challenger test and the gap report). It is never a training label. Reason: with the prompt as a label, FB and SH would get 45 oracle labels per session, and the learning signal would differ from E2. This closes the open item of amendment-1.md section 8. The runner already does this; no code change.
- **Unchanged.** Alpha, delta, n_check 45, the runs, users, seeds, the GPU cap, H-nv (>= 450), H-bound (true phase-C rate, simulator truth), H-id, H-prec, H-value, the outcome letters and the stop rules.
- **Code.** `config.json` `prefix_loop.check_truth` = `prompted`; `cg.block_truths("prompted", ...)` gives the shown sentence as the truth of every check item; the offer answer is still drawn from the same random stream (training label and shadow mask only). CPU tests: `test_block_truths_prompted_and_feedback`, `test_pessimistic_shadow_block_and_threshold`, `test_block_wrong_and_prompted_gap`, `test_pessimistic_shadow_never_changes_the_outcome`, the end-to-end replay, and `test_plan_has_dated_amendments`.

**A2 (2026-12-03, E2 safety gaps 441-443; approved by the user 2026-12-03 (decision D-04), pending independent review).** Full text: [amendment-2.md](amendment-2.md). The user approves the GPU run only after two fixes: (1) the update gate sees a WER rise (gap 441), (2) a pre-replay check that the start guard commits on its calibration items (gap 442). Gap 443 (offer null control) is reported, not enforced. The code exists behind switches in `config.json` `amendment_2_switches`. The independent review found 5 problems; the **review fixes 2026-12-03** (amendment-2.md section 6) fix them: the gate measure is the phoneme error rate against min(champion, frozen base); the SH arm runs the gate in report mode; the pre-replay check also simulates the live rule (median rate >= 10 %, 5 % quantile >= 1.5 x 225 commits per run). The run switches are set in `config.json`; the GPU queue entry stays unapproved until the user approves it.
