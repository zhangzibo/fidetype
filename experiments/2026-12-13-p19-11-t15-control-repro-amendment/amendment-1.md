> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-11 T15 control, amendment 1: check 3 (reproduction against HX0)

- Date: 2026-12-13.
- Amends: [p19-11-t15-control-preregistration.md](../2026-12-11-multi-person-decoder/p19-11-t15-control-preregistration.md), section 6, check 3 only. The SHA-256 of that file (LF bytes) is `6c149820f42198f0950ee1d4206ae66029c20f7a2512260f51b13343d0eba60d`. That file does not change.
- Status: **accepted by the owner on 2026-12-13 (decision D-41**, [decision queue](../../wiki/questions/decision-queue.md)).
- Freeze: the SHA-256 of this file (LF bytes) is in [amendment-1.md.sha256](amendment-1.md.sha256). The runner config pins it. After its commit, this file does not change.
- Location: this folder, not the multi-person-decoder folder. `score.py` refuses any `*amend*.md` file in that folder, because such a file forces a scorer review. This amendment changes only the control runner, not the P19-05 scorer.
- Evidence: [diagnosis.md](diagnosis.md) (a copy of the 2026-12-13 diagnosis).

## 1. What was seen before this file was written

The first full run of the control (`<bci-data>/derived/p19-11-t15-control/`) stopped with label C-X. That folder stays as the record of the fault and is not reused.

| Item | Seen |
|---|---|
| Prior gate labels, seed 2 | S9-S26 decoded (810 labels). No gate count or threshold was read from them. |
| S27-S30, seed 2 (`run.log`) | Each session: gate open, block rule uncertified, 0 commits, 0 wrong. |
| S31, seed 2 | Check 3 failed: "reproduction: max \|delta s_1\| 0.0633 > 0.002". Label C-X. |
| Seed 3 | Not started. |
| Not computed | No seed result, no guard count after S30, no calibration, no secondary layout and no control label. |

The diagnosis found one discrete n-best flip at the S31 phase-C item with index 42. The CPU gives s_1 = 0.6134 and the HX0 log (GPU) gives 0.5501. Both values are below the 0.90 floor, so the item is offer-only in both runs. The other 1,202 of the 1,203 items in S27-S31 match within 1.07 × 10⁻⁶. A correlated change of the log-probabilities of about 10⁻⁶, of the kind a GPU and a CPU GRU produce, moves the item between the two n-best states. The diagnosis expects about 1 flip per 1,200 items.

## 2. Why check 3 is changed

Check 3 allows the top-1 text to differ on up to 1 % of items, but it applies the bound max |Δ s_1| ≤ 2 × 10⁻³ to every item. A top-1 change almost always comes from an n-best change, and an n-best change moves s_1 by much more than 2 × 10⁻³. So the 1 % budget can never be used: any one flip gives C-X. The 7 × 10⁻⁴ figure in check 3 came from items without a flip.

## 3. The change

Check 3 now reads as follows. Other checks do not change.

| Part | Text now (section 6, check 3) | Amended text |
|---|---|---|
| Item ids and order | the same item ids in the same order | unchanged |
| Reproduced item | — | An item is **reproduced** if its top-1 text **and** its offered list equal the HX0 log of the same seed. |
| s_1 bound | max \|Δ s_1\| ≤ 2 × 10⁻³ over items with a finite logged s_1 (`mono[0]`) | max \|Δ s_1\| ≤ 2 × 10⁻³ over **reproduced** items with a finite logged s_1. A breach = C-X. A non-finite CPU s_1 on a reproduced item with a finite logged s_1 is a breach. |
| Flips | the top-1 text equal on ≥ 99 % of items | Every item that is not reproduced is a **flip**. Flips count against the same 1 % budget: at most 34 of the 3,433 S27-S44 items per seed. More flips = C-X. |
| Report | — | Per seed: the flip count, the \|Δ s_1\| of each flip, and the number of flips where either score (CPU or HX0 log) is ≥ 0.90. Descriptive only. |

**What does not change:** the decoder, the items, the frozen rule of section 4 (score, threshold floor, strict gate, block rule, commit rule), the coverage floor, the labels of sections 4 and 7, the expected label of section 8 and every other check of section 6.

## 4. Run

- The rerun writes only to a new folder, `<bci-data>/derived/p19-11-t15-control-r2/`, and starts from the beginning. It does not reuse the checkpoints of the faulted run.
- An independent code review of the runner change passes before the rerun.
