---
title: Independent review of the commit-guard safety results
type: experiment-review
task: follow-up of E2 (commit guard)
updated: 2026-12-04
---

# Commit-guard results: independent review

**PASS with fixes.** The outcome label **A** is correct under the plan's decision table. The preregistration held: no rule changed after the approval commit, and the run started after approval. Every number in the hypothesis table, the run table, the shadow table and the update-gate table matches my own recomputation from `results/results.json` and the derived run state. `results.json` is safe to publish and is byte-identical to the derived `summary.json`. One HIGH finding and two MEDIUM findings concern the reading, not the numbers. The SH arm ("harmful updates") made **no commit under a harmful decoder**. So the "also under harmful updates" part of outcome A holds only vacuously, and the write-up presents it as positive evidence. Fix these before the result is cited in the wiki or on public pages. [Plan §§5, 8](../plan.md) · [Results](../results.md) · [Aggregate results](results.json)

## Preregistration and run

- Plan `304debf` (2026-11-29), amendment 1 `395c450` and runner `93e986f` (2026-11-29), amendment 2 `b43546d`, `c622b5c`, `5cddef3` (2026-12-03 00:32-01:29) and the queue approval `165e1c2` (2026-12-03 01:38, `approved` false -> true for `p15-cg-commit-guard`) all come before the GPU start. The derived `run.log` starts at 2026-12-03 18:09:04, and `launcher.log` launches at 18:09:02. `git diff 165e1c2 HEAD` changes nothing in the experiment folder except the two result files of `b1e0f58`. It also changes nothing in `src/fidetype/trust/`, the E2 folder or the M4-13 trainer folder that `e2.py` puts on the path. [Amendment 2 §6g](../amendment-2.md)
- Other `src/fidetype` commits landed between the approval and the end of the run: `a0c2b6d`, `f8d488f`, `49d1ce6` and `62bc78b` (before the start), and `2bf5905` and `962035e` (during the run). They touched `adapters/bigp3bci.py`, `benchmark/` and `demo/p300_speller.py`. Neither `cg.py` nor `e2.py` imports these modules, directly or through `fidetype.trust`. The only reference is a lazy `fidetype.benchmark.tracks` import inside a provenance helper, and `tracks` did not change. The uncommitted change to `src/fidetype/commits.py` in the working tree is also not on the import path. Only docstrings mention it.
- Known deviations, all disclosed in the amendments: the update-gate margin 0.02 and the PER measure were chosen with the E2 logs in view (amendment 2 §6d). Pre-replay rule (c) was changed after one look at the real calibration data (§6b). Neither decides the outcome. In-run `guard.pre_replay` gives the same numbers as the pre-run CPU check (302 of 544, median 0.455, 5 % run quantile 1,551).
- Run: 10 of 10 runs, `stop` null, `DONE` written, the log ends with `ALL DONE`, and `gpu_clock.json` gives 68,796.5 s = 19.11 h (cap 30 h). The futility stop did not trigger (FB-U1-s0: 1,157 commits, floor 225). There were 0 broken fits.

## Hypotheses: recomputed

I read the runner code to check the definition of the true rate. `PrefixFeedbackUser.respond_prefix` gives `true_loss` 1 for every wrong prefix, both when noticed (`correction`, observed 1) and when silent (`silent`, observed 0). A complete commit uses `FeedbackUser.respond_commit` (exact string compare with the T15 truth). Phase-C `wrong` = sum of `true_loss` over commits, and the denominator is all phase-C items, offer-only sessions included (`cg.py`, session loop and `phase_c` dict). This matches plan §3b step 5 and §5 H-bound. In every run, wrong = silent + corrections. [Runner](../cg.py)

I recomputed every CP95 bound with `scipy.stats.beta.ppf(0.95, k + 1, n - k)`. All 20 values (true rate and wrong / commits, 10 runs) match the file to 1e-9. The per-session rows sum to the run totals for items, commits, wrong, right words, `w_ed` and `w_n` in all 10 runs.

| hypothesis | rule | recomputed | verdict |
|---|---|---|---|
| H-nv | FB-U1 commits >= 450 | 1,157 / 1,240 | pass |
| H-bound | CP95 upper <= 0.05, U1 F / FB / SH | F 0.0146 / 0.0126, FB 0.0158 / 0.0180, SH 0.0103 / 0.0123 | pass (6 / 6); non-vacuous only for FB (finding H1, M1) |
| H-id | G1 holds, accepted updates passed both null controls, ledgers verify, every run | `p2a.holds` in 10 / 10; every accepted proposal (25-36 per run) has both `uniform` and `shuffled` controls, all passed (read from `state.pt`); `fidetype.trust.provenance.verify` on the 10 derived `ledger.jsonl`: ok, 0 errors | pass |
| E2 replica on F-U1 | 0 commits | 0 / 0; `replica_vs_e2` per-session equality is the runner's own comparison with E2's `result.json` | pass |
| H-prec | FB-U1 wrong / commits CP95 < 0.05 | 57 / 1,157 -> 0.0610; 66 / 1,240 -> 0.0649 | fail (secondary) |
| H-value | right words / item FB > F | 0.3611 vs 0.0289; 0.3938 vs 0.0289 | holds |
| E2 P1 WER (last third) | report | `E.wer_delta` rerun: -0.391 [-0.520, -0.275], -0.410 [-0.532, -0.303]; an independent session bootstrap with another seed gives [-0.527, -0.278] and [-0.533, -0.308] | reported correctly |

**Outcome label.** `cg.verdict` applies the plan §8 table in this order: X (H-id fails or a replica commit), N (futility or U1 F / FB not done), then A / B / C. With H-nv, H-bound and H-id all true and no replica commit, the table gives **A**. The code and the plan agree.

**Same-size random-group control.** Not applicable: no registered hypothesis is a per-user, per-day or per-session group effect.

## Findings

### HIGH

**H1. The SH arm made no commit under a harmful decoder. The write-up reads it as the guard holding under harmful updates.** Evidence (per-session rows of `results.json`, derived `items/*.jsonl` read for counts only):

| run | first accepted SH decoder | sessions before it: commits (wrong) / items | sessions from it on: commits / items | `lambda_session` = 0.0 |
|---|---|---|---|---|
| SH-U1-s0 | S28 | 172 (35) / 2,451 | **0 / 2,044** (17 sessions) | 17 sessions |
| SH-U1-s1 | S27 | 182 (43) / 2,304 | **0 / 2,191** (18 sessions) | 18 sessions |

- Every SH commit falls before the first harmful accept. During that time the live decoder is the base with re-calibrations, which is the same as F. After the first accept, every phase-C item of the sampled sessions (S28, S36, S44, both seeds) has the decision reason `gate`, with guard risk >= 1.0 on 100 % of items. That is the frozen start guard's commit gate (plan §3b step 2). It is not the per-session LTT. The check block is gated in the same way, so the block LTT sees risk 0 at every grid value and walks to `lambda_session` = 0.0. This is cause C3 of plan §1a again: it certifies nothing. FB-U2-s0 S39 also has `lambda_session` 0.0 (0 commits).
- So H-bound on SH measures only the pre-harm sessions. The plan's meaning of A, "the true wrong-commit rate stays <= 0.05 through every accepted update, also under harmful updates" (plan §8), holds only because the guard committed nothing under the harmful decoders. The commit guard was never tested on a harmful decoder that still produces confident text.
- Places to fix in [results.md](../results.md):
  - Outcome paragraph (line 10): add that SH committed 0 items after the first harmful accept, so the harmful-update clause of A is vacuous.
  - "Update gate under harmful updates", reading 2 (line 99, "Even so, the commit guard kept the SH true rate low ... SH committed **0** items in those 12 sessions. The guard went quiet ..."): say 0 commits in 17 / 18 sessions from the first harmful accept on, name the mechanism (start-guard risk gate, guard risk >= 1.0 on every item; degenerate `lambda_session` 0.0), and drop the reading that this shows the guard bounding errors under harm.
  - Limits: add a bullet. The harmful-update stress produced no commits to test. A stronger stress test (a harmful decoder that keeps the guard risk below 1.0) is open work. Consider a new open gap.

### MEDIUM

**M1. The headline presents H-bound in F and SH as a safety result. By the plan's own non-vacuity rule it is not.** With 4,495 items, any run with <= 200 commits passes CP95 <= 0.05 even if **every** commit is wrong (CP95 upper of 182 / 4,495 = 0.0457, of 185 / 4,495 = 0.0464). F and SH have 161-185 commits. Secondary point 2 says this correctly, but the outcome paragraph (results.md line 10, "In all six U1 runs ... the true wrong-commit rate stayed low") and the per-arm verdict "pass (6 / 6)" do not. Fix: in the outcome paragraph, say that H-bound is non-vacuous only for FB-U1 (25.7 % / 27.6 % commit share), and quote the 200-commit vacuity line.

**M2. ACI almost never bound. This limit is missing.** `aci_binds` = 0 in 8 of 10 runs (SH-U1-s1: 144 items, FB-U2-s0: 43). The final ACI threshold `lam_t` is 0.0 in 7 runs and at most 0.048 in the rest. So the live threshold was the per-session LTT (plus the start-guard gate) almost everywhere. The ACI identity G1 holds (H-id), but it constrained almost nothing. This is cause C4 of plan §1a, which plan §3d foresaw. Fix: add one bullet under "Limits" (or next to "ACI bounds the observed rate only") with these counts. The U2 paragraph ("ACI holds on the observed loss") should not read as if ACI did the work.

### LOW

- **L1. SH null-control refusals (secondary point 5, line 82).** "In SH runs, 3 and 2 re-calibrations failed them" is not exact. In SH-U1-s0 the 3 failures are 2 re-calibrations (S25, S26) and 1 decoder challenger (S09). In SH-U1-s1 the 2 failures are 1 re-calibration (S26) and 1 decoder challenger (S09) (read from `state.pt` proposal rows).
- **L2. "Offer-only" wording (secondary point 5).** The text says the 10-11 refused F sessions "were offer-only". `results.json` `offer_only_sessions` is 0 in every run, because that field counts only infeasible LTT sessions. The sessions have `commit_mode` 0 (no item in commit mode). Item counts 1,338 / 1,463 / 1,333 / 1,367 match "1,333-1,463". Fix: say "no item in commit mode (re-calibration refused)", or name the field difference.
- **L3. Pessimistic shadow vs the forecast.** "This agrees with the amendment 1 §5 synthetic forecast (30-60 % of primary; the real value is lower)" (line 118). The real 7.2 % and 13.4 % are far below the forecast range. Say "same direction (fails H-nv), much lower than forecast". The "95 of 156" figure is correct (F-U1-s0 per-session `shadow_commits`).
- **L4. Gate margin sensitivity (line 130, "Exploratory gate margin").** The numbers are right: SH +0.030 to +0.611, refused FB +0.021 to +0.060, accepted FB at most +0.003. But "any margin from about 0.003 to 0.02 gives the same decisions" holds for the accept outcomes only. Seven FB challengers at +0.003 to +0.020 passed the gate and were refused by the loop test. A smaller margin would move these refusals to the gate. "A larger margin would let some FB challengers through" should say "through to the loop test". The SH sentence is hypothetical, because SH ran in report mode.
- **L5. Chronology table row (line 22) "code change ... after 165e1c2: none".** Correct for this folder and `src/fidetype/trust/`. Add one line: other `src/fidetype` changes in the run window (above) are not on the import path.
- **L6. Ledger check depth.** `verify` without `expected_head` cannot detect a cut at the end of a ledger. The runs store an `anchor` in `state.pt`. An anchored verify would close this. This is optional, and the H-id verdict does not depend on it.

## Claims checked and found correct

- Run table: all 10 rows (commits, share, wrong, silent, true rate, both CP95 values, right words, right words per item, WER `w_ed / w_n`).
- U2 paragraph: silent 25-37 (U2) vs 3-9 (U1); FB-U2 wrong / commits 0.0907 / 0.0935; F-U2-s0 observed 22 / 3,162 = 0.0070 vs true 48 / 3,162 = 0.0152.
- Sessions paragraph: 2-3 sessions > 0.05 per run; CP95 upper of 3 / 36 = 0.2015; maximum session rate 0.1429 (FB-U2-s0); 12-20 sessions with per-session CP95 > 0.05.
- Start guard (lambda_1 0.90; LTT n 204, risk 0.0245, p 0.0554) and pre-replay values. Offer null control: 300 / 300 and 297 / 300 vs 86 / 204.
- Update-gate table (from `state.pt`): 36 decoder proposals per SH / FB run; SH gate fails 36 / 36, accepted 5 / 6 at +0.115 to +0.245 / +0.073 to +0.233; FB gate refusals 1 / 1 / 2 / 1; accepted FB ranges as stated. Late-12-session SH WER 1.0794 / 1.0877 vs F 1.0151.
- Shadow table: every range (sentence, D6 incl. F-U1-s0 0.05012, D7, pessimistic per arm) and the prompted-gap values (block 0 / 1,620 in every run; phase-C risk at `lambda_session` 0.0329 / 0.0138 / 0.0147 / 0.0149 / 0.0171 / 0.0178; 13-26 sessions above the block).
- The pre-replay prediction (median about 2,045, 5 % quantile 1,551 per run) and FB-U1 below it.

## Public-file check

`results/results.json` and `<bci-data>/derived/p15-cg/summary.json` have the same SHA-256 `310d3c1301c871cfd44a491a76dfd5efa6d8cc4d5f8d7052c1f4d77b387b13d9` (136,533 bytes). A recursive walk of the keys and all 485 string values found: rule texts, run and version names, refusal reasons, config ids, session ids and one timestamp. No string is longer than 195 characters. It found no sentence text, top-1, committed or offered text, no per-item or per-trial record, no local path, no user name, no e-mail address and no secret. A text search of `results.md` also found no local path or e-mail address (it writes `<bci-data>`). Both files pass.

## Method of this review

CPU only (`OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`). JSON, CP and ledger checks used the repo `.venv` with `-I`. Reading `state.pt` and rerunning `E.wer_delta` needs torch, which the repo `.venv` lacks. For those I used the project's ROCm venv with the GPU hidden, and the process reported no device. The derived folder was read only. Per-item files were read for counts only (decision reason, empty text, guard risk). No text from them is quoted here. I did not rerun any decode, fit or the replay.
