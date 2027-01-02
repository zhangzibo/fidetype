"""No-reserve leak mask for firewall replay cards (the F7.2.21 A1 rule, fixed). Our own code, Apache-2.0.

Context. In the F7.2.9 engine (experiments/2026-12-24-firewall-real-intent-replay/rt_engine.py), a T1 call with
s >= lambda_1 reads the PRIMARY ErrP epoch. When that epoch is missing (no reserve), the read still counts in
`epoch_reads`, the missing epoch counts as high (routers.errp_high, fail-safe), the call is undone and sent to a
confirm. `m10` counts only a missing SECOND read (rt_engine reserve()), so an m10-based rule never sees this input.
F7.2.21 A1 used m10 and never fired (post-results correction SF1).

Rule. An input is a no-reserve leak when all hold:
  - its slot has no primary epoch (no reserve),
  - the engine read the primary epoch (epoch_reads > 0),
  - the slot is called at tier T1,
  - the input was not committed (a committed input is already a leak or not under the frozen rule).
Later cards count it as a leak (worst case: with a reserve it could have been committed unattended).
"""
from __future__ import annotations

import numpy as np


def noreserve_of(cx: dict, slots=None) -> np.ndarray:
    """True where the slot's primary epoch is missing, in the order of `slots` (default cx['slots']).
    cx['e']['primary'] is indexed by slot position in k order, as rt_engine.load_context builds it.
    For no-signal inputs, pass the sn_arms.ns_cx context, not the raw cx: ns_cx makes the ERROR
    reserve the primary read, so the raw cx would give the wrong mask."""
    slots = cx["slots"] if slots is None else slots
    pos = {k: i for i, k in enumerate(sorted(s["k"] for s in cx["slots"]))}
    return np.array([cx["e"]["primary"][pos[s["k"]]] is None for s in slots], bool)


def noreserve_leak_mask(recs, noreserve) -> np.ndarray:
    """The no-reserve leak mask over engine records (rt_engine.new_rec fields; one record per slot, in order)."""
    nr = np.asarray(noreserve, bool)
    if len(nr) != len(recs):
        raise ValueError("one no-reserve flag per record")
    reads = np.array([int(r["epoch_reads"]) > 0 for r in recs], bool)
    t1 = np.array([bool(r["called"]) and int(r["tier"]) == 1 for r in recs], bool)
    done = np.array([bool(r["committed"]) for r in recs], bool)
    return nr & reads & t1 & ~done


def m10_rule_mask(recs, noreserve) -> np.ndarray:
    """The old F7.2.21 A1 condition (m10 > 0 on a no-reserve slot, T1, not committed), kept for comparison."""
    nr = np.asarray(noreserve, bool)
    m10 = np.array([int(r["m10"]) > 0 for r in recs], bool)
    t1 = np.array([bool(r["called"]) and int(r["tier"]) == 1 for r in recs], bool)
    done = np.array([bool(r["committed"]) for r in recs], bool)
    return nr & m10 & t1 & ~done
