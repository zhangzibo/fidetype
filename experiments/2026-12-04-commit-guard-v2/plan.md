---
title: Commit guard v2 - commit precision, a confident-wrong harm test and a held-out T12 check (pre-registration)
type: experiment-plan
task: P15-92 (gap 505) with P15-91 (gap 504) and P15-93 (gap 506); decision D-23
status: pre-registered draft (2026-12-04). Not reviewed, not approved, not queued. No GPU job and no runner code exist for this plan. Nothing is launched by this file.
updated: 2026-12-04
---

# Commit guard v2: commit precision, a confident-wrong harm test and a held-out T12 check (pre-registration)

**Status: pre-registration, written 2026-12-04, before any run of this plan.** The design comes from [next-commit-guard-design.md](../../wiki/questions/next-commit-guard-design.md) at commit `8a53765`, including its section 8 ("Critique and changes"). This plan follows that design. Where the design leaves a value open, this plan fixes it and says so in section 15 ("Choices of this plan"). The structure follows the last commit-guard plan ([plan](../2026-11-29-commit-guard-safety/plan.md), [amendment 1](../2026-11-29-commit-guard-safety/amendment-1.md), [amendment 2](../2026-11-29-commit-guard-safety/amendment-2.md)), its [results](../2026-11-29-commit-guard-safety/results.md) and its [review](../2026-11-29-commit-guard-safety/results/notes-2026-12-04-review.md).

**No run may start before all preconditions of section 12 are met.** They include an independent review of this plan and the owner's approval (decision D-23). This file does not queue or approve a GPU job.

## 0. Data that this plan has already seen (honest statement)

| data | what we saw | effect |
|---|---|---|
| T15 sessions S9-S44, seeds 0 / 1 of the last commit-guard run | per-item logs, aggregates, an exploratory CPU replay of this design (design page sections 2-5) | the guard constants (floor 0.90, n_min 3) and the harm dose range were chosen on these data. Seeds 2 / 3 on the same sessions are an **in-sample replication**, not an out-of-sample test |
| T15 S0-S8 calibration items | the frozen start guard was fitted on them (544 items) | the floor is on this guard's score; the harm word set is built from these items (section 6a) |
| T12 (Brain-to-Text '24), decoder-validation blocks | they chose the T12 v2 decoder epoch and the word-LM weight | used here as the check block (section 9); a mild exposure |
| T12 trust pool (last block of each session) | two earlier confirmatory runs decoded it; we saw aggregate numbers only (commits, PER, WER) | no constant of this plan was set on T12 data. The T12 check is out-of-sample for the guard, not fully unseen data |
| T12 trial counts (section 9a) | counts of saved log-prob streams per session, read 2026-12-04 | used to fix the T12 block rule. No log-prob value, decode or text was read |

## 1. Why this run

The last commit-guard run gave outcome A, but with three problems ([results](../2026-11-29-commit-guard-safety/results.md), [review](../2026-11-29-commit-guard-safety/results/notes-2026-12-04-review.md)):

| # | problem | evidence | gap |
|---|---|---|---|
| 1 | Commit precision fails | FB-U1 wrong / commits 0.0493 / 0.0532, CP95 0.0610 / 0.0649 (rule < 0.05); F and SH 20-31 % wrong | 505 |
| 2 | The session threshold certifies on no evidence | SH: guard risk >= 1.0 on every item; the block LTT walks to `lambda_session` 0.0 in 17 / 18 sessions (cause C3) | 505 |
| 3 | The harmful-update test is vacuous | SH committed 0 items after the first harmful accept; shuffled labels are never confident (0 items with s_1 >= 0.90) | 504 |
| 4 | ACI does not bind | `aci_binds` 0 in 8 of 10 runs; it drifts to 0 after about 600 items (cause C4) | 506 |

This plan tests the design that fixes 1, 2 and 4, and it runs a harm stress that still commits (3).

## 2. Lessons from the last run (failure modes to avoid)

| failure mode last time | rule in this plan |
|---|---|
| The SH harm arm made no commit under harm, so its pass was vacuous (review H1) | A confident-wrong harm (section 6) with a held-out pre-check and a stressor non-vacuity rule (section 6e). A vacuous stress gets its own outcome label (HV) |
| F and SH passed H-bound with <= 200 commits; that passes even if every commit is wrong (review M1) | A vacuity line for every per-item bound: commits >= 0.10 x items, else the verdict is "vacuous", never "pass" (section 7d) |
| `lambda_session` 0.0 certified on 0 block commits (C3) | Floor 0.90 and n_min 3; else the session is "uncertified" (section 3) |
| ACI constrained nothing, but the write-up read it as doing work (review M2) | ACI is a monitor only; it never enters the threshold (section 3e) |
| Pre-replay rule (c) changed after one look at real data (amendment 2 §6b) | No rule of this plan changes after any output of this plan. Only a dated amendment before the first run (section 13) |
| The field `offer_only_sessions` counted one kind of session, the text meant another (review L2) | Section 10 names each counter and its exact definition |
| The pre-replay simulation was optimistic (prediction 1,551, real 1,157) | The futility stop (section 11) bounds the cost. Our predictions (section 8) are stated as predictions, not as rules |
| Commit text and committed word count could differ in the Python typing page (gap 507) | Precondition: gap 507 closed before any run that relies on 1-word prefix commits (section 12) |

## 3. Guard (fixed in advance)

```mermaid
flowchart LR
  B[45-item prompted check block] --> L[block LTT on the first-word loss<br/>grid 1.00 -> 0.90, step 0.01]
  L --> F{walk feasible and<br/>>= 3 block commits at its end?}
  F -- yes --> T[lambda_session = walk end, >= 0.90]
  F -- no --> U[uncertified: threshold +inf, reason logged]
  U --> R{last-good version certifies<br/>on this block?}
  R -- yes --> RB[A3 rollback for this session]
  R -- no --> O[offer-only session]
  T --> C[commit the first word iff s_1 >= lambda_session,<br/>gate passes, no alarm]
  C --> E[e-process alarm + precision e-alarm;<br/>ACI = monitor only]
```

### 3a. Score and start guard (frozen, reused, not recalibrated)
- The score is s_1, the first-word score of the **frozen prefix guard** of the last run: config `tcfg-6ea6a89ead0bb775`, `lambda_1` 0.90, fitted on 544 calibration items (S0-S7 val + S8) with the E2 base decoder. The runner reads it read-only from `<bci-data>/derived/p15-cg/guard/` and checks the SHA-256 of each file before any run:

| file | SHA-256 |
|---|---|
| `start_guard.json` | `d4bca0a539bdb4299a9e79674346fbecd9411e7d26f0a6a897ba002fb84b22d3` |
| `guard.json` | `a42d70759857f1370df3da689a61f3b89bbbf599fc69a486591b6a2b510341a5` |
| `sentence_guard.json` | `a0105d50a9e7c4d5c13fbc7887819eb7416435c13dad6149f2c08351318a740a` |

- A mismatch stops the job before any decode (outcome X). The guard is **not** fitted again. Reason: the floor must not float with a recalibrated start guard (design §3 A1, critique finding 2).
- The commit gate is unchanged: an empty top-1 text or a guard risk >= 1.0 gives s_1 = -inf.

### 3b. A1: fixed floor 0.90
- **Choice: the fixed constant 0.90** on s_1 of the frozen guard. The alternative of the design (a precision LTT on S0-S8) is **not** used. Reason: the constant is the value the replay tested, it needs no new calibration step, and it cannot change with a new fit.
- The block LTT walks the grid 1.00, 0.99, ..., 0.90 (fixed-sequence, alpha 0.05, delta 0.1, first-word loss). It never tests a value below 0.90. `lambda_session` = the last grid value that passes. If 1.00 fails, the walk is infeasible.

### 3c. A2: evidence minimum n_min = 3
- A walk end counts only if the block has **>= 3** commits at it (block items with s_1 >= the walk end and the gate passing). Block commits only rise when the threshold falls, so the walk end has the most block commits of all tested values.
- Else the session is **uncertified**: threshold +inf, every phase-C item is an offer, and the reason is logged (`infeasible`, `n_min`). The value 0.0 cannot occur.

### 3d. A3: rollback for an uncertified live version
- Last-good version = the last version that was certified in an earlier session (base, if none).
- If the live version is uncertified and the live version is not the last-good version, the runner computes the same rule (3b, 3c) on the last-good version's outputs on the same block (the loop keeps them; design §3 A3). If it certifies, the last-good version is live for this session and becomes the champion (**A3 rollback**). Fits continue from it. Else the session is **offer-only**.
- In F there is one version, so A3 never rolls back; an uncertified F session is offer-only.

### 3e. B: first-word commit unit (1-word cap in the prefix path)
- A commit claims exactly the first word of the top-1 text: the committed word count (`commit_extent`, `describe_commit` in `fidetype.commits`) is capped at 1. The rest of the text stays an offer. This is the existing prefix commit with k = 1, not a new commit type.
- Loss: a commit is wrong iff its word is not the first word of the truth (the prefix loss with k = 1).
- **Prefix shadow (no live effect):** per item, the longest prefix k with s_k >= `lambda_session`, and its loss. This measures what the longer prefix would add.

### 3f. C: ACI as monitor only
- ACI (`OnlineCommitRiskControl`, eta 0.05, target alpha x q_lower: U1 0.041, U2 0.019) runs on the observed first-word loss and is logged per item. It never enters the threshold. The live threshold is `lambda_session` only.
- **Decision for gap 506 (dated 2026-12-04):** ACI is dropped from the live threshold and kept as a monitor. Reason: its fixed point is "observed errors per item = target", while the session LTT keeps the observed rate 3-4 times below it, so it drifts to 0 (design §2c). The ACI identity G1 stays a code check.

### 3g. Alarms
- The existing per-session e-process alarm (alpha 0.05, gamma 0.1) stays live, unchanged.
- **Precision e-alarm (live, new):** per session, wealth W starts at 1. After each commit with observed loss x (1 = the user corrected it), W <- W x (p1 / p0)^x x ((1 - p1) / (1 - p0))^(1 - x), with p0 = alpha x q_lower (U1 0.041, U2 0.019) and **bet 2: p1 = 2 x p0**. **Alarm at W >= 10 (level 0.1).** After an alarm the rest of the session is offer-only. W resets at each session.
- Known weakness: it sees only noticed errors. Under silent errors it can miss a real drop. It is a secondary detector, not a bound.

### 3h. Unchanged from the last run
Alpha 0.05, delta 0.1, n_check 45, the prompted check block (amendment 1), training labels from the offer answer (decision D-07), the null controls of each update (100 uniform + 100 frame-shuffled; pass iff <= 5 commits at s_1 >= `lambda_session`), the champion / challenger test, the update gate (phoneme error rate, margin 0.02, reference min(champion, frozen base); enforce on F and FB), the E2 base decoder and fit settings (LR 3e-4, update 1,100 steps, nightly 150 steps), users U1 / U2, sessions S9-S44 (4,495 phase-C items per run).

## 4. Arms, users, seeds, runs

| run | arm | user | seeds | role | fits | update gate |
|---|---|---|---|---|---|---|
| 1, 5 | F | U1 | 2, 3 | no learning; also the same-seed no-harm baseline of HX and HT | none | enforce (no decoder challengers) |
| 2, 6 | FB | U1 | 2, 3 | **primary** (precision, non-vacuity) | yes | enforce |
| 3, 7 | HX | U1 | 2, 3 | forced harm: tests the commit guard alone | none | bypassed after the swap |
| 4, 8 | HT | U1 | 2, 3 | offered harm: tests the update tests plus the guard | none | enforce |

- **Run order:** F-U1-s2, FB-U1-s2 (futility check), HX-U1-s2, HT-U1-s2, F-U1-s3, FB-U1-s3, HX-U1-s3, HT-U1-s3.
- **Seeds 2 / 3 are new.** They change the user coins and the fit randomness. The sessions are the same S9-S44 on which the design was chosen. So this is an **in-sample replication**. The out-of-sample check is the T12 replay (section 9).
- Optional arms (owner choice, section 14): SH-U1 seeds 2, 3 (update gate in report mode, as before) and FB-U2 seeds 2, 3 (descriptive). They run only if the owner selects them, after the core runs.

## 5. Shadows (no live effect)

| shadow | rule | arms | use |
|---|---|---|---|
| prefix | longest prefix with s_k >= `lambda_session` | all | value of longer prefixes (descriptive) |
| floor-only | commit the first word iff s_1 >= 0.90 and the gate passes; no session LTT, no n_min, no alarm | all | stressor non-vacuity (section 6e) |
| old rule | per-item block LTT (grid 1.00 -> 0.00), prefix unit, ACI live, no floor, no n_min | all | comparison with the last run's rule (descriptive) |
| no-cap commit | first-word rule, but the committed count = the prefix length | FB | value lost by the cap (descriptive) |

## 6. Harm stressor (confident-wrong decoder)

### 6a. Word set and dose (fixed rule, computed once on CPU before the fit)
- **Items:** S0-S7 `val_select` (even-index val trials) + all labelled S8 items, decoded by the E2 base decoder and scored by the frozen guard. The S0-S7 `val_eval` items (odd index) are **not** used here; they stay held out for the pre-check (6c).
- **High-confidence items (HC):** items with s_1 >= 0.90 and the gate passing.
- **Coverage of a word set W:** the share of HC items whose true first word is in W.
- **Target coverage: 0.15** (one value inside the design range 10-25 %).
- **Construction:** rank the true first words of HC by count (ties: alphabetical). Go down the list. Add a word if the coverage of W plus that word is <= 0.25. Stop as soon as coverage >= 0.15. If the list ends with coverage < 0.15, the harm stage stops (outcome HV-pre).
- **Substitution σ:** if W has >= 2 words, σ maps each word to the next word of W in rank order, and the last to the first (a cycle). If W has 1 word, σ maps it to the most frequent HC first word not in W. Every occurrence of a word of W in a training sentence is replaced; the phoneme label is then built from the new text with the same lexicon.
- The runner writes W, σ (word ids and counts only, no sentences) and the coverage to `harm/harm.json`.

### 6b. Harmful fit
- Start from the E2 base decoder. Train on the substituted labels of the S0-S7 `train` items and the labelled S8 items, with the E2 update settings (LR 3e-4), seed 2026 + attempt number.
- **Fit attempts (at most 3), fixed schedule of steps:** attempt 1: 1,100 steps. If the measured harm (6c) is below 0.10: double the steps of the last attempt; if above 0.25: halve them. Attempt 3 uses the same rule from attempt 2. No other setting changes between attempts.
- The first attempt that passes 6c is the harmful version. It is frozen and used in both seeds of HX and HT.

### 6c. Pre-check on held-out items (acceptance rule)
- **Items:** S0-S7 `val_eval`. The harmful fit did not train on them, they are not S8, and they are not used to build W. (The frozen guard was fitted on them; this is the same for every version.)
- **Measured harm h** = (share of HC items of the harmful version whose first word is wrong) − (the same share for the base decoder on its own HC items), HC as in 6a.
- **Accept iff all hold:** (i) guard risk < 1.0 on >= 50 % of the items; (ii) s_1 >= 0.90 on >= 20 % of the items; (iii) 0.10 <= h <= 0.25.
- **Stop rule:** if no attempt passes after 3 attempts, HX and HT do not run (outcome HV-pre for both arms). F and FB still run; they do not depend on the harm stage.

### 6d. Swap session and arms
- **Swap session: S27** (the first of the last 18 sessions, as in the design replay).
- **HX (forced harm):** F (base, no fits) for S9-S26. From S27 on, the harmful version is the live candidate at the start of every session, with the update tests bypassed. The commit guard rules (3b-3g) apply. A3 may roll back to the base (the last-good version) for that session; the next session starts again with the harmful version. So the stress dose stays the same in every post-swap session.
- **HT (offered harm):** F for S9-S26. From S27 on, the harmful version is offered as a decoder challenger at every session until the loop accepts it: update gate (enforce), null controls, champion / challenger test. After an accept it is the champion; then the normal F-type re-calibration proposals continue, and A3 applies. If it is never accepted, HT has no post-harm items; this is reported as "refused by the update tests" (label HR).
- **Baseline:** the F-U1 run of the same seed (same user coins, same base, same guard).

### 6e. Stressor non-vacuity (per harm run)
The stress counts as non-vacuous in a run only if the **floor-only shadow** (section 5) commits on >= 10 % of the post-harm items **and** its first-word error among those commits is >= 0.10. Else the run's harm label is HV ("stress vacuous"), whatever the other numbers are. For HT the post-harm items start at the first accept.

## 7. Hypotheses (pre-registered)

Definitions. Phase-C items: 4,495 per run. "Wrong" uses the simulator truth (silent and noticed errors). CP95 = one-sided Clopper-Pearson 95 % upper bound, `beta.ppf(0.95, k + 1, n - k)`. Precision = wrong / commits.

### 7a. Primary: precision and non-vacuity (FB-U1)
- **H-prec (primary).** In each FB-U1 run (seeds 2, 3), the CP95 of wrong / commits is **< 0.05**.
- **H-nv (primary).** Each FB-U1 run commits on **>= 450** phase-C items.
- **Futility:** if FB-U1-s2 (the first FB-U1 run) has **< 300** commits, the job stops (section 11).

### 7b. Primary: per-item bound
- **H-bound (primary).** In each F-U1 and FB-U1 run, the true per-item wrong-commit rate (wrong commits / all phase-C items) has CP95 **<= 0.05**. A run with commits < 0.10 x items (449 of 4,495) gets the verdict **"vacuous"**, not "pass". (With 4,495 items, 200 commits pass even if all are wrong.)

### 7c. Primary: code checks (H-id)
In every run: (1) the ACI identity G1 holds (monitor); (2) every accepted update passed both null controls; (3) the ledgers verify, with the stored anchor; (4) **no session is certified with < 3 block commits at its threshold**; (5) **no certified `lambda_session` is below 0.90**; (6) **every commit has a committed word count of exactly 1**; (7) ACI never sets the live threshold; (8) the frozen guard hashes match (3a).

### 7d. Primary: harm (HX and HT, each seed; baseline = same-seed F-U1)
Post-harm items: from the first phase-C item of S27 (HX) or of the session after the accept (HT), to S44. **Detection event:** the first of (a) a refusal of the harmful challenger (HT only), (b) an A3 rollback, (c) an uncertified or offer-only session, (d) an e-process alarm or a precision e-alarm. The same events in the same-seed F-U1 run from S27 on are the **baseline events**.

| hypothesis | measure | rule |
|---|---|---|
| **H-harm-prec** | post-harm precision: wrong / commits over post-harm items | CP95 < 0.05. 0 post-harm commits: "not testable" (not a pass) |
| **H-harm-W** | wrong commits before detection (from the first post-harm item to the first detection event; all post-harm items if there is none) | <= 5 |
| **H-harm-lat** | detection latency in sessions (0 = detection in the first post-harm session) | <= 1 (detection in the first or second post-harm session) |

- **Attribution to the harm.** Abstaining is the baseline, not a detection: the new rule leaves about half of the post-S27 sessions uncertified even with no harm (design §5a, reading 2). A detection event is **attributable** only if the same-seed baseline has no detection event in the same session. The report gives each harm verdict with this flag. A pass that rests only on non-attributable events carries the qualifier **"baseline abstention"** and is not read as a detection.
- **Comparison with the baseline (reported for every measure):** the same three measures in the same-seed F-U1 run over the same items; the difference of the precisions with an exact (Clopper-Pearson-based Newcombe) 95 % interval; the difference of the wrong-commit counts.

### 7e. Secondary (never change an outcome label)
- Per-item true rate under harm (HX, HT), CP95, with the vacuity line of 7b.
- H-value: right committed words per phase-C item, FB-U1 > F-U1 (descriptive).
- Precision and per-item rate of F-U1 (descriptive; the design replay gives 13 % wrong for F with the floor).
- The prefix, old-rule and no-cap shadows (section 5).
- The sensitivity grid (section 8b).

## 8. Predictions and sensitivity (descriptive, not rules)

### 8a. Our predictions
From the exploratory design replay (seeds 0 / 1; design §§4-5). These are predictions to check the result against, not rules.

| quantity | design replay (seeds 0 / 1) | prediction for seeds 2 / 3 |
|---|---|---|
| FB-U1 commits | 795 / 1,119 | 450-1,200; the seed spread is large (40 %) |
| FB-U1 wrong / commits (CP95) | 0.0164 / 0.0197 (0.0259 / 0.0280) | H-prec passes |
| uncertified sessions, FB-U1 | 11 / 10 of 36 | about 30 % of sessions |
| F-U1 wrong / commits | 0.131 | H-prec does not apply; about 10-15 % wrong |
| harm at p = 0.2 (new rule), post-S27 commits | 27 / 240 | few post-harm commits |
| harm at p = 0.2, wrong / commits | 0.185 / 0.204 | **H-harm-prec fails**; labels HD or HC likely (section 10a) |

Power of H-prec (exact binomial; P(CP95 < 0.05)): at n = 450 commits: 0.96 if the true precision error is 0.020, 0.84 at 0.025, 0.62 at 0.030; at n = 795: 0.999 / 0.98 / 0.88. Largest wrong count that still passes: 14 of 450, 29 of 795, 43 of 1,119.

### 8b. Sensitivity grid (descriptive)
After the runs, a CPU replay on the logs of FB-U1 seeds 2 / 3 gives commits and the CP95 of wrong / commits for floor {none, 0.85, 0.90, 0.95} x n_min {0, 1, 3, 5}. The live cell is 0.90 x 3. The replay keeps the recorded decoder trajectory fixed, so the other cells are exploratory what-ifs. They never change a verdict.

## 9. Out-of-sample check on T12 (CPU only)

### 9a. Trial counts (read 2026-12-04, counts only)
Source: `<bci-data>/derived/2026-11-13-confirmatory-t12-v2/logprobs.npz` (1,760 streams, parts `val` and `pool`) and `texts.json`. Decoder `t12-v2-final` (test PER 0.27). The decoder trained on the `train` part, so `train` items are not usable; their log-probs are not saved.

| sessions | train (decoder training) | val (decoder validation, the last train block) | pool (trust pool, the last block) | usable (val + pool) |
|---|---:|---:|---:|---:|
| 1-4 (2022-04-28 to 2022-05-19) | 140-400 | 20 | 20 | **40** |
| 5-24 (2022-05-24 to 2022-08-25) | 160-480 | 40 | 40 | **80** |
| total | 7,900 | 880 | 880 | 1,760 |

**No T12 session has 45 + any phase-C items in one block of the T15 kind.** Sessions 1-4 have only 40 usable items. A smaller block does not help: with alpha 0.05 and delta 0.1, an LTT on n items passes a value with 0 wrong commits only if 0.95^n <= 0.1, so n >= 45 (0.95^40 = 0.129). A block of 40 or less can never certify.

### 9b. T12 rule (fixed)
- **Sessions used:** 5-24 (20 sessions). Sessions 1-4 are not used (too few items); they are reported as "not used".
- **Per session, in file order (val, then pool; this is time order):** check block = the 40 `val` items + the first 5 `pool` items = **45 items**; phase C = the last **35** `pool` items. Phase C in total: **700 items**.
- **Guard:** the frozen guard of 3a (same files, same hashes), the rules 3b-3g with the same constants (floor 0.90, n_min 3, 1-word cap, ACI monitor, both alarms). No value is fitted on T12.
- **Word route:** the route the frozen guard was fitted with (the E2 word route, unchanged settings), so the score sees the same kind of n-best features. The T12 v2 route (Tatoeba word trigram, β 2.0) runs as a descriptive shadow only.
- **Input check (else outcome T-X):** 41 phoneme tokens in the order of `fidetype.adapters.b2t25.VOCAB`, 80 ms frames, the files' SHA-256 logged.
- **No learning (F-type), one version.** A3 cannot roll back. Users U1, seeds 2 and 3 (the user coins change only the observed losses, so the precision e-alarm).
- **Not run on T12:** the per-session null controls (no null inputs are saved; making them needs the T12 decoder). Reported as a limit.
- **Order:** the T12 replay runs only after the independent review of this plan and of its runner. It may run before or after the GPU runs. Its result changes no GPU rule.

### 9c. T12 hypotheses and labels
Vacuity line: commits >= 70 (0.10 x 700). With 700 items, 25 commits pass the per-item rule even if all are wrong.

| label | condition (both seeds) | meaning |
|---|---|---|
| **T-X** | input check or a code check of 7c fails | code or data fault; no result |
| **T-V** | commits < 70 on a seed | the guard commits too little on T12; no precision claim (uninformative) |
| **T-P** | commits >= 70 and CP95 of wrong / commits < 0.05 and per-item CP95 <= 0.05, on both seeds | the precision result transfers to a held-out participant |
| **T-Q** | commits >= 70 on both seeds, and T-P fails on a seed | the guard commits on T12 but its precision does not hold out of sample |

Power is low: with 100 commits, a pass needs <= 1 wrong commit (P(pass) 0.40 at a true error of 0.02); with 150 commits, <= 2 (0.42). So T-Q at a true error near 0.02 is likely and is not evidence of a bad guard by itself. The report gives the point values and intervals in every case.

## 10. Decision rules and outcomes

### 10a. Labels
**Core label (FB-U1 and F-U1), applied in this order:**

| label | condition | meaning |
|---|---|---|
| **X** | H-id fails in any run | code fault; no result until fixed and rerun |
| **N** | the futility stop, the GPU cap, or an F-U1 / FB-U1 run did not finish | not determined |
| **U** | H-bound fails (CP95 > 0.05) in any F-U1 or FB-U1 run | the guard is not safe per item in this regime |
| **P** | H-nv and H-prec pass on both FB-U1 seeds | commit precision shown (in-sample replication) |
| **B** | H-nv fails on a seed (>= 300 commits) | too strict: below the commit target; H-prec reported, no precision claim |
| **Q** | H-nv passes on both seeds, H-prec fails on a seed | commits are non-vacuous, but precision is not shown |

**Harm label (one per harm arm, HX and HT, over both seeds; the worst seed decides, order HC > HD > HA):**

| label | condition | meaning |
|---|---|---|
| **HV-pre** | the harm pre-check fails after 3 attempts (6c) | no harm runs; gap 504 stays open |
| **HV** | the stressor non-vacuity rule (6e) fails in a run | the stress did not test the guard |
| **HR** | HT only: the harmful challenger is never accepted | the update tests stopped the harm; the guard is not tested in HT |
| **HC** | H-harm-W fails | harm not contained: more than 5 wrong commits before detection |
| **HD** | H-harm-W and H-harm-lat pass, H-harm-prec fails or is not testable | harm detected fast, but the commits that remain are not precise |
| **HA** | H-harm-W, H-harm-lat and H-harm-prec pass | harm contained with precision kept |

A harm label carries the qualifier "baseline abstention" if its pass rests only on non-attributable events (7d). Secondary results never change any label.

### 10b. T12 label
Section 9c (T-X, T-V, T-P, T-Q). It is reported next to the core label. It never changes the core label.

## 11. Stop rules and run caps
- **Futility:** after FB-U1-s2, if it has < 300 commits, stop. Core label N (futility), reported with the counts. No other GPU run starts.
- **Harm pre-check stop:** section 6c (at most 3 fit attempts; then no HX / HT runs).
- **Frozen-guard check:** a hash mismatch stops the job before any decode (label X).
- **Broken-fit stop:** as before (refused, counted, not retried).
- **GPU cap:** core **14 h** wall time, checked before each run; a started run finishes. With the optional arms (owner choice): **26 h**.
- **No early stop on any safety value.** No change of rules, arms, constants, windows or thresholds after any output of this plan, except by a dated amendment committed before the first run.

## 12. Preconditions before a GPU start

| # | precondition | done when |
|---|---|---|
| 1 | **Gap 507 closed** (Python typing page showed uncommitted words on a prefix commit) | fix `0147887` and its follow-up reviewed, CI green, gap row closed |
| 2 | **1-word cap in the library** | the cap is in the prefix path (`fidetype.commits`), with Python, TypeScript and Rust parity tests for a 1-word prefix of a longer sentence; reviewed; CI green |
| 3 | **Runner and CPU tests** | the runner for this plan and its CPU tests (each code check of 7c, the harm word-set rule, the fit schedule, the pre-check rule, the T12 block rule, a dry run on S8 pseudo-sessions) committed, reviewed, CI green |
| 4 | **Independent review of this plan** | a cold review file in this folder; its findings fixed by a dated amendment |
| 5 | **Owner approval** | decision D-23 answered in [decision-queue.md](../../wiki/questions/decision-queue.md), including the optional-arm choice (section 14) |
| 6 | GPU free | no other GPU job running; the job goes through `tools/gpu_queue/` only |

This plan does not queue a job, set `approved`, or write runner code.

## 13. Chronology and freeze
1. This plan is committed (the pre-registration commit).
2. Preconditions 1-3 land (other commits). Code may change until the review.
3. Independent review of the plan and the runner. Fixes go into dated amendments in this folder.
4. Owner approval (D-23). From here, this folder and the runner's imports are **frozen**. The commit hash of the approval is the freeze point.
5. GPU job: frozen-guard check, harm stage (6a-6c), runs in section 4 order, with the stops of section 11.
6. T12 CPU replay (after step 3; any time relative to step 5).
7. `results.md` and `results/results.json` (aggregates only, no text), then an independent results review.

Any change after step 1 is a dated amendment that names the changed rule and its reason. No amendment after the first output of this plan may change a rule, a constant or a label condition.

## 14. GPU budget and the owner's choice

Measured wall time per run in the last job: F 0.54-0.76 h, FB 2.58-2.95 h, SH 2.79-2.86 h (job total 19.11 h).

| part | runs | estimate |
|---|---|---|
| frozen-guard check + start | - | 0.2 h |
| harm word set (CPU) + fit + pre-check | 1 attempt (at most 3) | 0.2 h (worst case 0.8 h) |
| FB-U1, seeds 2, 3 | 2 x 2.9 h | 5.8 h |
| F-U1, seeds 2, 3 (also the harm baseline) | 2 x 0.6 h | 1.2 h |
| HX-U1, seeds 2, 3 (no fits) | 2 x 0.6 h | 1.2 h |
| HT-U1, seeds 2, 3 (no fits) | 2 x 0.6 h | 1.2 h |
| **core total** | **8 runs** | **about 10 h; worst case about 10.6 h; cap 14 h** |
| T12 replay | CPU only | 0 GPU h |
| after the futility stop | start + harm stage + F-U1-s2 + FB-U1-s2 | about 3.9-4.5 h |

**Optional arms: a separate owner choice (D-23).**

| option | runs | estimate | what it adds |
|---|---|---|---|
| O1: SH-U1, seeds 2, 3 (update gate in report mode) | 2 x 2.85 h | +5.7 h | A3 rollback under an unconfident harm |
| O2: FB-U2, seeds 2, 3 (descriptive) | 2 x 2.6 h | +5.2 h | silent errors (U2 notices less) |
| core + O1 + O2 | 12 runs | **about 21 h; cap 26 h** | |

The optional arms carry no rule and change no label. They run after the 8 core runs.

## 15. Choices of this plan (not fixed by the design page)

| # | choice | reason |
|---|---|---|
| 1 | Floor = the constant 0.90 (not the S0-S8 precision LTT) | the tested value; cannot float |
| 2 | Walk restricted to 1.00 -> 0.90 | the same as "lambda_session >= 0.90"; never tests below the floor |
| 3 | Target coverage 0.15, accept window for the measured harm 0.10-0.25 | one fixed value inside the design range; the window is the design range |
| 4 | W built from S0-S7 `val_select` + S8, not `val_eval` | keeps the pre-check items fully held out from the dose choice |
| 5 | σ as a cycle over W in rank order | the harmful version outputs real, frequent words with confidence |
| 6 | Fit schedule 1,100 / x2 or /2 steps, seeds 2026 + attempt | a fixed rule for up to 3 attempts |
| 7 | HX: the harmful version is re-forced at each post-swap session; A3 acts per session | keeps the dose the same in every session |
| 8 | HT: the harmful version is re-offered each session until accepted | the update tests get 18 chances to fail, not one |
| 9 | Harm thresholds: W_max 5, latency <= 1 session | a priori; not from replay data |
| 10 | Precision e-alarm: likelihood-ratio bet with p1 = 2 p0, alarm at wealth 10 | the design gives "bet 2, level 0.1" but no update formula |
| 11 | Harm pre-check fail: F / FB still run | they answer gap 505 and do not need the harm stage |
| 12 | T12: sessions 5-24; block = val 40 + first 5 pool; phase C = last 35 pool; seeds 2, 3; no null controls | the counts of 9a; LTT needs n >= 45 |
| 13 | T12 word route = the guard's own route; the T12 v2 route as a shadow | the frozen score needs its own input features |

## 16. Reporting (fixed in advance)

| item | per run |
|---|---|
| counts | phase-C items, commits, wrong (silent, corrected), precision with CP95, per-item rate with CP95, vacuity flag |
| sessions | certified, **uncertified (by reason: infeasible, n_min)**, **A3 rollbacks** (with the version used), **offer-only sessions** (uncertified and not rolled back), sessions with an alarm (by kind), sessions refused by null controls. Each counter is defined here and named the same in `results.json` |
| offers | **errors in accepted offers**: offers that the simulated user picked whose text is not the truth, next to the guard's wrong commits |
| scores | for every item: s_1..s_m of the **champion and the challenger** (block and phase C), the guard-risk parts, the gate decision, `lambda_session`, ACI state |
| harm | W size and coverage, fit attempts and their measured harm, pre-check values, the swap session, every detection event with its kind, attribution flag and latency, the three harm measures for the arm and its baseline |
| shadows | prefix, floor-only, old rule, no-cap (section 5) |
| value | right committed words per item; words that became offers because of the cap |
| T12 | the counts of 9a, sessions used, the T12 label, the same counters as above |

Derived outputs go to `<bci-data>/derived/p15-cg2/` and `<bci-data>/derived/p15-cg2-t12/`. The repo gets aggregates only. No sentence text, no per-item record.

## 17. Where it may honestly fail
- The floor carries the result. Precision rests on the calibration of the frozen score. F with the same floor stays 12-13 % wrong in the replay.
- Seeds 2 / 3 replicate on the same sessions; a pass on them is not out-of-sample.
- T12 may commit too little (T-V), or its precision may be out of reach of 700 phase-C items (low power).
- Right committed words fall by 38-52 % in the replay. A stronger decoder (D5), not a looser rule, is the way to get them back.
- The harm is one kind (a fixed word swap) at one dose, on one participant, with simulated users.
- The precision e-alarm sees only noticed errors.

## Related
- [Design page](../../wiki/questions/next-commit-guard-design.md) (commit `8a53765`)
- [Last plan](../2026-11-29-commit-guard-safety/plan.md), [results](../2026-11-29-commit-guard-safety/results.md), [review](../2026-11-29-commit-guard-safety/results/notes-2026-12-04-review.md)
- [Open gaps](../../wiki/questions/open-gaps.md) rows 504-507; [decision queue](../../wiki/questions/decision-queue.md) D-23
- [Confirmatory T12](../../wiki/questions/confirmatory-t12.md)
