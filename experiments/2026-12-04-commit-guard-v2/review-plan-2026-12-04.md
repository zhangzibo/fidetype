---
title: Commit guard v2 - independent cold review of the pre-registration
type: experiment-review
reviews: experiments/2026-12-04-commit-guard-v2/plan.md (commit c023f34); basis wiki/questions/next-commit-guard-design.md (commit 8a53765)
updated: 2026-12-04
---

# Commit guard v2: independent review of the plan (2026-12-04)

## Verdict: REVISE

The core part (F / FB, sections 3, 4, 7a-7c) follows the design page and its critique well. The numbers I checked are right. But the **harm part (sections 6, 7d, 10a) will very likely be vacuous as written**: the harm arms use the F base. On data that we have already seen, the F base with the new rule certifies **0 of 18** sessions after S27, and its floor-only shadow commits on **1 and 0 of 2,191** post-S27 items (seeds 0 / 1). So the stressor non-vacuity rule (6e) will very likely give HV, and the detection measures (H-harm-W, H-harm-lat) pass by baseline abstention. Two more issues need a fix before approval: the precision e-alarm formula is not the one the design replay used (section 3g), and the harm label table has holes. The fixes are a dated amendment. None needs new data.

## Method of this review

- Read [AGENTS.md](../../AGENTS.md), the plan, the design page (including its section 8), the last plan, both amendments, its results and its review.
- Read the exploratory replay scripts of the design and of its critique (private scratch folder, not committed).
- CPU only (`OMP_NUM_THREADS=1`, GPU hidden), repo `.venv`, read-only on `<bci-data>/derived/p15-cg/`. Three small scripts (not committed):
  1. the design rule (floor 0.90, n_min 3, first-word loss, block LTT) on the F-U1 and FB-U1 seed 0 / 1 logs, split by session;
  2. the false-alarm and detection rates of the two e-alarm formulas (simulated Bernoulli streams);
  3. the exact binomial numbers of sections 7b, 8a and 9c.
- Checked: all exact-binomial numbers in sections 7b, 8a, 9a and 9c are right (power 0.96 / 0.84 / 0.62 at n = 450; 0.999 / 0.98 / 0.88 at n = 795; largest passing wrong counts 14 / 29 / 43; 200 of 4,495 and 25 of 700 all-wrong commits pass the per-item rule; 0.95^45 = 0.0994, 0.95^40 = 0.129; T12 power 0.40 / 0.42). The plan's walk "1.00 -> 0.90, stop" gives the same threshold as the replay rule "LTT walk, then max(walk end, 0.90)", with n_min counted at the result. So 3b-3c match the replay.
- No sentence text was read or quoted.

## Findings

### HIGH

**H1. The harm arms on the F base are predictably vacuous (sections 6d, 6e, 7d, 8a).**
- Evidence (seeds 0 / 1, design rule, read 2026-12-04):

| run | certified sessions S27-S44 (of 18) | commits S27-S44 | floor-only shadow commits S27-S44 (of 2,191 items) | sessions certified (all) |
|---|---:|---:|---:|---|
| F-U1-s0 | **0** | 0 | **1** (1 wrong) | S10-S13, S15, S16, S18, S20 |
| F-U1-s1 | **0** | 0 | **0** | the same 8 sessions |
| FB-U1-s0 | 9 | 305 (5 wrong) | 529 (23 wrong) | 25 of 36 |
| FB-U1-s1 | 10 | 437 (8 wrong) | 576 (21 wrong) | 26 of 36 |

- The F base is never confident after S20 (drift). The harmful version is fitted from the same base on S0-S8 data only, so it is likely to have the same drift. Then 6e needs floor-only commits on >= 10 % of post-harm items (about 219), and the F-type decoder gives about 0. The harm label is then HV on both arms. The 6c pre-check uses S0-S7 `val_eval` items (no drift), so it cannot see this.
- The design replay that motivated the harm test (design §5a, plan §8a "27 / 240 commits") injected the harm on the **FB-U1** stream, not on F. The plan's prediction row for the harm therefore does not apply to the arms that it runs.
- If 6e passes by chance, H-harm-lat passes trivially: the F baseline is uncertified in every post-S27 session, so every detection is non-attributable (see H3).
- **Required change (choose one, in a dated amendment):**
  - (a, recommended) **Branch the harm arms from the FB-U1 run of the same seed.** The FB-U1 run saves its full loop state at the end of S26. The harmful version is fitted from the FB champion of S26 with the substituted labels (on the same training labels that the FB loop used plus S0-S8). HX and HT continue from that state for S27-S44. The baseline is the same-seed FB-U1 run, S27-S44 (certifies 9-10 of 18 sessions in replay, so attribution is possible). This makes the harmful version per seed, so the pre-check and fit schedule run per seed. Update the GPU estimate (the fits add about 2 x 0.2-0.8 h; HX / HT cover 18 sessions, not 36).
  - (b) Keep the F base but move the swap to S10 and the harm window to S10-S20, where F certifies 8 of 11 sessions. This is cheaper but the window is short and F commits little (H-harm-prec is then likely "not testable").
- **Also add** a pre-check (iv) that sees drift: on the check block of the swap session (S27 for (a), with prompted truth, not used by the harmful fit), the floor-only commit share of the harmful version is >= 10 %. If it fails, the harm label is HV-pre without spending the HX / HT runs.

**H2. The precision e-alarm is not the detector that the design replay tested (section 3g, choice 10).**
- The design replay scripts (design §3 Candidate C, §5a "new + precision e-alarm") use a **linear bet**: W <- W x (1 + 2 x (x - p0)), with p0 = 0.05 x q_lower, alarm at W >= 10. "Bet 2" is the bet fraction 2. So the design does give a formula; it is only not written on the page.
- The plan uses a likelihood-ratio bet with p1 = 2 p0. Both are valid test supermartingales for "observed error rate per commit <= p0" (the linear factor is positive for a bet < 1 / p0 = 24; the LR factor has mean <= 1 for every p <= p0 because p1 > p0). So the plan's choice is valid, but it is a different and weaker detector:

| | factor on an error | factor on a right commit | errors needed from W = 1 |
|---|---:|---:|---:|
| linear, bet 2 (replay) | 2.918 | 0.918 | 3 |
| LR, p1 = 2 p0 (plan) | 2.000 | 0.957 | 4 |

- Simulated alarm probability per session (U1, p0 = 0.041):

| observed error rate | commits in the session | linear | LR |
|---|---:|---:|---:|
| 0.045 (true precision 0.05, notice 0.9) | 30 | 0.041 | 0.011 |
| 0.18 (harm, p = 0.2) | 5 | 0.045 | 0.005 |
| 0.18 | 15 | 0.44 | 0.24 |
| 0.36 | 15 | 0.91 | 0.80 |

- Post-harm sessions in the replay have about 1-13 commits each. So the LR alarm is almost inert under the harm, and the replay numbers for "new + e-alarm" (design §5a) do not apply to the plan.
- **Required change:** use the replay formula W <- W x (1 + 2 (x - p0)), alarm at W >= 10, and write it into 3g. (It is also the form of the library's betting tests in `fidetype.trust.drift`.) If the author keeps the LR form, the plan must say that it was not replayed and drop the claim that it is the design's "bet 2".

**H3. The harm label table has holes, and "baseline abstention" does not stop a vacuous pass (sections 7d, 10a).**
- **Missing combination.** H-harm-W pass and H-harm-lat fail (few wrong commits, no fast detection) has no label. This is a likely case when the guard commits little. Add a label (for example HL, "few wrong commits, detection late or absent").
- **"No detection" is not defined for H-harm-lat.** Say: no detection event in the post-harm items = H-harm-lat fails.
- **Precedence is incomplete.** "Worst seed decides, HC > HD > HA" does not place HV-pre, HV, HR or the new HL. Fix one total order, for example HV-pre > HV > HR > HC > HL > HD > HA, and report the per-seed labels too. Say what HT gets if one seed is HR and the other accepts.
- **The qualifier does not fix the vacuity.** A pass "on non-attributable events" still gets HD or HA with a qualifier. With an F baseline (0 of 18 sessions certified after S27), every event is non-attributable, so HD / HA would always carry the qualifier but would still be read as labels of success. **Required:** H-harm-W and H-harm-lat use only **attributable** events (sessions in which the same-seed baseline is certified and has no alarm). If the baseline is certified in fewer than a fixed number of post-harm sessions (I suggest 6 of 18), the harm label is HV ("baseline abstains; not testable"), not HD / HA. Keep the all-events version as a secondary measure.
- **Start of HT post-harm items.** 6e says "start at the first accept"; 7d says "the session after the accept". Say which one, from when the accepted version first decides phase-C items.
- **GPU cap during the harm arms.** Add a "not determined" harm label (for example HN) for a harm run that does not finish.

### MEDIUM

**M1. H-bound on F-U1 is predictably vacuous, and "vacuous" vs "fail" is ambiguous (sections 7b, 10a).**
- The design (§4 reading 4, §6 item 11) says to report F as descriptive. The plan makes H-bound primary for F-U1. The replay predicts about 107 F commits (<< 450). So this primary hypothesis is "vacuous" before the run. This is a deviation from the design.
- "commits < 0.10 x items (449 of 4,495)": 0.10 x 4,495 = 449.5. Write the integer rule "**commits >= 450**" (the same as H-nv).
- Say that "vacuous" replaces only a pass. A CP95 > 0.05 is a fail at any commit count (label U).
- **Required:** H-bound primary on FB-U1 only; F-U1 descriptive (or keep it primary and state that its expected verdict is "vacuous" and that a vacuous verdict does not block P).

**M2. Label B has a gap (section 10a).** B is "H-nv fails on a seed (>= 300 commits)". Futility is checked only on FB-U1-s2. If FB-U1-s3 has < 300 commits, neither N nor B applies. Fix: B = "H-nv fails on a seed (and the futility stop did not fire)".

**M3. The precision e-alarm null is the observed-rate null, not the precision null (section 3g).** p0 = alpha x q_lower = 0.041 for U1. The simulated U1 notices with p 0.9. At a true precision error of exactly 0.05 the observed rate is 0.045 > p0. So "level 0.1" holds for H0': "observed error rate per commit <= alpha x q_lower" (a sufficient condition for precision <= alpha), not for "precision <= 0.05". The direction is conservative for safety (more alarms), so the rule can stay. **Required:** say this in 3g. Also say that W resets each session, so the 0.1 is per session; over 36 sessions false alarms add up (the attribution rule of 7d covers this for harm).

**M4. A3 needs the last-good version's block outputs (section 3d).** The design says the loop keeps the **champion's** block outputs. The plan uses the **last-good** version, which can differ from the champion (for example after an accepted but uncertified challenger). Then its block outputs are not kept and need a decode. **Required:** say that the runner decodes the last-good version on the block when it is not the champion, log it, and count its cost. (With fix H1 (a), this happens in HX / HT too.)

**M5. T12 check: keep it pre-registered, but as a secondary check, and split T-Q (section 9c).**
- Fairness. It is out-of-sample for the guard constants. Two mild biases: (1) the 40 `val` items chose the decoder epoch and the LM weight, so the decoder is a little better on the block than on the pool items, which makes the block LTT a little optimistic; (2) block and phase C come from two different recording blocks, so they are not exchangeable in the strict sense. The floor carries the rule in practice, so both effects are small. State them as limits.
- Power. The plan's numbers are right: at the vacuity line (70 commits) a pass needs 0 wrong (P 0.24 at a true error of 0.02); at 100 commits P 0.40. The two seeds change only the user coins, so the commits are almost the same; "both seeds" adds no independent evidence.
- **Required:** label it as a **secondary pre-registered check**, not primary (it already never changes the core label; say "secondary" in the title of 9c). Split T-Q into **T-Q** (inconclusive: CP95 >= 0.05, but the lower one-sided 95 % bound of wrong / commits <= 0.05) and **T-F** (the lower bound > 0.05: precision fails out of sample). Without the split, an underpowered result and a clear failure get the same label.
- Also fix: the text normaliser for "first word of the truth" on T12 (`texts.json` casing and punctuation) = the T15 normaliser; report the share of T12 first words that are not in the E2 word route's vocabulary (they are wrong by construction).

**M6. The T12 replay may run before the freeze (sections 9b, 13).** Step 6 allows the T12 replay "after step 3", before the owner approval (step 4) that freezes the runner. Then a T12 output can exist from a runner that still changes. **Required:** T12 replay after step 4, with the frozen runner.

### LOW

- **L1. Fit schedule can oscillate (6b).** Below 0.10 -> x2, then above 0.25 -> /2 returns to 1,100 steps (only the seed differs). Use a geometric midpoint for attempt 3 (for example 1,556 steps after 1,100 and 2,200), or state that the repeat is intended.
- **L2. Hash checks (3a, 9b).** Add pre-registered SHA-256 values for the E2 base decoder checkpoint and for the T12 `logprobs.npz` and `texts.json` (the plan only logs them). Record the harmful version's hash in `harm.json` when it is frozen, and check it at the start of each HX / HT run.
- **L3. Exposure after detection in HX (7d).** In HX the harmful version is re-forced every session, so wrong commits after the first detection do not count in H-harm-W. H-harm-prec covers them, but also report "all post-harm wrong commits" next to the baseline count, as a named measure.
- **L4. Strict and non-strict bounds.** H-prec uses "< 0.05", H-bound uses "<= 0.05". This follows the last run; keep, but say it is on purpose.
- **L5. Precondition 1 (gap 507) is a product precondition, not a validity precondition.** The runner does not use the typing page. Keep it if the owner wants it, but precondition 2 (the 1-word cap in `fidetype.commits` with parity tests) is the one that the run depends on.
- **L6. T12 null controls.** True null controls need the T12 decoder. A cheap partial substitute is possible on CPU (uniform and frame-shuffled log-prob streams through the guard). Optional; the plan already states the limit.
- **L7. Harm-stage order.** The harm fit runs before F-U1-s2 / FB-U1-s2, so its GPU time is spent before the futility check. With fix H1 (a) the harm stage moves after FB-U1 anyway.

## Deviations from the design page (in addition to the author's section 15)

| # | design | plan | judgement |
|---|---|---|---|
| 1 | F descriptive (§4 reading 4, §6 item 11) | H-bound primary for F-U1 | not listed by the author; see M1 |
| 2 | e-alarm "bet 2" = linear bet in the replay | LR bet, p1 = 2 p0 | listed as "no formula given"; the scripts give one; see H2 |
| 3 | A3: champion's block outputs | last-good version | sensible, but needs a decode; see M4 |
| 4 | §5a evidence on the FB stream | harm arms on the F base | inherited from design §5b; the design's own evidence does not support it; see H1 |
| 5 | detection = refusal, uncertified session, alarm | adds A3 rollback | fine |
| 6 | §6 items 6, 7, 9, 10, 11 | present (logging s_1..s_m of champion and challenger, errors in accepted offers, the dated gap-506 note, preconditions) | faithful |
| 7 | critique changes 1-7 | all present | faithful |

## Views on the choices of section 15 and the owner's choice (section 14)

| # | choice | view |
|---|---|---|
| 1-2 | floor constant 0.90; walk 1.00 -> 0.90 | agree; equal to the replay rule |
| 3 | coverage 0.15; harm window 0.10-0.25 | agree |
| 4-5 | W from `val_select` + S8; σ as a cycle | agree; deterministic and held out from the pre-check |
| 6 | fit schedule | agree, with L1 |
| 7 | HX re-forced each session | agree, but on the FB branch (H1) |
| 8 | HT re-offered each session | agree; 18 chances is a fair stress of the update tests |
| 9 | W_max 5, latency <= 1 session | sensible a priori, **only if** they use attributable events (H3). With about half of the baseline sessions uncertified, "latency <= 1" passes by chance about 75 % of the time if every event counts |
| 10 | LR e-alarm | change to the replay formula (H2) |
| 11 | F / FB run if the harm pre-check fails | agree |
| 12-13 | T12 block rule and word route | agree; secondary, with the T-F split (M5) |
| O1 | SH-U1 seeds 2, 3 (+5.7 h) | not recommended: SH is never confident, so it tests only A3, and the FB-branched harm arms test A3 too |
| O2 | FB-U2 seeds 2, 3 (+5.2 h) | optional; descriptive only. Spend the GPU time on the FB-branched harm arms first |

## Public-repo check

- No local absolute path with a user name; data paths use `<bci-data>`. No sentence text, no participant data.
- Internal ids (P15-xx, gaps 504-507, D-23, `tcfg-…`) appear. [AGENTS.md](../../AGENTS.md) section 3 ("Public wording") allows them in experiment folders. Pass.

## Re-review of Revision 1 (2026-12-04)

**Reviewed:** plan.md at commit `1f6936f` (section "Revision 1 (before approval, 2026-12-04)" and the changed text). Same reviewer; read only; no new data read.

### Verdict: APPROVE with changes

All 3 HIGH, 6 MEDIUM and 7 LOW findings are resolved, and the fixes are correct. One new MEDIUM issue comes from the FB branch: HX stops learning after S26, but its attribution baseline keeps learning (R1 below). A dated amendment can fix it before approval. A further re-review is not needed if the amendment does only R1-R4.

### Check of each finding

| finding | status | note |
|---|---|---|
| H1 F-based harm | resolved | Branch at the end of S26 from the same-seed FB-U1 state. Per-item random streams `[seed, user, session, index]` and a state hash check (7c (9)) make the baseline comparison item-for-item. Harmful fit starts from the S26 champion. Pre-check (iv) is on the S27 block. The harm stage comes after the futility check. |
| H2 e-alarm | resolved | 3g uses the replay formula. The factors 2.918 / 0.918 are right, 3 errors in a row give an alarm (2.918^3 = 24.8, 2.918^2 = 8.5), and the Ville / per-session / observed-rate wording is correct. |
| H3 harm labels | resolved | Every W / lat / prec combination has one label. "No attributable event = lat fails" is stated. The total order HN > HV-pre > HV > HC > HL > HD > HA > HR is consistent. HR last plus "HR only if both seeds" plus the "accepted in 1 of 2 seeds" qualifier handles a mixed HT. One start point for post-harm items. A refusal is no longer a guard detection; this is correct. |
| M1 | resolved | H-bound applies to FB-U1 only. The vacuity line is ">= 450", and "vacuous" replaces only a pass. |
| M2 | resolved | B excludes only the futility case; FB-U1-s3 < 300 is B. |
| M3 | resolved | See H2. |
| M4 | resolved | 3d decodes the last-good version, logs it and budgets it. |
| M5 | resolved | T12 is secondary. The T-F label uses `beta.ppf(0.05, k, n - k + 1)`, which is the correct one-sided lower bound. T-F comes before T-P, which is correct. Normaliser, out-of-vocabulary share and stated limits are added. |
| M6 | resolved | T12 runs after the approval, with the frozen runner. |
| L1-L7 | resolved | Attempt 3 uses the geometric midpoint (1,560 after 1,100 and 2,200). Hashes are added for the base decoder, the T12 files and the harmful version. All post-harm wrong commits are reported. Strict vs non-strict is stated. Gap 507 is a product precondition. A T12 null substitute is added. The harm stage comes after futility. |

### Answers to the focus questions

- **Harmful fit on σ(S0-S8) + FB's own S9-S26 labels.** I found no leakage into an outcome. All training items come before S27. The `val_eval` pre-check items are in neither the base training nor the FB S9-S26 labels. The baseline never sees the harmful version. The FB S9-S26 labels are offer answers, so some are wrong (silent errors). The S26 champion trained on the same labels, so this is the same for both versions and gives no confound in h. The measured harm h is relative to the S26 champion of the same seed, so drift and adaptation cancel. This is correct.
- **Pre-check (iv) on the S27 check block.** This block belongs to the post-harm period. The check uses only scores and the gate, not the truth, so no label leaks. Selection on it is mild: the attempt chosen can be the one that commits more on that block, and that block also sets `lambda_session` of S27. This is acceptable. State it as a limit (R3).
- **Attributable = baseline certified and no alarm in that session.** This is the right definition. With the FB baseline (9 / 10 of 18 certified after S27 in replay), the ">= 6" testability rule is likely met. For HT, a late accept leaves fewer than 6 post-harm sessions and gives HV by rule. This is correct, but say it in 7d so that it is not read as a fault (R4).
- **HX freezes learning after S26 while FB keeps fitting (new, MEDIUM, R1).** The plan names this difference (6d, §17), but it biases toward a pass. A frozen S26 champion drifts in S27-S44, while the fitting baseline adapts. So HX gets uncertified sessions from no-learning drift. When the FB baseline is certified in such a session, the plan counts the event as attributable to the harm. This lowers H-harm-W and H-harm-lat toward a pass (HD / HA) without the harm causing the event. HX also rolls back (A3) to the frozen S26 champion, so part of HX is the no-harm frozen decoder.
- **Budget.** Core 11.4 h adds up (0.2 + 1.2 + 5.8 + 0.4 + 0.7 + 2.9 + 0.2). Worst case 12.6 h assumes 0.2 h per attempt. A fit with 2,200 or 4,400 steps costs about 2x or 4x. With the plan's own schedule, the worst case is up to 1,100 + 2,200 + 4,400 steps per seed, about 1.4 h per seed. That gives a worst case of about **13.8 h**. This is still under the 15 h cap (R2).

### Required changes (dated amendment, before approval)

- **R1 (MEDIUM).** Add a no-harm frozen branch **HX0-U1** per seed. It starts from the same S26 state, the S26 champion is live in S27-S44, there are no fits, and the update tests are bypassed (as HX). It costs about 0.35 h per seed, +0.7 h in total. Use HX0 as the **attribution and comparison baseline of HX**, for the attributable events, the ">= 6 certified" testability rule and the precision difference. FB-U1 S27-S44 stays the baseline of HT. Report the HX-vs-FB comparison as secondary. If the owner declines R1, keep FB as the HX baseline, but add a qualifier "no-learning confound" to every HX label and do not read HX HD / HA as evidence of detection.
- **R2 (LOW).** Correct the worst-case budget to about 13.8 h, or about 14.5 h with R1. This is still under the 15 h cap, so no cap change is needed.
- **R3 (LOW).** State in 6c / §17 that pre-check (iv) selects the attempt on the S27 check block (scores only), and that this block also certifies S27.
- **R4 (LOW).** State in 7d that an HT accept after S38 leaves fewer than 6 post-harm sessions and gives HV by rule.

### Public-repo check (Revision 1)

Pass. The plan has no local absolute path with a user name. It contains hashes and `<bci-data>` paths only, and no sentence text.
