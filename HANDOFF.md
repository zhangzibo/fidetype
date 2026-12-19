> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](README.md).

# HANDOFF: where are we

Start each CLI session with the [shared handbook](AGENTS.md), this handoff, the [tracker](wiki/progress/tracker.json) and the [decision queue](wiki/questions/decision-queue.md). These records are authoritative across CLIs. The startup prompt points to all four (`d70fe9e`). Claude-specific memory is optional.

Updates from 2026-11-13 to 2026-12-07 are in [docs/archive/handoff-2026-11-13-to-2026-12-07.md](docs/archive/handoff-2026-11-13-to-2026-12-07.md). Older updates are in [docs/archive/handoff-2026-11-08-to-2026-11-12.md](docs/archive/handoff-2026-11-08-to-2026-11-12.md).

## Update 2026-12-19 09:30 PST (records R-113: work done, publishing day, then a pause)

**Where we are.** P19-19 is finished. The GPU is idle. No long-running jobs are active (the P19-19 launcher and `train-all` job ended; nothing to check, stop or resume). Main CI is green: the tests workflow passed at 3dca8a82 (run 50513910653).

Done 2026-12-18/19:
- **P19-19** (3dca8a82, [results](experiments/2026-12-18-p19-19-front-end/results.md)). Training 2026-12-18 23:08 to 2026-12-19 02:30, 3.332 GPU h of the 4.5 h cap. CPU eval 08:11-08:54. Arm A2 selected. H1 passes: H PER 0.3648 against 0.3861 (A0), difference -0.0213, upper bound -0.0165. Control C1 fails for A1-s1, A2-s0 and A2-s1 (shuffled PER 0.89, 0.84, 0.85; rule > 0.9). The next step (end-to-end on H, with an amendment that states how the C1 failure is handled) is parked until the owner re-evaluates.
- **P19-21 / P19-07** (preprint 1 audit). Frozen pre-registration 11777ba7, results f616a8f7 on six data sets (includes the measured T15 audit that P19-07 waited for). Manuscript 8686dc9f. Paper fixes becfffbe (Table 1 related work, Fig. 1, supplement, references checked).
- **P2-24** (1ea1b254): retry saves in the remaining writers. Pinned, self-hashing and audit-folder writers are left unchanged by design.
- **P18-10** (525f3e18 CI causes; 32eda75a stale `sdk/c/Cargo.lock` after the 0.2.0 bump). Closed on the green run.
- **P8-12** partial (038f0873, 15 launchers and 6 helpers). Stays open.
- Publishing prepared, not yet published: release 0.2.0 (adcd8cea), Hugging Face model cards and uploader (0f1d29e6, D-60 c41f88d8), venues page and bioRxiv package (39d2dca3).

**Owner steps today (2026-12-19), in order:**
1. Upload the two pretrained models to Hugging Face.
2. Claude commits the model URLs, updates `tests/test_pretrained.py` (willett manifest test) and `weights_status`, before any tag.
3. Wait for green CI on that commit.
4. Push the tags as in [docs/RELEASING](docs/RELEASING.md).
5. Owner reviews the preprint 1 Discussion.
6. Rebuild the preprint PDF (`papers/preprint1/biorxiv/`).
7. Post to bioRxiv (submission sheet in the same folder).

**Then a planned pause** to re-evaluate direction. Do not start new work during the pause unless the owner asks.

Parked groups (do not start without the owner):
- New GPU studies: P19-10 (UBM front end on SpanishBCBL) and the other D-53 runs; P19-19 next step.
- Stronger-decoder rows.
- Outside-data rows: P19-20 needs the CSL-EMG data.
- PR and hosted-check rows (installer PR #4, proposal #5 after 2026-12-25, DCO, Pages).
- P8-12 remainder.
- Quiet-machine timing tests.

## Update 2026-12-18 11:20 PST (depth lane: P19-17 done, P19-19 queued)

- Done today: P19-22, P19-18, P19-17 (word-level commit: test precision 0.735 at coverage 0.262). D-53: owner approved three GPU runs (P19-19, P19-10, P19-20 front end), one at a time after the preprint 1 audit.
- Claude now also does breadth items (owner, 2026-12-18).
- P19-19 job: finished 2026-12-19 (see the update above). The job entry was removed.

## Update 2026-12-17 23:50 PST (records R-112)

- Head 8ca5fb09. Split twelve outside waits from eleven R-111 parents (gaps 548 to 559, [mapping](wiki/log.md)). Only P9-01 local delivery closed at 6c7fbbbf after review and GitHub registration checks. P9-05 tracks the licence and patent decision. P9-06 tracks hosted DCO evidence independently. 739/846 done, 107 remaining, 71 externally blocked and 28 parked.
- P14-89 and P13-03 remain open. Check installer PR #4 run 50248526759 against head 7fa9945b82946ed95f02b407b0f732ed85f524a1 separately. PR #3 validation does not establish scoring or public delivery. No hosted checks here. Check proposal #5 for objections after 2026-12-25 07:31:47 UTC.
- Preserve the preprint freeze, R-100 inputs, R-102 recovery safeguards and P13-24 hold. No restart, concurrent studies or timing. Keep the separate Pages verification and all earlier holds.

## Update 2026-12-17 23:43 PST (records R-111)

- 6c7fbbbf covers the 11 requested items. Two moved from todo to in progress. No full closure. 738/846 done.
- [Installer PR](https://github.com/zhangzibo/fidetype/pull/4) and [coverage proposal](https://github.com/zhangzibo/fidetype/issues/5) opened. Check the exact run and consensus period before adoption. No signing, release or data collection.
- Keep the audit freeze, R-100 and R-102 instructions and P13-24 hold below. No new local study or GPU work. The approved Pages dispatch 50243461368 was cancelled. Verify the replacement main deployment separately.

## Update 2026-12-17 22:46 PST (records R-110)

- Head 87aad081. P2-27 (gap 284) closed for coverage at 5a210094. All 34 [inventory rows](experiments/runner-recovery.md) reviewed. Seven strict restart failures remain unresolved in P2-84 (gap 547). 738/846 done, 108 remaining.
- 22be0b11, bcdb510c and 8a8bb5fc advanced save retries, path cleanup and browser setup. Pins and hosted verification remain. See [log](wiki/log.md).
- P5-34 registered at 87aad081 after the selection-commit fix (18 generated tests, seven probes). No study ran. P13-35 fixture checker a1610be8 passed 86 generated tests. Both items remain open.
- Owner authorized the live test and conditional SDK release. PR #3 open, validation 50237077793 queued. SDK preview 50234753385 queued. Keep D-44 review and hosted checks. No closure for either path.
- Conditional follow-up for the two queued runs requires independent review and activation. No schedule is confirmed. If activated, read `%TEMP%/ft112-hosted.status.json` for status and create `%TEMP%/ft112-hosted.stop` to request a stop.
- Preserve the 15:40 preprint freeze, R-100 inputs and R-102 safeguards. No concurrent studies, timing or P13-24 restart. Attempt 3 requires investigation, exclusive CPU coordination and separate approval.

## Update 2026-12-17 21:54 PST (records R-109)

- Head c3077f72. P19-14 (gap 535) closed at 49d3c013 after review. Failure two survives restart and fails the cell. Unfinished legacy states lack retry history and fail closed. 737/845 done, 108 remaining.
- 8698eed2 covers legacy saves, paths and TD-4. 77daffb2 adds one MPD restart check, offline PR rehearsal, site comparisons, SDK links and a KT offer candidate. c3077f72 adds validation metadata checks and a paired bias summary. [Eleven open items advanced and one closed](wiki/log.md). Generated checks only. No evaluation. Hosted CI verification and deployment remain open.
- Preserve the 15:40 preprint freeze and instructions below, R-100 inputs and R-102 recovery safeguards. No concurrent studies, timing work or P13-24 restart. Attempt 3 requires investigation, exclusive CPU coordination and separate approval.

## Update 2026-12-17 20:51 PST (records R-108)

- Head 3c3d1238. P14-13 (gap 27) started around 20:41 PST and remains in progress. The KT decoder and scorer passed generated checks and independent review. All four oracle entries are labeled. Post-commit leaderboard `--check` passed. Unchanged at 736/845 done, 109 remaining.
- Verify real asset provenance and review burst alignment before KT evaluation and a scored entry. No study or approval. D-27 remains paused.
- Keep the 15:40 preprint freeze and instructions below, R-100 inputs and R-102 recovery safeguards. No concurrent studies, timing work or P13-24 restart. Attempt 3 requires investigation, exclusive CPU coordination and separate approval.

## Update 2026-12-17 20:33 PST (records R-107)

- Head 25e293b6. First batch 9a51c632 covers P15-67, P15-69, P4-46, P3-11 and P13-32. The second batch covers P15-42, P15-46, P15-76, P15-48, P11-24 and P8-12. All 11 remain open. Unchanged at 736/845 done, 109 remaining.
- [Review notes](wiki/log.md) include the P15-76 wall-time correction and the withdrawn P11-24 excess-risk claim. No new results or approvals. D-27 remains paused.
- Preserve the 15:40 preprint freeze and instructions below. No concurrent studies or timing work. Keep R-100 inputs and R-102 recovery safeguards. No P13-24 restart during the audit. Attempt 3 still requires investigation, exclusive CPU coordination and separate approval.

## Update 2026-12-17 19:14 PST (records R-106)

- Head 9c2e74de. P8-12 (gap 457) remains open. Portable paths cover 23 replay scripts (two docstring-only changes) and the shared trust loader. All 100 generated checks and three independent reviews passed.
- P2-27 (gap 284) remains open at 92fac6b9. All four independent reviews passed. Generated CPU checks had 16 passes and four strict expected failures for skipped-loss counts. Frozen M4-13 still diverges on stochastic resume. Unchanged at 736/845 done, 109 remaining.
- Keep the 15:40 preprint audit freeze and instructions below. No concurrent studies or timing work. Preserve the R-100 inputs and R-102 P13-24 recovery hold. No restart during the audit.

## Update 2026-12-17 18:58 PST (records R-105)

- Head cd75f961. All three items remain open. Tracker unchanged at 736/845 done, 109 remaining. No new decisions or approvals.
- **Preprint audit active.** Keep the 15:40 freeze and its check, stop and resume instructions below. No concurrent studies or timing work.
- **P13-24 recovery hold.** Preserve the R-100 inputs, wrapper, evidence and scratch. R-102 safeguards remain in force. No restart during the audit. Attempt 3 still requires investigation, exclusive CPU coordination and separate approval.
- P2-24 (gap 281). Reviews passed for 17 runners at 939c03f9 and 10 at 5f10be51 after the retry logging fix. The frozen M4-13 evaluation cache and legacy coverage remain open.
- P2-27 (gap 284). Four GRU restart checks passed at 5f10be51 after correcting the lookahead fixture. Other restart paths and stochastic recovery remain open.
- M2-12. cd75f961 registers the [simulator comparison](experiments/2026-12-17-guard-retune/plan.md) after the frame evidence fix. No measurements. Keep the CPU hold.

## Update 2026-12-17 18:42 PST (records R-104)

- Base 0796a4b8. The owner approved both decisions. Dashboard 736/845 done, 109 remaining. Retain the preprint freeze and P13-24 recovery hold below.
- P1-21 (gap 321). D-50 approved at ef37ba77. The written specification governs through 1.0 Stable. Both schemas remain informative. Local generation matched and all 244 comparable cases agreed.
- P18-11 (gap 532). D-51 approved at ef37ba77. The owner accepted the cross-body design in b0f22d57. P18-04 stays parked. No training or release approved.
- Local lite parity excluded 109 cases and 41 NPZ cases. No RC4 rule changed. Hosted tests queued.

## Update 2026-12-17 17:26 PST (records R-103)

- Base 5633c2c3 through 61f863a1. One historical correction and one completed draft bring the tracker to **734/845** countable tasks done, 111 remaining. Hosted CI pending. Rebuilt the dashboard and engineering queue.
- M1-10 was checked off at cbb6e8cf on 2026-11-08 at 17:47:40 PST. Start unknown. The [M1-C comparison](experiments/2026-11-08-m1c-decoder-aux/results/table.md) at f289ef35 shows no improvement. Mean sentence greedy test CER rose from 0.670 to 0.684.
- P15-55 stays parked under D-33. The [P19-09 results](experiments/2026-12-11-gaddy-emg-path/results-step3.md) count once. P15-53 still needs the registered stage-two amendment. P15-67 has a plan only.
- P11-04. The spec and benchmark manuscript draft is complete at 61f863a1. Technical checks passed after two corrections to the methods. External peer review (P11-05) and submission are separate and remain pending. [Manuscript](papers/spec-benchmark/manuscript.md).
- P14-14 (gap 29) stays open. Reviewed arithmetic at afbe2db0 puts the current whole-sentence ceiling at 3.590386 WPM even with perfect selection at no cost. Beating 4.003056 WPM requires at least 6.561% of reference words in exactly correct top choices. The current share is 5.762%. The stronger decoder entry with certification status and both controls is still missing. [T12 speed bound](experiments/2026-12-17-input-controls/t12-speed-bound.md).
- The breadth audit found no additional closure candidates.
- Keep the R-102 P13-24 recovery hold and all freezes. Preserve the R-100 inputs and evidence. No restart during the preprint audit. Keep the 15:40 preprint freeze and check, stop and resume instructions below. No concurrent study or timing work.

## Update 2026-12-17 16:41 PST (records R-102)

- **P13-24 recovery hold.** Attempt 002 ended at 16:32:01 PST with INCOMPLETE (SystemExit). Owned job termination was confirmed. The cause is unknown. No resource stop was logged. Independent validation confirmed all 155 S checkpoints (3,100 draws). No rank verdict. Keep all freezes. No restart during the preprint audit. Attempt 3 requires guard investigation, coordination for exclusive CPU use and separate approval. The independent check used validate_existing in `$env:TEMP/p1324-supervisor99-68ef3ab2/verify.py`. The earlier attempt deadlines and worker IDs are historical. Preserve the R-100 inputs, wrapper, evidence and scratch. Follow R-100 and R-101 recovery safeguards only after approval.
- **Preprint audit active.** Keep the 15:40 freeze and the audit check, stop and resume instructions below. No concurrent study or timing work.
- Head 914386a0. All ten tasks remain open. af7478e4 covers live-view paths (P8-12) and offline action confirmation reporting (P12-09). bcbf86ff covers three E1 restart schedules (P2-27). b0f22d57 prepares schema authority (P1-21, D-50), cross-body design (P18-11, D-51), partial ranking (P6-07) and field registration (P1-26). 970e2d1e compares future consumer behavior (P1-27) separately from FEP-0013. D-50 and D-51 await owner decisions. No closures or new gaps. Last dashboard count 732/845.
- P6-17. 914386a0 adds optional aggregate tables for raw EMG decision time and recorded null exposure. Generated reports are excluded. Real paired evidence, end-to-end latency and matched intervals remain outstanding.
- P17-03. Ethics review is still outstanding. No submission.

## Update 2026-12-17 15:40 (depth lane: preprint 1 audit running)

- P19-21: the owner approved the pre-registration. Frozen at `11777ba7` (code `34f200d6`, 82 hashes in `freeze.json`). Amendment A1 (`f6d98572`, [amendments.md](experiments/2026-12-13-preprint1-lm-share-audit/amendments.md)) fixed a parse error in `run_audit.ps1` before any step ran.
- **Active job: the preprint 1 audit**, started 2026-12-17 15:35. About 39 CPU h, cap 50. Order: hw, e2q, ge, t12, t15, sb, then family. Output: `D:\bci-data\derived\preprint1-audit`.
  - Check: `Get-Content D:\bci-data\derived\preprint1-audit\run.log -Tail 5`. It is done when `DONE` exists. `PAUSED` means a memory stop.
  - Stop: `Stop-Process -Id (Get-Content D:\bci-data\derived\preprint1-audit\run.pid)`, then stop its python child (`harness.py ... --part audit`).
  - Resume: run the launch line again (`Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','experiments\2026-12-13-preprint1-lm-share-audit\harness\run_audit.ps1'`). Finished rows are skipped.
  - **Do not edit** any file that `harness.code_hashes()` covers during the run: prereg.md, the experiment's adapters/harness/pilot, and `src/fidetype/{pretrained,lm,decoders,data,streams}`. A change breaks the lock and stops the later steps. A needed change is a dated amendment in amendments.md.

## Update 2026-12-17 15:33 (records R-101)

- P13-24 at 34f200d6. After the PC interruption, attempt 002 resumed at 15:32:34 PST on Dec 17. Three groups passed validation. Group 4 was all zero bytes and was preserved separately. The worker recomputed its 20 draws from the registered seed. No rank verdict. Still 732/845 done.
- Keep the R-100 freeze and exclusive CPU slot. Monitor 15116 and initial S worker 21388. The 18-hour cap falls at 09:32 PST on Dec 18. Use the same $r and $d below. Check `Get-Content "$r/monitor-002-35d0197c6e8143de95508a5529952f60.log" -Tail 5` and `Get-Content "$r/002/S/stage.log" -Tail 2`. Substitute SL after transition. Require EXTENSION COMPLETE, 002/complete.json and bound receipts before review.
- Stop with `New-Item -ItemType File -Path "$d/STOP"`. Confirm shutdown before any recovery. Use the R-100 procedure with attempt 2 for receipt validation. Only after investigation and authorization use ResumeReviewed -Attempt 3. Never reuse a claim.
- The local tracker contained only zero bytes. Preserved a private backup and restored the committed copy before updating records.

## Update 2026-12-17 15:05 (records R-100)

- One reviewed closure since `c5316c62` through `b4bbb455`. The [dashboard](wiki/progress/index.html) count moves from 731 to 732 of 845 countable tasks done, leaving 113.
- P4-33 (gap 341) closed at 14:56:05 PST. The documentation and public-data option passed independent review. c6040053 fixed the protocol before measurement. 4f0bb91b reports three SpanishBCBL recordings with 306 channels. Zeroing the fourth second changed 0/900 earlier output rows and 0/9 completed flag reports, then 300/300 tail rows and 3/3 tail reports. This checks startup in two-second chunks only. Windowed tSSS needs later samples. The preset adds no SSS or tSSS and the check establishes neither general causality nor noise removal quality. [Protocol](experiments/2026-12-01-p4-31-preset-validation/meg-prefix-protocol.md), [public MEG check](experiments/2026-12-01-p4-31-preset-validation/meg-prefix-results.md) and [causal limits](docs/signal-processing.md#meg-noise-removal).
- P2-24 (gap 281) remains open. e870ae83 deferred retry imports in P11-09/11 so archived SDK reads still work. 8e69be38 covered seven EMG runners and dataset cache writes (26 generated tests). bdd49019 covered six CPU replay runners (18 tests), including two that load the checkout save helper by path without replacing the archived SDK. b4bbb455 covered profile and soak saves (nine tests). Re-review confirmed soak retry messages omit private paths and errors, and broken logging no longer reports failure after a successful save. Remaining work includes the M4-13 periodic evaluation cache and legacy one-shot helpers whose retirement is unconfirmed. Preserve pinned P11-14, P15-35/35b, F2-E3 for P15-26, P5-57, P13-24, P4-12 and P6-06 versions. Protect new versions before reuse, including the onset fit cache. Review direct training status writes separately and preserve exclusive directory renames. The static audit excluded depth studies and cannot establish full coverage.
- P11-15 (gap 125) remains on hold. Three further 20-second samples ending by 14:54:12 PST measured 54.94%, 51.19% and 44.68% machine load against a strict below-25% gate. The 1,221-item order, eight users, model digest, guard ID and 38 supporting files checked out. No timing arm ran. Recheck admission before each arm after the P13-24 slot is released.
- P13-24 (gap 350, [registration](experiments/2026-12-16-es-rank/plan.md) `b9530874`). On 2026-12-17 at 15:04:10 PST the reviewed supervisor started attempt 001 at b4bbb455 and verified the S worker. All six wrapper hashes, 147 input pins and 122 verification receipts matched. The serial S, SL and summary stages have exclusive CPU use. Allow an estimated 12.58 hours plus overhead, with an 18-hour cap per invocation. No rank result yet. At 15:04:45 PST the first S checkpoint passed the 20-draw evidence check and archived first-draw comparison. The supervisor reported an active worker at 15:05:10 PST. The recovery review caught unverified stage skips and interrupted attempt markers. The revision binds successful receipts to the worker checks, log and ordered checkpoint hashes, and publishes claims and completion markers by rename. Re-review passed.

### Active P13-24 run

- No concurrent study or timing work. The supervisor holds the shared timing lock and keeps the machine awake. At admission 10.181 GiB was available against 4.5 required. The job commit limit and sampled worker working-set cap are 2 GiB with a 2.5 GiB reserve. One thread, below-normal priority, both GPU masks set to -1. The cap falls around 09:04 PST on December 18. Monitor 43188 verified S worker 43060. Worker IDs change by stage. Never stop by PID.
- Freeze `experiments/2026-12-16-es-rank/{plan.md,run.py}`, `experiments/2026-11-19-p11-09-emg-trust/run.py`, `experiments/2026-11-19-p11-11-emg-nonvacuous/run.py`, `experiments/2026-11-20-p11-12-emg-nosignal-gate/run.py`, `src/fidetype/utils/{isolation,power}.py`, package initializers and environment. Preserve the wrapper, scratch, SDK snapshot `8dde818`, historical Git sources `d6b93e4`, source caches and all pinned inputs. No other writers.
- From the repo root in PowerShell, set `$r=Join-Path $env:TEMP 'p1324-supervisor99-68ef3ab2'` and `$d=Join-Path $env:TEMP 'es-rank-641b77b20dd84f4faaa978b8beefde49'`. Check `Get-Content "$r/monitor-001-84071dba2b924156b447c5a266b76aec.log" -Tail 8` and `Get-Content "$r/001/S/stage.log" -Tail 2`. Substitute SL after transition. Require `EXTENSION COMPLETE`, `001/complete.json`, bound receipts and `001/summary/stage.log`, then independent review. Keep partial outputs private.
- Stop only with `New-Item -ItemType File -Path "$d/STOP"`. Allow 90 seconds to reach a draw boundary plus bounded cleanup. Confirm exit and keep the marker and evidence. No automatic retry. See `$env:TEMP/p1324-active99.txt` and `$env:TEMP/p1324-supervisor99.txt`.
- Recovery requires investigation, separate authorization and approved STOP clearance. In a separate shell set OMP_NUM_THREADS, MKL_NUM_THREADS and OPENBLAS_NUM_THREADS to 1 and HIP_VISIBLE_DEVICES and CUDA_VISIBLE_DEVICES to -1. Only a verified clean drained exit missing its receipt permits validation after independent digest approval, e.g. `& .venv\Scripts\python.exe -I -B "$r/monitor.py" --validate-receipt 1 S '<reviewed-exit-json-sha256>'`. Failed provenance stays on hold. After separate approval for the next attempt following claim 001 use `& "$r/launch.ps1" -Mode ResumeReviewed -Attempt 2`. Revalidate completed groups and restart an incomplete group from its registered seed.

## Update 2026-12-17 14:51 (records R-99)

- One closure since `b63ded7c` through `6500d29a`. P6-06 (gap 28) brings the tracker to 731/845 countable tasks done, 114 remaining.
- P6-06 followed `f7a9ff4d` and `24d82446`. Both registered CPU runs exited 0. Independent review passed for both reports. T12 v2 (196de840) reran all 880 trials with real, time-shuffled and zero neural input. Both CER gaps passed. The guard committed on 17, 1 and 0 trials respectively. It offered text on all 880 zero inputs. Always commit failed the 5% ceiling (880/880). Handwriting v2 (869a3d4a) covered all 27/254 sentences held out by both splits across three sessions. Real CER was 21.429% versus 100% on each control. The guard offered on 24 real trials, abstained on both controls and never committed. This gives no commit accuracy evidence. The published RNN retains its output-level stand-ins on 81/254. Rankings unchanged. [Results](experiments/2026-12-17-input-controls/results.md), [T12 cards](experiments/2026-12-17-input-controls/t12-controls.json), [handwriting card](experiments/2026-12-17-input-controls/willett-controls.json), [benchmark guide](benchmark/README.md) and [track table](docs/benchmark-tracks.md).
- T12 ran 14:27:43 to 14:41:03 PST. Willett ran 14:42:29 to 14:46:32 PST after T12 shutdown and receipt checks. The reviewed reports landed at 14:43:58 and 14:49:43 PST respectively. Both aggregate hashes matched their receipts. All CPU studies for this batch have ended. Their freezes on `src` and registered dependencies are released. Earlier stop and resume instructions are historical. P11-15 still awaits a quiet slot.
- P2-24 (gap 281) remains in progress. fdd99843 protects EMG and logits saves. Review passed 23 generated EMG tests after repairs for missing labels and truncated markers, and five focused logits tests. 6500d29a protects shared parallel checkpoints, preprocessing and five historical runners. Review passed 21 shared publication tests after rollback and writer contention fixes, plus 28 historical tests. The study freezes have ended. The onset cache and full runner coverage remain open.
- P5-25 and P5-26 (gaps 73 and 74) remain in progress. The first T15 attempt was inconclusive. A separate authorized T15 diagnostic (14:47:54 to 14:48:11 PST) found 0 of the first 16 complete float32 output matrices byte-identical across 11 sessions. The cause, numerical differences and decision impact are unknown. The 701-output projection remains on hold. No admission, tuning, policy scoring or retry. The diagnostic exited 2 with a receipt. The verified T12 result in `81c58264` stands. Mixed-text approval is limited to these two tasks. D-27 remains paused.

## Update 2026-12-17 14:28 (records R-98)

- One reviewed closure through `185d7115` brings the tracker to 730/845 countable tasks done, 115 remaining. CI queued.
- P5-29 (`185d7115`, 14:25:08 PST) completed the registered `a5f8c8b0` T12 comparison. The supervisor recorded exit 0 and completion at 14:20:50 PST. With midpoint 0.99 fixed, hybrid gave 4.499 versus single 4.507 safe WPM. The paired difference of -0.0082 (95% interval -0.0153 to -0.0031) favored single while clearing the -0.25 margin. Without reading cost both gave 4.761. Stream gave 4.739 with reading cost. Both stream comparisons were unclear. Median correct-prefix delays were 3.24 s hybrid, 3.42 s single and 1.16 s stream. All passed controls. Wrong trials were 19/400, 19/400 and 11/400 respectively. One participant, reused sessions and estimated word ends limit inference.
- P4-12 (`89eea982`, 14:15:29 PST) remains incomplete. The frozen fit passed independent checks despite the monitor teardown exception. Both test processes exited 2 on the final run. No resource stop was logged. Cause unknown. No retry, no refit and no full F1, precision or CER verdict. Any new evaluation requires a separate decision and preregistration accounting for test exposure.
- P5-25 (`81c58264`, 14:18:19 PST) verified all 400 T12 scores bit for bit from scratch. The interrupted attempt contributed no rows. Fixed, ACI and marginal bandit ACI gave 1.821 safe WPM. Sliding window and adaptive-window ACI prevented two wrong commits each but fell to 1.582 and 1.675. One simulated trajectory. The T15 first-batch provenance attempt exited 3 at 14:26:33 PST without a usable result or receipt. Cause and stage unknown. Neither byte equality nor mismatch was established. No retry, policy scoring or admission. Verification of all 701 outputs remains required. Mixed-text approval stays limited to P5-25 and P5-26. D-27 remains paused.
- P6-06 (`f7a9ff4d`, `24d82446`) passed independent inventory verification for both cohorts. T12 alone started at 14:27:43 PST under single-thread CPU supervision. Heartbeat at 14:28:43 PST. Freeze the entire `src` tree and all registered dependencies. No concurrent timing runs. Willett has not launched. Results and card updates remain pending. The 27/254 handwriting overlap cannot replace the original RNN.
- P11-15 remains blocked by load. The 13:50 PST stop preceded all timing arms. P5-29 ran from 13:57:26 to 14:20:50 PST without CPU timing overlap. Its earlier monitoring instructions are historical.
- P6-06 supervision (`$env:TEMP/p606-active97.txt`). Supervisor 23228, owned launcher 19980, verified worker 12996. Both GPU masks are -1. Set `$d=Join-Path $env:TEMP 'p606-full97-2435ad68b7c24677b32db17bbe3d7848'`. Check `Get-Content "$d/t12.monitor.log" -Tail 5` and `Get-Content "$d/t12.progress" -Tail 3`. Check `t12.monitor.err` and `t12.errors` privately. Require exit 0, job drain, `t12.done` and a matching `$env:TEMP/p606-inventory97-bb3bbfc2ff5b1c9c/t12/aggregate.json` before review.
- To stop, use `New-Item -ItemType File -Path "$d/STOP"` and confirm supervisor shutdown. Never kill by PID. No automatic restart or Willett launch. Resume only after separate coordination and review with matching inputs, code, receipt, environment and complete session checkpoints in the same inventory scratch. The wrapper pair is single-use. Keep claims intact and do not rerun inventory.

## Update 2026-12-17 14:04 (records R-97, first pass)

- First pass from about 13:36 PST through `3bb27727`, after `9ad24b81`. Three closures move the tracker from 726 to 729 of 845 countable tasks, leaving 116. New starts are estimates. Finishes use Git times.
- P14-133 and P14-135 (`c3af4ac2`, 13:38:10 PST). The registered 30/27/49 split met the alternative LTT minimum. Both guards were feasible with zero LTT commits. On 80 test sentences the built-in guard committed zero and the LM committed twice, once wrongly. The LM also made one wrong commit on 80 frame shuffles within the allowed four. Decoder selection reused validation, tests were previously inspected and prompts overlapped. P14-47 numerical result only. The existing offer-only release stays unchanged.
- P2-06 (`a7053979`, 13:56:29 PST). Manual CI builds and verifies vcpkg, Conan, NuGet and Maven candidates. No dispatch or publication. P2-07 registry arrangements are separate.
- P5-25 `91b5829a` isolates the two private projections. P5-26 `3bb27727` checks roster and eligibility. Real verification and replay remain open. Mixed-text approval applies only to these two tasks. D-27 preparation for P15-48 remains paused.
- P6-15 `5cdaa663` checked KT, Toronto and original MEG cohort metadata. Fits remain open. P6-06 `f7a9ff4d` and `24d82446` registered and implemented input controls. The 27 held-out handwriting overlaps cannot replace the original RNN. Results pending.
- P2-24 1566ad03 (14:05:48 PST) adds bounded Windows replacement retries to six save paths across four historical runners. All 17 generated CPU review tests passed. Shared parallel and preprocessing changes must wait because P5-29 pins the entire src tree. The onset cache remains frozen under P4-12.
- P5-25 T12 matched 320 of 400 trials through the last checkpoint. The resource monitor stopped verification at 14:02 PST without logging which limit fired. No attestation or retry. A coordinated restart must check all 400 from scratch. T15 lacks an authenticated full matrix or ordered score digest. Different synthetic final frames produced the same historical digest. Exact agreement on all 701 outputs remains required. Neither replay ran.
- P4-12 The d6d14290 fit exited 0. The monitor reported INCOMPLETE after an unidentified job member remained at exit. Shutdown was confirmed. Independent verification of the fit digest, gate, bindings and budget passed. The frozen fit is accepted under the plan despite the monitor exception. Keep the original INCOMPLETE marker. Do not refit. See `$env:TEMP/p412review97.txt` for the receipt and remaining budget. Held-out testing has not started and requires separate authorization. F1, precision and CER remain open.
- P11-15 `dfcf4189` and `174c2904` blocked by load. Monitor stopped at 13:50 PST before any arm.
- P5-29 `a5f8c8b0` started at 13:57:26 PST under the reviewed supervisor after eight input pins passed. Calibration active at 14:04 PST. No outcome yet.
- Keep P5-29 inputs, runner and dependencies frozen until release. No timing overlap. The revised supervisor owns the job after review identified a PID stop risk. It enforces one CPU worker with both GPU masks set to -1, a 4 GiB peak limit and a 2.5 GiB reserve.
- Check `Get-Content "$env:TEMP/p529-97.txt" -Tail 6`. Set `$root=Join-Path $env:TEMP 'p529-reviewed-f3f05042473c488bb02702b5cf88ba71'`. Read `Get-Content "$root/monitor.log" -Tail 4` and `Get-Content "$root/progress.log" -Tail 3`.
- Stop with `New-Item -ItemType File -Path "$root/STOP"` and verify supervisor shutdown. Never stop by PID. No partial resume. Recoordinate a full restart with the verified pair in `$env:TEMP/p529-final97.txt`, fresh private scratch, the same pins and masks, single-thread BLAS, at least 6 GiB free and the reserve above combined demand.

## Update 2026-12-17 00:01 (records R-96)

- Batch started at 22:53 PST on 2026-12-16. Main at `12922f6a`. Ten reviewed closures since `03ce019c` move the tracker from 716 to 726 of 845 countable tasks, leaving 119. Finish times use Git commits. New starts are estimates from registration or batch start. CI queued. GPU idle. P15-62 still needs approval.
- P6-05 `d366bec2` 23:01:59 PST. Option (c) for the present KT-sEMG v0.2 oracle-timed LDA guard. Even zero errors in 34 give minimum LTT p = 0.17482461 above .10 (45 needed). Removing the confidence floor yielded 34 offers and zero eligible commits. CRC also fails. No new split or certified guard.
- P15-65 `739530f1` 23:20:46 PST. Retrospective CPU smoke2 on six files from 0f1562c resumed at step 3 and finished 42/42 (19 core, 23 extension), exit 0. N at 24 is a smoke result only. Relaxed checks and disabled gates cannot restore prelaunch evidence or change the main verdict of none (C2 partly invalid).
- P11-30 `4a48c0c4` 23:35:29 PST. Frozen MEG replay on 637 trials from 19 people. Mean trial CER was .506304 with signal and .746704 with timing and noise. Paired difference 24.04 points (95% interval 20.53 to 28.17), zero exact in both. CPU strings differed from archive on 108 trials. No historical checkpoint digest. Timing shortcuts remain possible.
- P16-01 `cb7c0e01` 23:37:09 PST. Ten source pages distinguish a personal responsive DBS case from conventional sham evidence and short-term recall effects from durable benefit. Participant overlap limits affect decoding claims. Research questions only. D-35 parks remain.
- P4-43 `8ced410e` 23:40:09 PST. Keep the +/-5 clamp. It changed 1,706/48,000 GUI and 5,270/230,000 Mendeley values. Upstream flags and scaler stayed identical. A separate output observer added 32/192 and 104/1,840 clipped channel-seconds. These are not fault labels.
- P4-44 `3c76866a` 23:44:21 PST. Nine of 13 bigP3BCI files met the high-swing proxy (any channel at least 200 microvolts in at least 10% of measured seconds). With CAR, robust scaling improved bulk scale in 6/9 but median clamp fraction rose from .189% to 1.252%. Keep plain z-score with CAR as default. This comparison supplied no physical mains fault labels.
- P16-11 `3c76866a` 23:44:21 PST. B1b outcome B with a behaviour qualifier. Gate commitments b6185b5a preceded scoring. Mean within-person AUC .5743 (95% interval .5472 to .6008). G+ certified nobody and flagged 0/7,200, so wrong-flag rate is undefined. N1 and N6 each certified in 0/20 draws. N6 matched 26/30 people (6,276 words). B0 flagged 84 with 38 wrong. Reused cohort. B1 C stands.
- P16-03 `c8a8c447` 23:44:28 PST. Eight source pages support the consent, agency, coercion, dual use, privacy and oversight review. It separates project safeguards from legal duties. P16-04 links here and stays parked. No authorization for P16-05.
- P4-53 `d6df7e0a` 23:49:23 PST. At seven sequences, calibration lags 1 to 6 gave 22, 14, 10, 19, 12 and 14 commits per 468. All passed the inclusive 23 limit. Participant bootstrap upper endpoints exceed 23 at lags 1 and 4 and for the maximum (13 to 36). Fragile margin. No test rerun.
- P4-40 `034a052e` (Dec 16, 23:58:16 PST) and `12922f6a` (Dec 17, 00:01:42 PST). Keep the research EEG threshold at 0.5. Deliberate digital 60 Hz injections on 13 continuous bigP3BCI recordings tested the flag with the notch at 60 Hz. Both thresholds flagged 0/29,536 untouched channel-seconds. Only the varying 500 microvolt condition supplied large residuals after onset. Lowering the threshold to 0.25 reduced paired misses there from 26.53% to 5.58% but added 4,494 warnings in the first second after offset. Physical fault performance remains unknown. Cold replay matched all 144 paired rows.
- Review and recovery. The CPU smoke cleared an import issue and a memory pause after the monitor switched from launcher to worker PID. The timing control checked run, seed and participant identity. EEG analysis followed a local plan before its Git commit and reproduced exactly with `b6185b5a`. Review clarified the any-channel rule. B1b review separated the private inventory from its public projection and restored the N6 entropy component before fitting. The gate manifest preceded held-out scoring. The independent P300 recount reproduced all six totals and the 10,000 participant resamples.
- P14-12 and gap 26 remain open (`9d162eee`, 23:53:12 PST). Partial coverage (81/254). The frozen word unigram raised exact matches from 3/81 to 10/81 and reduced CER from 8.015% to 6.807%. Calibration refused the guard. Near-uniform frames triggered 256/300 candidate commits and shuffled frames 123/300, both above the 15/300 cap. Refusal is neither certification nor a vacuous guard. Test commits remain unknown.
- P11-15 timing (`dfcf4189`, `174c2904`) has not launched. P13-24 (`b9530874`) matched all 122 verification checks. The estimated 12.58-hour extension is pending. P14-133 (`7a3270b1`, `86b10781`) was running on CPU at midnight PST on Dec 17 (calibration builtin, 10 CPU-hour cap). All three remain open.
- P14-133 CPU check. Read `Get-Content "$env:TEMP/w133-86b10781.out" -Tail 5`, the matching `.err` and `Get-Content "$env:TEMP/whole-block-g1co_sqs/stage.json"`. The stage file reports progress only. Keep private scratch out of Git.
- Stop only if necessary. Use Ctrl+C in the foreground. For a detached run inspect `Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like '*2026-12-16-willett-calibration*run.py*--implementation-reviewed*' } | Select-Object ProcessId,ParentProcessId,CreationDate`. Verify the worker against the launch time and parent before `Stop-Process -Id <verified-worker-PID>`. There is no STOP poll or checkpoint resume.
- After interruption, first confirm no worker or complete result remains. Check [registration](experiments/2026-12-16-willett-calibration/plan.md), identical pins and remaining budget (36,000 CPU seconds, peak below 4 GiB, over 2.5 GiB available). Restart only within budget in fresh scratch with `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1` and `.venv\Scripts\python.exe -I -B experiments/2026-12-16-willett-calibration/run.py --implementation-reviewed`. Keep isolated timing separate.

## Update 2026-12-16 22:17 (records R-95)

- Main at `bdbacf83`. Ten reviewed closures since `aa012fdf` bring the tracker from 706 to 716 of 845 countable tasks, leaving 129. Hosted CI queued. No active runs. GPU idle. P15-65 smoke test deferred for insufficient available RAM. Queue freeze unchanged and `p15-62` disabled.
- P13-26 (`88349246`). Without the floor Toronto T-CAL committed 19 times (6 wrong) and T-XS 8 times (6 wrong). All three nulls certified on 20/20 seeds per guard. The NP exception and R2 gave a pass without useful discrimination.
- P16-15 (registration `ea2f2987`, results `065f0bc7`). Two-image EEG selection was 103/4,000 and 92/4,000, both below 5%. Neither arm had an observed wrong commit. Both passed the conditional error checks and N1-N3.
- P2-38, P2-40 and P2-42 (`c8dd7713`). Approved jobs with incomplete declarations trigger warnings. The log inventory covers eight commands under the documentation alternative. Start and watchdog checks cover all declared output disks.
- P14-22 (`348de748`). The original 250 records matched. Redirecting eight splits per B2T decoder crossed no original half-width in repeated splits, selective risk or v3. The two fixed-fit analyses received saved-table and count checks only. No new decodes.
- P2-39 (`ba372b4f`). Opt-in watchdog recovery now requires verified worker exit 3 and healthy checks. First review failed on launcher exits and final admission. Both fixes passed 42 fake tests and eight independent probes. The sandbox blocked dummy termination in the timeout test. That test passed in isolation outside the sandbox.
- P13-27 (`9abe1d64`). Independent rebuild recovered the S-T15 grid floor 0.40 (18.785 eWPM, 11/231 wrong). LTT restored the shipped 0.51. The 60 nulls and group checks reproduced. The overall null check still fails. Historical asset byte identity remains unverified.
- Other failed reviews resolved. P2-38 now rejects blank or NUL prune fields (20 focused tests). P2-06 rejects commented-out CMake targets and ZIP directories with payloads (26 generated tests).
- Partial only. P2-06 (`4dc089e4`) passed 26 offline package tests. Four release CI paths remain open. P6-07 and P6-11 (`84954519`) preview matched coverage and repeated-prompt rules. D-45 and D-46 selected the draft. Consensus and adoption remain pending. P2-27 (`64c215b8`) matched uninterrupted E1 logits files on fresh-process restarts after one and two models. Other paths remain open.
- P11-27 (47235dad at 22:00:15 PST). Guard renormalization, float32 rounding and the first writer of a shared cache key explain all 203/2,442 X2 window mismatches (1,043/11,689 ranks, zero residual). Independent replay and 10 tests passed. Native scores only. No downstream decision claim.
- P14-25 (004fe9ec at 21:50:43, bdbacf83 at 22:16:26 PST). R6 review passed. With keep-awake, M4-13 reproduced 16 commits, 104 offers and 3 wrong in 120 decisions. Edit 8 gave 18 commits and 4 wrong. M4-12 committed zero at both settings, so conditional error was undefined. None of five comparisons reached its registered Wilson half-width. The terminal max_streams record and complete aggregate after validation and cleanup establish completion. Empty exit.txt left the child exit code unknown.

## Update 2026-12-16 21:12 (records R-94)

- Main at `71b88781`. Nine distinct reviewed closures take the tracker from 697/843 to 706/845, leaving 139 countable tasks. P2-10 and P2-53 moved from externally blocked to done and now count. No substep credit.
- P2-01 (`71b88781`). Versioned 1.0 Python streams retain the legacy default. Checked decision logs cover text, intent and control. Review findings on cancellation, quality, invalid scores and replay were fixed. Local CPU checks passed 296, skipped two for jsonschema and deselected seven. Focused re-review passed 68. With jsonschema isolated in TEMP, all 184 tests in test_intent_trust.py, test_control_trust.py, test_sdk_decisions.py and test_sdk.py passed with zero skips, including both previously skipped checks. No release. Hosted CI queued.
- P2-10 (`1471930f`) used the named-blocker alternative. The 47 h5py 3.16.0 wheels lack cp315 support. Python 3.15 CI remains pending. P2-53 (`38003fa9`) used the D-47 exception for these five patches only. The owner accepted three passing main runs after landing. Pre-landing CI remains unverified.
- P11-03 (`63e93c16`) added opt-in aligned support for each lexical label occurrence. The LM disambiguated a generated homophone. All 48 checks passed, with masked inputs re-reviewed after two fixes. Benefit on recorded signals remains unmeasured for the strict option.
- P15-21 registered the reciprocal swap checks at `22bd2680` before `c5308984`. Independent reproduction verified exact checks across 42 cards and 19 patterns. Relative and absolute error bounds stayed below 0.05 under the registered assumptions. Historical independence remains unknown.
- Four numerical decisions. P15-47 (`fe66863d`) declined an estimated 6.3-hour five-seed extension. The smallest passing budget remains unknown. P15-77 (`048a2473`) declined combined GRU validation at an illustrative 50.63 hours and four later fits to repay it. P15-79 (`ee042adb`) retained the GRU. Arm I covered at most 1.97% of the estimated input budget and reported no T15 PER. P16-17 (`74f096f6`) found the A1 design cannot separate concept and repetition effects. No new training or recalibration.
- Still open. P15-08 and P15-09 (`e6e2a3d3`) lack the clean arm, matched tracks and reverse comparison. P13-27 (`f824b76a`) narrowed the grid to three values that leave 60 thresholds unchanged. P16-15 (`2243dfc4`) bounded forced choice only. P16-11 (`22ad1f26`) has 99 sessions against 120 for four separate roles. Within-person comparisons remain possible.
- P2-29 (`61381317`) found no Python Triton provider in the Windows ROCm preflight. No compiled benchmark ran. P2-55 remains blocked after the approved normal prune. Windows denied all nine stale removals. Both live worktrees remain intact with no manual changes.
- The queue freeze remains in force. `p15-62` stays disabled. GPU and real-data work remain pending. No new gaps or owner decisions.

## Update 2026-12-16 20:37 (records R-93)

- Main at bd7cf8b2. Ten reviewed items closed, taking the count from 687 to 697 of 843 countable tasks. 146 remain. The four partial items below stay open.
- P15-71 (14d7b320) quantified correction markers. Effective deletions identified 204 of 1,697 errors. The offline predictions were never displayed, so the archive cannot measure live rejection or learning gain. The proxy replay remains unrun.
- P2-21 (6b9fc4d2) stopped MIOpen GRU retries on the two failed Windows builds. Synchronous hybrid passed at 1.70 times native throughput. P2-36 (194d9135) verified private-index publication by two concurrent sessions across eight commits with disjoint paths. Each session keeps one publisher.
- P1-22 (57ef21a1) recorded Development-only acceptance of FEP 0011 after the objection window. RC4 intent feedback still forbids free text. P14-29 (71af07df) found no direct checking duration in the reviewed sources. The T15 prefix advantage was 2.07 safe WPM under the default assumption and 1.82 at a flat three seconds.
- P5-40 and P14-47 (809a3de9) closed on numerical evidence. The original direction gate has zero unused eligible sentences. Both packaged versions have 40 LTT items against a minimum of 45, zero commits and vacuous safe WPM. P14-133 remains open for a new registered split.
- P16-08 (bd7cf8b2) declined ten-fold transfer at an estimated 65.3 GPU-process hours under proportional scaling. P16-09 and P16-10 (55c12324) declined the NICE fallback and 16 cluster retraining fits. The two retraining estimates were 10.16 and 11.61 hours. A1 outcome B stands.
- Partial work at 6b9fc4d2 covers Toronto BatchNorm for P2-18, pending hardware smoke. P2-22 traced the bf16 failure to a run using native GRU and asynchronous input. The cause is unknown. P4-53 (fbd16e29) corrected the lag cutoff to 23 passing and 24 failing out of 468. The interval across delays or seeds is missing. P6-05 (4be36454) documented 34 LTT bursts against 45 required and 0/172 exact first choices. No alternative guard or split was evaluated.
- No hardware or real-data runs in this batch. Queue entry `p15-62` remains disabled. Hosted CI queued at handoff. No new owner decisions or gaps.

## Update 2026-12-16 18:59 (records R-92)

- Main at 6daa9ecc. Ten distinct reviewed IDs closed, from 677 to 687 of 843 countable tasks. Claude added P19-25 (ee41573f), raising the denominator from 842. No substeps counted.
- P5-45 (5c2f534b) quantified the shared-grid limit of 2, 8 and 8 test commits. Alternative thresholds remain untested. P11-22 (b201b7f6) needs at least 8 exceedances in 40 more draws under the proposed test. No new draws or firm duplicates verdict.
- P11-29 (847bdfe3) accounted for all 1,135 sessions. No fresh BX3 test remains in the split. P11-15 is partial and open. The batch p95 of 64.82 ms does not decide streaming latency.
- P15-16 (7fdf5c55) found 13 control passes in 21 rows but no advance useful-rate threshold. Await a prospective test of grounded T15 M4-13 with learned confidence. P15-61 (ffb36e7f) tested a spontaneous notice bound in simulation only.
- P15-74 and P15-75 (dc8364a3) closed by decision notes. No Plan A cell triggered the drift study. One source seed supports only the fixed-checkpoint comparison.
- P15-78 and P15-80 (127d6160) retained the indexed day layer without a grouped benchmark and verified the prior synchronous hybrid registration (a7cc7da7). P15-48 results remain outstanding.
- P15-90 (353c1ad7) requires matched C2 for every future E0 fit in the new plan. Seven rules tests and a generated resume replay passed review. The original torch tests were unavailable on recheck. No retrospective control for seed 51. P15-67 remains open.
- P4-47 remains unresolved. The KT-sEMG voltage unit is unconfirmed. No GPU runs in this batch. Queue entry `p15-62` remains disabled. Hosted CI queued at handoff. No new gaps or decisions from this batch.

## Update 2026-12-16 (depth lane: owner decisions)

- **Owner: "go with recommendation".** D-27 follow-up, D-38, D-43, D-44, D-45, D-46, D-47 and D-49 are decided, each with its recommended option. Read the exact conditions in the [decision queue](wiki/questions/decision-queue.md#decided) before you act.
- **For the Codex lane:** D-43 to D-47, D-38 and the D-27 follow-up unblock breadth items. Their roadmap and tracker statuses are not updated yet. D-44 still needs hosted CI and the review first.
- **Preprint 1 (Claude):** D-49 is in the draft and in the harness. P19-25 (intended vs unintended output) is new. Next: adapters for handwriting, face EMG and T15.

## Update 2026-12-16 18:39 (records R-91)

- Main at 380b5642. Ten reviewed roadmap IDs closed. The tracker now has 677 of 842 countable tasks done, up from 667. Nine gaps closed. The completed_batches list is unchanged.
- Standing owner preference. A batch means ten distinct roadmap IDs closed only after each meets its done-when criterion. Substeps receive no credit.
- P15-60 (25c197dc) bounded repeat sensitivity under stated assumptions. P13-23 and P13-31 (47a01174) recorded the small-group screen and fallback loss checks. P13-25 applied the group rule in plan 97de5293 and result c323ab0f. Independent reproduction confirmed limited power.
- P15-66 and P16-16 (cb42c959) set future F3 and all-null rules. The malformed scope and Boolean flag fixes passed review and 26 tests. P14-134 (f6e755e5) corrected the frame-order claim in the documentation and manifest. The pinned card is unchanged.
- P17-10 (3b945553) mapped AAC claims and corrected the FDA link. Legal review remains with the owner. P15-64 (726f5419) documented the degraded-input counts without causal attribution or a fix. P15-93 (380b5642) verified the dated removal of ACI from live thresholds and distinguished drift estimates from observations.
- No new gaps or decisions from these closures. Existing job instructions and freezes remain in force. See the [log](wiki/log.md) for the evidence.

## Update 2026-12-16 18:19 (records R-90)

- Main at 332cfaef. The rebuilt dashboard shows 59 completed steps and 7 roadmap tasks finished in the last 24 hours.
- P8-12 remains open. Commit 332cfaef reduced home-path matches from 23 lines to zero across ten EMG trust and benchmark scripts. All 80 generated CPU cases passed across 20 scripts, including 40 new cases. Independent review passed.
- The tracker now lists 59 distinct completed steps across ten commits. Task totals remain 667/842.

## Update 2026-12-16 18:12 (records R-89)

- Main at 437b7e09. The dashboard passed independent review and rolling-window tests. The rebuilt page shows 49 steps under Last 24 hours.
- For future batches, mark each verified step done in `completed_batches` after its commit. Use the format in [the progress guide](tools/progress/README.md). Count a finished parent as a roadmap closure only once.
- P8-12 remains open. Commit 437b7e09 removed 21 lines containing local home paths from ten EMG analysis scripts. All 40 generated CPU path checks and independent static review passed.
- The tracker now lists 49 distinct completed steps across nine commits. P2-32 already counts as a completed task and is excluded from the step list. Task totals remain 667/842.

## Update 2026-12-16 18:07 (records R-88)

- Main at c3f6d94a. Dashboard unchanged at 667/842 countable tasks done.
- P8-12 remains open. Commit c3f6d94a removed 27 lines matching the local path check across ten scripts. These cover four latency and streaming scripts, three guard scripts and three benchmark and scoring scripts.
- All 16 generated CPU path checks and independent static review passed. Verification ran no experiment scripts and accessed no experiment data.

## Update 2026-12-16 18:02 (records R-87)

- Main at aa29b4a3. Dashboard unchanged at 667/842 countable tasks done. P2-66 stays done with caveats.
- P2-66 follow-up aa29b4a3 shipped ten React typing improvements. Shortcuts ignore IME composition and key repeats. Escape clears a correction draft. Action names and choice groups identify the decision. Mixed-direction text and narrow layouts keep choice numbers readable.
- All 46 tests passed, including Python feedback export and Chromium checks for right-to-left layouts, forced colors and a 320 px viewport. axe found no automated violations across 12 states. Manual color contrast checks remain.
- Independent recheck passed after fixes to the RTL assertion and wrapping of the demo text echo.

## Update 2026-12-16 17:54 (records R-86)

- Main at 84ce7591 with ten SDK fixes in one batch. Dashboard unchanged at 667/842 countable tasks done.
- P1-01 remains open. Python, Rust and TypeScript now skip used hypothesis IDs, including IDs from raw events. Rust and TypeScript validate signal-quality units. Python and TypeScript release IDs when delivery fails and guard against terminal callbacks. Local checks passed for 94 Rust tests, the no_std build, 102 TypeScript tests and TypeScript type checks.
- P2-01 remains open. Python JSONL export preserves dense normalization and distinct frame times. The writer blocks end during a pending write and retains accepted frame times and counts if flush fails. Independent review passed after both fixes. All 50 focused Python writer cases and 14 export checks passed locally.

## Update 2026-12-16 16:59 (records R-85)

- Main at 98ea3363. Dashboard unchanged at 667/842 countable tasks done.
- P1-01 remains open. In 5d4b6837 the Rust and TypeScript writers preserve normalization through JSON rounding and float32 conversion. Review found that scaling finite scores could overflow. Both writers now keep the original score in that case. Independent review passed after the fix. All 90 Rust tests, the no_std check, and TypeScript builds and tests passed locally. Python, Rust and TypeScript produced identical parsed values for the extreme-score sample.
- P8-12 remains open. In 98ea3363 four scripts now use the configured data root for collector replay, learned confidence, prefix commits and streaming prefixes. Independent review confirmed that path suffixes and pins stayed intact. Four generated tests passed for unset, empty, tilde and absolute roots.
- GitHub typecheck passed on fc486dc2 in run 49944117904 (job 153949252687, 35 seconds). P18-10 remains open for the broader CI criteria.

## Update 2026-12-16 16:52 (records R-84)

- Main at 2c5eabb8. Dashboard at 667/842 countable tasks done.
- P2-32 and gap 295 closed in c40ff8ee. Windows saved a minidump after the Dec 15 crash. The page file and dump settings passed inspection. Windows Error Reporting named rtwlane613. Earlier crashes remain unexplained.
- P8-12 remains open. e975406a replaced 13 hard-coded paths in six personal replay and benchmark scripts. Independent review and four tests passed for unset, empty, tilde and absolute data roots.
- P2-01 remains open. 2c5eabb8 keeps Python StreamWriter frames normalized after JSON rounding and float32 conversion. Independent review, 35 focused tests and 200 generated boundary frames passed.

## Update 2026-12-16 16:44 (records R-83)

- Main at fc486dc2. Dashboard unchanged at 666/842 countable tasks done.
- P3-03 remains open. 30932858 revokes macOS field consent before client lookup can trigger a callback. Independent review and 45 local checks passed. Native macOS gates remain pending.
- P8-12 remains open. Reviewed path fixes reached main in c90ea9a9 (overlap and commit analyses), 49d3193f (seven Nov 12-14 analyses) and cb91c50a (beam retuning and word offers). The two Nov 8 runners and their test were recovered from files filled with NUL bytes. Recheck passed for unset, empty, tilde and absolute roots after the fallback fix. At fc486dc2 the home-path matcher found 544 tracked files with 1,263 matching lines and none in src/fidetype or sdk. Preserve results and provenance in 181 reports and logs, 58 configurations and 95 protocols (691 lines total). The incremental CI guard leaves historical matches in place.
- P18-10 remains open. After run 49718191652 failed type checking, fc486dc2 separated NumPy and Python maxima in frame normalization. The independent pinned checker found 853 diagnostics against 853 recorded. GitHub typecheck passed on fc486dc2 in run 49944117904 (job 153949252687, 35 seconds). P18-10 remains open for the broader CI criteria.

## Update 2026-12-15 20:25 (D-42 Codex breadth, main at 4f957afd)

- P2-45 and gap 331 closed locally. 10 Windows CI runs show no failure. All eight Windows pytest jobs passed in each of ten main runs descended from 2da98403. Eight workflows passed in full (49676776452, 49678308514, 49679235068, 49680905930, 49681461138, 49682670237, 49686313315, 49709061909). Both additional runs included test_gpu_queue.py on both Python versions. Run 49677680126 at 18c52a0e recorded 11.6/10.9 s (macOS cancelled). Run 49706925550 at 43187adf recorded 12.1/14.7 s (Rust and TypeScript parity failed). This count makes no claim of ten consecutive runs or ten fully green workflows.
- P2-01 remains open. Commit 4f957afd reached main. Python, Rust and TypeScript writers reject frame times that collide after rounding to nine decimal places. Python also rejects invalid signal-quality units. Python and TypeScript guard against reentrant frame writes from callbacks. Independent review passed after the TypeScript reentry finding was fixed.
- P18-10 (gap 518) remains open pending hosted verification. The WebSocket fix for delayed cumulative acknowledgements was pushed in aefd27d5. Hosted run 49717439494 was queued at the last check. The records shipped in c29eb853. The earlier 23-file SDK and records batch is already on GitHub main (3c7fa58a and 90b1ec92).
- Dashboard totals are 666/842 countable tasks done.
- P3-03 remains open. The macOS input controller now revokes the old field before client lookup can trigger a callback. Review and 45 local tests passed. Native macOS verification remains pending.
- P8-12 remains open. The historical path fixes in `retro_check.py` and `analyse.py` passed one generated test and static cold review.
- Automatic approval review initially rejected both pushes. Both fixes later reached main in 30932858 and c90ea9a9.
- The Nov 8 beam path identified here was fixed in cb91c50a.
- Rust and TypeScript parity passed in runs 49714741696 and 49714778388. Both full workflows remain pending.

## Update 2026-12-15 20:02 (D-42 Codex breadth, main at 90b1ec92)

- The owner revoked all prior holds. All 23 reviewed files are on GitHub main in 3c7fa58a (SDK) and 90b1ec92 (records). P1-01 and P2-01 remain open.
- The initial P2-45 count included eight fully green workflows through 49709061909. The later review counts Windows CI results independently.
- P18-10 (gap 518) remains open. Main run 49710412811 at a0ce18d0 failed in job 153134188545. The WebSocket pipeline test reported a producer error at tests/test_collector_pipeline.py:408 (expected producer_errors == []).
- The WebSocket producer now keeps the highest cumulative acknowledgement when an older one arrives late. Resume checks still reject lost progress. All 24 focused CPU tests passed, including the implant-speech loopback case. Independent review passed. Hosted confirmation is pending.
- No new closures. The dashboard still shows 665/842 countable tasks done.

## Update 2026-12-15 19:30 (D-42 Codex breadth, local records)

- **Resolved publication hold.** Automatic approval review blocked publication of the seven records after `a0ce18d0`, citing earlier no-write instructions. The owner later lifted the hold. Commit 90b1ec92 published the records.
- All nine commits in `43187adf..a0ce18d0` are on main. No new closures. Dashboard shows 665/842 countable tasks done.
- **P1-01 and P2-01.** Local rechecks passed for malformed decision profiles in Rust and TypeScript (`db70d749`), sparse rest mass (`0f97e804`) and HYP-5 writers (`c6fcd70c`) after fixes for all-rest input, integer handling and TypeScript serialization.
- **SDK follow-up.** Local Python, TypeScript and Rust fixes for full-width sparse rows in files and streams passed review after corrections to precision, header isolation and mixed rows. Rust uses a conservative fallback for ambiguous rows in caller-built raw streams. The fixes reached main in 3c7fa58a. Broader criteria remain open.
- **P3-03 and P8-12.** Windows consent and deactivation changes in `e240e654` passed the native windowless check. A standard editor test remains pending. Local review passed for 13 portable paths across three historical analysis scripts in `c2ae4871`. Commit `e73cc8b1` resolves offer-control recheck paths from the configured data root.
- **P2-06 and P14-131.** The readiness guide in `f1455f00` distinguishes package checks from registry publication. Hosted run 49706552207 at `2a5ad626` passed both Maven package consumer builds. The remaining non-primary registry publication flows are unimplemented and unauthorized. Hosted Linux job 153116699627 passed the live server check.
- **P18-10, gap 518.** Main run 49706552283 failed Rust parity (153116699788), TypeScript parity (153116699609) and two Windows jobs (153116700068 and 153116700240). The exact failing parity mutant was reproduced and the fix in `db70d749` passed local rechecks. Commit `d6524074` waits for browser readiness before sending live previews. One local headless test passed. Both parity checks passed at `f1455f00` in run 49709061909 (jobs 153126576560 and 153126576729). Hosted verification of the browser fix remains pending.
- **P12-09 in progress.** Commit `a0ce18d0` adds a draft, an offline scorer, a nonnormative action provenance note and a guide. Independent synthetic checks passed. Only listing metadata was verified on PhysioNet. No registration, real-data run or empirical result.

## Update 2026-12-15 19:04 (D-42 Codex breadth, publication)

- **The owner lifted the Git hold.** The orchestrator pushed nine reviewed commits after `206604b7`. Local main and origin/main both point to `2a5ad626`. Dashboard shows 665/842 countable tasks done.
- **P13-30 (gap 356) closed** in `dfc482dc`. The registry records the matching Dryad and local SHA-256 values. The paired replay and clamp tools still need real evidence.
- **P14-129 (gap 438) and P14-131 (gap 440) closed** in `6bcc8bbc`. The dated guide explains why the audit bound remains descriptive under D-19. The real typing server passed the synthetic-board check. Hosted Linux remains unverified.
- **Other published work.** `ea419951` and `9afb7092` made historical paths portable. `f2c7966e` documents signal limits. `a0fe7b60` updates SDK stream readers, profiles and the 854-entry type baseline. `73316973` covers editor adapters and Maven. `6eff744a` covers checkpoints and Windows retries. Native execution, hardware and hosted checks remain open where specified in the tracker.
- **P2-53 remains externally blocked.** `2a5ad626` records the missing pre-landing receipt. [D-47](wiki/questions/decision-queue.md#decided) awaits the owner. Earlier hold and local-only entries below are historical.

## Update 2026-12-15 18:31 (D-42 Codex breadth, local only)

- Git writes remain on hold. All four items remain open. Dashboard shows 662/842 countable tasks done.
- P2-45 has 7/10 qualifying runs. P18-10 still needs hosted verification of the shared browser helper for Windows keyboard and preview timeouts.
- P3-03 passed independent review after the target continuity fix. Native Android and macOS evidence is pending. P8-12 removed three home paths in two historical stream scripts.

## Update 2026-12-15 18:20 (D-42 Codex breadth, local only)

- Git writes remain on hold. Dashboard shows 662/842 countable tasks done.
- **P2-56 closed (gap 378).** Main run 49682670237 at `73ebdfc7` includes `ac0959bb` and passed 39/39 jobs. All 12 local action pin tests passed.
- **P2-57 closed (gap 412).** The slowest Ubuntu pytest job fell from 979 s in run 49676776452 (`a6a4d05a`) to 753 s in run 49683988302 (`e9f94158`, including `8bd466bb`). All six candidate jobs passed. The reduction was 226 s (23.1%). File inventories and case counts showed no unexplained loss. Two individual shards slowed. This single comparison spans other changes and runner variability. It cannot establish causation, a sustained gain or whole-workflow speedup.
- **P2-45 remains open.** Two of ten full green post-fix Windows runs are confirmed (49676776452 and 49682670237). Eight more are needed. Count runs, not shards.
- **P3-03 remains open.** The manual-only Linux IBus workflow passed local review. Native execution remains unverified.
- **P2-53 remains externally blocked.** Policy review passed. D-47 remains open pending the owner decision on retrospective evidence. The pre-landing receipt remains unverified.

## Update 2026-12-15 18:12 (D-42 Codex breadth, local only)

- Git writes remain on hold. Local head `f2c7966e`. Dashboard shows 660/842 countable tasks done.
- **P2-51 and P8-18 closed.** Run 49683988302 at `e9f94158` passed the typecheck and wording jobs. The hosted baseline is 855 diagnostics. The uncommitted local baseline is 854. These receipts cover individual jobs.
- **P2-63 closed.** Run 49676776452 at `a6a4d05a` verified the three pinned dataset IDs on Ubuntu, Windows and macOS.
- **P1-05 remains open.** Four in-process and eight gRPC probes passed locally. The SDK guide clarifies the experimental status.
- **[D-47 awaits the owner](wiki/questions/decision-queue.md#decided).** P2-53 is externally blocked. Three successful main runs establish retrospective coverage. The required combined branch result before landing remains unverified.

## Update 2026-12-15 17:56 (D-42 Codex breadth, local only)

- Git writes remain on hold. All four items remain open. Dashboard shows 657/843 countable tasks done.
- **P1-01 and P2-01.** GEN-7 reader and CLI checks passed locally. Single-stream validators still reject multiple streams. Standalone checks return structured failure reports for malformed profile values. Unknown profile strings fail when the version is omitted or set to 0.1 or 1.0. Newer minor versions ignore unknown strings without crediting profile coverage. Independent review passed 72 malformed-value comparisons and 144 enum comparisons.
- **P2-51.** Local mypy matched 854 known diagnostics with zero new or stale entries.
- **P18-10, gap 518.** Run 49676233515 timed out on Ubuntu keyboard and Windows voice correction tests. The navigation fix passed local checks. Hosted verification is pending.

## Update 2026-12-15 17:36 (D-42 Codex breadth, local only)

- Git writes remain on hold. Local head `f2c7966e`. Both items remain open and uncommitted. Dashboard shows 657/843 countable tasks done. This pass started no jobs.
- **P2-27 (gap 284).** Fresh-process CPU restart tests passed independent review for P11-01, E1 text, P15-33 and A1. On the generated fixture, restoring the Torch RNG state reproduced the uninterrupted epoch-2 loss of 1.317937. Legacy resume gave 3.053721. Old checkpoints warn and retain prior behavior. Historical results are unchanged. Hardware remains unverified and M4-13 remains frozen.
- **P8-12 (gap 457).** Four audit and reader scripts now use portable paths in 15 more places. Five tests and independent syntax comparisons passed.

## Update 2026-12-15 17:20 (D-42 Codex breadth, local only)

- Git writes remain on hold. Local head `f2c7966e`. Both items remain in progress and uncommitted. Dashboard shows 657/843 countable tasks done. This records pass started no jobs.
- **P14-131 (gap 440).** Five author and three independent server runs passed with a synthetic board. Calibration was refused after a missed wrong commit. Hosted Linux remains unverified.
- **P6-17 (gap 451).** The paired replay CLI passed offline review. Real measurements remain open. Decision time excludes acquisition and OS typing.
- **P8-12 remains open.** Personal home paths in the progress records now use the portable `<user>` placeholder. Historical files elsewhere still need review.

## Update 2026-12-15 17:13 (D-42 Codex breadth, local only)

- **Git writes remain on hold.** Local head `f2c7966e`. No closures. Dashboard shows 657/843 countable tasks done. No jobs started in this pass.
- **P2-06.** Hosted run 49686313744 at `206604b7` passed both installed C consumers. Maven checks passed locally. The workflow remains unstaged and hosted Maven is pending.
- **P18-10, gap 518 (I).** MNE Raw replay stopped before tests in locked sync. The lockfile lacks the `arrow` and `grpc` extras. Keep locked sync enabled and do not run uv.
- **P13-29.** The opt-in generator passed synthetic checks and independent verification. The actual archive manifest is pending.
- **P2-10.** Python 3.15 CI remains blocked on the h5py 3.16.0 wheel for `cp315`.

## Update 2026-12-15 16:54 (D-42 Codex breadth, local only)

- **Git writes on hold.** Automatic review rejected the local P2-24 commit citing a prior Git hold. Do not retry Git writes until resolved. Local head `f2c7966e` and `ea419951` remain unpushed. The local tracking ref for main is `206604b7`. Dashboard shows 657/844 countable tasks done. This pass started no jobs.
- **P4-41 and P4-42 closed locally** under their documentation criteria in `f2c7966e`. The guide records the 13.37% weak-mains flag rate with a wrong notch and the 0.62 Mendeley robust bulk scale. P8-12 remains open after 14 path updates in seven modules (`ea419951`).
- **Unstaged work remains open.** P4-43 passed synthetic checks and paired flag review. Real evidence remains pending. The P2-24 retry race fix for P14-65 passed local checks. The onset cache freeze remains in force.
- **P18-10, gap 518.** Unresolved. Hosted run 49674783070, job 153008256675, reported exit 3 at `tests/test_site_how_to.py:117` on `6bc87c64`. This is the first observation here. The introducing commit is unknown.
- **Local only, all items below remain open.** P13-30 matched the official Dryad size and SHA-256. P14-129 passed export and downstream checks for both accept types. Coordinated changes cannot be authenticated. The audit unlock stays off.
- **P2-18 and P2-27.** The mock gfx1101 probe passed. Real hardware and the Toronto wrapper remain outstanding. Three F3 trainers passed synthetic resume checks in fresh processes. M4-13 stays frozen. CG and E2 passed independent cold reviews of fresh-process restart tests with CPU PyTorch. CG used generated FB fixtures and E2 used generated frozen-arm fixtures.
- **P18-10 local checks.** ACK closure and invalid welcome and ACK fixes passed 58 focused checks and 33 plus 12 independent checks. The WebSocket typing fix passed 672 independent comparisons. Isolated mypy reported zero new and zero stale diagnostics against the 855-entry baseline. Hosted verification remains pending.
- **P4-33 and P13-29 remain open.** The signal-processing guide clarifies spatial geometry and windowed tSSS limits. Per-file checksum tooling is underway. Neither item has been tested on actual data.

## Update 2026-12-15 16:44 (D-42 Codex breadth)

- Head `c23df50d`. Dashboard shows 655/844 countable tasks done. No jobs started in this pass.
- **P4-20 closed** against the documented Ganglion index rules. Independent checks passed 28 synthetic tests and 80,200 transitions. The caller must specify the mode. Whole-cycle losses cannot be detected from indices alone.
- **[D-45 and D-46](wiki/questions/decision-queue.md#open) await the owner.** P6-07 has a reviewed offline coverage comparator (`c23df50d`). P6-11 awaits a rule for repeated text on distinct trials. Ranking and eligibility are unchanged.
- **P4-24 remains open.** The 78 synthetic cases passed after review fixes in `c821f9e2`. Real streams remain unverified.
- **P2-06 remains open.** The relocated C consumer passed offline in `12495299`. Hosted vcpkg and Conan runs are pending. Run 49680905653 verified the local NuGet consumer separately.

## Update 2026-12-15 16:29 (D-42 Codex breadth)

- Head `16bbf8d7`. Dashboard shows 654/845 countable tasks done. This records pass started no jobs.
- **P4-23 and P4-24 remain open.** In `4b2326f9`, both CLI roles completed 816 simulated paced trials without faults. The 12 ms delay was injected. In `16bbf8d7`, all three frame paths agreed on 816 synthetic trials. Real two-host latency and real-stream parity still need verification.
- **P8-12 remains open.** Three historical analysis scripts now use portable paths in `4b2326f9`. Formulas stayed unchanged. All 15 tests and independent review passed.
- **P2-60 and P2-75 closed** under the [manual fallback policy](CONTRIBUTING.md#macos-runner-shortages-2026-12-15). Confirm capacity loss on the exact tested revision. Retry each affected macOS leg once at most, with two requests total per SHA. Preserve the original red result. Releases require full success on the exact release commit.
- **P2-57 remains in progress.** Held-out Ubuntu replay projects a median critical path of 898.0 seconds versus 1014.2 seconds. Hosted runtime improvement still needs measurement.
- **P2-55 is blocked.** Windows denied pruning nine stale metadata entries. Both checkouts remain intact. The owner can schedule a quiet maintenance window to retry Git's normal prune and verify both checkouts, or defer cleanup.

## Update 2026-12-15 16:21 (D-42 Codex breadth)

- Head `3191b61f`. Dashboard shows 652/846 countable tasks done. This records pass started no jobs.
- **P2-59 and P2-58 closed.** All 254 files have weights (`2743bd2c`). With macOS weights (`3191b61f`), both replay load ratios met the 1.10 target (1.014 and 1.090). These are estimates from file timings.
- **P1-24 and P10-01 closed** in `3191b61f`. The dated control label guide distinguishes RC4 from the draft proposal. Six posts and seven contact notes are drafts only. No outreach occurred.
- **P4-47 remains open.** The corrected guide preserves uncertainty about KT-sEMG voltage units. The loader scale is unchanged. P4-23 and P4-24 harness work started. Both still require real-stream evidence.

## Update 2026-12-15 16:13 (D-42 Codex breadth)

- Head `9bd8993c`. Dashboard shows 648/846 countable tasks done. This records pass started no jobs.
- **P2-54 (gap 374) closed** under the manual runbook criterion in `d00311dc`. Both jobs remain queue-only. Stress testing awaits pause support. Monitor the detached convolution benchmark child and recover elapsed time on restart.
- **P2-50 (gap 336) and P8-19 (gap 503) closed** in `9bd8993c`. Shared files have one writer and a standalone check for changes after review. All 57 leaderboard entries were verified. The [decision note](wiki/progress/leaderboard-identifiers.md) keeps machine identifiers stable and labels readable.
- **P2-56 and P8-18 await hosted CI.** Review verified the action pins in `ac0959bb`. The expanded wording checks in `597b1b1b` and `9bd8993c` passed 11 tests and covered 141 files. P8-12 remains open after four utility updates in `597b1b1b`.
- D-43 and D-44 still await the owner.

## Update 2026-12-15 16:03 (D-42 Codex breadth)

- Head `e683356b`. Dashboard shows 645/846 countable tasks done. No jobs started in this pass.
- **P8-20 (gap 531) closed.** The standards and privacy guide passed independent review and local site checks. The defaults are recommendations with no legal assurance. No outreach occurred.
- **P8-18 and P2-56 started.** Public wording and workflow pinning remain in progress. D-43 and D-44 await the owner.

## Update 2026-12-15 15:59 (D-42 Codex breadth)

- Head `bc5b7704`. The dashboard shows 644/846 countable tasks done. This records pass started no jobs.
- **P14-136 (gap 463) closed** in `bc5b7704`. An explicit choice remains medium reliability because limited alternatives can hide errors. The high-only option is documented. D-19 and calibration policy are unchanged.
- **P2-01 remains in progress.** In `bc5b7704`, 58 generated Python keys matched the generator and 332 vector uses. All 129 local tests and both guide examples passed. Hosted CI and the full SDK 1.0 requirements remain open.
- **P17-01 closed against its original criteria.** Hosted run 49663792603 on `eae5caa7` passed installed desktop sessions on Windows, Linux and macOS with bundled LSL, public replay and corrections. The guard loader changed after that run. The local accessibility and withheld-text check passed at `a6a4d05a`. P14-37 still needs a clean Windows VM without the required runtime.
- **P2-45 remains open.** The bounded Windows startup read retry in `2da98403` passed two focused checks and ten independent probes. Count ten clean Windows CI runs after the change. The earlier ten do not count.
- **P8-12 remains open.** In `a6a4d05a`, 12 historical README guides now use portable paths. Syntax checks covered 58 references.
- **D-43 awaits the owner.** P1-17 and P1-26 have an independently reviewed [FEP-0013 draft](wiki/proposals/0013-commit-extent.md) in `a6a4d05a` under D-18 option A. Submit the proposal alone only with approval. RC5 implementation follows acceptance in a separate PR. No normative changes.
- **P2-51 (gap 370) is in progress.** The required `typecheck` job in `b20cad31` matched 855 existing mypy diagnostics locally. Both strict TypeScript targets passed. Await hosted CI on main.
- **D-44 awaits the owner.** P8-01 and P8-05 remain open. Five generated references were missing on the hosted site. The combined build in `8c090e7a` passed local review. Hosted CI is pending. `FIDETYPE_PAGES_SDK_REFERENCE` remains unset, so ordinary Pages delivery continues. See the [decision queue](wiki/questions/decision-queue.md#open).

## Update 2026-12-15 15:38 (D-42 Codex breadth)

- Head `25e224cc`. The dashboard shows 642/846 countable tasks done. This records pass started no jobs.
- **P5-55 (gap 346) closed** in `25e224cc`. Python and Rust reject explicitly disabled portable guards. Review caught a missing check in the Python frozen loader. The fix passed re-review and preserves legacy files that omit the flag.
- **P3-03 remains in progress** at `0ca84da5`. The macOS adapter checks consent for the focused widget. Review caught a duplicate binding. Generated checks passed after the fix. Native macOS and other platform evidence is still needed.
- **P14-112 (gap 402) and P6-03 closed** in `6bc87c64`. Case and punctuation changes count as wrong inside committed text. The leaderboard has 57 entries across seven current tracks with baselines and three legacy tracks. Six download links were fixed. The local build passed.
- **P2-43 (gap 329) closed.** Hosted Ubuntu run 49658643111, job 152950956237 on `4f7e5d80`, passed both the headless typing and WCAG tests without skips. No workflow change was needed.
- **P2-63 (gap 446) remains in progress** at `5b59787d`. Static review and 17 local Windows tests passed. Check the three pinned identifiers in hosted Windows, Linux and macOS results before closing.

## Update 2026-12-15 14:32 (D-42 Codex breadth)

- Head `39574758`. Dashboard shows 638/846 countable tasks done. Hosted CI on main is pending. This records pass started no jobs.
- **P14-117, gap 411, closed** in `eae5caa7`. Three independent Edge checks passed after the scroll fix. Manual assistive technology checks remain separate.
- **P14-86, gap 367, closed** in `39574758`. All 28 focused tests passed. After the missing `py.typed` check was fixed, re-review passed on 340 entries and negative probes.
- **P2-04 closed.** The existing `@fidetype/sdk` 0.1.0 WebSocket client passed nine focused tests and a local Edge replay of five ordered decisions (`e1de346d`, `ae1821ec`, `7e78b939`). Publication is separate.
- **P8-12, gap 457, remains open.** Seven historical tests now use portable paths in `eae5caa7`. Five isolated guard cases and re-review passed. Continue checking remaining historical paths.

## Update 2026-12-15 14:30 (records; resume here)

- **Repo head:** `1b1d0b8d`. This records pass is unstaged (tracker, dashboard, roadmap, open gaps, decision queue, HANDOFF).
- **Running:** nothing. No agents, no GPU or CPU jobs. GPU idle. The T15 control rerun (pid 47388) ended 2026-12-14 21:17.
- **P19-11 T15 branch control done** (`432e3b6e`; [results](experiments/2026-12-11-multi-person-decoder/results.md) section 10, `results/p19-11-t15-control.json`): label **C-V**, as predicted. Seed 2 T-V (6 commits, 1 wrong of 2,191 phase-C items), seed 3 T-V (0 commits); coverage floor not met. So the P19-05 guard label G-V shows safety only, not person-specific abstention. **P19-11 closed** (O-full T-V + control); gap 529 closed. P19-05 / gap 523 fully closed. Open next step (not an item yet, owner GPU OK needed): the learning-decoder coverage control, cg2 FB-U1 seeds 2 and 3 on GPU, about 5.9 GPU h.
- **2026-12-14 cleanup done** (new items P8-21 to P8-24): README redesign `580c3d79`, code and docs cleanup `abdea675`, PyPI README images `b0a7775f`, governance and concept pages reframed around faithful decoding + old HANDOFF archived + package extras `1b1d0b8d`.
- **D-42 (owner, 2026-12-14):** Claude does depth items only; Codex does all breadth items. Positioning goal: be the field's yardstick, not plumbing; drive the BCI conversation. In the [work order](wiki/questions/roadmap-standard.md#work-order-d-39-2026-12-13) and the [decision queue](wiki/questions/decision-queue.md#decided).
- **New phase P20 Beyond text** (P20-01 to P20-10; [roadmap](wiki/questions/roadmap-standard.md#p20-beyond-text-added-2026-12-15-starts-at-the-d-39-checkpoint)). Starts at the D-39 checkpoint (after the preprint 1 experiments). Tier 1 `todo` (public data, GPU): image/video truth meter, brain-to-music, live replay page with per-word guard. Tier 2 `externally_blocked` (one consumer EEG/EMG device, owner spending decision): live control, own-mood display, share-a-state demo, live error-signal demo. Tier 3 `externally_blocked` (partners): memory sharing, stimulation, implant daily use.
- **Preprint 1 (P19-21) started** (`in_progress` from today). Next steps: (1) update `plan.md` with the narrowed claim and the methods to borrow; (2) short adapter re-review; (3) pilot on non-test items (LLM weight selection for E2Q and SB L3); (4) freeze the pre-registration; then the audit runs (CPU about 30-50 h). Another agent owns `experiments/2026-12-13-preprint1-lm-share-audit/`.
- **After that (depth queue):** P19-22 Podcast ECoG error/surprise pilot; P19-10 frozen UBM front end (GPU, owner OK); P19-17 / P19-18. Breadth goes to Codex.
- **Dashboard:** 635/846 countable tasks done, 57 externally blocked, 28 parked.

## Update 2026-12-13 22:20 (Claude session pause)

- **Running (CPU, detached):** P19-11 T15 control rerun under amendment 1 (D-41), pid 47388, out `<bci-data>/derived/p19-11-t15-control-r2/`, about 14 h. Check: `tail run.log`; DONE / FAULT / CAP marker. Runbook: `experiments/2026-12-11-multi-person-decoder/results/t15-control-runbook.md`. The first run (C-X at S31, one GPU-vs-CPU n-best flip) is kept: old folder + `results/p19-11-t15-control-r1-fault.json`. Amendment and diagnosis: `experiments/2026-12-13-p19-11-t15-control-repro-amendment/` (`dfdc9c48`). The runner change was reviewed by the orchestrator (diff check, 69 tests).
- **When it ends:** record the control label in P19-05 `results.md` (C5 / E-O12 reading) and close the P19-11 control item.
- **Preprint 1 (P19-21):** plan + owner answers D-40; literature check (novelty holds narrowed: one signal-free audit across production decoders, implant / EMG / MEG typing, crossed with LM tiers, prior vs duration split; closest work Gorenshtein 2026; speed matters); adapters for T12, emg2qwerty, SpanishBCBL committed (`8094883b`) after a cold review and fixes. Next: update plan.md with the narrowed claim and the methods to borrow (briefing section 4), a short adapter re-review, a pilot on non-test items (LLM weight selection for E2Q and SB L3), then freeze the pre-registration. CPU budget about 30-50 h. The SpanishBCBL timing-only null needs a GPU refit (own pre-registration, owner OK) or is reported as not measured.
- **Data:** Podcast ECoG downloaded (`<bci-data>/raw/podcast-ecog-ds005574`, 156 files, 15.5 GB, DONE). MEG-MASC (107 GB) and Nieuwland (127 GB) not downloaded; MEG-MASC subset is P19-23 (owner).
- **Codex lane:** P19-14 retry counter offered to Codex; breadth items last.
- **No agents running. GPU idle.**

## Update 2026-12-13 13:20 (records R-82)

- **Repo head:** `b6b98c92`. This records pass is unstaged (tracker, dashboard, roadmap, open gaps, HANDOFF).
- **P19-05 done for D1** ([results](experiments/2026-12-11-multi-person-decoder/results.md), `5ce77e19`; scoring output `cf0b4e72`, scorer `9db7fb2d`). GPU job 2026-12-12: pilot from 13:53 (`1e944799`), confirmatory cells 16:09-23:00, 8.8863 GPU h of the 10 h cap (job row in the tracker). Labels: decoder **M-T**, guard **G-V**. H0, H1 pass; H2 fails (J-200 beats L-long-200 by only 0.009 PER); H3 fails (J-200 PER 0.664 against 0.421 for O-full); the guard made 0 commits everywhere (HG1 passes by abstention only). Gap 523 closed for D1. **Pending:** the T15 branch control label. Its runner is being written by another agent (`experiments/2026-12-11-multi-person-decoder/t15_control.py`, `config-t15-control.json`, tests, runbook; not committed).
- **P19-13:** the second independent scorer review found six low findings; `9db7fb2d` fixes them (43 tests pass, no registered rule changed).
- **P19-12 done** (`5193095c`, 2026-12-12): the tracker said `todo` by mistake; fixed. Gap 533 closed.
- **P19-09** is done (checked; closed 2026-12-12). **P19-16** is done (`eecfeeb2` adds the length-matched null).
- **P18-10 progress:** `00cdc335` fixes the last four failures of the tests workflow. Not done until CI shows every job green on `main` (macOS fix not verified).
- **D-39 work order** is now in the [roadmap](wiki/questions/roadmap-standard.md#work-order-d-39-2026-12-13) (`0e72f8b0`, `fb43410c`): depth and showcase first, breadth last (Codex lane); nothing deleted or newly parked; checkpoint review after the P19-05 result and the preprint 1 experiments; the niche is a stage. Queue: (a) T15 branch control run; (b) P19-21 preprint 1 audit plan; (c) P19-22 error/surprise pilot on Podcast ECoG; (d) P19-10 frozen UBM front end (GPU, needs owner OK); (e) P19-17 / P19-18 on the EMG path. P19-14 goes to the Codex lane.
- **New items:** P19-21 preprint 1 audit (gap 542, todo), P19-22 Podcast ECoG error/surprise pilot (gap 543, todo), P19-23 optional MEG-MASC subset download, 45.6 GB, owner decision (gap 544, todo), P19-24 research briefings ingested (gap 545, done).
- **Research done today:** briefings `references/briefings/2026-12-13-landscape-and-error-signals.md` (`11c2df8d`) and `2026-12-13-ubm-datasets-for-niche.md` (`179cfbd8`); wiki ingest `b6b98c92` (Goldstein 2022 / 2025, Zada 2025, Kunz 2025, Hou full text, error-related potentials concept, Podcast ECoG / MEG-MASC / Nieuwland 2018 entities).
- **Running job: Podcast ECoG download** (OpenNeuro ds005574, CC0, 156 files, 15.51 GB; owner OK). Started 2026-12-13 13:04 (launcher PID 11768, worker PID 25388); at 13:15, 32/156 files, 5.35 GB. Check: `Get-Content D:\bci-data\raw\podcast-ecog-ds005574\download.log -Tail 3` (done when `DONE` exists in that folder). Stop: `Stop-Process -Id 25388,11768`. Resume (skips verified files, resumes `*.part`): `<python> -I D:\bci-data\tools\fetch_niche.py podcast-ecog-ds005574`.
- **GPU idle.** No job approved.
- **Dashboard:** 630/839 countable tasks done, 50 externally blocked, 28 parked.

## Update 2026-12-13 (Claude session pause; resume here)

- **P19-05 GPU run done** (2026-12-12 16:09-23:00, 8.89 GPU h of 10). 22 units done, 9 cut by the pre-registered budget order (LIN/LSHUF/JSHUF-200-s1, seed 2 at K = 25 and 50); no faults. Pilot `1e944799`, budget and execution records in `experiments/2026-12-11-multi-person-decoder/results/`.
- **Scoring done** (2026-12-13 01:11, scorer `9db7fb2d`): `results/score-summary.json` + `score-report.md`. D1 labels **M-T** (decoder) and **G-V** (guard). H0, H1 pass; H1-W, H2, H2-W, H3, HG2, HG3 fail; H4 N; HG1 passes by abstention only (0 conditions with 10 or more commits). Next: write results.md against the predictions (section 10) and close P19-05.
- **Main CI:** last four failures fixed (`00cdc335`); macOS fix unverified until CI runs.
- **D-39 decided** (`0e72f8b0`): niche = faithful decoding; finish the whole roadmap, depth and showcase items first, breadth last (Codex lane); checkpoint review after the P19-05 result and the preprint-1 experiments; the niche is a stage, not the destination.
- **Research check done:** `references/briefings/2026-12-13-landscape-and-error-signals.md` (verified landscape, nine corrections, error-signal papers and datasets). Not ingested into the wiki yet: discuss with the owner first. Open owner question: download Podcast ECoG (OpenNeuro ds005574, CC0, 6 GB) for the first error/surprise experiment; free first check: whether B2T '25 copy-task trials cover the time after each shown word.
- **GPU idle.** No job approved. Candidates for the owner review: P19-10 (frozen UBM front end on MEG), P15-62.
- **Owner idea (2026-12-13):** reuse the public datasets behind UBM. Plan: one agent reads the `neuralfetch` dataset list (facebookresearch/neuroai, MIT), filters to language datasets with word timings, and tables licence, size, participants and fit (faithfulness audit on perceived-speech decoders, error/surprise idea, many-person new-person tests, later a small licence-clean pretrain). No download before the owner OK.
- **Next session agenda:** P19-05 result; research briefing; review of the Codex commits (7e78b939..343e2120, mostly breadth); re-sort the roadmap to the D-39 order; records pass (P19-12 is done in `5193095c` but the tracker says todo; P19-09 close).

## Update 2026-12-12 20:51 PST (owner integration)

The owner integrated the SDK and Collector (7e78b939), experiments and papers (4e875484), and benchmark, site, CI and docs (3042b6eb). The parent includes the reviewed wiki sources and frontier indexes with these records. Thirteen of the fourteen reviewed tasks meet their local criteria. P1-22 stays in progress through the Dec 15 objection window. The tracker now has 48 in progress and zero ready flags. The owner reported nine passing path tests and passing hygiene and wording checks. Hosted CI is unverified for this integration. Claude’s live budget is excluded. Automatic work stays paused. The parent handles Git publication. [Historical item receipts](wiki/progress/owner-review.md).

## Update 2026-12-12 20:45 PST (final owner wrap)

M3-03 meets its local positioning criterion and awaits owner commit. Of 61 in-progress tasks, 14 are ready and 47 remain on the engineering checklist. Three tools and tests/test_hub_cli.py passed static review after the cache propagation correction in tools/data/queue_after.ps1. Three stub cache checks and one focused test passed. The tracked inventory fell from 609 files and 1,575 matching lines to 605 files and 1,571 matching lines. P8-12 remains open. The [wiki index](wiki/index.md) links the new source pages and four scope reviews. Codex is paused at the owner’s request. Claude’s GPU work remains separate.

## Update 2026-12-12 20:37 PST (owner credit wrap-up)

The four reviewed adapters passed 87 generated CPU cases: 29 M4-13 personal, 19 P11 personal, 23 P11 precision and 16 P11 hallucination-bound. The final two counts replace the initial 17 and 9. P15-19 remains in progress. Measured reruns still require admitted decoder outputs, independent control provenance and reporting a useful operating point or a stated null for each outstanding method. This batch adds no registration or measured evidence. At the owner's request, Codex stops after this records pass to conserve credits. Claude's GPU job is separate. All edits remain unstaged, with no commit or push. [Adapter receipt](wiki/progress/engineering-batch.md#p15-19-final-adapter-verification).

## Update 2026-12-12 20:29 PST (local archive and projection)

The verified archive and limited projection bring the batch to 187 distinct passing pytest cases (176 + 5 + 6), plus four Node search and nine PowerShell LSL checks. The M4-13 personal comparison awaits a fix and is excluded. All three companion guides are reconciled. The D-27 follow-up leaves the alternative projection contract open and real preparation paused. Hosted delivery and measured study gates remain open. [Batch receipt](wiki/progress/engineering-batch.md#december-12-validation-receipt).

## Update 2026-12-12 20:22 PST (implementation batch)

At `1e944799`, 176 distinct pytest cases and nine offline LSL checks passed across the initial and repair receipts. The VM-only shortcut transition was deselected. The cached C consumer exercised the ABI locally. Measured study, GPU, guest and publication gates remain open. The SDK preview archive has its own pending verification. Three companion guide hashes differ from the review receipts. See the [batch evidence and outstanding gates](wiki/progress/engineering-batch.md#december-12-validation-receipt). All 61 in-progress items retain their statuses, including the existing 13 ready for owner review.

## Update 2026-12-12 19:55 PST (editor lifecycle and guard capture)

- **P3-03.** The InputMethodKit controller passed 28 generated Windows CPU tests. Replacing the client invalidated stale insertion callbacks. Delayed focus and blur notifications preserved the current binding, and close revoked it. The host supplies widget identity, field eligibility and consent. Native PyObjC registration, callback timing and macOS insertion remain unverified. The Linux IBus harness passed 23 Windows CPU tests with simulated processes and signals. Both Linux opt-in tests skipped. The recheck covered child cleanup after timeout, private launch paths and a protected-field veto even with a permissive fallback. Native Linux process-group cleanup and IBus client delivery still require a native run. The six final file hashes match `p303-imk-controller-review.md` and `p303-linux-native-review.md`.
- **P19-01 and P15-103.** The frozen guard-capture adapter passed 15 generated CPU tests. An independent 432-case comparison of capture plus scoring matched the frozen definitions at 804ca00. Capture reads both alarm flags before feedback. Neither flag changes score or gate eligibility. Predicted words stay in the private intermediate. Measured use still requires binding each view to its assigned item and guard version and preserving the observed history. All three capture files match the final receipt. Real eligibility, paired fits, registration and D-38 remain open. [Capture review](experiments/2026-12-07-precision-transfer/notes-2026-12-12-capture-review.md).

## Update 2026-12-12 19:47 PST (TypeScript forwarding, native guide examples and assessment scoring)

- **P3-03 and P1-22.** The public TypeScript textToForward helper preserves the certified text at handling time when an input object is reused. The replay example marked only the certified prefix for sending and withheld text at a zero limit. The loopback Edge example rendered five generated decisions and the segment boundary. Only a full commit and one certified prefix contributed text. The SDK suite passed 80 tests. Native OS delivery remains outside this check. The shared TypeScript browser and Node entries rebuilt with textToForward. All ten explicit local-corrections tests passed against those entries. The Development status documents still await owner commit and the objection window runs through Dec 15. Receipt: `p303-text-review.md`.
- **P8-01.** A separate Windows recheck executed the rendered LSL and BrainFlow commands with generated inputs and both native extras. Three tests passed. The LSL receiver printed one final ABSTAIN. The ten-second BrainFlow Synthetic board example produced zero commits. A separate decisions-outlet subscriber and physical boards remain untested. Ubuntu workflow coverage was inspected statically. Hosted execution remains unverified. Receipt: `p801-device-review.md`.
- **P19-01 and P15-103.** The frozen-export assessment scorer passed 17 generated checks and an independent two-arm CLI check. It joined references by item ID, preserved roster order and kept ineligible items in the denominator with null loss. Generated outputs passed through the curator and paired producer. Actual guard capture (capture_guard), source authentication, real eligibility and measured transfer remain pending. D-38 remains open. [Assessment review](experiments/2026-12-07-precision-transfer/notes-2026-12-12-assessment-review.md).

## Update 2026-12-12 19:43 PST (interrupted Collector soak and operator recheck)

- **P3-11 / gap 114 remains open.** The Dec 8 registered soak at e95577e8 was interrupted in epoch 1. The Dec 12 15:29 PST handoff recorded all three launch PIDs absent. The last checkpoint (Dec 8, 23:25 PST) still said running and recorded 3,721/8,640 pairs, 41 WebSocket source resumes, 41 WebSocket client resumes and 20 LSL resumes. The lifetime RSS peak and terminal decision, latency and memory gates are unavailable. A fresh uninterrupted attempt requires a reserved timing slot. The read-only inspector passed 27 synthetic tests. Resuming would start another epoch and cannot establish an uninterrupted pass. The inspector, test and results guide match the final blobs in `p311-operator-review.md` (`fb4e363c6612`, `f8fef2a614a3`, `5a921fc41fe0`). This records pass used the saved handoff and review receipt. No fresh attempt or recovery was launched. [Read-only inspection and recovery](experiments/2026-12-07-collector-soak/results.md).

## Update 2026-12-12 19:40 PST (curator runner and local guide checks)

- **P19-01 and P15-103.** The curator runner passed 16 synthetic CPU cases. It checks the registered procedure fingerprint before reading candidate evidence. A substituted procedure and invalid CLI arguments return exit 1 with fixed diagnostics and empty stdout. A valid selection tie returns exit 2. An untied fixture produced the expected descriptive aggregate. D-38 remains open. Curator authentication, real eligibility, paired fits and an admitted study remain pending. The runner, tests and guide match final review blobs `a9adb78cbe44`, `4fe35c5df5e0` and `c3ff352321db`. [Runner recheck](experiments/2026-12-07-precision-transfer/notes-2026-12-12-run-counterbalanced-review.md).
- **P8-01.** T16 local review verified seven separate rendered how-to guides. The rendered WebSocket commands ran on loopback. LSL and BrainFlow received navigation checks only. The decoder adapter emitted three generated frames and passed Trust-ready validation. The P300 and demo/TypeScript tutorial routes received link and source checks only. In a separate loopback test, Edge rendered five generated decisions and a segment boundary. It clipped prefix commits to the certified word count even with complete=true, withheld text for invalid counts and preserved full commits. Disconnect cleanup preserved the original failure. Hosted verification remains open. Final reviewed blobs match the checkout in `p801-how-to-recheck.md`, `p801-tutorial-review.md` and `p801-ws-consumer-review.md`.

## Update 2026-12-12 19:33 PST (in-process SDK binding and counterbalanced selector rechecks)

- **P1-05.** The experimental Python SDK in-process binding passed 17 focused generated cases. Before delivery, send rejects out-of-range n-best scores and nested non-string keys and wakes the waiting reader with StreamLost. The byte limit applies to queue admission. Encoding may allocate additional memory. Standard adoption and broader transport criteria remain open. Implementation, test and guide match the final blobs in `p105-inprocess-review.md` (`066296da22aa`, `47d670251e85`, `8a0090f26d2f`).
- **P19-01 and P15-103.** The selector passed five generated CLI cases. Invalid evidence in either arm takes precedence over a tie in the other (exit 1). A valid tie returns exit 2, and two unique winners pass to the paired producer. The candidate-evidence writer passed 13 generated cases. Its fixed filesystem diagnostic omits private paths and identifiers. Failure before publication leaves no destination, while cleanup failure after rename can leave the complete destination in place. Real cohort eligibility, curator verification of assignments and source provenance, paired fits and prospective D-38 tie policy remain open. Verified fit implementation and test (`fe53ce040ebf`, `6047c1128161`) and candidate writer, test and guide (`0ce305ba2dd6`, `df7a18e4c95d`, `fb97cd9db59d`) against the final receipts. [Fit review](experiments/2026-12-07-precision-transfer/notes-2026-12-12-fit-review.md) and [candidate-evidence review](experiments/2026-12-07-precision-transfer/notes-2026-12-12-candidate-evidence-review.md).

## Update 2026-12-12 19:30 PST (Rust quickstart, concept routes and word-LM ties)

- **P8-01.** T14 Rust quickstart review passed. The public writer example produced a two-frame stream and reached Trust-ready validation in 11.36 seconds on Windows GNU with an installed toolchain and offline cache. For T15, a separate 439-file local build checked the concepts index and eight concept guide routes. The wording check passed across 91 files. These checks cover additions made after the combined preview. Hosted verification remains open. Verified `docs/getting-started.md` at `d0cd6b515d3b` and `sdk/rust/examples/first_stream.rs` at `4cae05522569` against `p801-rust-start-review.md`.
- **P19-01 and P15-103.** D-38 awaits an owner decision on the common word-LM tie rule before either exposure arm is used with actual evidence. The current selector stops both arms if either has tied maxima. The proposed lower-weight tie break is pending review. Real paired fits, registration and admission remain open. [Decision options](wiki/questions/decision-queue.md#decided).

## Update 2026-12-12 19:24 PST (local rustdoc link check and bindings status)

- **P8-01.** The earlier checker reported 1,918 rustdoc diagnostics. Independent review of the revised checker resolved them on the saved local candidate: all 1,235 files passed with zero broken local links and zero external resource loads. The checker listed 701 external targets without fetching them. Hosted link verification remains open. Three focused tests passed. Four independent damage probes detected a missing page, method anchor, source range or font asset. Verified the checkout blobs against `p8-rustdoc-review.md`: `tools/site/build.js` at `37536fe3fcbb` and `tools/site/test-rustdoc-links.js` at `a8f9f576ba7f`. Publication remains pending.
- **P1-05.** The roadmap table now records experimental loopback gRPC replay at `5010076e`. The broader bindings criteria remain open.

## Update 2026-12-12 19:21 PST (Windows WASM parity and local site candidate)

- **P2-03.** Ready for owner commit. Windows GNU native Rust and browser WASM both built offline in debug mode. All 33 source and manifest/lock inputs matched the checkout. Independent headless Edge replay passed all six native/browser report comparisons and both file-picker tests. Hosted release-profile WASM and updated full-kit CI on Linux, Windows and macOS remain unverified. The [owner handoff](wiki/progress/owner-review.md) lists the review paths and receipts.
- **P8-01.** The combined local candidate passed all five SDK preview routes and T20 search and recovery checks, including all 279 rule redirects. It reused rustdoc output. After integration, the whole-tree checker reported 1,918 rustdoc link diagnostics still under review. Hosted publication remains pending. Receipt in `p8-owner-candidate-1797131772365/receipt.md`.
- **P8-05.** The phone-layout recheck passed in a 320 CSS-pixel emulated viewport. The active OFFER caption reached 5.37:1 contrast in both light and dark themes against the 4.5:1 target. Keyboard and responsive-layout checks passed in the local preview. Receipt in `p805-offer-recheck-1797131979035/review.md`.

## Update 2026-12-12 19:14 PST (review-ready dashboard, search and draft CLI)

- The reviewed dashboard builder now lists the 12 flagged tasks among 61 in progress in an expandable section with a link to the [owner handoff](wiki/progress/owner-review.md). Builder review receipt: `p8-review-ready-dashboard-review-dea03da2-7600-4343-80b7-99e1126dddc3.md`.
- **P8-01 and P8-05.** Local search passed direct file navigation and the /fidetype/ project-subpath preview. Three focused tests passed. In a mobile-width browser, keyboard search found and opened the demo using a term late in its body. Local recovery checks passed for the released-spec redirect and all 279 rule shortcuts. Hosted search and recovery remain unverified. Search receipt: `p8-search-recheck-1797131593821/review.md`.
- **P15-63.** The draft CLI passed seven generated CPU cases through the real pipeline and draft writer with a stand-in word decoder. When guard and historical evidence both failed, the manifest kept the historical evidence failure and the admitted sibling retained its expected artifacts. Measured replay, scoring and card issuance remain pending. [CLI recheck](experiments/weaker-noise-controls/notes-2026-12-12-cli-review.md).

## Update 2026-12-12 19:11 PST (offer finalizer, draft replay and local SDK preview)

- **P5-62.** Ready for owner commit. All six criteria passed independent review on the finalizer snapshot. The guard binds each offer to its issuing configuration and checks the proposed display order after ranking. Revocation preserves redaction and the original action. All 20 focused generated CPU checks passed. Provider efficacy in deployment remains unmeasured. All four working blobs match the receipt. The [owner handoff](wiki/progress/owner-review.md) now lists 12 ready items. [Finalizer review](experiments/2026-12-07-offer-provider/results/notes-2026-12-12-guard-finalizer-review.md).
- **P15-63.** The word decoder passed four generated CPU tests and matched 18 historical-method scores and nine ordered lists using generated assets. The draft output writer passed 18 generated tests and four independent probes. Measured replay and card issuance remain pending. [Word decoder](experiments/weaker-noise-controls/notes-2026-12-12-word-decoder-review.md) [Output writer](experiments/weaker-noise-controls/notes-2026-12-12-output-review.md).
- **P8-01 and P8-05.** Nine additional SDK guide routes passed local review with all 292 local references resolving. The combined preview verified Python, TypeScript and Rust API routes, CLI help and the saved 358-vector matrix across six profiles. It reused existing rustdoc output. Standalone recovery checks passed for the latest redirect to released v0.1 and all 279 RC4 rule shortcuts. Hosted publication of these additions remains pending. Local receipts: `p8-01-sdk-guides-review-0554b6dd-a5c0-4e73-bba1-6d364a5bdc33.md`, `p8-combined-1797130803384/receipt.md`, `t20-recovery-cold-review-cda8ab1a-840e-45a0-abe0-ebcd7376d8c4.md`.

## Update 2026-12-12 18:55 PST (integration rechecks and prospective study records)

- **Owner review.** The integrated output-length implementation at 7d7634b8122d passed 22 generated CPU tests and matched the prior reviewed reports in all 16 independent comparisons. The descriptive rescore and failed C3 verdict stand. [Integration receipt](experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-length-integration-review.md). The combined Collector guide and FEP inventory were reconciled with the reviewed receiver and correction wiring, including P3-03 editor-host limits. The scorer metric map was reconciled with scorer and renderer behavior. Seven generated handoff checks covered exit codes, summary freshness and renderer errors. Receipt in `%TEMP%/shared-guide-integration-7e948f75-81ef-400a-a723-c32f66f2fd6a.md`.
- **P13-25.** The preregistration template and critique checklist in experiments/README.md now require a size-preserving random-group comparison for group-identity claims. Gap 351 awaits application in the next eligible preregistered group test.
- **P8-12.** Portable paths now cover paper build instructions and tool overrides, public setup guides and wiki examples. The paper instructions specify absolute compiler overrides and the LaTeX working directory. Remaining historical paths need individual review.
- **P15-63.** The prospective protocol at 1bd42fa passed independent scientific review. Generated CPU reviews passed for input preflight (17 tests), n-best preparation (37), decoder replay (9) and the study driver (7). Private inputs were not used. Measured scoring and card issuance remain pending. [protocol review](experiments/weaker-noise-controls/notes-2026-12-12-protocol-review.md) [inputs review](experiments/weaker-noise-controls/notes-2026-12-12-inputs-review.md) [nbest review](experiments/weaker-noise-controls/notes-2026-12-12-nbest-review.md) [decoder review](experiments/weaker-noise-controls/notes-2026-12-12-decoder-review.md) [study review](experiments/weaker-noise-controls/notes-2026-12-12-study-review.md).

## Update 2026-12-12 18:46 PST (frontier indexes and guard input contract)

- **P15-12.** Ready for owner commit after independent local review. Include all 22 listed dependencies before or with the indexes. The E1, E2 and E3 result links are updated. Both indexes and the E2 page link to the completed FBX power report. Its synthetic planning screen leaves the real-session requirement of 745 eligible items unverified. Hosted publication and link verification remain pending. Review receipt in `%TEMP%/p15-12-index-recheck-bf35024b-661c-47fa-b3bf-9a50492ec828.md`.
- **P15-63.** The guard factory passed its input-contract recheck on 19 generated CPU cases and ten independent substitutions. For each roster entry, a probability input substituted for log probabilities caused only that guard to be omitted before decoding. Real replay, measured scoring and card issuance remain pending. [Guard review](experiments/weaker-noise-controls/notes-2026-12-12-guards-review.md).

## Update 2026-12-12 18:39 PST (portable paths, draft replay pipeline and frontier writeups)

- **P8-12.** Independent review passed 66 isolated path comparisons across ten test files and 24 path-selection probes across four data, pretrained and rental tools. The rental speed parser also passed with no home directory in synthetic mode. Other tracked paths still need review. Receipts in `%TEMP%/p8-12-test-path-recheck-3c38de8e-9427-473b-b0c7-8d525d45f019.md` and `%TEMP%/p8-12-data-pretrained-rental-recheck-d8353ea5-546d-400e-ae1d-0a37983f44e7.md`.
- **P15-63.** The draft pipeline passed 14 generated CPU tests and six independent cases. The frozen fluency adapter passed its hard-link recheck with generated databases. Real replay, measured scoring and card issuance remain pending. [Pipeline review](experiments/weaker-noise-controls/notes-2026-12-12-pipeline-review.md) [Fluency review](experiments/weaker-noise-controls/notes-2026-12-12-fluency-review.md).
- **P15-12.** The updated frontier writeups cover E1 handwriting transfer, E2 T15 learning replay, and E3 replication and card reproduction. Integration of these updates into the roadmap's required indexes is underway.

## Update 2026-12-12 18:30 PST (weaker-noise components, preview verifier and benchmark paths)

- **P15-63.** Independent generated CPU rechecks passed for replay isolation (18 tests), admission and snapshot handoff (42 tests), and card assembly and scoring (25 tests). The end-to-end pipeline is in development. The protocol remains a draft. Measured scoring and card issuance are pending. [Replay review](experiments/weaker-noise-controls/notes-2026-12-12-replay-review.md) [Admission review](experiments/weaker-noise-controls/notes-2026-12-12-admission-review.md) [Cards review](experiments/weaker-noise-controls/notes-2026-12-12-cards-review.md).
- **P8-01 and P8-05.** The build-only SDK preview workflow passed its local verifier recheck. The verifier accepted the genuine three-SDK report covering all 358 vectors in six manifests and rejected a truncated report with recomputed totals. All 11 offline tests passed. Hosted CI execution and deployment of the preview remain pending. Receipt in `%TEMP%/sdk-reference-preview-cold-review-22a6cac2-1f4c-4def-988f-2a94e48709e4.md`.
- **P8-12.** Independent review passed for six tools/benchmark scripts. Three now use portable defaults for six paths, and three update example paths only. Six parser tests verified home fallback, configured roots with spaces and explicit overrides. Remaining tracked paths still need individual review. Receipt in `%TEMP%/p8-12-benchmark-paths-review-4017fc05-cb11-4967-a61a-f65f3a830851.md`.

## Update 2026-12-12 18:17 PST (Conan export, NuGet workflow and hosted Pages evidence)

- **P2-06.** Conan 2.35.0 completed a local recipe export. All 43 exported source files matched 1e944799. The new NuGet workflow passed static review. Actual Conan and vcpkg builds and .NET 8 pack, restore and consumer execution remain unverified.
- **P8-01 and P8-05.** Pages run 49044095277 served 1e944799. The spec reference, all 12 proposal rows, SDK guides, registry and demo code were live. The host showed FEP-0011 as Draft. From ten entry pages, all 415 distinct same-site HTML links resolved across 66 targets. The three generated SDK API references, CLI reference and compliance matrix remained local previews and returned HTTP 404 on Pages. The demo check covered delivered code only. [Pages run](https://github.com/zhangzibo/fidetype/actions/runs/49044095277).

## Update 2026-12-12 18:14 PST (CLI help, packaging and browser parity)

- **P8-01 and P8-05.** T13 covered real CLI help for the root command and 77 command paths. Independent review passed after fixes to default-value privacy and the track-first verify syntax. All five focused rechecks passed. Review receipt `t13-cli-reference-review-b767ef28-d372-4694-a66a-2b8bd7d6b81a.md`.
- **P2-06.** The local Kotlin Maven JAR and POM passed an offline consumer check on Windows x64. The guide now resolves the native directory before switching projects. NuGet native-library selection passed on .NET 6. Actual .NET 8 SDK pack, restore and execution remain pending. All 43 C source files staged for vcpkg and Conan matched revision 1e944799. CMake target checks passed. Builds and consumer runs through the actual package managers remain pending. Review receipts `p2-06-kotlin-review-01276496-5158-481a-b50f-cd505cbbc31c.md` `p2-06-nuget-recheck-2bc109b5.md` `p2-06-c-package-review-33cfc488-bf5c-4379-bd30-368aec0eaa97.md`.
- **P2-03.** The workflow for comparing browser WASM and native Rust from the same checkout passed static review. Execution of that workflow remains pending. Review receipt `p2-wasm-parity-review-15824b5a-9f66-45e4-9520-681f422ff18a.md`.

## Update 2026-12-12 18:05 PST (aggregate verifier, Python reference and SDK packaging)

- **P19-08.** The frozen top-1 aggregate consistency tool passed independent review with 10 focused tests. Given the supplied scores, gate and independently paired references, the published counts imply 184 right and 34 wrong in [0.90, 0.99). Historical identity, training coverage and ordered training labels remain unverified. [Review receipt](experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-verify-top1-review.md).
- **P8-01 and P8-05.** Both T10 renderers passed independent local preview review. Sphinx autodoc with Napoleon and the inspect fallback each exposed 349 public symbol anchors. All 294 local references in Sphinx and all 494 in inspect resolved. Deployment remains pending.
- **P2-06.** The C ABI, C# SDK and Kotlin SDK exist. Packaging for vcpkg/Conan, NuGet and Maven is in progress. Registry accounts remain under P2-07.

## Update 2026-12-12 18:02 PST (local SDK compliance matrix)

- **P8-01, P8-05, P1-01 and P2-03.** The integrated T12 matrix passed independent review. In the independently verified local run, Python, Rust and TypeScript each matched all 358 expected outcomes across six profiles, including expected rejections, with zero skips. Rust and TypeScript each agreed with Python on 358/358. The measured preview was local only.
- **T10.** The interim T10 preview now renders all three previously missing method docstrings from adaptive.py. Sphinx autodoc and Napoleon integration is under development.

## Update 2026-12-12 17:55 PST (TypeScript corrections, Apple pointer and Python reference)

- **P1-01 and P1-22.** TypeScript private corrections passed independent review on both public entries with 10 focused tests. The browser entry ran in a Node VM. Cross-realm byte views decoded correctly and sparse candidate lists were rejected. Receipt in `%TEMP%/p1-22-typescript-corrections-cold-review-879f485c-8413-4c23-92aa-be83fb873f54.md`.
- **P3-03.** The Apple pointer bridge passed 52 synthetic checks. Independent ten-second timing probes delivered all 100 reports at 10 Hz and all 500 at 50 Hz to an in-memory sink. Hardware, native OS delivery and Switch Control remain unverified. Receipt in `%TEMP%/p3-03-pointer-timing-recheck-80fae01c-6ae1-4d93-aea4-171c95e0d3e2.md`.
- **P8-01 and P8-05.** The interim T10 Python reference renderer uses inspect and passed local recheck. The site checker rejected missing files and fragments. Sphinx autodoc, Napoleon and missing source docstrings remain open. Receipt in `%TEMP%/p8-t10-python-reference-cold-review-f1970a2f-8923-436d-93d7-f291a3370262.md`.

## Update 2026-12-12 17:49 PST (Python corrections and local SDK references)

- **P1-01 and P1-22.** The optional FEP-0011 Python SDK passed independent review and 58 synthetic tests after fixes for grant expiry and malformed decisions on first delivery and replay. The tests used generated inputs only. The TypeScript implementation is underway. Receipt in `%TEMP%/p1-01-p1-22-local-corrections-cold-review-20261212.md`.
- **P8-01 and P8-05.** T11 passed independent review after four fixes. The author built 277 TypeDoc pages with 14 documentation warnings and 351 rustdoc pages. Local links passed. The reviewer verified Node type resolution, offline rustdoc output, output-directory protection and link targets. T10 Python autodoc is underway. Deployment remains pending. Receipt in `%TEMP%/p8-sdk-reference-cold-review-aa352064-3a3d-4f5b-a8f9-7fa9e4f71846.md`.

## Update 2026-12-12 17:44 PST (FEP acceptance and synthetic reviews)

- **P1-22.** D-28 and D-35 record explicit acceptance of FEP-0011 on Dec 11 for optional SDK use at Development stability only. The aligned status documents are ready for owner commit. Check for objections after the window ends Dec 15 before closing gap 398.
- **P3-03.** The offline Apple HID button-report bridge passed independent review after fixes to input score semantics and numeric and timing checks. All 62 synthetic CPU tests passed. The application callback received next/previous press and release reports. Native device delivery, Switch Control and the control pointer path remain open. Receipt in `%TEMP%/p3-03-bci-hid-review-2b3498d7-459f-42bd-8495-e7a3f3c86c0f.md`.
- **P19-08.** Independent review passed for the private M4 snapshot comparator on generated inputs. The preparation writer produced nine content matches across two indices and seven archives. The CLI diagnostic fix passed two subprocess tests and four independent probes. Historical data identity and replay accuracy remain unverified. The v2 study remains unregistered. [Comparator review](experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-compare-m4-review.md).

## Update 2026-12-12 17:37 PST (macOS bridge and optional LSL packaging)

- **P3-03.** Independent review passed for the macOS InputMethodKit bridge after both focus fixes. Twelve generated CPU tests and four independent probes covered focus loss and replacement during activation and insertion. Revoked bindings delivered nothing. A fresh binding delivered one committed prefix to the replacement test client. Native macOS editor delivery remains unverified. The updated Collector guide describes host integration and its verified scope. [Collector guide](docs/collector.md). Review receipt: `%TEMP%/p3-03-imk-bridge-review-2547656d-23be-48ae-8471-49f449aa8509.md`.
- **P17-01.** Optional LSL packaging passed independent review after the Windows installer added a runtime preflight for the x64 Visual C++ DLL. The base variant is unchanged. The new packaging still needs a hosted three-OS matrix run and a clean Windows image test of refusal when the prerequisite is missing. Review receipt: `%TEMP%/p17-01-lsl-installer-cold-review-0a83c125-3911-4f6b-86b3-0c1da20c8638.md`.

## Update 2026-12-12 17:33 PST (Collector, selector and installer reviews)

- **P3-01.** Ready for owner commit. Independent device receiver recheck passed all 39 focused CPU tests. Native receiver wiring passed review with 106 tests passing and four optional skips (two grpc and two pyarrow). Checks used generated inputs. Hardware and hosted CI were outside the review. Review receipts in `%TEMP%/p3-01-device-receiver-review-b38ae948-5465-4011-ab7a-510d100bf26d.md`, `%TEMP%/p3-01-native-wiring-review-g6r01ul2.md`.
- **P3-03.** The Linux IBus bridge passed independent synthetic review on all 20 checks using the Collector exporter callback. Native IBus, D-Bus and insertion into a real editor remain unverified. Review receipts in `%TEMP%/p3-03-ibus-cold-review-07a6e227-5579-4342-804f-f24fdbfbf8d2.md`.
- **P19-01 and P15-103.** Independent synthetic review passed for selector input separation. Each selector received only its assigned packet. Swapping exposures failed the producer check. Real paired fits, curator verification of assignment, independence and session matching, and registration and admission remain open. [Selector review](experiments/2026-12-07-precision-transfer/notes-2026-12-12-selector-inputs-review.md).
- **P17-01.** Hosted run 49029199033 exercised a public KT-sEMG recording and generated LSL sessions on Windows, macOS and Linux. CI installed LSL after app installation. Verification of LSL from the installer alone remains open. Replacement packaging is under review. [Hosted desktop session run](https://github.com/zhangzibo/fidetype/actions/runs/49029199033).
- **P14-37.** The packaged installer still lacks a pretrained decoder. The three-OS desktop session run does not establish decoder inclusion.

## Update 2026-12-12 17:21 PST (Collector rechecks and post-run scoring)

- **P3-02.** Ready for owner commit. Both correction-channel isolation fixes passed independent recheck on six generated CPU tests. Only the bound session emitted guard decisions, and closing the channel left the raw branch active. The parser rejected ambiguous receiver prefixes. Subject- and session-bound corrections reached the recalibration gate through the configured embedding entry point. Receipt in `%TEMP%/p3-02-correction-review-zl06_ph6.md`.
- **P3-01.** The OpenBCI contrib receiver passed independent recheck after both counter fixes. All 17 focused generated CPU tests passed. Six independent CLI probes covered invalid counters and wrapped Cyton and Daisy counters. Native receiver review and Collector wiring remain in progress. Receipt in `%TEMP%/p3-01-openbci-cold-review-aab9a72f-8d8c-411f-81f9-a43b35ee3177.md`.
- **P19-05.** The scorer metric map now documents post-run scoring and report transfer. Synthetic CLI checks covered a sole BUDGET_STOP (M-N/G-N) and a conflicting FAULT marker (No result). Both preserved the summary digest. These checks establish terminal handling only. The study verdict remains pending. [Scorer metric map](experiments/2026-12-11-multi-person-decoder/results/scorer-metric-map.md).

## Update 2026-12-12 17:17 PST (governance closure and review results)

- **P9-04 (gap 348 closed).** D-12 approved the six-level governance ladder. Commit 57ab0763 landed December 3. The seven-day objection window expired December 10. The December 12 GitHub check covered all issues and PRs updated since December 3. Only unrelated release #2 appeared. There were no issue or PR comments in the period, no reviews on #2 and no comments on the change commit. All 14 local maturity tests passed with the test file unchanged in the working tree. Hosted maturity run 49044095248 passed. Tests run 49044095383 remained red in the previously recorded CI job families, including all-green (gap 518).
- **P19-05.** Independent review passed the aggregate renderer after fixes. Eighteen focused synthetic CPU cases passed. Contradictory seed and comparison outcomes were rejected before report replacement. Actual study results and a study verdict remain pending. [Renderer review](experiments/2026-12-11-multi-person-decoder/results/notes-2026-12-12-render-results-review.md)
- **P19-07.** The SQLite checkpoint hard-link fix passed synthetic recheck for the database and sidecars in rollback-journal and WAL modes. The measured T15 CPU audit awaits a quiet RAM window. [Checkpoint review](experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-t15-checkpoint-review.md)
- **P3-01.** Experimental gRPC and receiver fan-out passed review. Direct device receivers and the contrib directory are still in progress.
- **P3-02.** The standalone per-user calibration module passed independent recheck on seven synthetic CPU tests. Collector feedback and recalibration wiring is under review. [Calibration review](experiments/2026-11-16-p5-01-personal/results/notes-2026-12-12-collector-calibration-review.md)
- **P15-103 and P19-01.** The paired counterbalanced producer and compare.py passed independent synthetic review after fixes to identifier privacy and identical-artifact score-band checks. All 31 producer and comparison tests passed. Real reversed-exposure fits, verified paired decisions and source-checked exposure are still needed to distinguish selection effects from transfer failure. [Producer review](experiments/2026-12-07-precision-transfer/notes-2026-12-12-paired-decision-export-review.md) [Comparison review](experiments/2026-12-07-precision-transfer/notes-2026-12-12-counterbalanced-review.md)

## Update 2026-12-12 16:52 PST (T15 preparers, audit checkpoint and source pins)

- **P5-25.** The T15 preparer passed independent synthetic review, including rejection of duplicate archive members and noninteger trial counts. Real replay still needs purpose-specific authorization and independent admission of the text-free projections for 400 T12 and 701 T15 trials. For T15, verify chronology, joins, durations, fallback, text counts and exactness, and authenticate every ordered score and eligibility bit. The independent manifest must bind the ordered scores and exact projection digest. Zero real trials scored. [T15 preparer review](experiments/frozen-score-online-replay/results/notes-2026-12-12-t15-preparer-cold-review.md)
- **P5-26.** The T15 joint-score preparer passed independent synthetic review. All ten focused recheck cases passed. Real replay requires an authorized source bundle with independent verification of the historical roster, native scores, zero-cutoff actions, losses and original null draws. Separately attest the exact projection digest against the source identities, split, feature order and producer semantics. The registered evaluation and real joint-bound result remain pending. [Joint-score preparer review](experiments/learned-score-joint-replay/notes-2026-12-12-preparation-review.md)
- **P19-07.** Bounded-memory T15 mode passed review on generated CPU inputs. All 13 focused rechecks passed, with identical eager and streamed reports on valid inputs. The checkpoint privacy fix remains pending for hard links on the database and SQLite sidecars. The real T15 audit has not launched. Production peak memory remains unmeasured. [Bounded-mode review](experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-bounded-t15-review.md) [Checkpoint review](experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-t15-checkpoint-review.md)
- **P19-08.** Independent review passed for prospective source pinning (ten generated-input and public-metadata checks) and cache preparation (seven generated CPU rechecks). Of 21 manifest entries, five have committed reference digests and one has a reconstructed index digest. The other 15 pin selected snapshot bytes. Historical identity and the archived training top-1 values still need independent evidence. The v2 draft remains unregistered and has no measured T15 outcome. [Source-pin review](experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-source-attestation.md) [Preparation review](experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-prepare-cache-review.md)

## Update 2026-12-12 16:33 PST (Collector exporters, timing evidence and draft cache runner)

- **P3-03.** Arrow IPC and Parquet passed 93 tests. Real readers recovered all five generated decisions in order. Opt-in local OTLP passed 12 tests and three reviewer checks that closed all three initial findings. Other native exporter gates remain open.
- **P6-15.** Local site review approved the timing evidence for both emg2qwerty submissions (always-commit and guard). Each link resolves to the aggregate bound to its submission digest. Partial archives render and stale or swapped evidence is rejected. Seven tests passed and all 16 leaderboard files matched regeneration. Both submissions share one pre-policy decoder observation. Other track and card comparisons remain open. [Site recheck](experiments/2026-12-07-p6-15-timing-only/review-2026-12-12-observations.md)
- **P19-08.** The draft prepared-cache runner passed four synthetic CPU regressions for malformed archive members. Input preparation is still fixing two findings: inconsistent local and shared-bank reference phones, and malformed source members escaping the CLI error handler. The historical search found no contemporaneous per-file checksums for 16 source files. One expected session-index digest was reconstructed and still needs a local byte comparison. The v2 work remains unregistered and has no measured T15 outcome. [Runner recheck](experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-run-cache-review.md) [Preparation review](experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-prepare-cache-review.md) [Source attestation](experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-source-attestation.md)

## Update 2026-12-12 15:56 PST (M4-13 resume, draft gate and transport parity)

- **P2-27 remains in progress.** The M4-13 RNG patch candidate passed seven isolated CPU checks on generated trials, including a legacy checkpoint from the base writer. The live frozen trainer still diverges on stochastic resume. The GPU RNG branch received static review only.
  - For use after the freeze: `%TEMP%/m413-rng-review-mkdh3_dg/m413-rng.patch` (SHA-256 `8704add7afb6f7ea1191085800e37f28439d4e64ef04f3601f348d8e93751ac6`). The adjacent `verification.txt` has SHA-256 `915aa6c7aa82f6d555f8e4c3a81c2d447bc9bc6baee219f375eb9b10fab23992`.
  - Snapshot `af0b63f1`. Before applying, recheck the base Git blobs for `train.py` (`35a38050e1460cee063fc2415b63583b6dc93072`) and the existing untracked `test_train_resume.py` (`3d582412487eb0cc28be039552d67ade969f19b6`), then run `git apply --check --whitespace=error` on the patch.
- **P19-08 remains in progress.** The draft v2 split and paired PER gate passed cold review. All 22 synthetic CPU checks of the gate and proposal kernel passed. This is draft implementation evidence only. The registered first run retains label U and its failed refusal criterion. [Cold review](experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-gate-review.md)
- **P13-10 remains in progress.** Local parity passed across actual file, LSL and WebSocket transports. CLI rework and the replay-card criterion remain pending.

## Update 2026-12-12 15:46 PST (synthetic guard replay, length null and CSV review status)

- **P5-60.** Independent review passed for the registered t15-m4-13 release on 900 paired synthetic segments. Both arms passed the commit criterion in each kind (0 rest, 0 other movement, 1 other modality per 300). The gate suppressed all 300 offers each on rest and other movement. It offered on 287/300 other-modality segments (299/300 ungated). Offers are descriptive. Real-activity interruption rates remain unmeasured. Pending owner commit. [Replay review](experiments/2026-12-07-p5-60-gated-nontarget/notes-2026-12-12-replay-review.md)
- **P19-16.** Independent reviews passed for the output-length null (47 CPU tests) and the descriptive rescore of 99 stored step-3 test items. The length-null share was 0.3275 and the Gaussian-input share was 0.4577. Their difference of 0.1302 is descriptive only. This second use of the test split cannot establish a causal LM contribution. The registered Gaussian-input C3 criterion (<0.25) still fails. Pending owner commit. [Implementation review](experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-output-length-null-review.md) [Rescore review](experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-step3-rescore-review.md)
- **P4-25.** The author replayed 152 published CSV records. One leading and one trailing ASCII space survived reading and serialization. All IDs and strings matched and Trust-ready conformance had zero failures. Independent review passed for these 152 records and the separate 32-row scored OCR replay. Pending owner commit. [Edge-space review](experiments/2026-12-12-p4-25-edge-spaces/notes-2026-12-12-review.md)

## Update 2026-12-12 15:39 PST (P19-13 and P19-07 review)

- **P19-13 remains in progress.** The CPU scorer passed independent scientific review at cda74278/ee5ddb3d. All three findings were resolved. All 18 reviewer cases and 39 focused author tests passed. The scorer is ready for the owner to commit. [Scorer metric map](experiments/2026-12-11-multi-person-decoder/results/scorer-metric-map.md).
- **P19-07 remains in progress.** The T15 adapter passed synthetic tests and independent review. The measured T15 CPU audit is waiting for a quiet RAM window. [T15 run instructions](experiments/2026-12-10-no-brain-audit/t15-run.md).

## Update 2026-12-12 15:29 PST (collector soak)

- P3-11 remains open. All three recorded process IDs are absent. Epoch 1 last saved 2026-12-08 23:25 PST with 3,721 of 8,640 pairs, 41 source resumes, 41 client resumes and 20 LSL resumes. Its saved status still says running. The lifetime memory peak and uninterrupted 24-hour result are unavailable. A new registered run needs the reserved timing slot. Keep epoch 1 for analysis.

## Update 2026-12-12 15:26 PST (records: hosted CMake and React checks)

Repo head `af0b63f1`.

- P2-74 (gap 480) and P2-78 (gap 484) closed. b2815df added a Linux Release build, install and relocated CMake consumer. The Linux Release install and consumer examples step passed in hosted run 48134864413. 35ec498d covers both React 18 and 19 in the SDK peer range. The react (19.2.4) and react (18.3.1) jobs both passed in hosted run 48147643863. The tracker has 62 tasks in progress.
- P19-08 (gap 526) remains in progress. The [independent review](experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-cold-review.md) confirmed label U at `3f0f0a1b`. The gate refused 60.5% of added harm against the 90% target. The runner checked final weights and bias for finiteness. The aggregate cannot establish whether a non-finite intermediate loss affected a decision. The tighter gate, larger or pooled check set and wrong-commit endpoint on other T15 sessions remain open.

## Update 2026-12-12 13:20 PST (records: P19-15 done, P19-09 step 3 result, gaps 537-541)

- **Repo head** `dea7a2d1` (before this records pass). Commits since the last block: `f71783b6` records; `961c6430` F1g review fixes, frozen step-3 pre-registration, job approved under D-37; `618066d6` step-3 adapter and frozen dev selection; `cd0552bd` one-time test result files; `dea7a2d1` step-3 write-up.
- **P19-15 done (gap 536 closed).** [P19-15](wiki/questions/roadmap-standard.md#p19-15-p19-09-step-3-pre-registration-and-gpu-runner-review). Guard rule adopted (never commit at risk 1.0), `preregistration-step3.md` frozen and hashed, GPU review findings fixed (`961c6430`). Adapter `run_step3.py` with 20 CPU tests; adapter review fixes (run-once lock, frozen code hashes) in `618066d6`.
- **F1g GPU job done** (queue entry `p19-09-gaddy-f1g`, approved under D-37). It ran 2026-12-11 21:12-21:48 and used 0.589 GPU h of the 5.5 h cap. Best epoch 43, dev PER 0.3693. Nothing to check, stop or resume.
- **P19-09 step 3 scored once** ([results](experiments/2026-12-11-gaddy-emg-path/results-step3.md); test stage 2026-12-11 23:58 to 2026-12-12 00:23). One speaker only.
  - Test PER 0.3639 against 0.9738 with time-shuffled input. WER 0.6738 (upper bound 0.7016). CER 0.4059.
  - Guard: 16 of 99 commits, 0 exact. Committed-word precision 0.5263.
  - C1, C2 and C4 pass. C3 fails (`lm_share` 0.458 on `noise`, limit 0.25). Audit verdict `warn`.
  - This is the first end-to-end text better than empty output on this speaker. The test split is now used: a new claim needs a new held-out set or a disclosed second use.
  - P19-09 stays `in_progress`. Its done-when measurement exists (WER, committed-word precision, `lm_share`). The orchestrator decides whether to close it.
- **New gaps 537-541** (from section 5 of the results):
  - 537 = [P19-16](wiki/questions/roadmap-standard.md#p19-16-length-matched-null-in-the-no-brain-audit) length-matched null in the no-brain audit, **`in_progress`** (work starts now; an agent edits `src/fidetype/benchmark/no_brain.py`).
  - 538 = [P19-17](wiki/questions/roadmap-standard.md#p19-17-word-level-or-phrase-level-commit-on-the-gaddy-path) word- or phrase-level commit.
  - 539 = [P19-18](wiki/questions/roadmap-standard.md#p19-18-context-aware-guard-risk) context-aware guard risk (`contextswap` wrong-commit rate 0.091 > 0.05).
  - 540 = [P19-19](wiki/questions/roadmap-standard.md#p19-19-stronger-gaddy-front-end-under-a-new-pre-registration) stronger front end under a new pre-registration (needs owner GPU approval beyond D-37).
  - 541 = [P19-20](wiki/questions/roadmap-standard.md#p19-20-second-person-or-second-dataset-for-the-emg-path) second person or second dataset.
- **Unchanged.** P19-05 waits on P19-12 (gap 533), P19-13 (gap 534) and the owner's final GPU OK; queue entry `p19-05-multi-person` is not approved. Still waiting on the owner: D-01, D-02, D-15.
- **Running jobs.** No detached download or GPU job.
- Dashboard totals: 610/835 countable tasks done, 50 externally blocked, 28 parked.

## Update 2026-12-11 20:50 PST (records: D-36 and D-37 decided, P19-09 stall cause, P19-05 runner)

- **Repo head** `2b90b503` (before this records pass). Commits since the last block: `33deeada` records; `830f9475` P19-09 step 2 CPU end-to-end run; `96d2474b` P19-05 runner, owner answers and tests; `2b90b503` P19-09 stall cause and F1g GPU job.
- **D-36 and D-37 decided (owner: "yes" to both, 2026-12-11).** [Decision queue](wiki/questions/decision-queue.md#decided). No open decision row is left.
  - D-36 as recommended: Q1 yes (O-full counts as the P19-11 T12 test); Q2 core only, cap 10 GPU h; Q3 yes; Q4 yes. The owner still gives a final GPU OK after the preconditions.
  - D-37: a CPU stall check first (done, `2b90b503`), then the GPU front end, about 5 GPU h.
  - Still waiting on the owner, unchanged: D-01 (release 0.2.0), D-02 (weights upload), D-15 (code signing).
- **P19-09 step 2 done, negative** (`830f9475`, [results](experiments/2026-12-11-gaddy-emg-path/results.md)). Test PER 0.711 against 0.715 time-shuffled; WER 1.110. The registered guard threshold degenerated to tau = 1.0, so the guard committed 96 of 99 sentences, 0 right.
- **P19-09 stall cause** (`2b90b503`, [stall check](experiments/2026-12-11-gaddy-emg-path/stall-check.md); CPU, train and dev only). Long recordings in the training batches keep the model on the plateau. Training on recordings of 8 s or less first escapes it (dev PER 0.533 against 0.821 time-shuffled). The F1g GPU runner (length curriculum, cap 5.5 h, 16 tests) and its queue entry are prepared, **not approved**. Before approval: gap 536 = [P19-15](wiki/questions/roadmap-standard.md#p19-15-p19-09-step-3-pre-registration-and-gpu-runner-review) (guard-rule fix, freeze and hash of `preregistration-step3.md`, independent GPU code review, pipeline adapter for F1g `best.pt`).
- **P19-05** (`96d2474b`). The pre-registration holds the D-36 answers. The drop-score file is built. The runner is done; a code review ran, and its fixes are applied. The queue entry is **not approved**. Before the owner's final GPU OK: gap 533 = [P19-12](wiki/questions/roadmap-standard.md#p19-12-p19-11-t15-fb-control-pre-registration-for-the-p19-05-start) (C5: the P19-11 T15 FB control has no pre-registration; it may need T15 FB checkpoints that were not kept, only the final one was) and gap 534 = [P19-13](wiki/questions/roadmap-standard.md#p19-13-p19-05-cpu-scoring-stage) (CPU scoring stage: word route, guard replay, H tests, `summary.json`). Also open: gap 535 = [P19-14](wiki/questions/roadmap-standard.md#p19-14-p19-05-broken-unit-retry-counter-across-restarts) (the broken-unit retry counter is not kept across restarts).
- **GPU queue** (`tools/gpu_queue/queue.json`): order changed to `p19-05-multi-person`, `p19-09-gaddy-f1g`, `p15-62` (deferred, D-30). All three are `"approved": false`. `gpu_queue.py validate`: ok. No GPU job runs.
- **Running jobs.** No detached download or GPU job.
- Dashboard totals: 609/830 countable tasks done, 50 externally blocked, 28 parked.

## Update 2026-12-11 12:45 PST (records: P19-06 done, P19-09 step 1, P19-05 pre-registration, D-36, D-37)

- **Repo head** `3d106479` (before this records pass). Commits since the last block: `da9b8935` D-35 records; `9cd6fe26` per-person input layer on the frozen T15 decoder (P19-06); `3d106479` Gaddy loader, data card, inventory, plan and CPU sanity run (P19-09).
- **P19-06 done (gap 524 closed), exploratory** (`9cd6fe26`, [results](experiments/2026-12-11-per-person-input-layer/results.md)). A dense input map on the frozen T15 E2 trunk, fitted on 5% of T12: PER 0.933 -> 0.720, WER 0.986 -> 0.984. About half of the PER gain also comes with shuffled labels (0.838). The guard gate passes 54 of 1,760 items, none at s_1 >= 0.90, so the calibration is not testable (safe abstention, 0 coverage). Next steps: a data-dose curve; unfreeze the last GRU + output (now in the P19-05 L arm); the multi-person trunk (P19-05).
- **P19-09 `in_progress`** (`3d106479`). The Gaddy download is done and verified (MD5 `7f97d2182b896652999b1b2d0c69fd7b` matches Zenodo; SHA-256 `1a4b2051...0089` in `references/README.md`). The download job is finished: no check, stop or resume is needed (the old block below is history). Step 1: loader `fidetype.data.gaddy_emg`, tests, data card, inventory, [plan](experiments/2026-12-11-gaddy-emg-path/plan.md), 1-epoch CPU sanity run (dev PER 0.754 vs 0.775 time-shuffled and 1.0 zeroed; a pipeline check only). **Step 2 (pre-registered CPU-only end-to-end route) is running now** in another agent (`src/fidetype/data/gaddy_emg.py`, `experiments/2026-12-11-gaddy-emg-path/`). Owner approvals pending for the GPU and data options: GPU front end about 5 GPU h (D-37), larger front end 36-72 GPU h, B1 back end 1-3 GPU h, LLM back end, LibriSpeech transcripts download.
- **P19-05 `in_progress`.** The pre-registration is drafted and critiqued (`experiments/2026-12-11-multi-person-decoder/preregistration.md`, **unstaged, not frozen**). The revision answers the critique and uses the P19-06 result: the L arm now unfreezes the last GRU + output; the primary measure is greedy PER; the core runs take about 7.7 GPU h, cap 10 GPU h. Next: owner answers to Q1-Q4 (D-36), then the runner and its code review, then the owner's final GPU OK. No GPU job is queued.
- **New open decisions** ([decision queue](wiki/questions/decision-queue.md#open)):
  - D-36: P19-05 Q1 count O-full as the P19-11 T12 test (recommend yes); Q2 core arms only (recommend core only); Q3 accept about 1,120 extra gate-label items (recommend yes); Q4 random calibration draws from sessions 1-16 (recommend yes).
  - D-37: Gaddy GPU front end (about 5 GPU h). Recommendation: decide after the CPU-only result.
  - Still waiting on the owner, unchanged: D-01 (release 0.2.0), D-02 (weights upload), D-15 (code signing).
- **Running jobs.** No detached download or GPU job. Active agent work: P19-09 step 2 (CPU).
- Dashboard totals: 609/826 countable tasks done, 50 externally blocked, 28 parked.

## Update 2026-12-11 10:30 PST (records: owner answers D-35, Gaddy download)

- **Repo head** `3f0f0a1b` (before this records pass). Commits since the last block: `1383da90` D-34 records; `dfce93cf` no-brain audit tool (P19-07); `3f0f0a1b` label-free self-teaching harm test (P19-08).
- **D-35 decided (owner, 2026-12-11: "do all recommended").** [Decision queue](wiki/questions/decision-queue.md#decided).
  - Parked (status `parked`, "Parked 2026-12-11 (D-35): weaker after landscape scan."; gaps stay open): P11-08 (gap 88, generic wrist sEMG decoder), P16-02 and P16-04 (emotion decoding and the closed loop that needs it), P16-12 (gap 228), P16-13 (gap 229, was externally blocked), P18-04 (own foundation model). EEG text decoding as the lead and implant vendor integrations have no open item (noted in the P19 table). Emotion: only the later literature review P16-01 stays, as a note. P18-11, P19-10, P11-06 and the E1 low-data items stay open.
  - Gaddy silent-speech download approved (P19-09, gap 527); started (see the job below).
  - P19-05 multi-person GPU run approved in principle. Next: pre-registration and critique; then the owner gives the final OK before the run.
  - P19-11 T12 confirmatory run waits for the P19-05 results.
  - D-26: keep the mean-only drift default (`spread=False`). D-27: route 2, a separate isolated CPU preparer runs the registered split writer under the stated read limits (recorded only; not run). D-28: FEP-0011 option A at Development stability. D-29: the paired character rate stays an opt-in SDK proposal. D-30: the 45 GPU-hour stable-head window is deferred. D-31: FEP-0012 deferred.
  - Still waiting on the owner, unchanged: D-01 (release 0.2.0), D-02 (weights upload), D-15 (code signing).
- **P19-08 result (`3f0f0a1b`), stays `in_progress`.** Registered label **U**: the gate refused 60.5% of the added harm (target 90%; 5 of 15 harmful cells); clean updates 60 / 60 accepted (gated -0.0052 PER); poison without the gate +0.0225 PER (non-vacuous). Next step: a new pre-registered gate with a tighter margin (for example 0.01) and a larger or pooled check set, plus a wrong-commit endpoint, on T15 sessions not used here.
- **P19-07 (`dfce93cf`), stays `in_progress`.** The no-brain audit tool is done (six conditions, LM-only share, retrieval, guard rates; tests; cold review passed). First run on `willett-hw`: all three pipelines pass. Done-when still needs the T15 pipeline run and a Gaussian-noise control inside the hallucination benchmark itself. Follow-up: an LLM-backed pipeline.
- **Closed job: Gaddy download** (finished 2026-12-11 10:34 PST; MD5 OK, SHA-256 recorded; nothing to check, stop or resume; the commands below are history only) (P19-09; Zenodo 4064409, `emg_data.tar.gz`, 3,919,507,637 bytes, CC BY 4.0, Zenodo MD5 `7f97d2182b896652999b1b2d0c69fd7b`). Detached Git Bash process (Windows PID in `<bci-data>\raw\gaddy-silent-speech.download.pid`); script `<bci-data>\scripts\gaddy-download.sh` (`curl -C -`, up to 50 attempts, then size + MD5 check, then SHA-256). About 1.3 MB/s at start (about 50 min).
  - Check: `tail -5 /d/bci-data/raw/gaddy-silent-speech.download.log; ls -l /d/bci-data/raw/gaddy-silent-speech/`. Done when the log shows `MD5 OK` and `DONE`; then copy the SHA-256 into the `gaddy-silent-speech` row of `references/README.md`.
  - Stop: `Stop-Process -Id (Get-Content D:\bci-data\raw\gaddy-silent-speech.download.pid)`, then stop any child `curl.exe` that still writes `emg_data.tar.gz` (`Get-Process curl`).
  - Resume: `Start-Process 'C:\Program Files\Git\bin\bash.exe' -ArgumentList '-c','"/d/bci-data/scripts/gaddy-download.sh >> /d/bci-data/raw/gaddy-silent-speech.download.log 2>&1"' -WindowStyle Hidden -PassThru` (write the new PID to the .pid file). The script continues from the partial file.
- **Active work.** Another agent works in `experiments/2026-12-11-per-person-input-layer/` (P19-06, CPU). No GPU job was started by this pass.
- Dashboard totals: 608/826 countable tasks done, 50 externally blocked, 28 parked.

## Update 2026-12-10 19:10 PST (records: landscape scan directions, D-34)

- **Repo head** `71c1fe86` (before this records pass). Commits since the last block: `38d9fc36` T12 failure analysis; `ca754f44` + `ce9c72a9` commit helper; `ebc4ae62` wiki ingest of the Universal Brain Model and Brain Perception Decoder papers (4 new wiki pages, 3 recorded contradictions); `71c1fe86` exploratory T12 fixes.
- **D-34 decided (owner, 2026-12-10).** Six directions from the landscape scan join the roadmap ([decision queue](wiki/questions/decision-queue.md#decided)). New items and gaps: P19-05 multi-person decoder and guard (523), P19-06 per-person input layer on the frozen T15 decoder (524, CPU), P19-07 no-brain audit tool (525, `in_progress`), P19-08 label-free self-teaching behind the gate (526, `in_progress`, next slot), P19-09 silent-speech EMG end to end (527), P19-10 frozen UBM front end, research only (528), P19-11 T12 confirmatory run (529), P12-09 guard for actions (530), P8-20 standards positioning (531), P18-11 cross-body design note (532). See [P19](wiki/questions/roadmap-standard.md#p19-depth-core-ability-added-2026-12-08-active-now).
- **Owner actions waiting.** GPU approval for P19-05 and P19-11 (after pre-registration and critique); the OK for the Gaddy download (3.92 GB, CC BY 4.0) for P19-09; review of the "candidates to park" table in P19 (EEG text decoding as the lead, our own foundation model, a generic wrist sEMG decoder against Meta, implant vendor integrations, emotion decoding under P16). Nothing is parked yet.
- **P19-01 progress.** Exploratory only: a per-person precision gate turns the T12 failure into safe abstention (0 commits); a score refit without frames_per_char cuts T12 ECE from 0.242 to 0.135; together still 0 T12 commits. Freeze list for the confirmatory run: [T12 analysis](wiki/questions/why-the-guard-failed-on-t12.md) section 9d.
- **Done.** P2-49 / gap 335 commit helper (`ca754f44`, `ce9c72a9`; two cold reviews; 31 tests). The orchestrator commits with `node tools/session/commit.js`.
- **Active work.** An agent builds the P19-07 no-brain audit tool (new files under `src/` or `tools/`; another agent's paths). No GPU job was started by this pass. The P3-11 collector soak status was not checked in this pass.
- Dashboard totals: 608/831 countable tasks done, 51 externally blocked, 22 parked. Checks: progress tests pass; links OK (1215); wording 0 internal ids.

## Update 2026-12-08 21:05 PST (records: depth phase)

- **D-33 decided (owner, 2026-12-08).** Depth of core ability is a priority now. One of the (up to 3) agent slots always works on a depth item; the other slots continue the roadmap. New breadth items are parked unless they block a release. Observation: the Dec 5-8 work was mostly breadth (SDK languages, platforms, device adapters, Spanish, installers); the core gap is cross-person reliability. [Decision queue](wiki/questions/decision-queue.md#decided).
- **New phase [P19 Depth: core ability](wiki/questions/roadmap-standard.md#p19-depth-core-ability-added-2026-12-08-active-now), active now.** P19-01 works on a new person (gap 519, `in_progress`: another agent runs the CPU analysis of why T12 failed); P19-02 reads more accurately (gap 520); P19-03 teaches itself (gap 521); P19-04 one real path end to end (gap 522). P18-10 stays the end-of-roadmap item before release.
- **22 breadth items parked** (new tracker status `parked`; not countable, never late, not in the engineering queue; nothing deleted): P2-05, P2-12, P2-70, P4-04, P12-04, P12-05, P13-04, P14-39, P14-40, P14-98, P14-99, P14-100, P15-30, P15-31, P15-32, P15-55, P17-08, P18-01, P18-02, P18-05, P18-06, P18-07.
- **AGENTS.md rule (depth lane).** Keep one agent slot on a P19 item at all times. Do not start parked items or add new breadth unless the owner asks or it blocks a release.
- **Tooling.** `tools/progress/build.js`, `engineering-queue.js`, `fragments.js` and the README accept and show the `parked` status. The progress tests pass locally. This is a small code change: give it to a reviewer.
- Dashboard totals: 607/894 tasks done, 51 externally blocked, 22 parked.

## Update 2026-12-08 20:30 PST (records: red-main decision)

- **D-32 decided (owner, 2026-12-08).** Red main CI is acceptable during roadmap work. The CI bugs are fixed at the end of the roadmap. [Decision queue](wiki/questions/decision-queue.md#decided).
- **New item [P18-10](wiki/questions/roadmap-standard.md#p18-10-make-main-ci-green-before-release) / gap 518: make main CI green before release.** Status todo, priority high for the end phase. Done when: every job in the tests workflow passes on main. It holds the known-failure list from the audit of run 48141648919 on 6d59c80f (causes A-G: FEP-0005 reject vectors 53 -> 56, trust-ready validate exit 1, `_StubResult` without `.event`, rust-msrv `f64::abs` under 1.81, fixed link, macOS conformance, flaky dwell-page port). About 100 CI runs queue because each main push has its own concurrency group (D-16 kept).
- **AGENTS.md rule.** Before closing an item, compare the failing jobs with the known-failure list. A failure that is not on the list is a new break: fix it or add it to the list. A done-when check that CI runs and that is red is recorded as verified locally.
- **Closed against red CI.** P2-35 (86 shared cases, TypeScript and Rust conformance jobs red) and P1-19 (CI failed on c3e7a1e) stay closed. Each has a note that the evidence was local.
- **Correction: the P5-26 publication hold is cleared.** 0ffedd44 includes its prospective registration (`experiments/learned-score-joint-replay/`). The 14:06 note "Publication is on hold ... The study remains unregistered" is stale.
- **P3-11 collector soak.** The soak now shows 27 source resumes and 27 client resumes (the 13:30 status showed 1 of each). Its evidence sits under %TEMP%. A temp cleanup could delete it. Copy or protect it before any cleanup.
- Dashboard totals are 607/839 countable tasks done and 51 externally blocked.

## Update 2026-12-08 19:21 PST | December 8 publication and pause

- Six product commits reached main. 5010076e covers SDK evidence checks, decision tracking, experimental gRPC replay and the browser WASM validator. 0ffedd44 covers benchmark provenance, registry lookup, replay checkpoints, the T12 preparer and the P5-26 prospective registration. 9b14b727 covers historical checkpoint writers. The onset cache remains frozen for P4-12.
- 6be996e3 completes P14-09 (recorded AAC replay), P14-76 (licensed typing demo) and P14-91 (installer signature verification). Desktop public-recording and three-OS evidence, hosted site verification and external AAC work remain open.
- 7b13a662 and ace13b8e complete P14-83, P14-84 and P14-85. All eleven quick starts have dispositions. The maturity check derives 70 states and identifies 266 manual states. The Collector example has a named passing test. Component levels are unchanged.
- P5-25 still needs independent attestation for both cohorts. P5-26 is registered and still needs eligible T15 inputs. Neither study reports a real replay result. P13-10 closes criterion 5 only. Hosted CI results are separate.
- Six additional countable items close. Dashboard totals are 607/838 done and 51 externally blocked. Work paused. The registered collector soak retains its import and CPU timing freeze. Its existing status, stop and resume procedures still apply.

## Update 2026-12-08 14:54 PST | Reviewed local product and maturity changes

- Repository tip cdf7901f. The new increments below passed independent local review and await publication. No additional countable item closes. The prior private P8-03 demonstration closure stands. Dashboard totals remain 601/838 done and 51 externally blocked.
- P14-09 R2 resolved both prior findings. The recorded B2T replay reached a real IDLE editor through the credentialed bridge. Grid evidence uses generated input. P14-76 reproduced COMMIT and OFFER from six licensed calibration inputs through the installed P300 demo. Both use example guards. Outside pilot and upstream contribution remain separate.
- P8-01 retained all 12 FEP status descriptions in the offline reference routes. P8-05 composed only the three completed commits from the existing example log. Browser playback, reset and static reading passed. Hosted delivery of these changes is pending.
- P17-01 passed its generated Windows file/LSL desktop session and keyboard focus checks. Public-recording and three-OS installer evidence are pending. P2-05 added a reviewed C# decision-tracker consumer on Windows x64 to the stream validators published in 71f83fd. P13-03 bound three output references to the generated scored files. Hosted submission and public delivery remain open.
- P14-83 assessed all eleven quick starts. Ten met the criterion and the pretrained guide failed its clean-cache load. The collector example and its named test also satisfy P14-85 locally. Both assessments await publication. The Arrow IPC/Parquet P3-03 change stays scratch-only pending the collector soak. Real-reader collision and orderly-shutdown checks passed.

## Update 2026-12-08 14:06 PST | Private three-device recording and replay publication holds

- **P8-03 closed.** The private demonstration met the recorded-demo criterion. The published replay entry fed recorded implant speech, wrist EMG and MEG decoder outputs through one Collector and one effective trust configuration. The ordinary typing page displayed three decisions. The saved action-only browser video reopened at 960 by 540 with playback beyond 4.5 seconds. The common example configuration has no fitted risk control. This demonstrates interoperability only. MEG data remain research-only and the capture remains private. Public distribution requires separate rights and approval.
- **P5-25 / gap 73.** 43c88bac registered the T15/T12 comparison and scorer. The T12 input preparer passed independent review on generated fixtures and remains unpublished under the publication hold. A privately prepared candidate still lacks independent score attestation. T15 also lacks an attested projection. Zero real trials have been scored. The online guarantee and safe WPM comparison remain open.
- **P5-26 / gap 74.** 3ee68a3 added the joint learned-score path. The prospective replay plan, scorer and generated checks passed independent review. Publication is on hold following automatic approval rejection. The study remains unregistered. *(Stale: the hold was cleared; 0ffedd44 includes the registration. See the 20:30 block.)* A real evaluation requires a published registration and eligible inputs. No real joint-bound outcome was measured.
- **P14-76 / gap 315.** The bundled P300 calibration replay passed independent local review of all seven files. The installed typing page showed a text-redacted commit and offer with CC BY 4.0 attribution. Both actions reproduced from the licensed calibration inputs. The sample illustrates a shared action category and its guard has no fitted EEG risk control. Publication remains pending.
- **P14-09 remains open.** The AAC replay review found two blockers. The standalone Collector WebSocket still needs access restricted to the intended bridge. The retained recorded-input screenshot came from a separate IDLE harness. The documented one-command path still needs recorded-input evidence in the receiving app. The generated replay passed its focused checks.
- Dashboard totals are 601/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 13:53 PST | Windows typing feedback destinations

- **P14-113 / gap 403 closed.** 0bd1a873 protects the final Windows feedback filename for both JSON Lines and SQLite. The writer checks a native handle before appending or opening the database. The CLI and typing page remind users to choose a private folder. Windows ACLs are not inspected.
- The independent Windows review verified ordered appends across two sessions and refusal of directory junctions for both formats. The focused suite passed 27 tests and skipped four. File-symlink creation required a privilege unavailable to the reviewer. The other three skips were POSIX-specific. Windows CI collects the tests on Python 3.12 and 3.13. Hosted execution remains unverified.
- Dashboard totals are 600/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 13:48 PST | Component assessments and admission for two registered comparisons

- **P14-82**. 45fc36e5 assesses all applicable RC and Stable criteria. Of 98 RC entries, 4 are met, 59 unmet and 35 unknown. Of 94 Stable entries, 0 are met, 61 unmet and 33 unknown. All 13 focused checks passed. The assessment completes gap 363. Component levels and external release gates remain as declared.
- **P4-12**. The registered KT-sEMG fit is queued for the next available local CPU timing slot after the collector epoch. Preflight matched the nine development fingerprints and verified registered file presence, the frozen detector and key-window weights. No held-out recording or key payload was opened. Fourteen generated checks passed. At actual slot release, recheck CPU availability, the 2 GiB peak working-set guard, the four-hour cumulative cap and prior stage state before fit. Held-out scoring requires a successful fit and its verified gate digest. F1, per-run precision and detected-versus-oracle CER remain open.
- **P5-25**. At the 43c88bac admission check neither real cohort qualified. Zero real trials were scored. T12 needs an authorized, independently attested text-free projection and digest for its 400 chronological trials. T15 needs the equivalent for its 701 validation-evaluation trials. Both require frozen decision, correctness, eligibility, fallback, count and timing bindings. Historical offline counts cannot establish the paired comparison. No real guarantee or safe WPM result is available.
- Dashboard totals are 599/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 13:38 PST | C cross-platform consumers and native OpenViBE replay

- **P2-73.** Run 48147086260 passed at 3d79dac. Windows job 147763873323 built and ran the static and shared CMake consumers with MinGW GCC. Linux job 147763872529 cross-built both examples for AArch64, checked their ELF machine and executed both under QEMU. Both target steps succeeded. This completes gap 479. [MinGW job](https://github.com/zhangzibo/fidetype/actions/runs/48147086260/job/147763873323) and [Linux ARM64 job](https://github.com/zhangzibo/fidetype/actions/runs/48147086260/job/147763872529).
- **P4-04.** 38a18d9 added process-separated BCI2000 UDP and OpenViBE LSL inputs. At 5ec3eed3 the native OpenViBE 3.5.0 headless player exported one generated 256 Hz Time signal through Send LSL. The receiver produced four ordered frames, one final hypothesis and a stream end in a Trust-ready file. BCI2000 has passed generated P3SpellerTask datagram replay. A native P3SpellerTask selection export remains unverified. The OpenViBE check covers neither the Designer acquisition GUI nor hardware.
- **P5-25 / gap 73.** 43c88bac publishes the prospective matched T15/T12 replay and scorer for offline and online thresholds on the same frozen learned score. Generated checks exercised the scorer. Admission of eligible private cohorts remains open, along with the measured online guarantee and safe WPM comparison.
- The separate P2-74 Linux Release step and P2-78 React matrix remain open. Dashboard totals are 598/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 13:31 PST | Maturity evidence map and Spanish vocabulary proposal

- **P14-68 / gap 304.** db519e56 links all 54 published checks to evidence or open work. The map accounts for 144 component-level Beta entries: 102 met, 29 unmet, 5 unknown and 8 not applicable. Eight components are Alpha and three are Development. This completes the mapping criterion. P14-82 separately owns the RC and Stable assessments. No component level changed.
- **P14-40 / gap 119.** 1c9faec preserved the English LM and trained a Spanish four-gram on 4,096 attributable Tatoeba sentences. c3bc40aa publishes draft FEP-0012 and candidate vectors for an ordered 37-class Spanish table and Unicode scalar validation. The Spanish runtime still emits an explicit vocabulary without a registered ID. Maintainer approval, registry adoption and normative Python, TypeScript and Rust conformance vectors remain open. D-31 records the decision options.
- **P3-11.** At 13:30 PST the registered status command reported 151 completed pairs in epoch 1. The original launcher was present with the recorded start time. One source resume and one client resume had been recorded. The 24-hour outcome and lifetime peak remain pending.
- Dashboard totals are 597/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 13:23 PST | Native installer and SDK closures, disk-backed MNE replay and two open evidence gates

- **P14-94**. Hosted Desktop packages run 47983497083 passed at 0af14b87 on Ubuntu 24.04 x64 and macOS 15 arm64. Each runner built and installed its native package, then exercised the installed typing page and demo using the bundled Python. The result covers native installation and both launchers. Signing and public distribution have separate gates.
- **P2-35**. 52402002 adds Rust HandledDecision.extent to the tracker and file consumer. TypeScript already exposed extent in 20d9b3ae. Both agree with Python on 86 shared cases. The Rust consumer distinguishes full and prefix commits, including redacted text. External Rust struct literals need the added field and exhaustive patterns need the field or '..'. The changelog records this source compatibility cost. Crate release and RC5 wire registration remain separate.
- **P4-03**. c1fb7ca4 adds disk-backed MNE Raw replay to the decoder and collector example. All 20 focused tests passed locally, including one licensed PhysioNet resting EEG file. All 9,760 sample times and 64 voltage channels matched the independent EDF reader within float32 tolerance. Two selected channels produced 244 frames and 61 hypotheses with a generated model. The dedicated workflow installs MNE and runs the hardware-free generated replay. Hosted execution is tracked separately. Hardware, typing accuracy and guard calibration were outside the check.
- **P4-25**. 49d3d7bb verifies 32 real third-party OCR CSV rows through the public reader. IDs, order, texts and numeric scores round-tripped with zero Trust-ready failures. All 32 texts had commas and newlines and 22 had literal quotes. The first 2,753 rows contained no leading or trailing ASCII space. A licensed external example with an actual edge space remains outstanding.
- **P15-62**. 3961e68d registered the stable-head comparison. 75a00f57 adds the reviewed real-data runner, state and tests, plus a disabled queue entry. Generated checks cover the runner and queue guard. The private source still needs admission and D-30 still requires the owner's compute allocation decision. Real training, H1 and H4 remain open.
- Dashboard totals are 596/838 countable tasks done and 51 externally blocked. Gaps 382 and 309 closed. Gaps 188 and 239 remain open. The registered collector soak continues under the operations block below.

## Update 2026-12-08 13:08 PST | Registered collector soak start, sensor presets, partial commits and decoder provenance

- **P3-11**. The registered 24-hour CPU soak started at 2026-12-08T13:05:26 PST on e95577e8. Estimated finish 2026-12-09T13:05:26 PST, plus startup and shutdown. Epoch 1 checkpoint confirmed 15 of 8,640 pairs. Start-up evidence only. The 17,280 expected decisions, zero losses/duplicates, RSS gates and p95 below 50 ms need terminal evidence.
- **P4-28**. The live adapter/preset chain records resolved processing metadata. Public calibration and replay checks cover the required sensor types: consumer and research EEG, wrist sEMG, MEG and intracortical features. The original five-of-six-preset study used eight public datasets; later HD-EMG checks measured common referencing, and ECoG/fNIRS excerpts checked chunked filter execution. e95577e8 completed the per-decoder declarations. All seven packaged cards specify raw external preprocessing and describe their native inputs and internal transforms. Fourteen normal CLI lookups and eight focused checks passed. Earlier cards with no declaration remain unknown. Independent clean-channel false-positive evidence is still outstanding under P4-46; that rate is a separate criterion.
- **P14-66**. Independent review confirmed the existing product behavior. The generated typing page showed three explicit partial entries in 12 decisions and typed only the two confirmed words of each three-word candidate. Live decisions, Python SDK results, TypeScript extent and the React display distinguish full and partial commits. Accept, correction and undo preserve confirmed text. P2-35 retains the separate Rust event-tracker parity requirement; D-18 retains the RC5 registration decision.
- **P6-12**. fe026e0d documents why training overlap cannot be mapped for eight published-decoder comparison entries. The public block catalogue and per-trial predictions omit the training/validation trial membership and decoder state for each online fit. The manifest producer records the upstream provenance limitation. The documentation alternative satisfies gap 175. Training disjointness remains unverified.
- Gaps 303, 246 and 175 closed. Gap 114 remains open. Dashboard totals are 593/838 countable tasks done and 51 externally blocked.

**Collector operations.** The run has a private launch record in `$env:TEMP/fidetype-p3-11-active.json` and evidence in `$env:TEMP/fidetype-collector-soak-registered-057ff9fc-2a7c-47c2-9a69-48fc85e96aa6/run`. At admission the Windows process tree was launcher 26592, controller 46048, collector 46508. Check creation time and the registration revision before relying on a PID. The previous short run's p95 was 294.459 ms; the day-long verdict is pending. Reserve the local timing slot. Leave the collector and its imports undisturbed.

From the repository root in PowerShell:

```powershell
$r = Get-Content -Raw -LiteralPath (Join-Path $env:TEMP 'fidetype-p3-11-active.json') | ConvertFrom-Json
$py = '.venv/Scripts/python.exe'
$soak = 'experiments/2026-12-07-collector-soak/soak.py'
& $py -IB $soak status $r.root
```

An operator can request an orderly stop with `& $py -IB $soak pause $r.root`. It takes effect at the next pair boundary. For diagnostic resume, use the exact recorded revision in a checkout with the reviewed dependencies, set HIP_VISIBLE_DEVICES and CUDA_VISIBLE_DEVICES to -1 and OMP_NUM_THREADS, OPENBLAS_NUM_THREADS and MKL_NUM_THREADS to 1, then run `& $py -IB $soak resume $r.root` with private log redirection. Resume starts another epoch and cannot earn an uninterrupted pass. Retain all epochs, including any failed one. The launch record names the detached stdout and stderr logs.

## Update 2026-12-08 12:55 PST | Matched EEG preprocessing, fit timings, local patch bundle and Windows build pin

- **P4-30**. 7baefb57 reports the registered 81e9aa6b comparison after nominal-clock amendment 45462c4b. Each arm fitted 13 private decoders with cards declaring its preprocessing. Mean paired held-out accuracy changed by -3.30 percentage points with the EEG research preset. Native had 61/91 correct and the preset 58/91; one person improved, eight tied and four worsened. Run 05 supplied held-out calibration items. The original feedback Test partition remained reserved. Independent review matched the registered endpoints to the aggregate.
- **P4-28**. 7baefb57 supplied real matched EEG preprocessing evidence for the P300 reference decoder. The 26 private fitted cards declare raw or eeg-research for those models. Remaining pretrained decoder declarations are separate work, assigned to Chandra. The prior unit-boundary and five-of-six preset validation evidence stands. Independently labelled HD-EMG clean-channel false-positive rates remain unavailable.
- **P2-62**. 39456604 added per-window and median seconds per training step to replay and commit-guard fit outputs. Nine independently reviewed generated CPU tests covered completed and paused fits, separate fallback attempts, cache reuse and checkpoint recovery. Historical output remained readable. No GPU throughput was measured.
- **P2-52**. The external post-E2 APPLY now names the rebased devices patch. On baseline 9a6b660, all five original-baseline prechecks, five consecutive application checks and five scratch applications passed in RUNBOOK order. Reverse application restored eight base blobs, and a second forward pass reproduced the combined tree. The external documents and patches are identified by SHA-256 in the December 8 log. The deliverable is the local bundle. Reconstructed sources stayed outside the checkout.
- **P14-90**. 84a214d6 pinned the Windows installer build's pip 26.3 wheel and verifies its recorded version and SHA-256 in the install test. An independent disposable Windows PowerShell 5.1/CPython 3.12.16 fixture exercised installation from an offline cache, a missing or corrupt wheel and a stale marker. Full hosted installer execution is separate.
- **P15-62**. 3961e68d registered the stable-head comparison and provided a generated CPU smoke. The smoke exercised the attempt and training rules and supplies no real training result. H1 and H4 remain open. The real-data wrapper, bound inputs, admission checks and decision on the proposed 45 GPU-hour limit remain outstanding (D-30).
- Gaps 338, 444, 372 and 377 closed. Gaps 303 and 239 remain open. Dashboard totals are 590/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 12:45 PST | P300 shuffle explanation and EEG preset admission

- **P4-52**. 3eb9dd26 published the paired comparison registered at 794d559b. On the same 468 calibration characters, the two-sequence guard fit passed all ten shuffle seeds with either input. The three-sequence fit passed seven seeds with two-sequence input and none with three. Changing the fit alone therefore crossed the nine-seed gate. Adding the third shuffled sequence raised candidate commits at both fixed fits. Both historical diagonal summaries reproduced. Independent review passed on the aggregate and generated checks. The production rule stayed fixed.
- **P4-30**. The registered EEG comparison (81e9aa6b) stopped on its first calibration fit input before producing any model or score. The manifest digest and 32 microvolt channels matched. The EDF duration field gave a quotient slightly above the nominal 256 Hz, while admission required exact equality. A prospective duration-precision amendment and generated fixtures need independent review and publication before fitting again. The feedback Test partition remains reserved.
- Gap 493 closed. Gap 338 remains open. Dashboard totals are 586/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 12:38 PST | Account-local typing profiles and SDK versioning links

- **P14-74**. 82c45730 binds a selected typing profile to the current OS account and scopes its replay streams and saved feedback. Eight paired launch checks in four fresh Windows processes kept each synthetic profile's text, actions and feedback separate. The revised denial path returned HTTP 403. Tests used disposable account directories. Native cross-login ACL enforcement and Unix execution remain unverified.
- **P14-87**. 99c40527 added a Versions and deprecation link to both the Rust and TypeScript SDK guides. Each targets the existing docs/versioning.md on main.
- Gaps 313 and 368 closed. Dashboard totals are 585/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 12:33 PST | Trust-test shard balance and F3 stage recovery

- **P2-27**. 2693837c adds fresh-process pause and resume tests for the F3 stage-1 selection fit and stage-2 deranged fit. Both restored the real trainer and AdamW state after update two and matched the uninterrupted four-update control on generated trials. This extends F3 arm I (bfdf4fc9) and the holdout test (cf9a1d0b). Standalone M4-13 and remaining uncovered stop/resume paths keep gap 284 open.
- **P2-61**. c91b282a split the slow trust-user tests across four files. Independent collection retained all 25 cases once in each two-, three- and four-way configuration. Maximum estimated file shares on Linux, macOS and Windows were 16.45%, 24.67% and 32.89%, below the stated 40% limit. Estimates use the recorded single-thread Windows timings and the CI shard weights. Hosted wall times remain unmeasured.
- Gap 416 closed. Gap 284 remains open. Dashboard totals are 583/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 12:29 PST | F3 resume coverage and the registered P300 calibration comparison

- **P2-27**. bfdf4fc9 adds fresh-process coverage for F3 arm I. Separate generated CPU control, pause and resume processes reached the selection boundary after four updates on two trials. The real trainer restored from step 1 and matched final model tensors and AdamW state. The holdout runner and template shipped at cf9a1d0b. F3 stage-1 and stage-2 training and standalone M4-13 remain outside this coverage.
- **P4-52**. 794d559b registered the paired two- versus three-sequence P300 shuffle diagnostic. Independent pre-outcome review passed. The protocol fixes 65 Study A calibration runs, 468 character selections, ten paired shuffles and the original limit of 23 commits. Only pooled calibration measurements enter the comparison. The explanation and results review remain open.
- Both gaps remain open. Dashboard totals are 582/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 12:21 PST | Windows uninstall, macOS memory admission and fresh-process holdout resume

- **P14-93**. 0e07ffbd Uninstall removes the empty user PATH value when the last remaining entry belongs to setup. Originally empty values, manual entries and later additions are preserved. Independent comparison ran 11 cases on each revision in a compiled disposable fixture. Hosted installer verification is separate.
- **P2-41**. a4d42119 The macOS queue guard estimates available RAM from free and inactive pages and refuses admission when the reading is unavailable. Independent review passed 17 focused Windows-hosted generated CPU tests, including dry-run admission at the floors and refusal below them. Native macOS execution remains unverified.
- **P2-27**. cf9a1d0b The holdout test starts separate interpreters for the uninterrupted control, pause and resume. The normal trainer restores generated model and optimizer state from disk and matches the control checkpoint and metric steps. The experiments README and runner template specify this test. Other runners with stop/resume still need coverage; Bohr is working on the next runner.
- Gaps 381 and 327 closed. Gap 284 remains open. Dashboard totals are 582/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 12:15 PST | Leaderboard names and raw model descriptions

- **P8-10**. 7a8b74d6 supplied plain decoder and policy names on the leaderboard, track pages and offline benchmark hub. Across ten tracks, 53 of 57 label pairs changed. Independent comparison preserved every other ordered board field, including ranks, IDs, measurements, intervals, controls and links. The normal leaderboard freshness check and offline rendering passed.
- **P8-13**. e5fe62c6 revised the raw pretrained manifest descriptions and the normal decoder information output. The source lookup keys for the fitted logistic no-signal gate and tuned beam settings remain available separately from the prose. Independent review verified unchanged typed numeric values, file digests, model and configuration identities and default and language-model guard IDs. A regression detects internal labels in descriptive text.
- Gaps 258 and 458 closed. Dashboard totals are 580/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 12:07 PST | Windows console launchers, AAC bridge status and the proposed character rate

- **P14-96**. 81253fcd replaced three batch launchers with native Windows console programs. The normal builder and disposable console tests verified arguments, streams, child status and cleanup after Ctrl+C, followed by a usable prompt. Full hosted installer and upgrade verification is separate.
- **P14-115**. 2e0de488 added the AAC bridge to the README status table at Development and bound its row to the maturity registry. The existing README-to-registry test passes.
- **P14-39**. 16000d3e published the proposed paired-exact-cpm/0.1 API. The generated Mandarin comparison yielded 20 and 30 characters/min with BCI and the matched ordinary input method. Both rates include the full session and credit only exactly delivered prompts. 8530d9f2 rejected the trailing-linefeed case at the common Python tag validator. The valid script and region tags retained their spelling and rates. D-29 remains open for benchmark adoption.
- Gaps 384 and 406 closed. Dashboard totals are 578/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 12:00 PST | SDK compatibility checks, offline site links and language rates

- **P2-73**. 3d79dac added Windows MinGW GCC and Linux ARM64/QEMU CI for both static and shared CMake consumers. Local Windows GNU ABI examples passed using Zig Clang. Run 48147086260 was queued at the check. Closure requires successful execution on both configured targets.
- **P2-74**. b2815df added the Linux Release install and consumer examples step inside c-api-cmake (ubuntu-latest, Debug). That job in run 48134864413 was queued at the check. Close after this exact hosted step passes.
- **P2-78**. 35ec498d updated the React SDK peer range to ^18.0.0 || ^19.0.0, tests the paired React/DOM 18.3.1 and 19.2.4 installations, and removed three browser shims. Each local test run passed all 40 cases. The tests workflow at this commit, run 48147643863, was queued at the check. Both hosted React matrix executions must pass.
- **P8-11**. e98c54fb added fidetype.commits and fidetype.typing_ui to the SDK guide and API reference. Generated inputs exercised an authorized prefix, an offer and its explicit choice through the documented interfaces.
- **P14-39**. The proposed paired-exact-cpm/0.1 reports NFC Unicode scalar values per minute on exactly completed prompts. Both conditions include the full elapsed session. The generated Mandarin example yielded 20 CPM with BCI and 30 CPM with the matched ordinary input method, or 4 and 6 five-character units/min. The new opt-in code passed independent review. Adoption is open under D-29.
- **Offline site**. 07270238 included the engineering queue in the offline site. A clean build generated 129 files and checked local links successfully. Hosted deployment remains separate.
- Gap 316 closed. Dashboard totals are 576/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 11:51 PST | Benchmark guarantee and control reporting

- **P13-02**. 94f34a7 completed guarantee reporting on the normal score command, offline benchmark hub and track pages. Independent review matched the 36 v0.2 hub rows to their cards and preserved 57 leaderboard entries. Each row reports the declared bound, calibration scope and count, measured marginal wrong-commit interval and control status or missing evidence. These displays do not verify calibration membership or confer certification. A missing progress/engineering-queue.html link still affects the whole-site build.
- P13-02 closed. Dashboard totals are 575/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 11:50 PST | Protocol field tables and cross-toolchain C consumers

- **P1-20**. 4c478d9 and e1efd33 completed the typed field tables and standalone checks for RC4 sections 4.1, 4.4, 4.7/4.7.2, 5.2, 5.4, 7.3.3-5, 7.4.3-5, 8.2.5-7, 8.3.3-4 and 8.3.8. The checker covered 25 messages and 19 enumerations. It rejected generated changes to ref_unit and ws_ack.seq. Independent clock checks confirmed the documented t_source values in source and LSL event clocks under receiver and sender correction. The tables describe producer fields and existing receiver obligations. This editorial change introduces no new conformance level.
- **P2-73**. The Windows MinGW and Linux ARM64 CMake consumer workflow is under independent review. Both static and shared examples passed a local Windows GNU ABI smoke using Zig Clang. The criterion requires hosted MinGW GCC and cross-build execution.
- Gap 320 closed. Dashboard totals are 574/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 11:41 PST | Checkpoint publication, SDK snapshots and startup normalization

- **P2-24**. 195fe6a adds logged bounded replacement retries to publication of the CG2 LATEST checkpoint pointer. Three native Windows CPU checks covered a held target, interruption, restoration and budget accounting. CG2 still publishes its fitted harm model, marker and terminal artifacts with direct os.replace calls. The onset tuning-feature cache also uses a direct replacement. Gap 281 remains open for new-run save helpers.
- **P14-88**. d1eca30 added committed Python signatures and TypeScript and Rust export inventories. The required rust-parity CI job compares each SDK with its snapshot and requires a new note in the affected package changelog on change. All three matched locally and ten focused tests passed independent review. Hosted tests run 48144450346 was queued at the records check. Reviewers still judge deprecation and the content of each note.
- **P4-45**. 96ab9dc completed the comparison registered at 3656b2d. Across two EEG and eight EMG recordings, the one-second start with doubled gains was the only cell to reduce both median paired departures in both intervals on both datasets. The production one-second start and original gains remain in use. This six-second diagnostic warrants separate replication. The original Toronto archive verified the eight-recording roster, and the public signal-processing guide cites the results.
- Gaps 369 and 430 closed. Dashboard totals are 573/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 11:26 PST | Local correction proposal and robust-normalization work

- **P1-22**. 6d59c80 publishes draft FEP-0011 for explicit-grant local correction of a delivered full final text commit. D-28 asks the owner to accept it at Development stability or reject the shared convention. Existing RC4 INT-F2 and decision formats remain in force. Draft publication does not resolve gap 398.
- **P4-45**. The two-dataset CPU sensitivity check is in progress. Compare the start window and quartile gains on fixed slices and publish aggregate preprocessing diagnostics.
- Dashboard totals remain 571/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 11:24 PST | Legacy feedback joins and Windows installer verification

- **P14-118**. f8ae48e documents the 2026-12-08 decision to exclude broken legacy references from score-based recalibration. An old internal u1 absent from the saved stream has no record hash. In the generated CLI check two hypotheses shared text but had different scores. The broken reference yielded weak_key without a stream ID and no_match with one. A valid stream/ID/hash joined the second hypothesis exactly. A decision-only record with no scores yielded no_nbest. Existing joins for valid older keys remain available.
- **P14-92**. 610774a passed the production Windows installer gate. Hosted installer run 48140335839, job 147739898031, passed both the silent install/smoke/uninstall step and the user PATH edge-case step. The latter exercises deselection and reselection on reinstall, exact PATH ownership and uninstall on a disposable runner. Earlier Inno fixtures used an in-memory registry. Legacy entries without ownership evidence still require manual removal. [Hosted Windows job](https://github.com/zhangzibo/fidetype/actions/runs/48140335839/job/147739898031)
- Gaps 418 and 380 closed. Dashboard totals are 571/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 11:19 PST | Decoder cards, Windows PATH, supervisor saves and RC4 field checks

- **P8-14**. bac9c07 removes internal research codes from the printed descriptions of all seven packaged decoder cards. The public decoders info command matched card() for each model. The public lookup names, guard IDs, filenames, raw JSON and 671 ordered numeric tokens were preserved. Seven packaged-card regression cases passed. Manifest source text remains a separate task.
- **P14-92**. 610774a restores the setup-owned PATH state when the task is deselected on reinstall and preserves manual entries. A legacy entry without ownership evidence is left in place with manual removal documented. The production installer compiled. Five independent native Inno fixture cases passed with an in-memory registry. The ordinary Windows setup/reinstall/uninstall test on a disposable hosted runner remains open; installer run 48140335839 was queued at the check.
- **P2-24**. 3658bbb adds logged replacement retries for the GPU supervisor receipts. Native Windows reader contention tests kept the watchdog active across foreground and detached PID publication. A low-resource pause preceded telemetry and the exit receipt survived. No real job ran. Coverage across new-run save helpers remains open; the commit-guard LATEST pointer still uses a single os.replace.
- **P1-20**. 4c478d9 adds typed field tables for RC4 sections 4.1, 4.4, 4.7/4.7.2, 5.2, 7.3.3-5, 7.4.3-5 and 8.2.6. CI caught a generated ref_unit type change that the standalone checker missed. Extend its section mappings and resolve the remaining 5.4/8.2/8.3 transport fields. Keep producer provenance distinct from optional receiver handling; any new receiver requirement needs a normative decision.
- Gap 464 closed and gap 380 remains open. Dashboard totals are 569/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 11:12 PST | Device units, benchmark truth, browser evidence and audit timing

- **P4-28**. 7758334 makes the live preset refuse mixed physical/counts units and partially labelled physical channels before writing output. Eleven independent generated EDF replays confirmed correct V/mV scaling, refusal with an incompatible override, and all-blank/counts-only compatibility. The live CLI and stream metadata already shipped. Earlier public data tested five of six original presets on eight datasets. HD-EMG common-reference studies do not supply independently labelled clean-channel false-positive rates. The registered matched preprocessing/decoder study is still open under P4-30. Decoder cards may still identify legacy training preprocessing as unknown. This generated boundary check supplies no new field or decoder outcome.
- **P13-34**. d8c51bc removes the environment truth-ref read from the benchmark CI fetch. Both workflow routes use main. Direct Python callers can still select an explicit ref. All 179 benchmark checks passed, including the unchanged hygiene test on retry. Independent dummy-transport checks confirmed both routes without accessing the live store.
- **P2-47**. 0f5aec2 ran the public TypeScript SDK in headless Chromium. Hosted job 147716748114 in run 48133801896 passed the fetched-stream and rejected-frame checks. 18683c9 cites the job in the maturity JSON. This satisfies the browser item. The SDK remains Alpha: beta.security and beta.outside-use are unmet and beta.docs is unknown.
- **P14-130**. 0c940d6 reports uncertain-link shares for all attached and committed checks. The opt-in Python session API uses a trusted common monotonic acquisition clock. On three generated cutoff cases uncertainty fell from two to one versus the prior session. With an unknown-clock late first decision the conservative corrected upper bound remained 0.04069645. The registered criterion requires a reported share, a reduction and a bound regression; the shared-clock path meets it. No built-in source opts in and no field-wide reduction was observed.
- Closed gaps 471, 333 and 439. Gap 303 remains open. Dashboard totals are 568/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 10:59 PST | Adapter frame clocks and LSL feedback attribution

- **P4-26**. 4aa8535 completes the device matrix for all 24 implemented adapters after the sender and receiver paths landed in 16ae5e0 and 3ee68a3. With check_frame_times enabled, Collector passes one timestamp per logit row to the trust guard. Generated file, WebSocket and LSL replays flagged reversed, reordered and duplicate frames and preserved decisions on valid segments. Raw sample clocks and n-best hypotheses have no per-logit clock at the live guard. Derived grids cannot detect earlier acquisition faults. Physical hardware was outside this check.
- **P14-127**. 77a079c marks both manual and scheduled accept-check links uncertain for replayable LSL inputs. The independent replay preserved decisions in prompted and unprompted runs. Gap 436 explicitly permits uncertainty. Positive live/replay identification and hardware testing remain unverified.
- **P2-24**. f1235e0 extends logged Windows replacement retries to onset-study state and final results. The generated held-target and interrupted-selection checks passed. P2-24 stays open. The GPU supervisor still publishes its watchdog, state and exit JSON through one-shot os.replace; check remaining new-run helpers.
- **P15-48**. D-27 is open. Supply the precomputed private rule-5 split and source-bound tune references, or authorize a separate isolated preparer with the listed inputs and outputs. Keep mixed labels unopened pending resolution. Give the smoke operator no validation or calibration feedback.
- Closed gaps 192 and 436. Dashboard totals are 565/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 10:53 PST | Paired null replay, Windows JSON saves and Linux Release CI

- **P6-17**. 58af516 adds paired false-activation replay. Across four generated sessions (24 windows, 48 seconds), top-1 committed 14 times and the guard zero. The earlier 120-trial speech replay measured policy and delivery overhead. Real annotated null exposure and end-to-end latency with matched intervals on public data remain open.
- **P2-24**. ad7b65d extends the Windows retry used for the 8b49c6b trainer checkpoints to the shared holdout JSON writer. A held target released during backoff produced the original bytes and digest. Timeout preserved the prior target. Other new-run saves still need coverage, including the onset-gate runner and GPU supervisor in this published revision.
- **P2-74**. b2815df adds a Linux Release build, install and relocated CMake consumer after Linux Debug. Independent source review passed. Hosted tests run 48134864413 was queued at this check. Closure requires the Ubuntu c-api-cmake Release step to pass.
- The three gaps remain open. Dashboard totals are 563/838 countable tasks done and 51 externally blocked.
- P15-48 admission found the pinned reference checkpoint. The private split.json and source-bound tune-labels.json were absent at admission. The normal CPU validator refused before decode. Supply the trusted pair or assign an isolated preparer with explicit authority to parse the mixed source. The protocol registers the split procedure but assigns no operator that access. The smoke worker remains tune-only. [Registered split and smoke order](experiments/2026-11-23-t15-calibration-holdout/plan.md#order-and-outputs), [rule 5](experiments/2026-11-23-t15-calibration-holdout/amendment-1.md#the-change), [local admission](experiments/2026-11-23-t15-calibration-holdout/amendment-2.md).

## Update 2026-12-08 10:45 PST | Portable MEG paths, Windows saves and browser SDK test

- **P8-12** (`c9ca0d5`). Five MEG commands resolve their data roots from the environment or home directory and honor explicit overrides. The tracked-path check catches new home paths and checks distributed files. Historical matches outside those packages still require per-file classification and cleanup. A match count alone cannot establish full coverage. Preserve archived result values.
- **P2-24** (`8b49c6b`). The P15-48 trainer now uses logged replacement retries for latest.pt and best.pt. A generated Windows resume test held and released both targets. The active holdout JSON helper still replaces its target once for split, fit, archive, draw and summary files. Cover held receipt targets and verify the remaining save helpers for new runs.
- **P2-47** (`0f5aec2`). The public TypeScript SDK passed a local headless-browser test for a fetched generated stream and typed rejection of a frame before its header. The dedicated CI workflow and maturity entry landed. Confirm a passing hosted browser job and cite its run in the maturity evidence before closure.
- All three tasks and gaps 457, 281 and 333 remain open. Dashboard totals are 563/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 10:39 PST | Registered drift comparison passed

- P5-12 and gap 19 closed on `a18a82c` under plan `985037a` and runner `64455a6`. Positive registered result on generated scalar scores (a18a82c). The fixed 90/10 split passed all nine gates across 2,800 paired replicates. Null alarms were 10/1,000 and 36/1,000 at levels 0.01 and 0.05 (limits 19 and 70). Widening produced 196/200 post-change detections and four early alarms. At -0.25 SD the split gained one detection over the mean baseline (126 vs 125/200); both had 126/200 under historical early credit. At -0.5 and -1.0 SD, primary median delays were 115.5 vs 110 and 46.5 vs 46 items; historical medians were 115 vs 110 and 46 vs 46. All four delay ratios met the 1.25 limit. Participant and field performance remain unmeasured. The default is spread=False. D-26 leaves adoption to the owner. [Results](experiments/spread-aware-drift/results.md)
- Dashboard: 563/838 countable tasks done, 51 externally blocked. P15-63 remains open.

## Update 2026-12-08 10:32 PST | Registered drift comparison and paired signal scorer

- **P5-12**. The registered CPU comparison started on 64455a6 under plan 985037a. Its six cells test the paired sensitivity, delay and false-alarm criteria. The reviewed runner consumed the full streams in a generated smoke check. Await the aggregate and independent review before recording a verdict or considering a default change.
- **P15-63**. The scorer in f5cb34a computes paired counts, bounds and commit transitions at noise levels 0.05 and 0.10 for already aligned flags from one system. Generated fixtures passed. Verify split order, historical signal digests and real-track flags before scoring eligible systems and issuing the cards registered in 1bd42fa.
- **Scheduler recovery**. 6cf6d6c preserves pending tickets and consent during a temporary owner usage limit. A scheduled tick stays held until an active, anchored foreground owner renews. The independent fake-transport review covered an automatic turn without a user message and a spent claim.
- Both studies remain in progress. The dashboard shows 562/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 10:26 PST | Spec field tables and Control.id conformance

- P1-19 / gap 319 closed on `c3e7a1e`. The documentation check catches planted field type and requiredness mismatches. Missing tables and columns remain under P1-20 / gap 320.
- P1-23 / gap 408 closed on `7131e38`. All three SDKs accepted repeated and absent control IDs and rejected numeric IDs. Each passed 56/56 vectors on the affected profile.
- Dashboard: 562/838 countable tasks done, 51 externally blocked.

## Update 2026-12-08 10:20 PST | External watchdog and two registered comparisons

- **P2-37** (`a4f3506`). The documented Windows attach command applies the queue watchdog disk and consecutive low-RAM rules to an identified external process. The reviewed generated CPU worker honored the pause marker. Unsupported hosts refuse attachment.
- **P5-12** (`985037a`). The reviewed plan fixes the false-alarm budget, paired streams, sensitivity and delay gates. Implementation and the generated CPU comparison require separate authorization. All outcomes and the default-change decision remain open.
- **P15-63** (`1bd42fa`). The reviewed signal protocol adds noise levels 0.05 and 0.10. Validate the runner on generated inputs, then verify split order, historical signal digests and real-track flags before scoring eligible systems. New versioned cards and their outcomes remain open.
- P2-37 and gap 323 closed. Gaps 19 and 244 remain open. The dashboard records 560/838 countable tasks done and 51 externally blocked.

## Update 2026-12-08 00:43 PST | Collector and CSV adapter

The collector can limit provisional display updates (`61f277c`). The public CSV adapter passed configurable-column and quoting checks on generated input (`3f3e845`). An independent third-party CSV remains open. The next CPU assignments are P1-19 (message-specific spec checks) and P2-37 (GPU use outside the queue).

## Update 2026-12-08 00:37 PST | Plan B checkpoint comparison complete

- P2-67 and gap 468 closed on `e28c154`. [Plan B CPU checkpoint resume](https://github.com/zhangzibo/fidetype/actions/runs/48020023611) passed on `7050b75`. On the generated GPU fixture, both uninterrupted controls and the resumed run reached update 4 with zero maximum absolute difference.
- GPU queue job `p2-67-plan-b-resume-01` started at 00:30:09 PST and ended at 00:30:42 PST on December 8. Attempt 1 exited 0. All five queue entries are done. The queue reports idle, with no current job to stop or resume and no next job to start.
- Tracker: 559/838 countable tasks done, 51 externally blocked. The queue author owns the dashboard rebuild.

## Update 2026-12-08 00:31 PST | Public replay quickstart complete

- **P8-02**. `7be21ee` shipped calibrated replay and `6e35277` completed the adapter examples. A fresh newcomer review checked all 24 implemented adapter routes and the three SDK commands. Independent replay on licensed public recordings reproduced 288 commits and 180 withholds across 468 test characters, with 2 wrong commits. Python and C agreed on the displayed scores and actions. TypeScript consumed the Python decision log.
- Tracker: 558/838 countable tasks done, 51 externally blocked. Dashboard regeneration is assigned separately.

