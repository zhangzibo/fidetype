---
title: Hosted benchmark scoring for the abstention fixture
type: overview
tags: [progress, benchmark, review]
sources: []
updated: 2026-12-23
---

# Hosted scoring evidence for PR 3

The [scoring run](https://github.com/zhangzibo/fidetype/actions/runs/50243479278) completed the gate, private truth fetch, scoring, cleanup and public report. Independent review confirmed the result on 2026-12-23. The [closed test submission](https://github.com/zhangzibo/fidetype/pull/3) deliberately abstained on all 172 units. It made zero commits and failed both signal controls as expected. It did not earn a leaderboard entry.

## How the runs connect

| Evidence | Check |
|---|---|
| [Validation 50237077793](https://github.com/zhangzibo/fidetype/actions/runs/50237077793) | Head `22ca68f0cf7b`. The scoring log identifies this run and its submission artifact `17202502492`. The fixture and each referenced public output matched the pinned hashes. |
| [Score and report](https://github.com/zhangzibo/fidetype/actions/runs/50243479278) | Workflow at `7641e082`. The job used the configured truth store. Both jobs passed. The [scorer](../../src/fidetype/benchmark/pr.py) checks the card JSON, text and comment against the truth before publication. A leak fails the step and prevents card delivery. |
| [Published comment](https://github.com/zhangzibo/fidetype/pull/3#issuecomment-7835237656) | Both public archive digests matched GitHub metadata. The [fixture checker](../../tools/benchmark/check_fixture_pr.py) functions `fixture()` and `score_evidence()` verified the pointer, coverage, controls, JSON, rendered text and report contents. Review of the public log found only the expected fetch and score status messages in those steps. No truth disclosure was observed. |
| [Second validation](https://github.com/zhangzibo/fidetype/actions/runs/50244119278) and [later workflow](https://github.com/zhangzibo/fidetype/actions/runs/50247612491) | Same head. The later workflow skipped scoring and reporting after the label was removed. Its green status alone would give the wrong conclusion. |

The archive review checked the closed PR, bot identity and exact run links separately. The live approval command requires an open PR. GitHub now returns empty PR associations for these validations. The live checker also expects the report after the second validation. The actual report used the initial artifact. No new approval, rerun or private fetch was needed to inspect this history.

## Repeat the archive check

From the repository root with authenticated GitHub CLI access, run the [read-only verifier](../../tools/benchmark/verify_scoring_receipt.py) under the CPU settings in [AGENTS.md](../../AGENTS.md).

```powershell
.venv\Scripts\python.exe -I -B tools/benchmark/verify_scoring_receipt.py
```

On 2026-12-23 this verified the actual submission download, the job sequence and both published artifacts. Exit 2 means that the evidence was unavailable or inconsistent. Expired artifacts can cause this. The command does not approve a label, fetch private truth or dispatch scoring.

## Scope

- **P13-22 and P13-36** have the requested live scoring evidence. This verifies the submission path for one fixture.
- **P13-03** stays open. The local leaderboard freshness check passed. The [Pages build](https://github.com/zhangzibo/fidetype/actions/runs/51447686928) succeeded and the [public JSON](https://zhangzibo.github.io/fidetype/benchmark/leaderboard.json) matched the committed board at `7e6223d0` byte for byte. The public HTML also loaded. The maintainer label is still required. Preserve that control until the approval policy is settled.
- **P13-35** stays open. A repeatable live dispatch needs a fresh fixture identity, reliable trigger matching and a visible CI failure if the expected report is absent. This historical verification cannot make a new scoring request.
