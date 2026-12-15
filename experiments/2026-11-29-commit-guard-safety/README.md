# Commit-guard follow-up of E2

**PowerShell paths**

Set `$BciData` to the data folder used by the runner. This setting only affects the examples in this guide.

```powershell
$BciData = Join-Path $HOME 'bci-data'
$Scratch = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
```

**Status: pre-registered (user-approved 2026-11-29), amended 2026-11-29 ([amendment-1.md](amendment-1.md); training labels decided 2026-12-03, D-07) and 2026-12-03 ([amendment-2.md](amendment-2.md), approved; review fixes 2026-12-03 applied, run switches set), not run.** The runner is built and CPU-tested. Nothing here has run on the GPU. Nothing here changes the running E2 (P15-49).

E2 commits 0 of 4,495 phase-C items in every finished run, so its wrong-commit bound holds without content. [plan.md](plan.md) designs a follow-up whose guard commits often enough that the bound can fail, and pre-registers how we test it.

## The design in short
- **Commit unit:** the longest confident word prefix of the top-1 text (P5-24), not the whole sentence. This lowers the base error mu and moves the feasibility frontier ([Kotte 2026](https://arxiv.org/abs/2606.29054)) away.
- **Score:** the P5-24 learned monotone prefix score, fitted once on S0-S7 val + S8, frozen.
- **Fix of the E2 score path:** the loop gets the real score of every item (E2 gives -inf unless the start guard already commits).
- **Session threshold:** prefix LTT on the session's own 45-item check block (the per-session statement of E2 unchanged). Amendment 1: the check items are prompted copy-typing items, so their truth is always known; the guarantee is then calibrated on prompted sentences, and the gap to free use is measured on phase C. ACI on the observed prefix loss with the noticing-adjusted target alpha x q_lower.
- **Target:** >= 450 commits per FB-U1 run (10 % of phase C), so a guard twice as bad as allowed would fail. Safety rule: the true wrong-commit rate, CP95 upper <= 0.05, in every U1 run of F, FB and SH.
- **Runs:** 10 (F, FB, SH with U1; F, FB with U2; seeds 0, 1). About 21-23 h GPU, cap 30 h, futility stop after the first two runs.

## Files
| file | what it is |
|---|---|
| `plan.md` | the pre-registration (user-approved 2026-11-29, commit 304debf) |
| `amendment-1.md` | amendment 1 (2026-11-29, before any GPU run): prompted check block; the pessimistic rule as a secondary shadow |
| `amendment-2.md` | amendment 2 (2026-12-03, approved by the user): E2 safety gaps 441-443 (update gate on check-block PER vs min(champion, frozen base), report mode on SH; pre-replay commit check with a simulated live rule; offer control on the record). Section 6: review fixes 2026-12-03. Run switches set in `config.json` |
| `config.json` | the run configuration of `cg.py`; all other values come read only from the E2 `config.json` |
| `cg.py` | the runner: `PrefixGuardedLoop`, `PrefixGuardUpdater` (the fixed score path), `PrefixFeedbackUser`, the session loop, the shadows, the gates and stop rules, the outcome |
| `launch.py` | starts `cg.py all` detached (no window, Normal priority), as the E2 launcher does |
| `test_cg.py` | CPU tests of the runner with tiny synthetic data (no T15 data, no E2 output, no GPU) |
| `sim_commit_rate.py` | CPU-only **synthetic** simulation of the candidate rules (design aid, not evidence; reads no recording and no E2 output) |
| `test_sim_commit_rate.py` | CPU tests of the simulation |

`cg.py` imports E2 (`e2.py`) and `fidetype.trust` and changes neither. Outputs go to `$BciData/derived/p15-cg/`. The item records hold texts, so they stay there. `results/results.json` gets aggregates only.

## Commands (PowerShell, repo root)
CPU tests and the simulation (CPU only):
```powershell
$env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"; $env:OMP_NUM_THREADS="1"
C:\venvs\fidetype-rocm\Scripts\python.exe -I -m pytest -q -p no:cacheprovider experiments\2026-11-29-commit-guard-safety
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-commit-guard-safety\sim_commit_rate.py
```
The tests take about 1-2 min on one core. The simulation also takes about 1-2 min.

Gate status (it prints the reason; exit 0 = the replay may start, 4 = waiting):
```powershell
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-commit-guard-safety\cg.py check
```

CPU dry run (plan.md section 12, step 2). Run it only after E2 wrote `DONE`. It writes to scratch folders only. It is not a result:
```powershell
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-commit-guard-safety\cg.py dry --out "$Scratch\cg-dry" --e2-out "$Scratch\cg-dry-e2" --dry-ckpt "$BciData\derived\p15-49\base\final.pt"
```

GPU run (one GPU job at a time; normally the GPU queue starts it: `tools/gpu_queue/queue.json`, id `p15-cg-commit-guard`):
```powershell
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-commit-guard-safety\launch.py
```
- Check: `Get-Content "$BciData\derived\p15-cg\run.log" -Tail 5`, or `python tools/gpu_queue/pause.py status --job cg`.
- Pause: `python tools/gpu_queue/pause.py pause --job cg`. It writes the `pause` file. The job stops at the next safe point (exit 3).
- Resume: `python tools/gpu_queue/pause.py resume --job cg` (or remove the `pause` file and run `launch.py` again). The job resumes from the checkpoint after the last finished session.

Exit codes of `cg.py`: 0 done (or the 30 h cap), 2 refused, 3 paused, 4 waiting at the gate (E2 has no `DONE` yet, or the runner is not committed and pushed), 5 data stop (futility stop, or the E2 replica fault). The launcher also gives 4 while E2 has no `DONE`.

## How the runner follows the plan
| plan.md | in `cg.py` |
|---|---|
| 3a start guard | `stage_guard`: `calibrate(confidence="learned", commit_unit="prefix")` on S0-S7 val + S8 (544 items), E2 base decoder, seed 0, 300 null trials. lambda_1 = its LTT threshold |
| 3b fixed score path | `PrefixGuardUpdater._item` and `prefix_out`: s_1 for every item with a top-1 text. -inf only if there is no prefix score. The loop's evidence gate refuses empty text or guard risk 1.0 |
| 3b commit length | `longest_prefix(scores, max(lambda_session, lambda_aci))` |
| 3c session threshold | `PrefixGuardedLoop._calibrate`: `ltt_prefix_threshold` on the 45-item block, grid 1.00 -> 0.00 step 0.01. A rollback to the champion uses the champion's prefix data |
| 3d ACI | the loop's ACI has the target alpha x q_lower (U1 0.041, U2 0.019) and starts at lambda_1 |
| 3e user | `PrefixFeedbackUser` (wraps E2's `FeedbackUser`), with the same per-item random streams as E2 |
| 6 shadows | F runs: the E2 rule replica (E2's guard file, E2's `guard_out` and `make_loop`), D1+D3 sentence score, D6, D7. FB runs: D1+D3 only. Each shadow has its own ACI and the same user coins. No shadow changes a live decision |
| 7 null controls | the base loop at s_1 >= lambda_session (100 uniform + 100 frame-shuffled inputs, pass iff <= 5 commits) |
| 8 outcome | `verdict`: X, N, A, B, C, checked in this order |
| 9 stops | futility after F-U1-s0 and FB-U1-s0; cap 30 h before each part; a started run finishes; no stop on safety values |
| amendment 1, A1-A3 (prompted block) | `block_truths("prompted", ...)`: the primary loop gets the shown sentence as the truth of every check item (`config.json` `prefix_loop.check_truth`). The offer answer is still drawn: training label (unchanged) and the shadow mask |
| amendment 1, section 3 (secondary) | the shadow `pessimistic` in every run: prefix LTT on the live version's block with unknown offer truth = every prefix wrong, its own ACI; `verdict` -> `secondary_pessimistic` (report only) |
| amendment 1, section 6 (gap) | per session `block_wrong` / `block_n` (prompted block at `lambda_session`) and `c_wrong_at_lambda` (phase C at the same threshold, simulator truth); per run `prompted_gap` |

## Choices not fixed by the plan (made before any run)
- **Unknown truth on the check block.** Settled by [amendment 1](amendment-1.md) (user decision 2026-11-29): the check items are prompted copy-typing items, so the primary loop always knows their truth. The earlier runner rule (pessimistic: unknown truth = every prefix wrong) is now the secondary shadow `pessimistic`, in every run, with no decision role.
- The E2 base decoder file is `base/final.pt`. It holds the weights of `latest.pt` at step 30,000, and the E2 replay loads it.
- The gate waits until E2 `DONE` is at least 10 min old. Until E2 writes `DONE`, no file of E2 is opened (existence and age checks only).
- The E2 replica fault (the replica commits on an F-U1 run) stops the job at once (exit 5, file `FAULT`, no `DONE`). Outcome X says "no result until fixed and rerun".
- D6 follows `sim_commit_rate.py`: if the block does not reject lambda_1, the phase-C threshold is the shadow's ACI only; else the session is offer-only.
- No "learning view" decode of a refused challenger (E2 had it; this plan does not use it).
- A top-1 text whose words differ from the words of the prefix scores never commits (counted as `word_mismatch`).

## The check-block truth (decided: amendment 1)
**Decided 2026-11-29 by the user: [amendment-1.md](amendment-1.md).** The check block is prompted copy-typing (truth always known); the pessimistic rule is a secondary shadow. With the prompted block the synthetic counts are the plan.md section 4 counts again (396 / 570 at word accuracy 0.45 / 0.60); 450 and 225 are kept (amendment 1, section 5). The text below is the finding that led to the amendment.

The synthetic simulation of plan.md section 4 knew the truth of every check item. The runner does not: it knows the truth only from the user's answer (accept, retype or correction). We ran a synthetic check with the pessimistic rule (the same model as `sim_commit_rate.py`, U1, retype 0.3, truth in the offered list 0.15, 2 seeds). It is a design aid, not evidence:

| word accuracy | commits, full truth (plan.md table) | commits, pessimistic unknown truth | true rate, pessimistic |
|---|---|---|---|
| 0.45 | 396 | 166 | 0.007 |
| 0.60 | 570 | 237 | 0.006 |

So with the pessimistic rule H-nv (450) is less likely, and the futility stop (< 225) can trigger. The options were: (a) keep the pessimistic rule; (b) a dated amendment before the first GPU run. The user chose (b).

## GPU-hour estimate
| part | estimate |
|---|---|
| start guard (2 calibrations, 544 items, 300 null trials each) | about 0.2 h |
| F run: E2 F 36-52 s per session, plus the E2 replica (its own decodes and null controls) and the sentence shadow | about 1.0-1.3 h per run, x 4 = 4-5 h |
| FB / SH run: E2 289-296 s per session, plus the sentence shadow on FB | about 3.0-3.2 h per run, x 6 = 18-19 h |
| **total** | **about 23 h (range 17-25 h)**; cap 30 h |
| after the futility stop (F-U1-s0 + FB-U1-s0) | about 4.3 h |

The shadows on the F runs cost more than the 5 % of plan.md section 10, because the E2 replica decodes every check and phase-C item a second time and runs its own null controls.

## Decisions of the user (2026-11-29)
The six open questions of the draft are answered. All answers are the recommended ones (plan.md section 0):
1. Design: prefix commits with the learned prefix score and the fixed score path. Not a stronger decoder first.
2. Target: 450 commits per FB-U1 run.
3. U2: keep the 4 U2 runs (10 runs, about 21 GPU h, cap 30 h).
4. Rule: alpha 0.05 on the per-item true wrong-commit rate is the primary rule. The error among commits is secondary, not a decision rule.
5. The runner reuses the E2 base checkpoint (read only) after E2 writes `DONE`.
6. Futility stop if FB-U1-s0 has < 225 commits. No early stop on safety values.
7. Amendment 1 (2026-11-29): the 45 check items are prompted copy-typing (truth always known); the pessimistic rule is a secondary shadow ([amendment-1.md](amendment-1.md)).

## References
- Kotte 2026, "When Can Conformal Risk Control Certify LLM Outputs? Bounds, Impossibility, and Adaptation for Structured Generation", arXiv 2606.29054, https://arxiv.org/abs/2606.29054 (CC BY 4.0). Wiki: [source page](../../wiki/sources/kotte-crc-feasibility.md).
- Gorenshtein et al. 2026, "AI agents at the brain-computer interface: separating inference from control", medRxiv, https://doi.org/10.64898/2026.09.13.26362955 (CC BY-NC 4.0). Wiki: [source page](../../wiki/sources/gorenshtein-agents-bci.md).
