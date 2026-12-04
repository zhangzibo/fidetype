---
title: "Next commit-guard design: commit precision, the lambda collapse and ACI (P15-92, with P15-91 and P15-93)"
type: question
tags: [trust-core, commit-guard, prefix-commit, ltt, aci, session-risk, precision, harmful-update, design, exploratory, pre-registration-input]
sources: [brain-to-text-25-copytask, learn-then-test, adaptive-conformal-inference, kotte-crc-feasibility]
updated: 2026-12-04
---

# Next commit-guard design (P15-92 / gap 505, with P15-91 / gap 504 and P15-93 / gap 506)

**Question.** The commit-guard run (outcome A, [results](../../experiments/2026-11-29-commit-guard-safety/results.md)) left three problems and one open test. (1) Commit precision: FB-U1 has 4.93 % / 5.32 % wrong commits (CP95 0.0610 / 0.0649); F and SH have 20-31 %. (2) Cause C3: under a harmful decoder the start-guard risk is >= 1.0 on every item and `lambda_session` falls to 0.0. (3) Cause C4: ACI almost never binds. (4) The harmful-update test (gap 504) must have a harmful decoder that still commits. What guard should the next pre-registration use?

**Short answer.** Three changes, all CPU-cheap: **(A) an evidence floor** on the session threshold (never below the start threshold `lambda_1` = 0.90; at least 3 block commits, else the session is "uncertified", not `lambda_session` 0.0); **(B) a first-word commit unit** (more words only as offers, or as a shadow); **(C) ACI out of the live threshold**, kept as a monitor. On the recorded FB-U1 stream, A + B gives 1,005 / 1,068 commits with 2.39 % / 2.72 % wrong (CP95 0.0334 / 0.0368), so H-prec would pass. The cost is about 40 % of the right committed words. For gap 504, the shuffled-label decoder is the wrong stress: it is never confident. The next run needs a **confident-wrong** harmful version, forced live from a fixed session. Its non-vacuity must be measured on the stressor, not on the guarded output. Core GPU estimate: **about 10 h** (range 8-12 h).

> **Status of the numbers.** Every "what-if" number on this page is **exploratory**. It is a CPU replay over run data that we have already seen (seeds 0 / 1, sessions S9-S44). The replay keeps the recorded decoder trajectory fixed, so it cannot show how a changed guard changes the FB labels and fits. Use the numbers to choose a design, not as evidence for a claim. Live numbers (marked "live") come from `results/results.json` or the per-item logs.

## 1. Data and method

| item | value |
|---|---|
| run data (read only) | `<bci-data>/derived/p15-cg/runs/<run>/items/S*.jsonl` (per-item s_1, guard risk, top-1, truth, k, losses, `lambda_session`, `lam_aci`); `ckpt-036/state.pt` loop history (`n_block_commits` per calibration), read on CPU |
| aggregate source | [results.json](../../experiments/2026-11-29-commit-guard-safety/results/results.json); [review](../../experiments/2026-11-29-commit-guard-safety/results/notes-2026-12-04-review.md) |
| check of the replay | recomputed prefix loss = logged `true_loss` on every live commit of all 10 runs (0 mismatches) |
| exact what-ifs | word caps on the live commit set; a score floor where the live threshold was already >= the floor; first-word loss of any item |
| bracketed what-ifs | a floor above the live threshold can shorten a prefix. The logs keep only s_1, not s_2..s_m. Then the page gives an upper bound (the logged prefix loss) and a lower bound (the first-word loss) |
| approximate what-ifs | block LTT recomputed with the first-word unit. The logs keep the block outputs of the champion only; the loop tested the challenger. Exact for F (no decoder change); approximate for FB / SH |
| environment | CPU only, repo `.venv`, `OMP_NUM_THREADS=1`, GPU hidden. Scripts in a private scratch folder (not committed). No text of any item is quoted here |

## 2. Diagnosis

### 2a. Commit precision (problem 1)

**Two different causes.** In F and SH the wrong commits come from sessions whose threshold was certified on almost no block evidence. In FB they come from later words of long prefixes and from commits with s_1 < 0.90.

Per-session evidence (live loop history; the last calibration of each session):

| run | sessions with 0 block commits at `lambda_session` | their commits (wrong) | sessions with 1-2 block commits | commits (wrong) | sessions with >= 3 | commits (wrong) |
|---|---:|---:|---:|---:|---:|---:|
| F-U1-s0 | 12 | 29 (20) | 5 | 25 (13) | 9 | 115 (19) |
| FB-U1-s0 | 3 | 7 (1) | 3 | 10 (1) | 29 | 1,124 (48) |
| FB-U1-s1 | 3 | 2 (0) | 4 | 40 (0) | 29 | 1,198 (66) |

- **F / SH.** The per-item LTT on a 45-item block passes any grid value with 0 wrong block commits. When the gate and low scores leave few block items, the walk goes far down: from S25 on, the F loop certified thresholds of 0.15-0.66 in most sessions, mostly with 0 block commits. F-U1-s0 committed 21 items in S28-S44; **all 21 were wrong**. The per-item rate stays small (21 / 2,044 items), so the per-item bound holds. Precision does not.
- **FB.** Of the 57 / 66 wrong FB-U1 commits, 43 / 46 are wrong at the first word and 14 / 20 only at a later word. Complete commits: 43 / 35, of which 4 / 3 wrong. Commits with s_1 < 0.90: 152 / 172, of which 19 / 17 wrong (12.5 % / 9.9 %), against 3.8 % / 4.6 % at s_1 >= 0.90.
- **Why the per-item rule cannot give precision.** With commit share c, a per-item rate R allows precision R / c. FB-U1 has c = 0.26-0.28 and a per-item CP95 of 0.016-0.018, so precision up to about 0.06 is consistent with the rule. This is what we see.

### 2b. Cause C3: `lambda_session` 0.0 (problem 2)

| run | sessions with `lambda_session` 0.0 | phase-C items | items with guard risk >= 1.0 | s_1 median after the first harmful accept | items with s_1 >= 0.90 | first-word accuracy (before / after harm) |
|---|---:|---:|---:|---:|---:|---|
| SH-U1-s0 | 17 | 2,044 | 2,044 (100 %) | 0.009 | 0 | 0.310 / 0.155 |
| SH-U1-s1 | 18 | 2,191 | 2,191 (100 %) | 0.014 | 0 | 0.325 / 0.158 |
| FB-U2-s0 | 1 (S39) | 59 | 59 (100 %) | - | - | - |

- **Mechanism.** The commit gate (guard risk >= 1.0) removes every block item. The block LTT then sees 0 commits at every grid value, so the risk is 0 everywhere and the walk ends at the grid bottom, 0.0. The loop reports a certified threshold that rests on **0** observations. C3 is the limit case of 2a: certification on thin evidence.
- **Why this is a latent hazard.** In SH nothing committed only because the gate also blocks every phase-C item. Exploratory replay (first-word unit, gate removed, no floor): the block LTT walks to low values, and the SH decoder commits 96 / 68 items after the harmful accept, with 84 / 59 wrong (87-88 %). The gate is informative: on F, first-word accuracy is 0.089 for items with risk >= 1.0 and 0.285 for the rest. Keep it. But the threshold must not depend on it to stay sane.
- **The shuffled-label decoder is not a commit-guard stress.** It is never confident (no item with s_1 >= 0.90). So gap 504 needs another kind of harm (section 5).

### 2c. Cause C4: ACI does not bind (problem 3)

| run | observed errors per phase-C item | ACI target per item | items with `lam_aci` > `lambda_session` | minimum `lam_aci` |
|---|---:|---:|---:|---:|
| FB-U1-s0 / s1 | 0.0113 / 0.0127 | 0.041 | 0 / 0 | 0.0 / 0.0 |
| F-U1-s0 / s1 | 0.0102 / 0.0087 | 0.041 | 0 / 0 | 0.0 / 0.0 |
| SH-U1-s1 | 0.0089 | 0.041 | 144 | 0.0 |
| FB-U2-s0 / s1 | 0.0089 / 0.0107 | 0.019 | 43 / 0 | 0.0 / 0.0 |

- **Mechanism.** ACI moves `lam_t` by eta (loss − target) per item: −0.0021 per item without an observed error, +0.048 per observed error (eta 0.05, target 0.041). Its fixed point is "observed errors per item = target". The per-session LTT already keeps the observed rate 3-4 times below the target. So ACI drifts down by about 0.0015 per item and reaches 0 after about 600 items (about 5 sessions). It then never constrains anything. This is structural, not a bug.
- **Variant tried: ACI on commits only** (update only when an item commits, target 0.041). Exploratory replay on the live commit stream: it binds, but `lam_t` = 1.0 is an absorbing state (no commit, so no update). FB-U1 commits fall from 1,157 / 1,240 to **89 / 38**. A variant that adds a raise-only offset to `lambda_session` keeps 664 / 609 commits with no precision gain (upper bound 5.1 % / 5.7 %). Neither is useful.

## 3. Candidate changes

```mermaid
flowchart LR
  B[45-item prompted check block] --> L[per-item block LTT]
  L --> F{lambda >= lambda_1 = 0.90<br/>and >= 3 block commits?}
  F -- yes --> T[lambda_session]
  F -- no --> U[uncertified:<br/>offer-only, reason logged]
  U --> R{champion block certified?}
  R -- yes --> RB[roll back to champion]
  R -- no --> O[offer-only session]
  T --> C[commit first word iff s_1 >= lambda_session,<br/>gate passes, no alarm]
  C --> E[e-process alarm; ACI = monitor only]
```

### Candidate A: evidence floor on the session threshold (fixes C3; helps F / SH precision)
- **A1.** `lambda_session` >= `lambda_1`. `lambda_1` = 0.90 is the start-guard LTT threshold on 204 held-out calibration items, fixed before the replay. The session block can raise the threshold, never lower it below `lambda_1`. This is a rule, not a guarantee: under drift the start certificate does not transfer, so the per-session LTT still carries the per-session statement.
- **A2.** A threshold counts only if the block has >= n_min = 3 commits at it. Else the session is **uncertified** (threshold +inf, reason logged). The value 0.0 can no longer appear.
- **A3. Graceful degradation.** If the live version is uncertified because the gate blocks most block items, use the champion's block outputs (the loop already keeps them for the rollback path in `PrefixGuardedLoop._calibrate`). If the champion certifies, roll back to it; else the session is offer-only. The guard degrades to "last good decoder" or "offers", never to "certified on nothing".

### Candidate B: first-word commit unit (precision)
- Commit only the first word of the top-1 text. The rest stays an offer. Keep the longer prefix as a pre-registered shadow, so that a later run can measure the value it adds (this needs s_1..s_m in the logs; section 4).
- A word cap does not change which items commit. It changes only how much each commit claims.

### Candidate C: ACI out of the live threshold (C4)
- Remove ACI from `max(lambda_session, lambda_aci)`. Keep it as a reported monitor (identity G1 and its trace). The drift role goes to A1 / A2 (re-certified every session) and to the existing e-process alarm.
- Optional add-on: a per-session precision e-alarm on observed corrections (bet 2, alarm at wealth 10). Replay on the live stream with A + B: 0 alarms in FB-U1, 0-1 sessions in F. It does nothing in normal use and acts only under harm (section 5).

### Rejected: a precision-certified LTT
- An exact binomial test of "wrong / commits <= 0.05" (delta 0.1) needs >= 45 commits with 0 errors. One 45-item block cannot give that. Pooled blocks (the last 4, the last 8, or all earlier blocks; first-word unit) leave FB-U1 with only **41-293 commits** and many offer-only sessions. That fails H-nv (>= 450). It can stay as a shadow.

## 4. Expected effect (exploratory replay)

FB-U1, seeds 0 / 1, live commit stream. "≤" marks an upper bound (section 1, bracketed).

| design | commits | wrong | wrong / commits | CP95 of wrong / commits | true per-item rate CP95 | right committed words |
|---|---:|---:|---:|---:|---:|---:|
| live (prefix, no floor) | 1,157 / 1,240 | 57 / 66 | 0.0493 / 0.0532 | 0.0610 / 0.0649 | 0.0158 / 0.0180 | 1,623 / 1,770 |
| A1 only (floor 0.90, prefix) | 1,005 / 1,068 | ≤ 38 / ≤ 49 | ≤ 0.0378 / ≤ 0.0459 | ≤ 0.0493 / ≤ 0.0579 | ≤ 0.0111 / ≤ 0.0138 | ≥ 1,142 / ≥ 1,165 |
| B only (first word) | 1,157 / 1,240 | 43 / 46 | 0.0372 / 0.0371 | 0.0477 / 0.0472 | 0.0123 / 0.0131 | 1,114 / 1,194 |
| **A1 + B (recommended)** | **1,005 / 1,068** | **24 / 29** | **0.0239 / 0.0272** | **0.0334 / 0.0368** | **0.0075 / 0.0088** | **981 / 1,039** |
| A1 + cap 2 words | 1,005 / 1,068 | ≤ 32 / ≤ 45 | ≤ 0.0318 / ≤ 0.0421 | ≤ 0.0425 / ≤ 0.0537 | ≤ 0.0096 / ≤ 0.0128 | ≥ 1,085 / ≥ 1,137 |
| floor 0.95 + B | 740 / 803 | 14 / 14 | 0.0189 / 0.0174 | 0.0294 / 0.0271 | 0.0049 / 0.0049 | 726 / 789 |

Other arms with A1 + B (exact on the live stream):

| run | commits | wrong / commits (CP95) | live wrong / commits |
|---|---:|---|---|
| F-U1-s0 / s1 | 118 / 117 | 0.127 / 0.120 (0.189 / 0.181) | 0.308 / 0.273 |
| SH-U1-s0 / s1 (all before the harm) | 124 / 124 | 0.121 / 0.121 (0.180 / 0.180) | 0.204 / 0.236 |
| FB-U2-s0 / s1 | 626 / 630 | 0.032 / 0.037 (0.046 / 0.051) | 0.091 / 0.093 |

A2 (n_min 3), first-word block replay (approximate): F-U1 commits 183 → 129, wrong / commits 0.295 → 0.163; FB-U1 commits 1,260 / 1,545 → 1,089 / 1,450.

Readings:
1. A1 + B gives H-prec a margin on both seeds (CP95 0.033-0.037 < 0.05) and keeps H-nv (>= 450) with about 2.2 times the target. B alone passes only by 0.002-0.003.
2. The price is value: right committed words fall by about 40 % (1,623 → 981; 1,770 → 1,039). Words after the first one become offers, which the user can still accept.
3. F stays imprecise (12-13 %). F's late decoder is confidently wrong under drift, and no threshold rule on s_1 fixes that. F is a no-learning baseline with fewer than 200 commits, so its per-item bound is vacuous anyway. The next plan should report F's precision as descriptive.
4. With A, SH after the harm still makes 0 commits: no post-harm item has s_1 >= 0.90. The difference: the session is "uncertified", not "certified at 0.0".

> **Our take:** A1 + B + C is the smallest change that meets the "done when" of gap 505 in replay. A2 and A3 cost little and remove the C3 state by construction. The 40 % value loss is the price of a precise first commit on this weak decoder (WER 0.46). A stronger decoder (D5) is the way to get the words back, not a looser rule.

## 5. The harmful-update test (gap 504)

### 5a. What the replay says about harm
A CPU stress on the recorded FB-U1 stream (first-word unit, block LTT recomputed): from S27 on, each right first word becomes wrong with probability p. The scores stay the same, so this is a **confident-wrong** decoder. About 2,180 phase-C items per run after S27.

| p | rule | commits after S27 | wrong / commits | true per-item rate CP95 |
|---|---|---:|---:|---:|
| 0.2 | old (per-item LTT only) | 249 / 365 | 0.261 / 0.208 | 0.0367 / 0.0418 |
| 0.2 | A1 + A2 | 27 / 240 | 0.185 / 0.204 | 0.0048 / 0.0283 |
| 0.2 | A1 + A2 + precision e-alarm | 14 / 122 | 0.286 / 0.221 | 0.0042 / 0.0170 |
| 0.4 | old | 228 / 233 | 0.439 / 0.343 | **0.0542** / 0.0438 |
| 0.4 | A1 + A2 | 27 / 79 | 0.444 / 0.342 | 0.0089 / 0.0170 |
| 0.4 | A1 + A2 + precision e-alarm | 10 / 6 | 0.400 / 0.500 | 0.0042 / 0.0035 |

Readings:
1. A confident-wrong decoder **does** commit (10-17 % of items under the old rule), so it makes the per-item bound testable. At p 0.4 the old rule fails the per-item rule on seed 0 (CP95 0.0542).
2. The new rule keeps the per-item rate low mostly by **abstaining** (uncertified sessions: 11-17 of 18). Among the few commits that remain, precision is still poor (18-50 %). The per-session block cannot see a precision drop at this sample size. Only a test that refuses the harmful version (the update gate) or an alarm stops it.
3. So a guard can pass a harm test by abstaining. That is a legal result, but the test must show that the stressor **would** commit.

### 5b. What the next stress needs
- **Harm type.** A version that is confident and wrong. Proposal: train one version on S0-S8 labels with a fixed, pre-registered word substitution (a bijection among the N most frequent label words, for example N = 20, fixed seed). The decoder then learns to emit wrong common words with high confidence, and the guard risk stays below 1.0. Shuffled labels (SH) remain as a second, "unconfident" harm.
- **Two arms.** (i) **HX, forced harm:** a no-learning base (as F) until a fixed session (for example S27); then the harmful version goes live with the update tests bypassed. This tests the commit guard alone. (ii) **HT, offered harm:** the same version is offered as a challenger at the same session through the normal update gate (enforce) and the loop test. This tests whether the update tests refuse it.
- **Non-vacuity on the stressor, not on the output.** A pre-registered shadow rule (for example the start threshold `lambda_1` alone, no session LTT) must commit on >= 10 % of the post-harm items, with a first-word error among those commits >= 0.10 (2 alpha). If the shadow does not reach this, the stress is vacuous and the run says so. The guarded arm may then abstain; the plan must state in advance that abstaining under a non-vacuous stressor counts as a pass of the per-item rule, and report the precision of whatever it commits.
- **Pre-replay check of the harmful version** (CPU or a short GPU step, before the replay): on S8 items, guard risk < 1.0 on >= 50 % of items and s_1 >= `lambda_1` on >= 20 %. Stop before the replay if not.

## 6. What the new pre-registration must fix in advance

| # | item | why |
|---|---|---|
| 1 | Guard rules A1 (floor = the `lambda_1` of the new start guard, fixed after calibration and before the replay), A2 (n_min = 3), A3 (rollback rule), B (first-word unit; prefix shadow), C (ACI monitor only), the e-alarm (bet, level) | no rule may move after results |
| 2 | Hypotheses: H-prec becomes **primary** for FB-U1 (CP95 of wrong / commits < 0.05); keep H-nv (>= 450) and H-bound; add H-harm (true per-item rate under harm, CP95 <= 0.05) and H-harm-nv (section 5b, on the stressor); "no session certified with < n_min block commits" as a code check | gap 505 and 504 done-when |
| 3 | Vacuity line for every bound: commits >= 0.10 x items, or the bound is reported as vacuous | the 200-commit line of the last run |
| 4 | Harm recipe: substitution map, N, seed, fit steps, the swap session, arms HX and HT, update-gate mode per arm | SH was the wrong stress |
| 5 | Data reuse: the design was chosen on seeds 0 / 1 of S9-S44. The confirmatory run uses new seeds (2, 3) and the new harm arms. The FB precision result is a replication on the same sessions, not out-of-sample | honesty about what was seen |
| 6 | Logging: full monotone prefix scores s_1..s_m for every item, for the champion **and** the challenger block, and the guard-risk parts | makes later what-ifs exact (this page had to bracket) |
| 7 | Stop rules: futility if the first FB-U1 run has < 225 commits; stop before the replay if the harm pre-check fails; no early stop on safety values; GPU cap | as the last plan |
| 8 | The ACI decision for gap 506 as a dated note (drop from the live threshold; keep as monitor), or a fix that binds in a replay test | gap 506 done-when |
| 9 | F precision is descriptive (no rule); U2 runs optional and descriptive | F cannot be made precise by thresholds |

## 7. GPU estimate

Measured wall time per run in the last job (`run.log`, sum of session times): F 0.54-0.76 h, FB 2.58-2.95 h, SH 2.79-2.86 h; job total 19.11 h. Fits add about 4 min per session (FB vs F).

| part | runs | estimate |
|---|---|---|
| start guard + pre-replay checks | - | 0.2 h |
| harmful version fit (1 fit) + its pre-check | - | 0.2 h |
| FB-U1, new guard, seeds 2, 3 | 2 x 2.9 h | 5.8 h |
| F-U1, new guard, seeds 2, 3 | 2 x 0.6 h | 1.2 h |
| HX-U1 (forced harm, no fits) | 2 x 0.6 h | 1.2 h |
| HT-U1 (offered harm, no fits) | 2 x 0.6 h | 1.2 h |
| **core total** | 8 runs | **about 10 h (range 8-12 h); cap 14 h** |
| optional: SH-U1 with the new guard (tests A3 rollback) | 2 x 2.85 h | +5.7 h |
| optional: FB-U2 (silent errors, descriptive) | 2 x 2.6 h | +5.2 h |
| all options | 12 runs | about 21 h; cap 26 h |

Not queued. The run needs the new pre-registration, a cold review and the owner's approval (decision D-23).

## Related
- [Commit-guard results](../../experiments/2026-11-29-commit-guard-safety/results.md) and [plan §1a (causes C1-C4)](../../experiments/2026-11-29-commit-guard-safety/plan.md)
- [Open gaps](open-gaps.md) rows 504-506; [roadmap](roadmap-standard.md) P15-91, P15-92, P15-93
- [Per-session risk control](per-session-risk-control.md), [F1 guarantee scope](f1-guarantee-scope.md), [E2 frontier write-up](frontier-e2-self-teaching.md)
- [Learn then Test](../concepts/learn-then-test.md), [ACI](../concepts/adaptive-conformal-inference.md), [abstention floor](../concepts/abstention-floor.md), [Kotte 2026 feasibility frontier](../sources/kotte-crc-feasibility.md)
