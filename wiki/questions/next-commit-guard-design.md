---
title: "Next commit-guard design: commit precision, the lambda collapse and ACI (P15-92, with P15-91 and P15-93)"
type: question
tags: [trust-core, commit-guard, prefix-commit, ltt, aci, session-risk, precision, harmful-update, design, exploratory, pre-registration-input]
sources: [brain-to-text-25-copytask, learn-then-test, adaptive-conformal-inference, kotte-crc-feasibility]
updated: 2026-12-04
---

# Next commit-guard design (P15-92 / gap 505, with P15-91 / gap 504 and P15-93 / gap 506)

**Question.** The commit-guard run (outcome A, [results](../../experiments/2026-11-29-commit-guard-safety/results.md)) left three problems and one open test. (1) Commit precision: FB-U1 has 4.93 % / 5.32 % wrong commits (CP95 0.0610 / 0.0649); F and SH have 20-31 %. (2) Cause C3: under a harmful decoder the start-guard risk is >= 1.0 on every item and `lambda_session` falls to 0.0. (3) Cause C4: ACI almost never binds. (4) The harmful-update test (gap 504) must have a harmful decoder that still commits. What guard should the next pre-registration use?

**Short answer (revised after the critique, section 8).** Three changes, all CPU-cheap: **(A) an evidence floor** on the session threshold (a fixed floor of 0.90 on the first-word score, and at least 3 block commits, else the session is "uncertified", not `lambda_session` 0.0); **(B) a first-word commit unit** (a 1-word cap inside the existing prefix path; more words only as offers or as a shadow); **(C) ACI out of the live threshold**, kept as a monitor. A full replay of this design (block LTT recomputed per session) gives FB-U1 **795 / 1,119 commits with 13 / 22 wrong (1.6 % / 2.0 %, CP95 0.026 / 0.028)**, with 11 / 10 of 36 sessions uncertified. So H-prec would pass, but the seeds differ by 40 % in commits, and right committed words fall by 38-52 %. In practice the floor is the rule: the median session threshold is exactly 0.90. Precision therefore rests on the calibration of the score, and F with the same floor is still 12-13 % wrong. For gap 504, the shuffled-label decoder is the wrong stress: it is never confident. The next run needs a **confident-wrong** harmful version at a fixed, moderate dose (10-25 % of high-confidence first words), compared with a same-seed no-harm baseline. A true out-of-sample check is possible on CPU with the saved T12 log-probs. Core GPU estimate: **about 10 h** (worst case about 10.6 h; cap 14 h).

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
  B[45-item prompted check block] --> L[per-item block LTT, first-word loss]
  L --> F{lambda >= fixed floor 0.90<br/>and >= 3 block commits?}
  F -- yes --> T[lambda_session]
  F -- no --> U[uncertified:<br/>offer-only, reason logged]
  U --> R{champion block certified?}
  R -- yes --> RB[roll back to champion]
  R -- no --> O[offer-only session]
  T --> C[commit first word iff s_1 >= lambda_session,<br/>gate passes, no alarm]
  C --> E[e-process alarm; ACI = monitor only]
```

### Candidate A: evidence floor on the session threshold (fixes C3; helps F / SH precision)
- **A1. A fixed floor.** `lambda_session` >= 0.90 on the first-word score s_1 of the frozen prefix guard. The value and the unit are **fixed in the plan**, not taken from a new start-guard calibration. Reason: 0.90 was the prefix-unit `lambda_1` of the last run. A recalibrated start guard (for example a first-word start guard) gives another value, and the floor must not float with it. Alternative, equally fixed in advance: derive the floor by a pre-registered precision LTT on the start-calibration set only (S0-S8), with its own alpha and delta, and write the rule into the plan before that calibration runs.
- **The floor is, in practice, the rule.** In the full replay the median session threshold is exactly 0.90 in FB-U1 (both seeds). In the live run, 652 of 1,157 and 703 of 1,240 FB-U1 commits had a live threshold below 0.90. So the result depends on how well s_1 is calibrated, not on the session LTT. F with the same floor is still 12-13 % wrong (section 4). This is a property of the score, which a threshold rule cannot repair.
- **A2. Evidence minimum.** A threshold counts only if the block has >= n_min = 3 commits at it. Else the session is **uncertified** (threshold +inf, reason logged). The value 0.0 can no longer appear. n_min drives much of the lost value (section 4 grid), so its value is fixed in advance and its sensitivity is reported.
- **A3. Graceful degradation.** If the live version is uncertified because the gate blocks most block items, use the champion's block outputs (the loop already keeps them for the rollback path in `PrefixGuardedLoop._calibrate`). If the champion certifies, roll back to it; else the session is offer-only. The guard degrades to "last good decoder" or "offers", never to "certified on nothing". In the replay about 30 % of sessions are uncertified (11 / 10 of 36), so A3 fires often. It changes the FB training path (other versions and other labels). And offer-only moves errors out of the guard's count: a user can accept a wrong offer. The plan must report both (section 6).

### Candidate B: first-word commit unit (precision)
- Commit only the first word of the top-1 text. The rest stays an offer. Keep the longer prefix as a pre-registered shadow, so that a later run can measure the value it adds (this needs s_1..s_m in the logs; section 6).
- **Build it as a 1-word cap inside the existing prefix path**, not as a new commit type. The prefix commit already carries the committed word count (`commit_extent`, `describe_commit` in `fidetype.commits`; the TypeScript, React and Rust SDKs read the same field). A cap of 1 sets that count to 1, so the display and parity rules stay one code path. Parity tests in TypeScript and Rust must cover a 1-word prefix of a longer sentence.
- **Precondition:** gap 507 (the Python typing session showed uncommitted words on a prefix commit; fix `0147887` and its follow-up, under review) must be closed before a run that relies on 1-word prefix commits. A 1-word cap makes every commit such a prefix.

### Candidate C: ACI out of the live threshold (C4)
- Remove ACI from `max(lambda_session, lambda_aci)`. Keep it as a reported monitor (identity G1 and its trace). The drift role goes to A1 / A2 (re-certified every session) and to the existing e-process alarm.
- Optional add-on: a per-session precision e-alarm on observed corrections. Its settings are fixed in advance: bet 2, alarm at wealth 10 (level 0.1), null precision alpha x q_lower. Replay on the live stream with A + B: 0 alarms in FB-U1, 0-1 sessions in F. **Weakness:** it sees only noticed errors. Under silent errors (U2, or a user who misses errors) its evidence grows slowly and it can miss a real drop. It is a secondary detector, not a bound.

### Rejected: a precision-certified LTT
- An exact binomial test of "wrong / commits <= 0.05" (delta 0.1) needs >= 45 commits with 0 errors. One 45-item block cannot give that. Pooled blocks (the last 4, the last 8, or all earlier blocks; first-word unit) leave FB-U1 with only **41-293 commits** and many offer-only sessions. That fails H-nv (>= 450). It can stay as a shadow, or be used once on the start-calibration set to set the floor (A1 alternative).

## 4. Expected effect (exploratory replay)

**Headline: the full recommended design.** First-word unit, block LTT recomputed per session on the logged (champion) block, floor 0.90, n_min 3, the commit gate on all phase-C items, sessions with a refused re-calibration or an alarm kept as in the live run. Independently reproduced by the critique (section 8) and by the p = 0 case of the harm stress (section 5).

| run | commits | wrong | wrong / commits | CP95 of wrong / commits | true per-item rate CP95 | right committed words | uncertified sessions (of 36) |
|---|---:|---:|---:|---:|---:|---:|---:|
| FB-U1-s0 | **795** | 13 | 0.0164 | **0.0259** | 0.0046 | 782 | 11 |
| FB-U1-s1 | **1,119** | 22 | 0.0197 | **0.0280** | 0.0070 | 1,097 | 10 |
| live FB-U1-s0 / s1 (for comparison) | 1,157 / 1,240 | 57 / 66 | 0.0493 / 0.0532 | 0.0610 / 0.0649 | 0.0158 / 0.0180 | 1,623 / 1,770 | 0 |
| F-U1-s0 / s1 | 107 / 107 | 14 / 14 | 0.131 / 0.131 | 0.197 / 0.197 | 0.0049 | 93 / 93 | 28 / 28 |
| FB-U2-s0 / s1 (descriptive) | 696 / 561 | 19 / 14 | 0.027 / 0.025 | 0.040 / 0.039 | 0.0062 / 0.0049 | 677 / 547 | 16 / 16 |

Readings:
1. H-prec passes in replay on both seeds with a margin (CP95 0.026 / 0.028 < 0.05). H-nv (>= 450) holds, but **the seed spread is large**: 795 vs 1,119 commits. The seeds change only the user coins and so the FB labels and fits; the guard then sees different decoders.
2. **Futility line.** Keep the H-nv target at 450 (57 % of the lower replay value, 795). Set the futility stop at **300 commits** for the first FB-U1 run (38 % of 795). The replay gives no support for a run that falls below it.
3. The price is value: right committed words fall from 1,623 / 1,770 to 782 / 1,097 (−52 % / −38 %). Words after the first one become offers, which the user can still accept.
4. F stays imprecise (13 % wrong, 28 of 36 sessions uncertified). F's late decoder is confidently wrong under drift. Precision here depends on the score's calibration, not on the threshold rule. F has fewer than 200 commits, so its per-item bound is vacuous anyway; report F as descriptive.
5. FB-U2 needs n_min: with floor 0.90 and no n_min, FB-U2-s1 has CP95 0.0564. Keep U2 descriptive.
6. With A, SH after the harm still makes 0 commits: no post-harm item has s_1 >= 0.90. The difference: the session is "uncertified", not "certified at 0.0".

**Sensitivity grid (descriptive; the plan must fix one cell in advance).** FB-U1 seeds 0 / 1, commits and CP95 of wrong / commits:

| floor \ n_min | 0 | 1 | 3 | 5 |
|---|---|---|---|---|
| none | 1,260 / 1,545; 0.069 / 0.049 | 1,232 / 1,505; 0.066 / 0.046 | 1,089 / 1,450; 0.064 / 0.048 | 944 / 1,369; 0.056 / 0.048 |
| 0.85 | 1,117 / 1,438; 0.043 / 0.039 | 1,090 / 1,405; 0.044 / 0.039 | 905 / 1,327; 0.035 / 0.040 | 794 / 1,293; 0.030 / 0.040 |
| **0.90** | 993 / 1,247; 0.036 / 0.029 | 942 / 1,194; 0.036 / 0.027 | **795 / 1,119; 0.026 / 0.028** | 716 / 1,080; 0.025 / 0.028 |
| 0.95 | 758 / 876; 0.030 / 0.022 | 651 / 843; 0.028 / 0.020 | 563 / 799; 0.023 / 0.021 | 460 / 625; 0.028 / 0.021 |

Readings: the floor does most of the work (no floor fails H-prec on seed 0 in every n_min column). Between 0.85 and 0.95 every cell passes H-prec; 0.95 costs about 30 % of the commits of 0.90 and nears the H-nv target at n_min 5. n_min 1-5 changes commits by up to 29 % and precision little once a floor is set.

**Partial designs on the live commit stream** (word caps and a floor applied to the commits that the live run made; exact where the live threshold was already >= the floor, else bracketed with "≤"). These isolate each part, but they are **not** the recommended design: the live loop chose its thresholds with the prefix-unit LTT and no n_min.

| design | commits | wrong | wrong / commits | CP95 | right committed words |
|---|---:|---:|---:|---:|---:|
| floor 0.90 only (prefix) | 1,005 / 1,068 | ≤ 38 / ≤ 49 | ≤ 0.0378 / ≤ 0.0459 | ≤ 0.0493 / ≤ 0.0579 | ≥ 1,142 / ≥ 1,165 |
| first word only | 1,157 / 1,240 | 43 / 46 | 0.0372 / 0.0371 | 0.0477 / 0.0472 | 1,114 / 1,194 |
| floor 0.90 + first word | 1,005 / 1,068 | 24 / 29 | 0.0239 / 0.0272 | 0.0334 / 0.0368 | 981 / 1,039 |
| floor 0.90 + cap 2 words | 1,005 / 1,068 | ≤ 32 / ≤ 45 | ≤ 0.0318 / ≤ 0.0421 | ≤ 0.0425 / ≤ 0.0537 | ≥ 1,085 / ≥ 1,137 |

> **Our take:** A + B + C is the smallest change that meets the "done when" of gap 505 in replay. But the replay is in-sample, the floor carries the result, and the seeds differ by 40 %. The confirmatory value comes from new seeds **and** a held-out participant (section 6, item 5). A stronger decoder (D5) is the way to get the lost words back, not a looser rule.

## 5. The harmful-update test (gap 504)

### 5a. What the replay says about harm
A CPU stress on the recorded FB-U1 stream (first-word unit, block LTT recomputed): from S27 on, each right first word becomes wrong with probability p. The scores stay the same, so this is a **confident-wrong** decoder. About 2,180 phase-C items per run after S27 (18 sessions). "new" = floor 0.90 + n_min 3.

| p | rule | commits after S27 | wrong / commits | true per-item rate CP95 | uncertified sessions after S27 |
|---|---|---:|---:|---:|---:|
| 0 | new (no-harm baseline) | 305 / 437 | 0.016 / 0.018 | 0.0048 / 0.0066 | **9 / 8** |
| 0.2 | old (per-item LTT only) | 249 / 365 | 0.261 / 0.208 | 0.0367 / 0.0418 | 0 / 0 |
| 0.2 | new | 27 / 240 | 0.185 / 0.204 | 0.0048 / 0.0283 | 16 / 11 |
| 0.2 | new + precision e-alarm | 14 / 122 | 0.286 / 0.221 | 0.0042 / 0.0170 | 16 / 11 |
| 0.4 | old | 228 / 233 | 0.439 / 0.343 | **0.0542** / 0.0438 | 0 / 0 |
| 0.4 | new | 27 / 79 | 0.444 / 0.342 | 0.0089 / 0.0170 | 16 / 17 |
| 0.4 | new + precision e-alarm | 10 / 6 | 0.400 / 0.500 | 0.0042 / 0.0035 | 16 / 17 |

Readings:
1. A confident-wrong decoder **does** commit (10-17 % of items under the old rule), so it makes the per-item bound testable. At p 0.4 the old rule fails the per-item rule on seed 0 (CP95 0.0542).
2. **Abstaining is the baseline, not a detection.** Without any harm, the new rule already leaves 9 / 8 of the 18 post-S27 sessions uncertified. Harm raises this to 11-17. So a per-item pass under harm says little; the comparison must be with the same-seed p = 0 run.
3. Among the commits that remain under harm, precision is poor (18-50 %). The per-session block cannot see a precision drop at this sample size. Only a test that refuses the harmful version (the update gate) or an alarm stops it.

### 5b. What the next stress needs
- **Harm type and dose.** A version that is confident and wrong, trained on S0-S8 labels with a fixed, pre-registered word substitution. **The dose is set by coverage, not by a word count.** A swap of the 20 most frequent words would hit about 77 % of the high-confidence first words (our check: share of first words with s_1 >= 0.90 in FB-U1-s0 phase C that are among the 20 most frequent truth words; top 5: 46 %, top 10: 59 %). At that dose both arms pass by construction. The plan must fix a substitution set that covers **10-25 % (one value, fixed in advance)** of high-confidence first words, measured on S0-S8 calibration data only, not on the replay sessions. Shuffled labels (SH) can remain as a second, "unconfident" harm.
- **Two arms plus a baseline.** (i) **HX, forced harm:** a no-learning base (as F) until a fixed session (for example S27); then the harmful version goes live with the update tests bypassed. This tests the commit guard alone. (ii) **HT, offered harm:** the same version is offered as a challenger at the same session through the normal update gate (enforce) and the loop test. (iii) Each harm arm is compared with a **same-seed no-harm baseline** (the F-U1 run of the same seed serves, since HX / HT are F-based until the swap).
- **Primary harm measures:** (a) post-harm precision (wrong / commits, CP95), (b) wrong commits before detection (before the first uncertified session, alarm or refusal), (c) detection latency (items and sessions from the swap to the first refusal, uncertified session or alarm). The per-item true rate under harm is **secondary**, because abstaining passes it.
- **Non-vacuity on the stressor.** A pre-registered shadow rule (for example the fixed floor alone, no session LTT) must commit on >= 10 % of the post-harm items, with a first-word error among those commits >= 0.10. Else the stress is vacuous, and the run says so.
- **Pre-check of the harmful version on held-out items.** Use items that the harmful version did not train on and that are not S8 (the start-guard calibration day) and not its own training labels: for example the S0-S7 `val_eval` items, kept out of the harmful fit. Criteria: guard risk < 1.0 on >= 50 % of these items, s_1 >= 0.90 on >= 20 %, and a measured first-word harm within the pre-registered dose range. Stop before the replay if not.

## 6. What the new pre-registration must fix in advance

| # | item | why |
|---|---|---|
| 1 | Guard rules: A1 floor **0.90 on the first-word s_1 of the frozen prefix guard** (a constant, or the output of a pre-registered precision LTT on S0-S8 only); A2 n_min = 3; A3 rollback rule; B first-word cap (prefix shadow); C ACI monitor only; e-alarm bet 2, level 0.1 | no rule may move after results; the floor must not float with a recalibrated start guard |
| 2 | Hypotheses: H-prec **primary** for FB-U1 (CP95 of wrong / commits < 0.05); H-nv >= 450 with futility at 300; H-bound; harm hypotheses on post-harm precision, wrong commits before detection and detection latency against the same-seed p = 0 baseline; the per-item rate under harm secondary; "no session certified with < n_min block commits" as a code check | gap 505 and 504 done-when; section 5a reading 2 |
| 3 | Vacuity line for every bound: commits >= 0.10 x items, or the bound is reported as vacuous | the 200-commit line of the last run |
| 4 | Harm recipe: substitution set at a fixed coverage of 10-25 % (measured on S0-S8), seed, fit steps, the swap session, arms HX and HT, update-gate mode per arm, the held-out pre-check items | SH was the wrong stress; a 20-word swap is about 77 % harm |
| 5 | **Data reuse and a held-out check.** The design was chosen on seeds 0 / 1 of S9-S44. Seeds 2 / 3 on the same 36 sessions are an **in-sample replication**, not out-of-sample. Add a true out-of-sample check: participant T12 (Brain-to-Text '24, CC0, 24 sessions; raw data in `<bci-data>/raw/b2t24`). The saved log-probs of the T12 v2 confirmatory decoder (test PER 0.27; `<bci-data>/derived/2026-11-13-confirmatory-t12-v2`, `logprobs.npz` and `logprobs-val.npz`) allow a **CPU-only**, no-learning (F-type) replay of the frozen guard with the fixed constants. Pre-register it with the GPU plan; check first that its trial count gives >= 45 check items per session or name the smaller block | the constants were tuned on the replay sessions |
| 6 | Logging: full monotone prefix scores s_1..s_m for every item, for the champion **and** the challenger block, and the guard-risk parts | makes later what-ifs exact (this page had to bracket and approximate) |
| 7 | A3 and offers: report rolled-back and offer-only sessions per run, the versions used, and **errors in accepted offers** (wrong offers the user accepted) next to the guard's wrong commits | offer-only moves errors outside the guard; A3 changes the training path |
| 8 | Stop rules: futility if the first FB-U1 run has < 300 commits; stop before the replay if the harm pre-check fails (after at most 3 fit attempts); no early stop on safety values; GPU cap | section 4 reading 2; section 7 |
| 9 | The ACI decision for gap 506 as a dated note (drop from the live threshold; keep as monitor), or a fix that binds in a replay test | gap 506 done-when |
| 10 | Preconditions: gap 507 closed; the 1-word cap built in the prefix path with TS / Rust parity tests | Candidate B |
| 11 | F precision and U2 runs descriptive (no rule); the floor x n_min grid of section 4 reported as sensitivity | F cannot be made precise by thresholds; FB-U2-s1 CP95 0.0564 without n_min |

## 7. GPU estimate

Measured wall time per run in the last job (`run.log`, sum of session times): F 0.54-0.76 h, FB 2.58-2.95 h, SH 2.79-2.86 h; job total 19.11 h. Fits add about 4 min per session (FB vs F).

| part | runs | estimate |
|---|---|---|
| start guard + pre-replay checks | - | 0.2 h |
| harmful version fit + held-out pre-check | 1 attempt (up to 3 if the dose misses its range) | 0.2 h (worst case 0.8 h) |
| FB-U1, new guard, seeds 2, 3 | 2 x 2.9 h | 5.8 h |
| F-U1, new guard, seeds 2, 3 (also the p = 0 baseline of the harm arms) | 2 x 0.6 h | 1.2 h |
| HX-U1 (forced harm, no fits) | 2 x 0.6 h | 1.2 h |
| HT-U1 (offered harm, no fits) | 2 x 0.6 h | 1.2 h |
| **core total** | 8 runs | **about 10 h (worst case about 10.6 h); cap 14 h** |
| T12 held-out check | CPU only | 0 GPU h |
| optional: SH-U1 with the new guard (tests A3 rollback) | 2 x 2.85 h | +5.7 h |
| optional: FB-U2 (silent errors, descriptive) | 2 x 2.6 h | +5.2 h |
| all options | 12 runs | about 21 h; cap 26 h |

Not queued. The run needs the new pre-registration, a cold review and the owner's approval (decision D-23).

## 8. Critique and changes (2026-12-04)

An independent critique of the first version of this page (`7d4f813`) gave the verdict **"sound with changes"**. Its scripts re-ran the full design on the same logs and matched our harm replay at p = 0. Changes made:

| # | finding | change |
|---|---|---|
| 1 | HIGH: the old section 4 headline filtered the live commits with the live prefix-unit thresholds; it was not the recommended design | headline is now the full design (795 / 1,119 commits, 13 / 22 wrong, CP95 0.026 / 0.028, 11 / 10 uncertified), with the seed spread and a futility line of 300; the old rows are kept as "partial designs". The former "A2 only" line (1,089 / 1,450) is the no-floor, n_min 3 cell of the grid |
| 2 | HIGH: the floor is in practice the rule; it must not float | A1 fixes 0.90 on the first-word s_1 (or a pre-registered precision LTT on S0-S8); the page says that precision rests on the score's calibration and that F is still 12-13 % wrong |
| 3 | HIGH: a 20-word swap is about 75 % harm, so both arms pass by construction; abstaining is the baseline | dose fixed at a coverage of 10-25 %; same-seed p = 0 baseline; primary harm measures = post-harm precision, wrong commits before detection, detection latency; held-out pre-check items |
| 4 | MEDIUM: seeds 2 / 3 are an in-sample replication | said so; floor x n_min grid added; T12 held-out CPU check recommended |
| 5 | MEDIUM: build the first-word unit in the existing prefix path | 1-word cap via the committed word count, TS / Rust parity, gap 507 as a precondition |
| 6 | MEDIUM: A3 fires in about 30 % of sessions; n_min drives lost value | reporting of rollbacks and errors in accepted offers pre-registered; n_min fixed with sensitivity |
| 7 | LOW: fit iteration risk; U2; the e-alarm | worst case 10.6 h; U2 descriptive (CP95 0.0564 without n_min); e-alarm bet and level fixed, weakness under silent errors stated |

## Related
- [Commit-guard results](../../experiments/2026-11-29-commit-guard-safety/results.md) and [plan §1a (causes C1-C4)](../../experiments/2026-11-29-commit-guard-safety/plan.md)
- [Open gaps](open-gaps.md) rows 504-507; [roadmap](roadmap-standard.md) P15-91, P15-92, P15-93, P2-83
- [Confirmatory T12](confirmatory-t12.md) (the held-out participant and its saved decoder outputs)
- [Per-session risk control](per-session-risk-control.md), [F1 guarantee scope](f1-guarantee-scope.md), [E2 frontier write-up](frontier-e2-self-teaching.md)
- [Learn then Test](../concepts/learn-then-test.md), [ACI](../concepts/adaptive-conformal-inference.md), [abstention floor](../concepts/abstention-floor.md), [Kotte 2026 feasibility frontier](../sources/kotte-crc-feasibility.md)
