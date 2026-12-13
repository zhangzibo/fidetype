# Counterbalanced selector cold review

**FAIL. An arm A tie can hide invalid arm B evidence.** In `fit_counterbalanced.py`, the return comprehension in `fit_pair` stops at the first `PendingSelection`. In a generated CLI case with an A tie, changing B's first checkpoint record from an integer edit count to JSON `false` still gave exit 2 and `Pending selection`. With a B tie and the same defect in A, the CLI correctly gave exit 1 and `Incomplete or invalid selector evidence.` Both cases had empty stdout. A curator following the first diagnostic would miss the need to repair the evidence. Check both arms through their individual stopping points before reporting a pending tie. Cover both mixed cases and retain empty stdout.

All three supplied synthetic CLI cases passed. A valid tie in either arm produced exit 2. With two unique winners, a malformed edit count in either arm produced exit 1. The successful fixture used disjoint prepared packets, selected different checkpoints and weights, and passed its private selector records to the paired-decision producer. The item paths and identity checks scope each selector to its declared packet. Actual roster assignment and evidence provenance still depend on the curator.

The checkpoint rule matches the original T12 configuration at `f9741df2` and the trainer's validation loop. It pools greedy edit counts, retains the first minimum, and stops after 20 unimproved epochs or 120 epochs total. The four weights and top-1 whole-sentence objective match the historical word-route validation. These checks used generated counts and flags only.

| Reviewed file | Git blob |
| --- | --- |
| `fit_counterbalanced.py` | `2433964d5da6d6e5280cf275d6ce4722ff346af5` |
| `test_fit_counterbalanced.py` | `81235f010a5ab5994c27b74b9751aab40d1ffc3b` |
| `fit-counterbalanced.md` | `9f0296afa6deebd7e1cdb5608f741bad99e2ac65` |

## Recheck of invalid evidence paired with a tie

**PASS.** All five generated CPU CLI cases passed. A tie in A with a Boolean edit count in B and the reverse assignment both returned exit 1 with the invalid-evidence diagnostic. A valid tie in either arm returned exit 2. Stdout was empty in all four cases. With two unique winners the CLI returned exit 0 and the paired-decision producer accepted the selected artifacts.

| Rechecked file | Git blob |
| --- | --- |
| `fit_counterbalanced.py` | `fe53ce040ebf814e05d9505e9bcd4fd7bfe68a37` |
| `test_fit_counterbalanced.py` | `6047c1128161b4f7b7d933cc6cf9f5230e6e0167` |
