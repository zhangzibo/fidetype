# Commit-guard follow-up of E2

**Status: pre-registered (user-approved 2026-11-29), not run.** Nothing here runs on the GPU yet. Nothing here changes the running E2 (P15-49).

E2 commits 0 of 4,495 phase-C items in every finished run, so its wrong-commit bound holds without content. [plan.md](plan.md) designs a follow-up whose guard commits often enough that the bound can fail, and pre-registers how we test it.

## The design in short
- **Commit unit:** the longest confident word prefix of the top-1 text (P5-24), not the whole sentence. This lowers the base error mu and moves the feasibility frontier ([Kotte 2026](https://arxiv.org/abs/2606.29054)) away.
- **Score:** the P5-24 learned monotone prefix score, fitted once on S0-S7 val + S8, frozen.
- **Fix of the E2 score path:** the loop gets the real score of every item (E2 gives -inf unless the start guard already commits).
- **Session threshold:** prefix LTT on the session's own 45-item check block (the per-session statement of E2 unchanged). ACI on the observed prefix loss with the noticing-adjusted target alpha x q_lower.
- **Target:** >= 450 commits per FB-U1 run (10 % of phase C), so a guard twice as bad as allowed would fail. Safety rule: the true wrong-commit rate, CP95 upper <= 0.05, in every U1 run of F, FB and SH.
- **Runs:** 10 (F, FB, SH with U1; F, FB with U2; seeds 0, 1). About 21 h GPU, cap 30 h, futility stop after the first two runs.

## Files
| file | what it is |
|---|---|
| `plan.md` | the pre-registration (user-approved 2026-11-29) |
| `sim_commit_rate.py` | CPU-only **synthetic** simulation of the candidate rules (design aid, not evidence; reads no recording and no E2 output) |
| `test_sim_commit_rate.py` | CPU tests of the simulation |

The runner (`cg.py`) and its tests come in a later commit, after this pre-registration commit.

## Commands (PowerShell, repo root, CPU only)
```powershell
$env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"; $env:OMP_NUM_THREADS="1"
C:\venvs\fidetype-rocm\Scripts\python.exe experiments\2026-11-29-commit-guard-safety\sim_commit_rate.py
C:\venvs\fidetype-rocm\Scripts\python.exe -m pytest -q -p no:cacheprovider experiments\2026-11-29-commit-guard-safety\test_sim_commit_rate.py
```
The simulation takes about 1-2 min on one core; the tests take a few seconds.

## Decisions of the user (2026-11-29)
The six open questions of the draft are answered. All answers are the recommended ones (plan.md section 0):
1. Design: prefix commits with the learned prefix score and the fixed score path. Not a stronger decoder first.
2. Target: 450 commits per FB-U1 run.
3. U2: keep the 4 U2 runs (10 runs, about 21 GPU h, cap 30 h).
4. Rule: alpha 0.05 on the per-item true wrong-commit rate is the primary rule. The error among commits is secondary, not a decision rule.
5. The runner reuses the E2 base checkpoint (read only) after E2 writes `DONE`.
6. Futility stop if FB-U1-s0 has < 225 commits. No early stop on safety values.

## References
- Kotte 2026, "When Can Conformal Risk Control Certify LLM Outputs? Bounds, Impossibility, and Adaptation for Structured Generation", arXiv 2606.29054, https://arxiv.org/abs/2606.29054 (CC BY 4.0). Wiki: [source page](../../wiki/sources/kotte-crc-feasibility.md).
- Gorenshtein et al. 2026, "AI agents at the brain-computer interface: separating inference from control", medRxiv, https://doi.org/10.64898/2026.09.13.26362955 (CC BY-NC 4.0). Wiki: [source page](../../wiki/sources/gorenshtein-agents-bci.md).
