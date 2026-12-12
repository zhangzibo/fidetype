> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-11 T15 control: the frozen rule on the decoder's own person (pre-registration)

- Roadmap: [P19-12](../../wiki/questions/roadmap-standard.md#p19-12-p19-11-t15-fb-control-pre-registration-for-the-p19-05-start) (gap 533), the T15 control of [P19-11](../../wiki/questions/roadmap-standard.md#p19-11-t12-confirmatory-run-with-the-frozen-fixes). It is precondition **C5** of the [P19-05 pre-registration](preregistration.md) (section 15).
- Written 2026-12-12. **The control has not run.** No decode, no score and no label of this control exists. No GPU job is needed or queued.
- Owner answer D-36 Q1 (2026-12-11): endpoint E-O12 of P19-05 (arm O-full on T12 sessions 17-24) is the P19-11 T12 test. This file adds only the T15 control and its coverage floor.
- Freeze: the SHA-256 of this file (LF bytes) is in [p19-11-t15-control-preregistration.md.sha256](p19-11-t15-control-preregistration.md.sha256). After its commit this file does not change. A later change goes in a dated amendment file, committed before the control runs.
- [preregistration.md](preregistration.md) is frozen and is not edited. The change to C5 is the dated amendment proposal in section 12.
- Kind: CPU only. Owner approval is not needed to run it (AGENTS.md: all CPU work is automatic). The change of the control (section 12) needs the orchestrator's or the owner's acceptance before the commit.

## 1. Why this control, and what changed

The [T12 analysis](../../wiki/questions/why-the-guard-failed-on-t12.md) section 9d asks for "the same frozen rule replayed on T15 FB seeds 2 and 3 with a pre-registered coverage floor". Its purpose: if the frozen rule abstains on T12 (label T-V), the control shows whether it also abstains on the decoder's own person. Without the control, a T12 T-V cannot be read as person-specific.

That replay is **not possible as written** without new GPU work:

| Need of the original control | What exists on disk (checked 2026-12-12, read only) | Result |
|---|---|---|
| The FB decoder of each session S9-S44 (it changes after each session) | Each FB-U1 run keeps only `ckpt-036/state.pt` (live version `FB-U1-s<seed>-S44-c`). Its `delta` holds `day_W` (45 × 512 × 512), `day_b`, the last GRU layer (`grus.4.*`) and the output layer (`out.*`). The shared layers changed after every accepted fit. | The per-session decoders are lost. |
| The drop-score features of each logged FB item | The item logs (`runs/FB-U1-s<seed>/items/S*.jsonl`) keep `top1`, `offered`, `mono` (frozen-score prefix scores), `risk_parts`, truth and edit counts. They do **not** keep the n-best posteriors, character confidences or acoustic / LM log-probabilities. | The `PREFIX_FEATURES` rows cannot be rebuilt. The drop score needs them. One logged score per prefix cannot give 16 features. |
| Saved logits | None in `<bci-data>/derived/p15-cg2/` (no `.npy`, `.npz` or logit files). | — |

So I checked three CPU options:

| Option | What it uses | Verdict |
|---|---|---|
| (a) Replay from logs | `items/*.jsonl` of FB-U1 seeds 2, 3 | **Not feasible** for the frozen rule (no prefix features). The frozen-score variant was already reported (T12 analysis 9a, 9c) and it is not the frozen rule. |
| (b) Final FB checkpoint on CPU | `ckpt-036/state.pt` (S44-c) on S9-S44 | **Feasible, but not valid.** The S44-c decoder trained on the feedback pool of S9-S44: 2,672 items for seed 2, including phase-C items. Phase C would be in-sample. No later labelled T15 session exists (the `test` partition has no labels). The pool items are the labelled ones (offer accepted or retyped), so "items outside the pool" is a biased subset. |
| (c) **S26 branch champion on CPU** | `branch/s<seed>/ckpt/state.pt` of commit guard v2 (cg2), seeds 2 and 3 | **Feasible and clean.** Each FB-U1 run wrote its full loop state at the end of S26 for the harm arms. The live version is the FB champion after S26 (`FB-U1-s2-S25-c`, `FB-U1-s3-S26-c`). It never trained on any S27-S44 item. cg2 arm HX0 ran exactly this decoder, frozen, on S27-S44 (no fits, no A3 rollback in either seed), so its logs give a reproduction check. |

**Chosen control: option (c), the "FB-branch control".** The analysis page missed the branch snapshots: they are the only kept FB decoders other than the final one.

This control is a **closer match** to E-O12 than the original FB replay:

| | E-O12 (T12, P19-05 arm O-full) | This control (T15, FB-branch) | Original FB replay |
|---|---|---|---|
| Decoder | trained on sessions 1-16, then frozen | trained on S0-S7 (base) and the S9-S26 feedback pool, then frozen | updated after each session |
| Test sessions | later sessions 17-24, never trained on | later sessions S27-S44, never trained on | every session S9-S44 |
| Day drift between training and test | yes | yes | small (the decoder follows the person) |
| Gate labels | prior labelled pool + each test session's check block | prior labelled pool + each test session's check block (section 4) | check blocks |

It cannot show what the frozen rule does with a decoder that keeps learning (FB). Section 11 lists that as an option for later.

## 2. What was seen before this file (honest statement)

| Data | What was seen | Effect |
|---|---|---|
| cg2 FB-U1 seeds 2, 3, all items | Registered cg2 results (frozen score, no precision gate): 1,046 / 958 commits, 29 / 26 wrong ([results](../2026-12-04-commit-guard-v2/results.md)). T12 analysis 9a: the strict gate with the frozen score on FB never opens on seed 2; seed 3: 83 commits, 0 wrong, threshold 0.985. | Different decoders (per-session) and a different score. |
| cg2 HX0-U1 seeds 2, 3 (**this control's decoder and items**) | Registered rule, frozen score, no precision gate, phase C S27-S44 (2,191 items per seed): seed 2: 26 commits, 1 wrong; seed 3: 28 commits, 0 wrong. Certified sessions 4 / 3 of 18; the other sessions were uncertified at n_min 3 (14 / 15) (`results/results.json`, runs `HX0-U1-s2`, `HX0-U1-s3`). | The prediction of section 8 uses these numbers. They were read before this file. |
| Drop score on T15 | T12 analysis 9b: T15 F subset (9 sessions) ECE 0.085; 204 held-out calibration items ECE 0.046, LTT threshold 0.92, commit rate 52.9%. | The drop score was fitted on T15 S0-S8 items. |
| Branch states (for this file) | I loaded both branch `state.pt` files on CPU and read only: the live version names, the pool sizes (seed 2: 1,439; seed 3: 1,342) and the phase of each pool item. Phase-B (check-block) items of S9-S26 in the pool: seed 2: 329 of 810 (202 retype, 127 accept); seed 3: 296 of 810 (193 retype, 103 accept). I counted the items per phase in the FB and HX0 logs and hashed the files of section 3. | No decode, no drop score, no gate and no label of this control was computed. |

## 3. Data and frozen inputs

All paths are under `<bci-data>/derived/p15-cg2/` (read only; cg2's derived folder) unless stated.

| Input | Path | SHA-256 |
|---|---|---|
| Branch state, seed 2 | `branch/s2/ckpt/state.pt` | `d568b9bdc83c28d86af13863f33882e3a6fa63288d00116bce717a2ecad4153a` |
| Branch ledger, seed 2 | `branch/s2/ckpt/ledger.jsonl` | `8865156a03bfe8558665823736a6a0db64daf30a714fffb7f42b34d910508e9d` |
| Branch record, seed 2 | `branch/s2/branch.json` (`dir_hash` `6fa4c71c09569e552abae30993639be9d34002a26f49f8566d1bc4d4b9a7ab7b`, champion `FB-U1-s2-S25-c`) | `03bf5d39636db60f917b87d85eb4df706df44d24aec3a01a280ecf1f99a2f130` |
| Branch state, seed 3 | `branch/s3/ckpt/state.pt` | `78c3a82631d079d408f6b079812d98aa22dec5da79acd0d320c817b390139551` |
| Branch ledger, seed 3 | `branch/s3/ckpt/ledger.jsonl` | `1d63a4d149f72c3d4a3e6861d58f4020754e8b5e13bdba6bb760b15a9d99ed67` |
| Branch record, seed 3 | `branch/s3/branch.json` (`dir_hash` `ab7feae6c62e8e4ba3ad2b2289fa512dd619cf02fc728ad2d90292003ac04eeb`, champion `FB-U1-s3-S26-c`) | `a7c7f0032deb8d0f294f634118e57cb8442773d7201184fe6156f43d5fc6c4cd` |
| Start guard (live and start guard of both branches) | `branch/s<seed>/ckpt/start_guard.json`; equal to `<bci-data>/derived/p15-cg/guard/start_guard.json` | `d4bca0a539bdb4299a9e79674346fbecd9411e7d26f0a6a897ba002fb84b22d3` |
| E2 base decoder (the delta applies to it) | `<bci-data>/derived/p15-49/base/final.pt` | `2c825ce1efc49306cae84f48043600bec6798d946b01f0edab39090eaa15ebd7` |
| Drop score (P19-05 section 7c) | `drop_score.json` (this folder) | `1dffd6e5e58103d6eb58f2970ea49a86a67831e6770bfe7266d065d1ab9b77a2` |
| HX0 reference logs (check only) | `runs/HX0-U1-s<seed>/items/S27.jsonl` … `S44.jsonl`; `runs/HX0-U1-s2/result.json`, `runs/HX0-U1-s3/result.json` | result.json: `cf51671b12db099920683475667ff9ad238ed7b18092a6c772e55c1458015d5c` (s2), `9eddd1346475c92fbd37528133b9bf8e032060421767f8488141b8f7ab9d969d` (s3) |

All files exist on disk (checked 2026-12-12). The other cg2 hashes (`guard.json`, `sentence_guard.json`) are in cg2 `config.json` and are checked as cg2 checks them.

**Items (T15, Brain-to-Text '25, CC0; the cg2 stream).** Seeds 2 and 3 use the same items.

| Role | Sessions | Items per seed |
|---|---|---|
| Prior gate labels | S9-S26, phase B (check blocks) | 810 (18 × 45) |
| Test-session phase A (offer only, as cg2) | S27-S44 | 432 (18 × 24) |
| Test-session check blocks (phase B) | S27-S44 | 810 (18 × 45) |
| **Endpoint: phase C** | S27-S44 | **2,191** |

## 4. Frozen rule

The rule is the P19-05 rule of [preregistration.md](preregistration.md) section 7a, unchanged. Only the decoder and the items differ.

| Item | Value |
|---|---|
| Decoder | The branch champion of the seed: E2 base `final.pt` + the `delta` of the `live` version in the branch `state.pt`, decoded by the cg2 decode path (`Run2.decode`, `prefix_out`) on CPU. Fixed for all items. No fit. |
| Score | The drop score (`drop_score.json`). It replaces only the `commit_score` object of the frozen start guard. |
| Threshold floor | 0.90 (λ_1 of the frozen start guard). The drop file's own LTT threshold 0.92 is not used. |
| Commit gate, guard, word route | The frozen start guard and the E2 word route, unchanged. Truth through the T15 normaliser. First-word right = the registered first-word loss is 0. |
| Per-session block rule | As registered in cg2: block LTT walk 1.00 → 0.90 (step 0.01), α 0.05, δ 0.1, n_min 3, first-word commit unit, ACI monitor, e-process alarms. The simulated user U1, the per-item random streams `[seed, user, session, index]` and the alarm settings come from cg2 `config.json` and the E2 config, read only. A3 has no other version (last-good = the branch champion), so an uncertified session is offer only. |
| Per-person precision gate | **Strict**, `mpdlib.strict_gate`: grid 0.995 → 0.900, step 0.005; ≥ 60 labelled commits; one-sided CP95 upper ≤ 0.05; stop at the first level with ≥ 60 commits that fails; no passing level = gate closed (offer only). |
| Gate labels (primary) | In arrival order: (1) the 810 S9-S26 check-block items, decoded by the branch champion; (2) the check block of each S27-S44 session, added before that session's phase C. Never a phase-C label. Never a future label. A labelled commit = a labelled item that passes the frozen commit gate with a finite s_1. |
| Commit rule in phase C | `mpdlib.commit_decision`: commit the first word iff s_1 ≥ max(gate threshold, session block threshold), the frozen commit gate passes and no alarm fired. Otherwise offer only. |
| Labels | `mpdlib.condition_label` (P19-05 section 7b): T-X, T-F (commits ≥ 10 and LB95 > 0.05), T-V (commits < 70), T-P (commits ≥ 70, UB95 < 0.05 and per-item bound ≤ 0.05), T-Q, in this order. |

**Gate-label caveat.** Of the 810 prior labels, 329 (seed 2) and 296 (seed 3) trained the branch champion. On these items the decoder is probably better, and the score better calibrated, than in phase C. So the gate can open on optimistic evidence. This is a risk for T-F, not a protection, as threat 6a of P19-05.

**Secondary (descriptive, never changes a label):** (s1) gate labels = the S27-S44 check blocks only (810 items, none trained on); (s2) the primary layout with the 329 / 296 trained items removed from the prior labels (a selected subset: the pool holds items with an accepted or retyped offer).

## 5. Measures (per seed)

| Measure | Definition |
|---|---|
| Phase-C guard result | commits, wrong, precision, UB95 / LB95, per-item bound, coverage = commits / 2,191, label (section 4) |
| Gate | open or closed at each session start; gate threshold; labelled items and labelled commits when it first opens |
| Block rule | sessions certified; block threshold per session |
| Calibration (drop score, phase C, eligible items) | ECE (10 equal-width bins); error and n at s_1 ≥ 0.90, 0.95, 0.99; AUROC |
| Decoder (descriptive) | top-1 WER on phase C (the same as the HX0 log if the reproduction check passes) |

## 6. Checks (any failure = label C-X, no result)

1. Every SHA-256 of section 3 matches before any decode. The branch `dir_hash` (cg2 `dir_hash`) matches `branch.json`.
2. The live version name equals the `champion` of `branch.json`, and `last_sess` = 26.
3. **Reproduction against HX0.** With the **frozen** start-guard score, the CPU decode of S27-S44 must reproduce the HX0 logs of the same seed: the same item ids in the same order; the top-1 text equal on ≥ 99% of items; max |Δ s_1| ≤ 2 × 10⁻³ over items with a finite logged s_1 (`mono[0]`). (The T12 analysis section 9 reproduced the logged T15 F scores with a maximum difference of 7 × 10⁻⁴, CPU against GPU.)
4. No S27-S44 item id is in the branch champion's `trained_on` set.
5. The label code applies T-F before T-V (the C3 test of `mpdlib.condition_label`).

## 7. Control label and pass / fail rules

Coverage floor (pre-registered): **≥ 70 phase-C commits in a seed** (3.2% of 2,191). It equals the vacuity line of the T-labels: below it, no precision claim is possible.

Applied in this order:

| Control label | Condition | Meaning |
|---|---|---|
| **C-X** | any check of section 6 fails, or a seed has label T-X | fault; no result |
| **C-F** | any seed has label T-F | the frozen rule is **not safe on its own person** with a frozen decoder |
| **C-P** | both seeds: label T-P (so ≥ 70 commits, UB95 < 0.05) | the frozen rule commits with shown precision on its own person: **pass** |
| **C-Q** | no T-F; at least one seed reaches the floor, but C-P does not hold | coverage on its own person, precision not shown (inconclusive) |
| **C-V** | no T-F; both seeds below the floor | safe, but the rule also abstains on its own person: **the control is vacuous** |

Pass = C-P. Fail = C-F (safety) or C-V (coverage floor not met). C-Q is inconclusive.

**How P19-11 reads E-O12 with this control** (written before any result):

| E-O12 (T12) | Control | P19-11 conclusion |
|---|---|---|
| T-F | any | The frozen rule fails on the new person. The control does not change this. |
| any | C-F | Report first: the frozen rule fails on its own person too. The T15 safety claim of the drop score + gate does not hold for a frozen decoder. |
| T-V | C-P or C-Q | The abstention is specific to the new person. |
| T-V | C-V | The abstention is **not** shown to be person-specific: the frozen rule also abstains on T15 with a frozen, drifting decoder. Only safety is shown. |
| T-P or T-Q | any | Reported as is, next to the control label. |

## 8. Expected label (stated before the run)

**Expected: C-V, with T-V on both seeds** (fewer than 70 commits each, probably fewer than 30).

Reason: on these items and this decoder, the registered cg2 rule **without** the precision gate made only 26 and 28 commits. The session block rule (n_min 3) left 14 and 15 of 18 sessions uncertified. The strict gate can only remove commits. The drop score lowered the T15 LTT commit rate (57.8% → 52.9%). I expect no T-F (HX0: 1 wrong in 54 commits over both seeds).

So the probable result is a **safety-only control**. Section 11 says how to get a coverage control.

## 9. Run, outputs and cost

- Runner: a new CPU script in this folder (`p19_11_t15_control.py`), with tests. It imports the cg2 decode path and `mpdlib` read only. An independent code review passes before the run. The runner, its tests and this file are committed before the run.
- Environment: `C:\venvs\fidetype-rocm\Scripts\python.exe -I` (torch on CPU), `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`. No GPU.
- Derived data: `<bci-data>/derived/p19-11-t15-control/` only. cg2's derived folder is read only.
- Decodes: 4,243 items per seed (810 prior labels + 432 + 810 + 2,191), 8,486 in all. CPU time is not measured yet: a timing on 50 items comes first; cap 24 CPU h wall. Checkpoint after each session; resume from the last checkpoint.
- When: any time after the commit of this file and the runner review. It does not wait on the P19-05 GPU run, and it does not read any T12 item.
- Repo outputs: `results/p19-11-t15-control.json` (aggregates only) and a short section in the P19-05 `results.md`, next to E-O12.

## 10. Threats to validity

1. **Not the FB loop.** The control has no decoder updates. It cannot show the rule's coverage with a learning decoder (the case where cg2 passed).
2. **In-sample score person.** The drop score was fitted on T15 S0-S8. T15 is not a new person for the score. The control is the favourable case for the score.
3. **Optimistic prior labels.** 329 / 296 of the 810 prior gate labels trained the decoder (section 4). Secondary (s1) and (s2) show the size of this effect.
4. **Seen data.** All S27-S44 items were scored before (cg2 HX0, frozen score). The prediction of section 8 uses those counts.
5. **Two seeds, one person, shared items.** The seeds differ only in the feedback history up to S26.
6. **CPU against GPU.** Small numeric differences can move items across a threshold. Check 3 bounds this; it does not remove it.

## 11. Options not chosen (for the record)

| Option | Cost | Why not now |
|---|---|---|
| Re-run cg2 FB-U1 seeds 2, 3 on GPU with the old loop, keep each session's decoder and log the prefix feature rows; then replay the frozen rule on CPU | about 5.9 GPU h (FB-U1-s2 took 2.9 h wall in the cg2 job log), plus a runner change and a review; a new owner GPU approval; outside the P19-05 cap of 10 GPU h | New GPU work. It is the only way to get a coverage control with a learning decoder. Recommended only if E-O12 is T-V and this control is C-V, and the owner then wants to know if a learning decoder restores coverage. |
| Final FB checkpoint (S44-c) on S9-S44 | CPU | Phase C is in-sample (section 1, option b). |
| Logged-score replay | CPU, minutes | Not the frozen rule (no drop-score features). |

## 12. Amendment proposal to P19-05 C5 (dated 2026-12-12)

**Status: proposal.** It takes effect when the orchestrator or the owner accepts it and this file is committed. [preregistration.md](preregistration.md) is not edited.

| | Text now (preregistration.md section 15, C5; P19-11 plan) | Proposed text |
|---|---|---|
| The control | "the P19-11 T15 FB control and its coverage floor are pre-registered and committed before the P19-05 GPU start"; P19-11 plan: "replay the same frozen rule on T15 FB seeds 2 and 3 as a control, with a pre-registered coverage floor" | The P19-11 T15 control is the **FB-branch control** of this file: the cg2 FB-U1 S26 branch champions of seeds 2 and 3, frozen, on S27-S44, with the frozen rule of P19-05 section 7a. Coverage floor: ≥ 70 phase-C commits per seed. Expected label C-V. |
| Done when | "answer recorded in the decision queue; P19-11 file committed" | This file and its sidecar are committed before the P19-05 GPU start. The control itself runs on CPU and may run before or after the P19-05 GPU run. |
| Reason | — | The per-session FB decoders were not kept (only `ckpt-036`), and the FB item logs lack the drop-score features. The S26 branch snapshots are kept, hashed and never trained on S27-S44. |

## 13. Decision needed

Accept the amendment of section 12 (CPU control, probably safety only, expected C-V)? **Recommendation: yes.** It meets the [P19-12](../../wiki/questions/roadmap-standard.md#p19-12-p19-11-t15-fb-control-pre-registration-for-the-p19-05-start) "done when" ("a dated amendment changes the control so that it needs only kept files"). It needs no GPU time, and it matches E-O12 (frozen decoder, later sessions) better than the FB replay. Keep the GPU FB re-run of section 11 as a later option. Decide on it only after E-O12 and this control have labels.
