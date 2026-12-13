# Capture the frozen first-word guard view

`capture_guard(item, view, loop)` returns one private in-memory row for [score_assessment](score-assessment.md). Call it in the existing sequential phase-C decision loop. Pass the assigned opaque item digest, the actual live-version result of [cg2.prefix_out](../2026-12-04-commit-guard-v2/cg2.py), and that version's loop. Capture immediately after computing the view, before deciding or applying item feedback.

```python
# Inside the existing loop, in assignment order:
view = prefix_out(guard, tap, lp, k)
rows.append(capture_guard(item_digest, view, loop))
# The caller then continues its original decision and observation for this item.
```

The row copies the full scored word sequence, including the tail of a capped prefix commit. Its score is the first monotone prefix score. A word mismatch, absent prefix sequence or nonfinite score gives null. The gate records the same configured text/risk check as cg2's `gate_ok`, including its requirement for risk evidence. A finite score can coexist with a refused gate. The scorer counts an item as eligible only when the gate passes and the score is present.

`alarm_clear` records whether both the session monitor and the precision e-alarm were clear **before this item's observation**. A newly triggered alarm affects the next row. Capture uses the alarm flags directly, so session acceptance, certification and the threshold remain separate fields in the analysis. The caller must preserve the original loop order and observed history.

Freeze all rows for the arm in memory before opening the independent reference store. Then pass the actual scoring manifest and rows to the reviewed join:

```python
from itertools import chain
from score_assessment import score_arm

scored = score_arm(assignment, chain([manifest], rows), reference_dir)
```

Use the actual registration, settings, selection, block, threshold and artifact identities from the frozen scoring run. Capture supplies only the per-item guard observations. Keep the rows private and release them after the join. The adapter takes no references, performs no file I/O and does not advance either alarm. The caller is responsible for binding the view and loop to the correct item and version.
