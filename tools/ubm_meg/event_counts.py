"""Count-only diagnostic for selected schedule gaps. Never grants source admission.

Supply only independently selected affected records. All blocks use local
MAT event records and unfiltered sidecars. No paths, file I/O or model access.
Do not pass the diagnostic view to a decoder or the full release verifier.
"""
from collections import Counter
from dataclasses import replace

from scipy.io.matlab import mat_struct

from . import reconcile as r
from .study import check


def _observe(row, block):
    side = block.sidecar
    check(block.sidecar_name == row["sidecar"] and side["schema"] == r.pp.SIDECAR_SCHEMA)
    check(all(side[k] == row[k] for k in ("participant", "subject", "session", "block", "qc")))
    check(block.log_name == side["source"]["log"] == row["qc"]["log_used"])
    check(row["qc"]["log_reassigned"] is False)
    events = block.mat["pr_trials"]
    presses = list(r._sequence(events["kp"]))
    triggers = r._sequence(events["keyTrig"])
    empty = 0
    for i, (cell, times) in enumerate(zip(presses, triggers, strict=True)):
        # simplify_cells may yield a fieldless scalar struct. The SDK pairs
        # no keys when the trigger cell is empty. Count this shape separately.
        # Never discard a field-bearing, nested or paired record.
        if (type(cell) is dict and not cell) or (type(cell) is mat_struct and cell._fieldnames == []):
            check(r._triggers(times) == 0)
            presses[i] = []
            empty += 1
    view = dict(block.mat, pr_trials=dict(events, kp=presses))
    counts = r._compare(row, replace(block, mat=view))
    check(counts["schedule_exceeds_index_blocks"] == 1)
    counts["fieldless_without_trigger"] = empty
    return counts


def audit(gaps, *, expected_blocks):
    """Compare ordered positions and key counts. Report no individual records."""
    try:
        check(type(expected_blocks) is int and expected_blocks > 0)
        seen_logs, seen_sides, totals = set(), set(), Counter()
        for row, block in gaps:
            check(type(block) is r.Block and block.log_name not in seen_logs
                  and block.sidecar_name not in seen_sides)
            seen_logs.add(block.log_name)
            seen_sides.add(block.sidecar_name)
            totals.update(_observe(row, block))
        check(totals["blocks"] == expected_blocks)
        return dict(totals)
    except Exception:
        pass
    raise ValueError("incomplete event count evidence")
