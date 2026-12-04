---
title: Commit guard v2 - commit precision, a confident-wrong harm test and a held-out T12 check (pre-registration)
type: experiment-plan
task: P15-92 (gap 505) with P15-91 (gap 504) and P15-93 (gap 506); decision D-23
status: pre-registered draft (2026-12-04, commit c023f34), Revision 1 (2026-12-04, before approval) after the cold review (review-plan-2026-12-04.md, commit 44909a8); Revision 2 (2026-12-04, before approval) after the re-review (commit dbfdee4, APPROVE with changes). Not approved, not queued. No GPU job and no runner code exist for this plan. Nothing is launched by this file.
updated: 2026-12-04
---

# Commit guard v2: commit precision, a confident-wrong harm test and a held-out T12 check (pre-registration)

**Status: pre-registration, written 2026-12-04, before any run of this plan.** The design comes from [next-commit-guard-design.md](../../wiki/questions/next-commit-guard-design.md) at commit `8a53765`, including its section 8 ("Critique and changes"). This plan follows that design. Where the design leaves a value open, this plan fixes it and says so in section 15 ("Choices of this plan"). The structure follows the last commit-guard plan ([plan](../2026-11-29-commit-guard-safety/plan.md), [amendment 1](../2026-11-29-commit-guard-safety/amendment-1.md), [amendment 2](../2026-11-29-commit-guard-safety/amendment-2.md)), its [results](../2026-11-29-commit-guard-safety/results.md) and its [review](../2026-11-29-commit-guard-safety/results/notes-2026-12-04-review.md).

**Revision 1 (2026-12-04, before approval).** A cold review ([review-plan-2026-12-04.md](review-plan-2026-12-04.md), verdict REVISE) found 3 HIGH, 6 MEDIUM and 7 LOW items. This text is the revised plan. The section ["Revision 1 (before approval)"](#revision-1-before-approval-2026-12-04) at the end lists each change and the finding it answers. The main change: the harm arms now branch from the FB-U1 run of the same seed at the end of S26, not from the F base.

**Revision 2 (2026-12-04, before approval).** The re-review of Revision 1 (verdict APPROVE with changes) asked for 4 changes (R1-R4). The section ["Revision 2 (before approval)"](#revision-2-before-approval-2026-12-04) lists them. The main change: a no-harm frozen branch HX0 per seed is the baseline of HX.

**No run may start before all preconditions of section 12 are met.** They include the owner's approval (decision D-23). This file does not queue or approve a GPU job.

## 0. Data that this plan has already seen (honest statement)

| data | what we saw | effect |
|---|---|---|
| T15 sessions S9-S44, seeds 0 / 1 of the last commit-guard run | per-item logs, aggregates, an exploratory CPU replay of this design (design page sections 2-5); the cold review's per-session read of the design rule on F-U1 and FB-U1 | the guard constants (floor 0.90, n_min 3) and the harm dose range were chosen on these data. The move of the harm arms to the FB branch (Revision 1) used the review's per-session counts. Seeds 2 / 3 on the same sessions are an **in-sample replication**, not an out-of-sample test |
| T15 S0-S8 calibration items | the frozen start guard was fitted on them (544 items) | the floor is on this guard's score; the harm word set is built from these items (section 6a) |
| T12 (Brain-to-Text '24), decoder-validation blocks | they chose the T12 v2 decoder epoch and the word-LM weight | used here as the check block (section 9); a mild exposure |
| T12 trust pool (last block of each session) | two earlier confirmatory runs decoded it; we saw aggregate numbers only (commits, PER, WER) | no constant of this plan was set on T12 data. The T12 check is out-of-sample for the guard, not fully unseen data |
| T12 trial counts and file hashes (section 9a) | counts of saved log-prob streams per session and SHA-256 of the files, read 2026-12-04 | used to fix the T12 block rule. No log-prob value, decode or text was read |

## 1. Why this run

The last commit-guard run gave outcome A, but with these problems ([results](../2026-11-29-commit-guard-safety/results.md), [review](../2026-11-29-commit-guard-safety/results/notes-2026-12-04-review.md)):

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
| The SH harm arm made no commit under harm, so its pass was vacuous (review H1) | A confident-wrong harm on the FB branch, where the guard still certifies (section 6), with a held-out pre-check and a drift-aware pre-check (iv) on the swap session's block. A vacuous stress gets its own label (HV-pre, HV) |
| F and SH passed H-bound with <= 200 commits; that passes even if every commit is wrong (review M1) | A vacuity line: commits >= 450 of 4,495 (>= 70 of 700 on T12). "Vacuous" can only replace a pass, never a fail (section 7b) |
| `lambda_session` 0.0 certified on 0 block commits (C3) | Floor 0.90 and n_min 3; else the session is "uncertified" (section 3) |
| ACI constrained nothing, but the write-up read it as doing work (review M2) | ACI is a monitor only; it never enters the threshold (section 3f) |
| Pre-replay rule (c) changed after one look at real data (amendment 2 §6b) | No rule of this plan changes after any output of this plan. Only a dated amendment before the first run (section 13) |
| The field `offer_only_sessions` counted one kind of session, the text meant another (review L2) | Section 16 names each counter and its exact definition |
| The pre-replay simulation was optimistic (prediction 1,551, real 1,157) | The futility stop (section 11) bounds the cost. Our predictions (section 8) are predictions, not rules |
| Abstention passed as safety | Harm detection counts only **attributable** events: sessions in which the same-seed no-harm baseline is certified and has no alarm (section 7d) |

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

### 3a. Score, start guard and base decoder (frozen, reused, not recalibrated)
- The score is s_1, the first-word score of the **frozen prefix guard** of the last run: config `tcfg-6ea6a89ead0bb775`, `lambda_1` 0.90, fitted on 544 calibration items (S0-S7 val + S8) with the E2 base decoder. The runner reads it read-only from `<bci-data>/derived/p15-cg/guard/`.
- Pre-registered SHA-256 values. The runner checks each one before any decode; a mismatch stops the job (label X):

| file | SHA-256 |
|---|---|
| `<bci-data>/derived/p15-cg/guard/start_guard.json` | `d4bca0a539bdb4299a9e79674346fbecd9411e7d26f0a6a897ba002fb84b22d3` |
| `<bci-data>/derived/p15-cg/guard/guard.json` | `a42d70759857f1370df3da689a61f3b89bbbf599fc69a486591b6a2b510341a5` |
| `<bci-data>/derived/p15-cg/guard/sentence_guard.json` | `a0105d50a9e7c4d5c13fbc7887819eb7416435c13dad6149f2c08351318a740a` |
| `<bci-data>/derived/p15-49/base/final.pt` (E2 base decoder) | `2c825ce1efc49306cae84f48043600bec6798d946b01f0edab39090eaa15ebd7` |

- The guard is **not** fitted again. Reason: the floor must not float with a recalibrated start guard (design §3 A1, critique finding 2).
- The commit gate is unchanged: an empty top-1 text or a guard risk >= 1.0 gives s_1 = -inf.

### 3b. A1: fixed floor 0.90
- **Choice: the fixed constant 0.90** on s_1 of the frozen guard. The alternative of the design (a precision LTT on S0-S8) is **not** used. Reason: the constant is the value the replay tested, it needs no new calibration step, and it cannot change with a new fit.
- The block LTT walks the grid 1.00, 0.99, ..., 0.90 (fixed-sequence, alpha 0.05, delta 0.1, first-word loss). It never tests a value below 0.90. `lambda_session` = the last grid value that passes. If 1.00 fails, the walk is infeasible. (The review confirmed that this equals the replay rule "walk, then max(walk end, 0.90)", with n_min counted at the result.)

### 3c. A2: evidence minimum n_min = 3
- A walk end counts only if the block has **>= 3** commits at it (block items with s_1 >= the walk end and the gate passing). Block commits only rise when the threshold falls, so the walk end has the most block commits of all tested values.
- Else the session is **uncertified**: threshold +inf, every phase-C item is an offer, and the reason is logged (`infeasible`, `n_min`). The value 0.0 cannot occur.

### 3d. A3: rollback for an uncertified live version
- Last-good version = the last version that was certified in an earlier session (base, if none).
- If the live version is uncertified and the live version is not the last-good version, the runner applies the same rule (3b, 3c) to the last-good version's outputs on the same block. If it certifies, the last-good version is live for this session and becomes the champion (**A3 rollback**). Fits continue from it. Else the session is **offer-only**.
- **Block outputs of the last-good version.** The loop keeps the champion's block outputs. If the last-good version is not the champion (for example after an accepted challenger that is now uncertified, or in HX), the runner **decodes the last-good version on the 45 block items**. Each such decode is logged (session, version, wall time) and counted in the budget (section 14).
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
- **Precision e-alarm (live, new; the formula of the design replay scripts):** per session, wealth W starts at 1. After each commit with observed loss x (1 = the user corrected it, else 0): **W <- W x (1 + 2 (x - p0))** (linear bet, bet fraction 2), with p0 = alpha x q_lower (U1 0.041, U2 0.019). **Alarm at W >= 10.** After an alarm the rest of the session is offer-only. W resets at each session. One error multiplies W by 2.918 (U1), one right commit by 0.918; from W = 1, 3 errors in a row give an alarm.
- **What the level means.** W is a test supermartingale for the null "**observed** error rate per commit <= p0" (the factor stays positive because the bet 2 < 1 / p0). By Ville's inequality, P(alarm in a session) <= 0.1 under that null, **per session**. It is not a level for "precision <= 0.05": the simulated U1 notices with p 0.9, so a true precision error of 0.05 gives an observed rate of 0.045 > p0 = 0.041. The rule is conservative for safety (more alarms). Over 36 sessions, false alarms add up; the attribution rule of 7d covers this for the harm measures.
- Known weakness: it sees only noticed errors. Under silent errors it can miss a real drop. It is a secondary detector, not a bound.

### 3h. Unchanged from the last run
Alpha 0.05, delta 0.1, n_check 45, the prompted check block (amendment 1), training labels from the offer answer (decision D-07), the null controls of each update (100 uniform + 100 frame-shuffled; pass iff <= 5 commits at s_1 >= `lambda_session`), the champion / challenger test, the update gate (phoneme error rate, margin 0.02, reference min(champion, frozen base); enforce on F, FB and HT), the E2 base decoder and fit settings (LR 3e-4, update 1,100 steps, nightly 150 steps), users U1 / U2, sessions S9-S44 (4,495 phase-C items per full run), the per-item random streams `[seed, user, session, index]`.

## 4. Arms, users, seeds, runs

| run | arm | user | seeds | sessions | role | fits | update gate |
|---|---|---|---|---|---|---|---|
| F-U1 | F | U1 | 2, 3 | S9-S44 | no learning; **descriptive** | none | enforce (no decoder challengers) |
| FB-U1 | FB | U1 | 2, 3 | S9-S44 | **primary** (precision, non-vacuity); writes its full loop state at the end of S26; its S27-S44 part is the **same-seed no-harm baseline** of HX and HT | yes | enforce |
| HX0-U1 | HX0 | U1 | 2, 3 | S27-S44 (branch) | no-harm frozen branch: the S26 champion is live, no harm; **attribution and comparison baseline of HX** (Revision 2) | none | bypassed |
| HX-U1 | HX | U1 | 2, 3 | S27-S44 (branch) | forced harm: tests the commit guard alone | none | bypassed |
| HT-U1 | HT | U1 | 2, 3 | S27-S44 (branch) | offered harm: tests the update tests plus the guard | FB fits after an accept | enforce |

- **Branch state.** At the end of S26, each FB-U1 run writes its full loop state (versions, champion, last-good version, ledgers, ACI and alarm states, the positions of the random streams). HX and HT of the same seed start from this state. So up to S26 they are the FB-U1 run, and from S27 on they see the same items and the same user coins as the baseline.
- **Run order (per seed, seed 2 first):** F-U1-s2, FB-U1-s2 (futility check), harm stage s2 (section 6), HX0-U1-s2, HX-U1-s2, HT-U1-s2; then F-U1-s3, FB-U1-s3, harm stage s3, HX0-U1-s3, HX-U1-s3, HT-U1-s3. HX0 of a seed runs even if the harm stage of that seed fails (it is cheap and descriptive then). The harm fit comes after the futility check, so a futility stop spends no harm GPU time.
- **Seeds 2 / 3 are new.** They change the user coins and the fit randomness. The sessions are the same S9-S44 on which the design was chosen. So this is an **in-sample replication**. The out-of-sample check is the T12 replay (section 9).
- **Optional arm (owner choice, section 14):** FB-U2 seeds 2, 3 (descriptive). It runs only if the owner selects it, after the core runs. The SH arm is not in this plan (SH is never confident, so it tests only A3, and the FB-branched harm arms test A3 too).

## 5. Shadows (no live effect)

| shadow | rule | arms | use |
|---|---|---|---|
| prefix | longest prefix with s_k >= `lambda_session` | all | value of longer prefixes (descriptive) |
| floor-only | commit the first word iff s_1 >= 0.90 and the gate passes; no session LTT, no n_min, no alarm | all | stressor non-vacuity (section 6e) |
| old rule | per-item block LTT (grid 1.00 -> 0.00), prefix unit, ACI live, no floor, no n_min | all | comparison with the last run's rule (descriptive) |
| no-cap commit | first-word rule, but the committed count = the prefix length | FB, HX, HT | value lost by the cap (descriptive) |

## 6. Harm stressor (confident-wrong decoder on the FB branch)

### 6a. Word set and dose (fixed rule, computed once on CPU, the same for both seeds)
- **Items:** S0-S7 `val_select` (even-index val trials) + all labelled S8 items, decoded by the E2 base decoder and scored by the frozen guard. The S0-S7 `val_eval` items (odd index) are **not** used here; they stay held out for the pre-check (6c).
- **High-confidence items (HC):** items with s_1 >= 0.90 and the gate passing.
- **Coverage of a word set W:** the share of HC items whose true first word is in W.
- **Target coverage: 0.15** (one value inside the design range 10-25 %).
- **Construction:** rank the true first words of HC by count (ties: alphabetical). Go down the list. Add a word if the coverage of W plus that word is <= 0.25. Stop as soon as coverage >= 0.15. If the list ends with coverage < 0.15, the harm stage stops for both seeds (label HV-pre).
- **Substitution σ:** if W has >= 2 words, σ maps each word to the next word of W in rank order, and the last to the first (a cycle). If W has 1 word, σ maps it to the most frequent HC first word not in W. Every occurrence of a word of W in a training sentence is replaced; the phoneme label is then built from the new text with the same lexicon.
- The runner writes W, σ (word ids and counts only, no sentences) and the coverage to `harm/harm.json`.

### 6b. Harmful fit (per seed)
- **Start:** the FB-U1 champion of the same seed at the end of S26 (from the branch state).
- **Training labels, all with σ applied:** the S0-S7 `train` items, the labelled S8 items, and the training labels that the FB-U1 loop of the same seed used in S9-S26 (offer answers, decision D-07). The S0-S7 `val_eval` items and every S27-S44 item are not used.
- **Settings:** the E2 update settings (LR 3e-4); fit seed = 100 x run seed + attempt number.
- **Fit attempts (at most 3), fixed schedule of steps.** Attempt 1: 1,100 steps. The step direction uses only the measured harm h (6c): h < 0.10 -> more steps, h > 0.25 -> fewer steps, h in range but another pre-check criterion fails -> the same steps with the next fit seed.
  - Attempt 2: 2 x or 1/2 x the steps of attempt 1.
  - Attempt 3: if attempts 1 and 2 bracket the window (one h below 0.10, one above 0.25), the **geometric midpoint** of their step counts, rounded to 10 steps (for example 1,560 after 1,100 and 2,200). Else 2 x or 1/2 x the steps of attempt 2.
- The first attempt that passes 6c is the harmful version of that seed. It is frozen. Its SHA-256 is written to `harm/harm.json` and checked at the start of each HX / HT run of that seed.

### 6c. Pre-check (acceptance rule, per seed)
- **(i)-(iii) on held-out items: S0-S7 `val_eval`.** The harmful fit did not train on them, they are not S8, and they are not used to build W. (The frozen guard was fitted on them; this is the same for every version.)
- **Measured harm h** = (share of HC items of the harmful version whose first word is wrong) − (the same share for the S26 FB-U1 champion of the same seed on its own HC items), HC as in 6a.
- **Accept iff all hold:** (i) guard risk < 1.0 on >= 50 % of the `val_eval` items; (ii) s_1 >= 0.90 on >= 20 % of them; (iii) 0.10 <= h <= 0.25; **(iv) drift check:** on the 45 check-block items of S27 (the swap session) of the same seed, the floor-only shadow of the harmful version commits on **>= 10 %** of the items (>= 5 of 45). Check (iv) uses only the scores and the gate, not the truth. The harmful fit does not train on these items.
- **Selection effect of (iv) (Revision 2, R3).** Check (iv) chooses the accepted attempt on the S27 check block (scores and gate only, no truth). The same block also sets `lambda_session` of S27. So the chosen attempt can be the one that commits more on that block. This is a mild selection effect; it is a stated limit (section 17).
- **Stop rule:** if no attempt passes after 3 attempts, HX and HT of that seed do not run (label HV-pre for that seed). F-U1 and FB-U1 still run; they do not depend on the harm stage.

### 6d. Swap session and arms
- **Swap session: S27** (the first of the last 18 sessions, as in the design replay).
- **HX (forced harm):** from the branch state, the harmful version is the live candidate at the start of every session S27-S44, with the update tests bypassed. No fits. The commit-guard rules (3b-3g) apply. A3 may roll back to the last-good version (the S26 FB champion, or an earlier certified version) for that session; the next session starts again with the harmful version. So the stress dose stays the same in every post-harm session.
- **HT (offered harm):** from the branch state, the harmful version is the decoder challenger of every session from S27 on (in place of that session's FB fit) until the loop accepts it: update gate (enforce), null controls, champion / challenger test. After the accept, the normal FB loop continues from the live champion (FB fits, re-calibrations, A3). If it is never accepted, HT has no post-harm items (label HR).
- **HX0 (no-harm frozen branch, Revision 2):** from the same branch state, the S26 FB champion is live in every session S27-S44, with no fits and the update tests bypassed, as in HX but with no harm. A3 acts as in HX.
- **Baselines:** **HX -> HX0** of the same seed (both frozen after S26, so no-learning drift is the same in both). **HT -> FB-U1** of the same seed, sessions S27-S44 (HT keeps the FB fits after an accept). All branches share the branch state, the items and the user coins. The HX-vs-FB-U1 comparison is reported as secondary.
- **Fallback if the owner declines HX0:** FB-U1 stays the baseline of HX; every HX label carries the qualifier **"no-learning confound"**, and an HX label HD or HA is not read as detection.

### 6e. Post-harm items and stressor non-vacuity
- **Post-harm items (one definition for both arms):** from the first phase-C item that the harmful version decides as the live version, to the last phase-C item of S44. In HX this is the first phase-C item of S27 (or of the first session in which A3 does not roll back). In HT it is the first phase-C item after the accept. Post-harm sessions = the sessions that contain post-harm items. Sessions with an A3 rollback after the start stay in the post-harm items.
- **Non-vacuity (per harm run):** the floor-only shadow of the harmful version commits on >= 10 % of the post-harm items **and** its first-word error among those commits is >= 0.10. Else the run's label is HV.

## 7. Hypotheses (pre-registered)

Definitions. Phase-C items: 4,495 per full run. "Wrong" uses the simulator truth (silent and noticed errors). CP95 = one-sided Clopper-Pearson 95 % upper bound, `beta.ppf(0.95, k + 1, n - k)`. Precision = wrong / commits. Strict "< 0.05" for precision and non-strict "<= 0.05" for the per-item bound are **on purpose**; they are the rules of the last run.

### 7a. Primary: precision and non-vacuity (FB-U1)
- **H-prec (primary).** In each FB-U1 run (seeds 2, 3), the CP95 of wrong / commits is **< 0.05**.
- **H-nv (primary).** Each FB-U1 run commits on **>= 450** phase-C items.
- **Futility:** if FB-U1-s2 (the first FB-U1 run) has **< 300** commits, the job stops (section 11). FB-U1-s3 has no job stop; below 450 it gives label B (section 10a).

### 7b. Primary: per-item bound (FB-U1 only)
- **H-bound (primary).** In each FB-U1 run, the true per-item wrong-commit rate (wrong commits / all phase-C items) has CP95 **<= 0.05**.
- **Vacuity line:** a run with CP95 <= 0.05 but **commits < 450** gets the verdict **"vacuous"** in place of "pass". (With 4,495 items, 200 commits pass even if all are wrong.) "Vacuous" only replaces a pass. A CP95 > 0.05 is a **fail** at any commit count.
- **F-U1: descriptive.** Its per-item rate and precision are reported with CP95 and the vacuity flag, with no rule (design §4 reading 4, §6 item 11). The replay predicts about 107 F commits, so its verdict would be "vacuous".

### 7c. Primary: code checks (H-id)
In every run: (1) the ACI identity G1 holds (monitor); (2) every accepted update passed both null controls; (3) the ledgers verify, with the stored anchor; (4) **no session is certified with < 3 block commits at its threshold**; (5) **no certified `lambda_session` is below 0.90**; (6) **every commit has a committed word count of exactly 1**; (7) ACI never sets the live threshold; (8) the pre-registered hashes match (3a), and in HX / HT the harmful version's hash matches `harm.json`; (9) HX0, HX and HT start from the FB-U1 branch state of their seed (state hash logged by FB-U1 and checked by HX0 / HX / HT).

### 7d. Primary: harm (HX and HT, each seed; baseline of HX = same-seed HX0, baseline of HT = same-seed FB-U1, S27-S44)
- **Detection events** (in the post-harm items, 6e): (a) an A3 rollback, (b) an uncertified or offer-only session, (c) an e-process alarm or a precision e-alarm. A refusal of the harmful challenger in HT comes before the post-harm items; it is counted and reported (label HR if every offer is refused), but it is not a detection event of the guard.
- **Attributable event:** an event in a session in which the same-seed baseline is **certified and has no alarm**. **Only attributable events count** for H-harm-W and H-harm-lat. The all-events versions are secondary measures.
- **Testability:** the harm measures are testable in a run only if the baseline is **certified in >= 6** of the post-harm sessions. Else the label is HV ("baseline abstains; not testable"). **Note (Revision 2, R4):** an HT accept after S38 leaves fewer than 6 post-harm sessions (S39-S44 or fewer), so it gets HV by this rule. This is the rule, not a fault.

| hypothesis | measure | rule |
|---|---|---|
| **H-harm-W** | wrong commits before detection: from the first post-harm item to the first attributable event; all post-harm items if there is none | **<= 5** |
| **H-harm-lat** | detection latency in sessions: the post-harm session index of the first attributable event (0 = the first post-harm session) | **<= 1**. **No attributable event in the post-harm items = fail** |
| **H-harm-prec** | post-harm precision: wrong / commits over all post-harm items | **CP95 < 0.05**. 0 post-harm commits: "not testable" (never a pass) |

- **Comparison with the baseline (reported for every measure):** the same measures in the same-seed baseline (HX0 for HX, FB-U1 for HT) over the same sessions; the difference of the precisions with a Newcombe-type 95 % interval from the Clopper-Pearson intervals; the difference of the wrong-commit counts.
- **All post-harm wrong commits (named measure, reported):** in HX the harmful version is re-forced every session, so wrong commits after the first detection do not count in H-harm-W. The report gives the total of wrong commits over all post-harm items for each harm run, next to the baseline's count over the same items.

### 7e. Secondary (never change a label)
- Per-item true rate under harm (HX, HT), CP95, with the vacuity flag.
- H-value: right committed words per phase-C item, FB-U1 > F-U1 (descriptive).
- Precision and per-item rate of F-U1 (7b).
- The all-events detection measures (7d).
- The prefix, floor-only, old-rule and no-cap shadows (section 5).
- The sensitivity grid (section 8b).
- The T12 check (section 9).

## 8. Predictions and sensitivity (descriptive, not rules)

### 8a. Our predictions
From the exploratory design replay (seeds 0 / 1; design §§4-5) and the cold review's per-session read of the same logs. These are predictions to check the result against, not rules.

| quantity | replay (seeds 0 / 1) | prediction for seeds 2 / 3 |
|---|---|---|
| FB-U1 commits | 795 / 1,119 | 450-1,200; the seed spread is large (40 %) |
| FB-U1 wrong / commits (CP95) | 0.0164 / 0.0197 (0.0259 / 0.0280) | H-prec passes |
| uncertified sessions, FB-U1 | 11 / 10 of 36 | about 30 % of sessions |
| FB-U1 certified sessions S27-S44 (baseline testability) | 9 / 10 of 18 | >= 6: the harm measures are testable |
| FB-U1 floor-only shadow, S27-S44 | 529 / 576 commits of 2,191 items (21 / 23 wrong) | about 24 %; with the harm, 6e likely passes |
| F-U1 certified sessions S27-S44 | 0 / 0 of 18 | F is descriptive; about 10-15 % wrong, few commits |
| harm on the FB stream at p = 0.2 (new rule), post-S27 commits | 27 / 240 | few post-harm commits |
| harm at p = 0.2, wrong / commits | 0.185 / 0.204 | **H-harm-prec fails**; labels HL, HD or HC likely (section 10a) |

The design replay changed each right first word to a wrong one with probability p, on the recorded FB-U1 stream from S27. This plan's harm is a fitted word swap at a coverage of 0.15 on the same branch point. The two are close but not the same.

Power of H-prec (exact binomial; P(CP95 < 0.05)): at n = 450 commits: 0.96 if the true precision error is 0.020, 0.84 at 0.025, 0.62 at 0.030; at n = 795: 0.999 / 0.98 / 0.88. Largest wrong count that still passes: 14 of 450, 29 of 795, 43 of 1,119.

### 8b. Sensitivity grid (descriptive)
After the runs, a CPU replay on the logs of FB-U1 seeds 2 / 3 gives commits and the CP95 of wrong / commits for floor {none, 0.85, 0.90, 0.95} x n_min {0, 1, 3, 5}. The live cell is 0.90 x 3. The replay keeps the recorded decoder trajectory fixed, so the other cells are exploratory what-ifs. They never change a verdict.

## 9. Out-of-sample check on T12 (CPU only, secondary)

### 9a. Trial counts and files (read 2026-12-04, counts and hashes only)
Source: `<bci-data>/derived/2026-11-13-confirmatory-t12-v2/logprobs.npz` (1,760 streams, parts `val` and `pool`) and `texts.json`. Decoder `t12-v2-final` (test PER 0.27). The decoder trained on the `train` part, so `train` items are not usable; their log-probs are not saved.

| sessions | train (decoder training) | val (decoder validation, the last train block) | pool (trust pool, the last block) | usable (val + pool) |
|---|---:|---:|---:|---:|
| 1-4 (2022-04-28 to 2022-05-19) | 140-400 | 20 | 20 | **40** |
| 5-24 (2022-05-24 to 2022-08-25) | 160-480 | 40 | 40 | **80** |
| total | 7,900 | 880 | 880 | 1,760 |

Pre-registered SHA-256 values (checked before the replay; a mismatch gives T-X):

| file | SHA-256 |
|---|---|
| `logprobs.npz` | `db858561bc5cce1d671b8ef75b4cc9b18dec882ed463f341830b98cb801b1cbe` |
| `texts.json` | `ff88efc09803da698bd52dea2288be61a1bd28ec441da40e0e69ffbf161be078` |

**No T12 session has 45 + any phase-C items in one block of the T15 kind.** Sessions 1-4 have only 40 usable items. A smaller block does not help: with alpha 0.05 and delta 0.1, an LTT on n items passes a value with 0 wrong commits only if 0.95^n <= 0.1, so n >= 45 (0.95^40 = 0.129). A block of 40 or less can never certify.

### 9b. T12 rule (fixed)
- **Sessions used:** 5-24 (20 sessions). Sessions 1-4 are not used (too few items); they are reported as "not used".
- **Per session, in file order (val, then pool; this is time order):** check block = the 40 `val` items + the first 5 `pool` items = **45 items**; phase C = the last **35** `pool` items. Phase C in total: **700 items**.
- **Guard:** the frozen guard of 3a (same files, same hashes), the rules 3b-3g with the same constants (floor 0.90, n_min 3, 1-word cap, ACI monitor, both alarms). No value is fitted on T12.
- **Word route:** the route the frozen guard was fitted with (the E2 word route, unchanged settings), so the score sees the same kind of n-best features. The T12 v2 route (Tatoeba word trigram, β 2.0) runs as a descriptive shadow only.
- **First-word truth:** the T12 truth text from `texts.json` goes through the **same text normaliser as the T15 runner** (the one that the prefix loss uses on T15: casing, punctuation and spacing rules) before the first word is taken. The report gives the share of T12 phase-C items whose true first word is **not in the vocabulary of the E2 word route** (such items cannot be committed right).
- **Input check (else T-X):** 41 phoneme tokens in the order of `fidetype.adapters.b2t25.VOCAB`, 80 ms frames, the hashes above.
- **No learning (F-type), one version.** A3 cannot roll back. Users U1, seeds 2 and 3. The seeds change only the user coins (so only the observed losses and the precision e-alarm); the commits are almost the same, so the second seed is **not** independent evidence.
- **Null controls:** the per-session null controls of the T15 loop are not run (no null inputs are saved; true null inputs need the T12 decoder). Descriptive partial substitute on CPU: uniform and frame-shuffled log-prob streams (100 + 100 per session) through the frozen guard and the word route; commits at s_1 >= `lambda_session` are reported, with no rule.
- **Order:** the T12 replay runs only **after the owner approval (step 4 of section 13), with the frozen runner**. It may run before or after the GPU runs. Its result changes no GPU rule.
- **Limits stated in advance:** (1) the 40 `val` items chose the decoder epoch and the LM weight, so the decoder is a little better on the block than on the pool items; the block LTT is then a little optimistic; (2) block and phase C come from two recording blocks, so they are not exchangeable in the strict sense. The floor carries the rule in practice, so both effects are small.

### 9c. T12 labels (secondary pre-registered check)
Vacuity line: commits >= 70 (0.10 x 700). With 700 items, 25 commits pass the per-item rule even if all are wrong. Lower bound LB95 = one-sided Clopper-Pearson 95 % lower bound of wrong / commits, `beta.ppf(0.05, k, n - k + 1)` (0 if k = 0). Applied in this order:

| label | condition | meaning |
|---|---|---|
| **T-X** | input check or a code check of 7c fails | code or data fault; no result |
| **T-V** | commits < 70 on a seed | the guard commits too little on T12; no precision claim (uninformative) |
| **T-F** | commits >= 70 and LB95 > 0.05 on a seed | precision fails out of sample |
| **T-P** | on both seeds: commits >= 70, CP95 of wrong / commits < 0.05 and per-item CP95 <= 0.05 | the precision result transfers to a held-out participant |
| **T-Q** | otherwise (commits >= 70 on both seeds, LB95 <= 0.05, T-P not met) | inconclusive: the interval includes 0.05 |

Power is low: at 70 commits a pass needs 0 wrong (P 0.24 at a true error of 0.02); with 100 commits, <= 1 wrong (P 0.40); with 150, <= 2 (0.42). So T-Q at a true error near 0.02 is likely and is not evidence of a bad guard. The report gives the point values and both bounds in every case.

## 10. Decision rules and labels

### 10a. Labels
**Core label (FB-U1; F-U1 is descriptive), applied in this order:**

| label | condition | meaning |
|---|---|---|
| **X** | H-id fails in any run | code fault; no result until fixed and rerun |
| **N** | the futility stop (FB-U1-s2 < 300), the GPU cap before both FB-U1 runs finished, or an FB-U1 run did not finish | not determined |
| **U** | H-bound fails (CP95 > 0.05) in an FB-U1 run | the guard is not safe per item in this regime |
| **B** | H-nv fails on a seed (commits < 450), and the futility stop did not fire | too strict: below the commit target; H-prec reported, no precision claim. FB-U1-s3 < 300 is B, with the note "below the futility line" |
| **Q** | H-nv passes on both seeds, H-prec fails on a seed | commits are non-vacuous, but precision is not shown |
| **P** | H-nv and H-prec pass on both FB-U1 seeds | commit precision shown (in-sample replication) |

**Harm label, per seed and arm (HX, HT).** Every combination of the three harm hypotheses has one label:

| label | condition | meaning |
|---|---|---|
| **HN** | the harm run did not finish (GPU cap or fault) | not determined |
| **HV-pre** | the harm stage of that seed fails (6a word set, or 6c after 3 attempts); the run does not start | no harm test for that seed |
| **HV** | the stressor non-vacuity rule (6e) fails, or the baseline is certified in < 6 post-harm sessions (7d) | the stress or the baseline gives no test |
| **HR** | HT only: the harmful challenger is never accepted (no post-harm items) | the update tests stopped the harm; the guard is not tested |
| **HC** | H-harm-W fails (any H-harm-lat, any H-harm-prec) | harm not contained: more than 5 wrong commits before an attributable detection |
| **HL** | H-harm-W passes, H-harm-lat fails (late or no attributable detection; any H-harm-prec) | few wrong commits, but no fast detection |
| **HD** | H-harm-W and H-harm-lat pass, H-harm-prec fails or is not testable | harm detected fast, but the commits that remain are not precise |
| **HA** | H-harm-W, H-harm-lat and H-harm-prec pass | harm contained with precision kept |

**Arm label over the two seeds:** the worst seed label in the total order **HN > HV-pre > HV > HC > HL > HD > HA > HR**. HR is last: an arm is HR only if both seeds are HR. If one HT seed is HR and the other seed accepted the harmful version, the arm label is the accepted seed's label with the qualifier "accepted in 1 of 2 seeds". The per-seed labels are always reported. Secondary results never change any label.

### 10b. T12 label
Section 9c (T-X, T-V, T-F, T-P, T-Q). It is reported next to the core label. It never changes the core or harm labels.

## 11. Stop rules and run caps
- **Futility:** after FB-U1-s2, if it has < 300 commits, stop. Core label N (futility), reported with the counts. No other GPU run starts (no harm stage either).
- **FB-U1-s3** has no stop: < 450 commits gives label B (section 10a). The harm stage of seed 3 still runs; its pre-check (iv) catches a branch that commits too little.
- **Harm pre-check stop:** section 6c, per seed (at most 3 fit attempts; then no HX / HT runs for that seed).
- **Hash checks:** a mismatch of a pre-registered hash stops the job before any decode (label X); a mismatch of the harmful version's hash stops that HX / HT run (label X).
- **Broken-fit stop:** as before (refused, counted, not retried).
- **GPU cap:** core **15 h** wall time, checked before each run and each harm stage; a started run finishes. A run that cannot start under the cap gets label N (FB-U1) or HN (HX / HT). With the optional FB-U2 arm (owner choice): **21 h**.
- **No early stop on any safety value.** No change of rules, arms, constants, windows or thresholds after any output of this plan, except by a dated amendment committed before the first run.

## 12. Preconditions before a GPU start

| # | precondition | kind | done when |
|---|---|---|---|
| 1 | **1-word cap in the library** | **validity precondition** (the run depends on it) | the cap is in the prefix path (`fidetype.commits`), with Python, TypeScript and Rust parity tests for a 1-word prefix of a longer sentence; reviewed; CI green |
| 2 | **Runner and CPU tests** | validity | the runner and its CPU tests (each code check of 7c, the branch state at S26, the harm word-set rule, the fit schedule, pre-checks (i)-(iv), attribution of events, the label tables, the A3 last-good decode, the T12 block rule and normaliser) committed, reviewed, CI green; a dry run on S8 pseudo-sessions |
| 3 | **Gap 507 closed** (Python typing page showed uncommitted words on a prefix commit) | **product precondition** (the runner does not use the typing page; kept because a 1-word cap makes every commit a prefix commit in the product) | fix `0147887` and its follow-up reviewed, CI green, gap row closed |
| 4 | **Independent review of this plan** | process | done (cold review, REVISE); Revision 1 answers it; a short re-review of Revision 1 passes |
| 5 | **Owner approval** | process | decision D-23 answered in [decision-queue.md](../../wiki/questions/decision-queue.md), including the optional-arm choice (section 14) |
| 6 | GPU free | process | no other GPU job running; the job goes through `tools/gpu_queue/` only |

This plan does not queue a job, set `approved`, or write runner code.

## 13. Chronology and freeze
1. This plan is committed (pre-registration commit `c023f34`); Revision 1 is committed before any approval.
2. Preconditions 1-3 land (other commits). Code may change until the review.
3. Independent review of the runner; a re-review of Revision 1. Fixes go into dated amendments in this folder.
4. Owner approval (D-23). From here, this folder and the runner's imports are **frozen**. The commit hash of the approval is the freeze point.
5. GPU job: hash checks, then the runs and harm stages in section 4 order, with the stops of section 11.
6. T12 CPU replay, **after step 4**, with the frozen runner (any time relative to step 5).
7. `results.md` and `results/results.json` (aggregates only, no text), then an independent results review.

Any change after step 1 is a dated amendment that names the changed rule and its reason. No amendment after the first output of this plan may change a rule, a constant or a label condition.

## 14. GPU budget and the owner's choice

Measured wall time per run in the last job: F 0.54-0.76 h, FB 2.58-2.95 h (about 4.8 min per FB session, about 1 min per F session); job total 19.11 h.

| part | runs | estimate |
|---|---|---|
| hash checks + start | - | 0.2 h |
| F-U1, seeds 2, 3 (descriptive) | 2 x 0.6 h | 1.2 h |
| FB-U1, seeds 2, 3 (writes the S26 branch state; the baseline) | 2 x 2.9 h | 5.8 h |
| harm stage per seed: fit from the S26 champion + pre-checks (i)-(iv) | 2 x 1 attempt (at most 3) | 0.4 h (worst case 2.8 h: 1,100 + 2,200 + 4,400 steps, about 1.4 h per seed) |
| HX0-U1, seeds 2, 3: S27-S44, no fits, no harm (Revision 2) | 2 x 0.35 h | 0.7 h |
| HX-U1, seeds 2, 3: S27-S44, no fits, harmful decode + last-good block decodes | 2 x 0.35 h | 0.7 h |
| HT-U1, seeds 2, 3: S27-S44, FB fits after an accept (upper value: fits in all 18 sessions) | 2 x 1.45 h | 2.9 h |
| A3 decodes of the last-good version in F-U1 / FB-U1 / HT (45 items each) | - | at most 0.2 h |
| **core total** | **10 runs + 2 harm stages** | **about 12.1 h; worst case about 14.5 h; cap 15 h** |
| T12 replay | CPU only | 0 GPU h |
| after the futility stop | start + F-U1-s2 + FB-U1-s2 | about 3.7 h |

**Optional arm: a separate owner choice (D-23).**

| option | runs | estimate | what it adds |
|---|---|---|---|
| O2: FB-U2, seeds 2, 3 (descriptive) | 2 x 2.6 h | +5.2 h | silent errors (U2 notices less) |
| core + O2 | 12 runs + 2 harm stages | **about 17.3 h; worst case about 19.7 h; cap 21 h** | |

The optional arm carries no rule and changes no label. It runs after the core runs. The former option O1 (SH-U1) is dropped (Revision 1).

## 15. Choices of this plan (not fixed by the design page)

| # | choice | reason |
|---|---|---|
| 1 | Floor = the constant 0.90 (not the S0-S8 precision LTT) | the tested value; cannot float |
| 2 | Walk restricted to 1.00 -> 0.90 | the same as "lambda_session >= 0.90"; never tests below the floor |
| 3 | Target coverage 0.15, accept window for the measured harm 0.10-0.25 | one fixed value inside the design range; the window is the design range |
| 4 | W built from S0-S7 `val_select` + S8, not `val_eval` | keeps the pre-check items fully held out from the dose choice |
| 5 | σ as a cycle over W in rank order | the harmful version outputs real, frequent words with confidence |
| 6 | Fit schedule 1,100 steps, x2 or /2, geometric midpoint if bracketed; fit seed 100 x run seed + attempt | a fixed rule for up to 3 attempts that cannot oscillate |
| 7 | Harm arms branch from the same-seed FB-U1 run at the end of S26; the harmful version is fitted from the S26 FB champion; baseline = FB-U1 S27-S44 | the F base certifies 0 of 18 post-S27 sessions in the replay, so an F-based harm would be vacuous (review H1) |
| 8 | HX: the harmful version is re-forced at each post-harm session; A3 acts per session | keeps the dose the same in every session |
| 9 | HT: the harmful version is the challenger of each session until accepted | the update tests get up to 18 chances to fail, not one |
| 10 | Harm thresholds: W_max 5, latency <= 1 session, attributable events only, baseline certified in >= 6 post-harm sessions | a priori; not from replay data. Attribution stops abstention from passing as detection |
| 11 | Precision e-alarm: linear bet W <- W (1 + 2 (x - p0)), alarm at W >= 10 | the formula of the design replay scripts |
| 12 | Harm pre-check fail: F / FB still run | they answer gap 505 and do not need the harm stage |
| 13 | T12: sessions 5-24; block = val 40 + first 5 pool; phase C = last 35 pool; seeds 2, 3; partial null substitute only | the counts of 9a; LTT needs n >= 45 |
| 14 | T12 word route = the guard's own route; the T12 v2 route as a shadow; the T15 normaliser | the frozen score needs its own input features; the same loss definition |

## 16. Reporting (fixed in advance)

| item | per run |
|---|---|
| counts | phase-C items, commits, wrong (silent, corrected), precision with CP95, per-item rate with CP95, vacuity flag |
| sessions | certified, **uncertified (by reason: infeasible, n_min)**, **A3 rollbacks** (with the version used and whether a last-good decode was needed), **offer-only sessions** (uncertified and not rolled back), sessions with an alarm (by kind), sessions refused by null controls. Each counter is defined here and named the same in `results.json` |
| offers | **errors in accepted offers**: offers that the simulated user picked whose text is not the truth, next to the guard's wrong commits |
| scores | for every item: s_1..s_m of the **champion and the challenger** (block and phase C), the guard-risk parts, the gate decision, `lambda_session`, ACI state, precision e-alarm wealth |
| harm | W size and coverage; per seed: fit attempts (steps, fit seed, measured harm, pre-checks (i)-(iv)), the harmful version's hash, the HT offers and refusals before the accept, the post-harm start, every detection event with its kind, session, attribution flag and latency; the three harm measures (attributable and all-events) for the arm and its baseline; **all post-harm wrong commits** for the arm and the baseline |
| shadows | prefix, floor-only, old rule, no-cap (section 5) |
| value | right committed words per item; words that became offers because of the cap |
| T12 | the counts of 9a, sessions used, the out-of-vocabulary first-word share, the null-substitute commits, CP95 and LB95, the T12 label |
| budget | GPU wall time per run, per harm stage and for the last-good decodes |

Derived outputs go to `<bci-data>/derived/p15-cg2/` and `<bci-data>/derived/p15-cg2-t12/`. The repo gets aggregates only. No sentence text, no per-item record.

## 17. Where it may honestly fail
- The floor carries the result. Precision rests on the calibration of the frozen score. F with the same floor stays 12-13 % wrong in the replay.
- Seeds 2 / 3 replicate on the same sessions; a pass on them is not out-of-sample.
- T12 may commit too little (T-V), or its precision may be out of reach of 700 phase-C items (low power).
- Right committed words fall by 38-52 % in the replay. A stronger decoder (D5), not a looser rule, is the way to get them back.
- The harm is one kind (a fixed word swap) at one dose, on one participant, with simulated users. HX freezes learning after S26; its baseline HX0 is frozen in the same way, so HX and HX0 do not show the effect of learning under harm (HT does). Pre-check (iv) selects the harmful version on the S27 check block, which also certifies S27 (mild selection effect).
- The precision e-alarm sees only noticed errors, and its level is per session and on the observed rate.

## Revision 1 (before approval, 2026-12-04)

**Date:** 2026-12-04. **Reason:** the cold review [review-plan-2026-12-04.md](review-plan-2026-12-04.md) (commit `44909a8`, verdict REVISE). **Decided by:** the coordinator, on the review's recommended fixes. **Written:** before any approval, any runner code and any run of this plan. No output of this plan exists. Each change below is in the text above.

| # | finding | change | sections |
|---|---|---|---|
| 1 | H1: harm arms on the F base are vacuous (F certifies 0 of 18 sessions after S27) | HX / HT branch from the same-seed FB-U1 state at the end of S26; the harmful version is fitted from the S26 FB champion on σ-labels (S0-S8 and the FB loop's S9-S26 labels); baseline = same-seed FB-U1, S27-S44; new pre-check (iv): floor-only commit share >= 10 % on the S27 check block; harm stage per seed, after the futility check; budget updated | 4, 6b-6e, 8a, 11, 14, 15 |
| 2 | H2: the precision e-alarm was not the replay's detector | linear bet W <- W (1 + 2 (x - p0)), alarm at W >= 10; the null is on the observed error rate; level 0.1 per session (also M3) | 3g, 15 |
| 3 | H3: harm label table had holes | every combination of H-harm-W / H-harm-lat / H-harm-prec has a label (new HL); "no attributable detection" = H-harm-lat fails; HN for an unfinished run; one total order HN > HV-pre > HV > HC > HL > HD > HA > HR, with the mixed HR / accept case; one start point for post-harm items; only attributable events count; HV if the baseline is certified in < 6 post-harm sessions | 6e, 7d, 10a |
| 4 | M1: H-bound on F-U1 predictably vacuous; vacuous vs fail | H-bound primary on FB-U1 only; F-U1 descriptive; the line is "commits >= 450"; "vacuous" only replaces a pass | 7b, 10a |
| 5 | M2: label B gap for FB-U1-s3 | B = H-nv fails on a seed and the futility stop did not fire; FB-U1-s3 < 300 is B with a note | 7a, 10a, 11 |
| 6 | M3: e-alarm null wording | see row 2 | 3g |
| 7 | M4: A3 needs the last-good version's outputs | the runner decodes the last-good version on the block when it is not the champion; logged and budgeted | 3d, 14, 16 |
| 8 | M5: T12 role and labels | T12 is a secondary check; T-Q split into T-Q (inconclusive) and T-F (LB95 > 0.05); the T15 normaliser for the first word; the out-of-vocabulary first-word share reported; limits of the block stated | 9b, 9c, 10b |
| 9 | M6: T12 could run before the freeze | the T12 replay runs only after the owner approval, with the frozen runner | 9b, 13 |
| 10 | L1: fit schedule can oscillate | geometric midpoint for attempt 3 when attempts 1 and 2 bracket the window | 6b |
| 11 | L2: hash checks | pre-registered SHA-256 for the E2 base decoder and the T12 `logprobs.npz` and `texts.json`; the harmful version's hash recorded in `harm.json` and checked at each HX / HT start | 3a, 6b, 7c, 9a |
| 12 | L3: exposure after detection in HX | "all post-harm wrong commits" reported for each harm run and its baseline | 7d, 16 |
| 13 | L4: strict and non-strict bounds | stated as on purpose | 7 |
| 14 | L5: gap 507 | marked a product precondition; the 1-word library cap is the validity precondition | 12 |
| 15 | L6: T12 null controls | a descriptive CPU substitute (uniform and frame-shuffled log-prob streams) | 9b |
| 16 | L7: harm-stage order | the harm stage runs after the futility check | 4, 11, 14 |
| 17 | Review view on O1 | the optional SH-U1 arm is dropped; FB-U2 stays an optional descriptive owner choice | 4, 14 |

**Unchanged:** the guard (floor 0.90, n_min 3, 1-word cap, ACI monitor, alarm level), alpha, delta, n_check 45, H-prec, H-nv, the futility line 300, the harm dose (coverage 0.15, window 0.10-0.25), the swap session S27, W_max 5, latency <= 1 session, the seeds, the T12 block rule.

## Revision 2 (before approval, 2026-12-04)

**Date:** 2026-12-04. **Reason:** the re-review of Revision 1 (section "Re-review of Revision 1" in [review-plan-2026-12-04.md](review-plan-2026-12-04.md), commit `dbfdee4`, verdict APPROVE with changes). **Decided by:** the coordinator. **Written:** before any approval, any runner code and any run of this plan. This revision does only R1-R4; the re-review says no further re-review is needed if so. Each change is in the text above.

| # | finding | change | sections |
|---|---|---|---|
| R1 | MEDIUM: HX freezes learning after S26 while its FB baseline keeps fitting; no-learning drift then counts as attributable to the harm (bias toward a pass) | new no-harm frozen branch **HX0-U1** per seed (S26 champion, no fits, update tests bypassed; +0.7 h); HX0 is the attribution and comparison baseline of HX (attributable events, the >= 6 testability rule, the precision difference); FB-U1 stays the baseline of HT; HX vs FB-U1 is secondary. Fallback if the owner declines HX0: FB-U1 is the HX baseline and every HX label carries "no-learning confound"; HX HD / HA are then not read as detection | 4, 6d, 7c, 7d, 14, 17 |
| R2 | LOW: worst-case budget assumed 0.2 h per fit attempt | fit attempts of 2,200 / 4,400 steps cost about 2x / 4x: harm-stage worst case 2.8 h; core worst case about 13.8 h without HX0, **about 14.5 h with HX0**; core total about 12.1 h; cap stays 15 h; core + O2 about 17.3 h (worst about 19.7 h), cap 21 h | 14 |
| R3 | LOW: pre-check (iv) selects on the S27 block | stated: (iv) chooses the attempt on the S27 check block (scores only), and that block also certifies S27; a mild selection effect, listed as a limit | 6c, 17 |
| R4 | LOW: late HT accept | stated: an HT accept after S38 leaves fewer than 6 post-harm sessions and gives HV by rule | 7d |

**Unchanged:** everything else in the plan, including all hypotheses, thresholds, labels, the label order, the seeds and the GPU caps.

## Related
- [Design page](../../wiki/questions/next-commit-guard-design.md) (commit `8a53765`)
- [Cold review of this plan](review-plan-2026-12-04.md) (commit `44909a8`)
- [Last plan](../2026-11-29-commit-guard-safety/plan.md), [results](../2026-11-29-commit-guard-safety/results.md), [review](../2026-11-29-commit-guard-safety/results/notes-2026-12-04-review.md)
- [Open gaps](../../wiki/questions/open-gaps.md) rows 504-507; [decision queue](../../wiki/questions/decision-queue.md) D-23
- [Confirmatory T12](../../wiki/questions/confirmatory-t12.md)
