# Frozen guard capture cold review, 2026-12-12

**PASS.** No findings in the reviewed adapter, tests or instructions.

| File | Git blob |
|---|---|
| `capture_guard.py` | `2533abf110114719e02bc53820e5638c6ac40530` |
| `test_capture_guard.py` | `d8c7b1fbbb4f146c9ffdd67b3e2cf2c03c1623f7` |
| `capture-guard.md` | `78008101299a9f6c73f22ff4628aa6cf5c5d52df` |

Compared the relevant definitions with revision `804ca00` by syntax tree, including `prefix_out`, `gate_ok`, `fw_entry`, the first-word loss, the text/risk gate, and the loop's decision and observation methods. They matched. The historical phase-C loop reads the live view before deciding and updates its session monitor and precision alarm after feedback. At the documented call site capture samples both alarm flags for the current item. Acceptance and session threshold remain separate.

All 15 focused generated CPU tests passed, including the ordered arm-level scorer join. An independent 432-case comparison exercised the capture and scorer together against the frozen scoring definitions. It covered all four alarm combinations, capped multiword and one-word outputs, mismatch and empty views, missing truth, risk at and below the refusal boundary, and finite zero, .99 and nonfinite scores. Eligible losses matched in every case. Ineligible rows succeeded with no reference file present. The alarm state did not change score or gate eligibility.

The intermediate row contains a detached list of predicted words and must stay private. The scored decision contained only the item digest, score, gate, alarm flag and loss. A generated gate exception carrying a private marker produced the fixed diagnostic, with no chained exception or console output.

This verifies the adapter on generated inputs. A measured caller still has to bind each view to the assigned item and live guard version, capture before feedback, and preserve the original observed history. The historical runner was inspected as source only.
