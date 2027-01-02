# P11-02 recorded MEG cohort and provenance gate

Proposed protocol, 2026-12-24. Independent review is pending. No model has been fit or scored under this protocol.

## Missing completion record, 2027-01-02

The historical summary used cached sidecars. Queue counts and a launcher
that skips existing files cannot independently confirm the earlier test
block. The [comparison tool](reproduction.py) checks the two artifacts
against the original SDK specification and processing settings. It rejects
out-of-range signals on either side, including identical invalid copies.
Independent review passed after this check was added.

Only generated examples were tested. A real comparison needs verified
original inputs, the original transform and environment, separate approval
and a memory budget for one isolated reproduction. Never overwrite the
cache. A match would establish content agreement only. Keep the release
and cohort unchanged until the evidence and study gates are met.

## Event count follow-up, 2027-01-02

The [eight-block diagnostic](../ubm_meg/inventory.md) includes the three
affected blocks in this fixed cohort. Five of 198 scheduled positions had
an empty structure and no trigger. The remaining 193 positions agreed in
order with the cached segments, and all per-position key counts matched
(7,837 paired keys). Independent review reproduced the comparison.
These three blocks still fail the original schedule equality check. Keep
that check unchanged. The separate missing preprocessing trace, trusted
source verification and release decision remain open. No model ran.

## Read-only preflight

Run from the repository root in PowerShell with the SDK data root already configured. The tool accepts no input paths or training commands.

~~~powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B tools/meg_personalization/cohort.py --preflight
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q tools/meg_personalization/test_cohort.py
~~~

The sidecar reader uses unbuffered single-byte reads. At each array opener it checks the enclosing metadata keys before reading further. It stops at the opening bracket of the trial array, even when values follow on the same line. Unsupported layouts fail closed.

Exit 3 means the inventory completed and training remains blocked. Exit 1 means the inventory could not be verified. Only aggregate diagnostics are emitted. Even a complete set of metadata checks cannot issue a trusted manifest.

## Ascertainment and fixed comparison

Freeze the entire [block protocol](blocks.md) at 48a93b8f. This cohort was ascertained from availability and alignment metadata before any outcome access. Of 81 original typing blocks, 80 have indexed pairs and 57 report all key triggers matched. The index and sidecar header checks agree on the default pipeline, 100 Hz output and one MNE version. Require both blocks of a session, in order. Keep raw clocks separate. Use the SDK repeat mapping and exclude duplicate directories. For repeated codes, take the lowest eligible numeric code per person per role. Remove every alias of the target from the source pool.

| Raw Hz | People with complete first session | Targets with both sessions | Other sources per target | Unresolved required blocks |
|---:|---:|---:|---:|---:|
| 1000 | 3 | 1 | 2 | 1 |
| 2048 | 10 | 3 | 9 | 3 |

Each target is held out of its own pool. Use every eligible source first-session train sentence. Adapt on the first **eight** eligible target first-session train trials by block and trial index. Exclude practice and respect the sentence split. No budget search or validation-based selection. Freeze all three [comparison](run.py) fits before accessing that target's second-session evaluation iterator. Score every nonpractice second-session test sentence once, with identical keys for the three arms. The independent publisher must supply the exact count before scoring. Never infer it from the aggregate index split totals, which include practice.

Require the full four-target roster. A count change, failed provenance check, insufficient budget, invalid trial or window crossing any excluded segment stops the study. Do not replace people, remove trials or rescue a subset. Report the unweighted mean across targets of paired personal-minus-frozen and personal-minus-target-only key error differences. Negative differences favor personalization. Report target-level sampling uncertainty with the small cohort and shared source pools disclosed. Known onsets and whole-block preprocessing limit interpretation to synchronous classification in this cohort.

## Evidence and outstanding gates

The archived SDK and preprocessing launcher at d327596e specify discovery, first-block destination, the default version and the completion record. The current SDK retains this pipeline revision. The historical log records configuration versions rather than an executable digest. The [archived handoff](../../docs/archive/handoff-2026-11-08-to-2026-11-12.md) documents the incomplete recording outside the cached inventory.

* The preflight enumerates all MEG files in the archived remote snapshot independently of the two local lists. An extra retry or log in the snapshot stops discovery even if both lists omit it. The snapshot, file list and download receipt agree on 315 MEG entries by size and object digest. The 34 required blocks map to 59 recording files including continuations and 34 original logs. All 93 object digests are distinct and the file sizes match. Receipts do not verify current file bytes.
* All 34 original log assignments and raw clocks agree. The reader follows FIFF measurement header tags, including the single HPI result fallback. For all 34 destinations it verifies the transform against the person's original first training block. It skips signal buffers.
* **33 of 34** required blocks have a matching version, queued recording, first-block origin, start and completion trace. One lower-clock block appears as cached only. Recover an independent publication record or reproduce the block from verified originals under separate approval.
* **31 of 34** cached segment counts agree with the scheduled MAT inventory. The reader checks the top-level trial count and dimensions of the sentence and practice cell arrays without reading their contents. Two first-session blocks and one later-session block in the higher-clock group disagree. Scheduled counts cannot establish actual logged trial identities. The SDK omits trials without keys. No cause is inferred.
* **30 of 34 blocks and zero of four comparisons** pass all metadata checks. The cohort stays fixed. The preflight does not inspect trial payloads, key labels, cache arrays or test outcomes.

Before training, an independent custodian must verify original file bytes against the trusted upstream inventory and resolve all four discrepancies. Under separately approved access, reconcile actual logged trial indices and key counts, including trials without keys, with the schedule and complete cache. Verify preprocessing lineage, channel order and types, sample clocks, window isolation and exact role counts. If a required trial is missing, stop under this protocol.

Have the custodian publish a separate, access-controlled manifest from verified publication evidence or independently reproduced blocks. Bind each ordered roster, budget, full trial and sample counts, exact test count, versions, channels and the three digests required by [Expected and Plan](blocks.py). Pin the manifest digest through a separate trusted review record. Verify that pin and the manifest against the fixed cohort before any future comparison. Never derive expected pins from the candidate cache. Confirm permitted use, independent review and a separate resource budget for training. This preflight neither issues nor accepts authorization.
