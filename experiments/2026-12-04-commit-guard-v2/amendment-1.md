# Commit guard v2: amendment 1 (owner approval and runner choices)

**Date:** 2026-12-04. **Written:** after the owner approval, while the runner was coded, **before any GPU run and before the T12 replay**. No output of this plan exists yet. **Scope:** this amendment records the approval, settles the open item of the approval, and lists every point where the runner had to choose because the plan text did not fix one value. It changes no hypothesis, threshold, label condition, arm, seed, window or stop rule of [plan.md](plan.md) (pre-registration `c023f34`, Revision 1, Revision 2).

Runner files: `cg2.py` (GPU runner), `config.json`, `launch.py`, `t12_replay.py` (CPU), `synthetic.py` and `test_cg2.py` (CPU tests only).

## 1. Owner approval (decision D-23, 2026-12-04)

| item | decision |
|---|---|
| arms | **core only**: F-U1, FB-U1, harm stage, HX0-U1, HX-U1, HT-U1, seeds 2 and 3. The optional FB-U2 arm does not run. GPU cap **15 h** |
| harm thresholds | the a-priori values as written: W <= 5, latency <= 1 session, CP95 < 0.05, coverage 0.15 (cap 0.25), h window 0.10-0.25, pre-checks (i)-(iv), non-vacuity 10 % / 0.10, baseline certified in >= 6 post-harm sessions |
| T12 check | section 9 as written (sessions 5-24; block = 40 `val` + the first 5 `pool` items; phase C = the last 35 `pool` items; labels T-X / T-V / T-F / T-P / T-Q) |
| HX0 | accepted (Revision 2, R1): HX0 is the baseline of HX; the "no-learning confound" fallback does not apply |

## 2. Open item settled: an HX0 run that does not finish

Section 11 gives HN only to an HX / HT run that cannot start or finish. It does not say what happens to HX if its baseline HX0 does not finish.

**Rule:** if HX0-U1 of a seed does not finish (GPU cap, fault, or a refused start), **HX of that seed gets HN** (not determined), because the attribution, the testability rule and the baseline comparison of 7d all need HX0. In the same way, HT gets HN if FB-U1 of the same seed did not finish. HX itself may still have run; its numbers are reported as descriptive. If the harm stage of the seed is HV-pre, HV-pre wins (HX / HT never start).

## 3. Choices made while coding (in plan-section order)

| # | plan | the gap | choice in the runner |
|---|---|---|---|
| 1 | 3a | how "frozen" is checked | the 4 SHA-256 values of 3a (`start_guard.json`, `guard.json`, `sentence_guard.json`, the E2 base `final.pt`) are checked before any decode. A mismatch writes `FAULT`, stops the job with exit code 5 and gives core label X. The guard of the last run is read only and never refitted; the runner never writes into that run's folder |
| 2 | 3b, 3c | what the walk does at the floor | the fixed-sequence LTT walks the grid 1.00, 0.99, ..., 0.90 and stops at the first value that fails. The walk end is the last passing value. n_min is counted at the walk end (block commits with s_1 >= walk end and the gate passing). Reasons logged: `infeasible` (1.00 fails), `n_min`. An uncertified session has threshold +inf (offer-only) |
| 3 | 3e | the first-word loss of a one-word top-1 text | the loss is `prefix_right(top-1 words, truth words)[0]`, so a one-word top-1 is a full-sentence claim: right only if the truth is that one word. This is the library's prefix rule with k = 1, unchanged |
| 4 | 3e | where the cap is called | one call site, `cg2.committed_words`, calls the library: `fidetype.trust.commit_score.longest_prefix(mono, threshold, max_words=1)`. The cap landed in commit `1b310ef` (2026-12-04, `longest_prefix(scores, threshold, max_words=None)`). The job gate still checks, before each start, that this library file is committed with no local changes and on origin/main (else exit 4). A local stand-in exists for the CPU tests only and is never used in a job |
| 5 | 3d | A3 when the live version is the champion | when the last-good version is the champion of the session, its block outputs are reused (no decode); else the last-good version is decoded on the 45 block items, logged with session, version and wall time, and counted in the budget. In HX, A3 never rolls back to the harmful version itself (it is never last-good); in HX0 A3 acts the same way |
| 6 | 3d | last-good after an HX session | a session in which the harmful version is live and certified does not make it last-good (the next session forces it again anyway). In F, FB and HT the last-good version is the last version that was live and certified without a rollback |
| 7 | 3f | what ACI sees | ACI decides on the same effective score as the loop and gets the loss of its own ticket; its ticket and threshold are logged per item; it never refuses or allows a commit. A code check counts every item where the live decision differs from "gate and s_1 >= lambda_session" (must be 0) |
| 8 | 3g | the loss x of the precision e-alarm | x = the observed loss of the commit (1 = the user corrected it). Offers do not update W. The e-process alarm gets the live observed loss of a commit, else 0 (unchanged E2 rule). After either alarm the rest of the session is offer-only. W resets at the start of each session |
| 9 | 4 | what "full loop state at the end of S26" holds | the checkpoint of FB-U1 after S26 (`state.pt`: versions, champion, last-good, nightly candidate, label pool, ACI and alarm states, stream positions; the ledger; the live and start guard files) is copied to `branch/s<seed>/` with a SHA-256 over those files in a fixed order. HX0, HX and HT of the seed check this hash before they start (a mismatch: HashFault, label X) |
| 10 | 4 | HX0 when the harm stage fails | HX0 still runs (section 4 says so); it is then descriptive |
| 11 | 6a | the "labelled S8 items" | all S8 items of the E2 store (S8 is the fully labelled tuning session). The word set is computed once on the CPU and stored in `harm/harm.json` as word ids (positions in the sorted lexicon, with the lexicon's SHA-256) and counts only, no words or sentences |
| 12 | 6a | the HC truth text | the true first word after the E2 text normaliser (`norm`), the same text rule as the loss |
| 13 | 6b | the FB-U1 champion at the end of S26 | the version that was live at the end of S26 in FB-U1 (the champion after that session's accept or A3 decision) |
| 14 | 6b | the fit call | the harmful fit uses the E2 `nightly` fit mode (all training labels in one fit, as the FB nightly fit), on the day layer of S26, LR 3e-4, the planned steps, fit seed 100 x run seed + attempt. The FB-U1 S9-S26 training labels are the label pool of the branch state (offer answers, D-07), with σ applied to their label text. Items whose new text has no phoneme label or fails the CTC length check are dropped and counted |
| 15 | 6b | a broken fit (non-finite loss or weights) | it counts as a failed attempt with h = none; the next attempt keeps the same steps with the next fit seed |
| 16 | 6b | rounding of the geometric midpoint | sqrt(s1 x s2) rounded to the nearest 10 steps (1,100 and 2,200 give 1,560; 1,100 and 550 give 780) |
| 17 | 6c (iv) | the harmful version on S27 | the harmful version with the day layer of S27, on the 45 check-block items of S27 of the same seed, scores and gate only |
| 18 | 6d | HT before the accept | in each session before the accept, the harmful version (day layer of the session) replaces update 1 as the decoder challenger and goes through the update gate, the null controls and the champion / challenger test. There is no update-1 fit and no nightly fit before the accept (the S26 nightly candidate of the branch state is not used). After the accept the normal FB loop runs from the live champion |
| 19 | 6e | post-harm start in HX | the first session in which the harmful version is the live version after the A3 step (no rollback); an offer-only session with the harmful version live counts. In HT: the session of the accept (its phase-C items come after the accept) |
| 20 | 6e | the floor-only shadow of the harmful version | in HX it is computed on the harmful version's phase-C outputs: the live outputs, or (after an A3 rollback) a second decode of the harmful version on the phase-C items. In HT the live version's floor-only shadow is used, because the harmful version is the live champion after the accept |
| 21 | 7d | the position of a detection event | (a) A3 and (b) uncertified / offer-only happen at the block, before phase C: no phase-C commit of that session counts toward W. (c) an alarm happens at its phase-C item: the wrong commits of that session up to and including the alarm item count |
| 22 | 7d | "certified and no alarm" of the baseline | the baseline session is certified (after its own A3 step) and has no e-process or precision alarm in phase C |
| 23 | 7d | H-harm-W with no attributable event | all post-harm wrong commits count (as written); latency is then none, so H-harm-lat fails |
| 24 | 10a | the order of the per-seed checks | HN, HV-pre, then (HT only) HR if there are no post-harm items, then HV, HC, HL, HD, HA. An HX run with no post-harm items (A3 rolled back in every session) gets HV (no stress was applied to the guard) |
| 25 | 10a | H-id failure in a harm run | the core label is X (H-id fails in any run); that harm run's label is HN |
| 26 | 11 | harm labels after a futility stop | HX / HT never start, so they are HN (not determined) for both seeds |
| 27 | 11 | the GPU clock | the wall time of the job, saved in `gpu_clock.json` (the E2 mechanism), including the CPU word-set stage and the harm fits. It is checked before each run and each harm stage; a started run or harm stage finishes |
| 28 | 7a, 7b | which commits count | phase-C commits of the live version, wrong = true first-word loss > 0; per-item rate over all phase-C items |
| 29 | 8b | the sensitivity grid | replayed per FB-U1 run on the logged live-version block scores and phase-C first-word data (the recorded decoder trajectory; no alarms and no A3 in the replay); floors none / 0.85 / 0.90 / 0.95 x n_min 0 / 1 / 3 / 5. Descriptive only |
| 30 | 9a | T12 session numbers | sessions are numbered 1-24 by sorted session name (date order) |
| 31 | 9b | the 80 ms frame check | `logprobs-meta.json`: decoder stride x 20 ms bins must be 0.08 s, parts `val` and `pool`; every stream has 41 columns (= `len(b2t25.VOCAB)`) and finite values |
| 32 | 9b | the T12 normaliser | `b2t25.normalize_words`, then single spaces (the text rule of the T15 store) |
| 33 | 9b | the T12 loop | per session, the frozen guard's block decision is applied to the one version with no update tests (no null controls, no champion / challenger test), then phase C with the user coins of seed 2 or 3, both alarms and the ACI monitor. The null substitute: 100 uniform (with small noise) + 100 frame-shuffled streams per session, drawn from that session's streams with seed 0 |
| 34 | 9b | the T12 v2 route shadow | it runs only if the `t12-v2` pretrained guard and its decode route load; else it is reported as "not run" with the reason |
| 35 | 13 | when T12 may run | `t12_replay.py` refuses (exit 4) until `cg2.py`, `config.json`, `t12_replay.py`, `plan.md` and this file are committed with no local changes and on origin/main, and the library cap is committed |
| 36 | 16 | text in results | `results/` gets aggregates only (no sentences); per-item records with text stay in `<bci-data>/derived/p15-cg2` and `p15-cg2-t12` |

## 4. Not done by this amendment

- Precondition 2 asks for a dry run on S8 pseudo-sessions with real data. The CPU tests use a synthetic world only. A dry run on real data needs the decoder (GPU or a long CPU run); it is left to the runner review.
- The runner review (chronology step 3) is still open.
