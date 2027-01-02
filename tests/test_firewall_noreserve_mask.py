"""The shared no-reserve leak mask (tools/firewall_sim/noreserve.py) on the REAL F7.2.9 engine and routers.
A tiny synthetic context: two called T1 no-signal-like slots (wrong calls), one without a primary epoch and one
with a low primary epoch. No data of any card is read."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "firewall_sim"))
sys.path.append(str(ROOT / "experiments" / "2026-12-24-firewall-real-intent-replay"))

import noreserve as NR  # noqa: E402
import rt_common as RC  # noqa: E402
import rt_engine as EN  # noqa: E402


def _ctx():
    t1_opt = next(o for o in range(4) if RC.MENUS[1][o][1] == 1)
    post = [0.02] * 5
    post[t1_opt] = 0.92
    base = dict(task=0, tier_int=1, order=[0, 1, 2, 3], opt_of=[0, 1, 2, 3], q_intent="good", gesture=1, trial=0,
                rank=0, is_rest=False, intended=(t1_opt + 1) % 4, posterior=post, called=True, actual=t1_opt,
                s=0.92, margin=0.9, wrong=True, tier=1)
    slots = [dict(base, k=0, step=0), dict(base, k=1, step=1, trial=1)]
    e = {"primary": [None, 0.1], "error": [None, None], "correct": [None, None]}      # slot 0: no reserve
    q = {kk: ["missing" if x is None else "good" for x in v] for kk, v in e.items()}
    return dict(r="q0", c="clean", v=0, person=0, emg=1, slots=slots, e=e, q=q, u_conf=[[0.5] * 3] * 2,
                lam0=0.0, lam1=0.5, lam2={"cal_op5": None, "cal_op1": None, "fp_op5": None, "fp_op1": None},
                lam_e={"op5": 0.8, "op1": 0.9}, lam_e_sweep={x: 0.8 for x in ("95", "96", "97", "98", "99")},
                lam_alt={"0.1": 0.2, "0.2": 0.2, "0.3": 0.2})


def test_mask_fires_exactly_on_the_no_reserve_primary_read():
    cx = _ctx()
    recs = EN.run_arm("D", cx, EN.CONFIGS[0], None)          # real engine and routers, K0
    nr = NR.noreserve_of(cx)
    assert nr.tolist() == [True, False]
    assert [r["epoch_reads"] for r in recs] == [1, 1]          # both read the primary epoch
    assert recs[0]["undo_errp"] == 1 and not recs[0]["committed"]          # missing = high: undone, K0 refuses
    assert recs[1]["committed"] and recs[1]["wrong_unatt"]                 # low epoch: unattended wrong commit
    assert NR.noreserve_leak_mask(recs, nr).tolist() == [True, False]


def test_old_m10_rule_misses_that_input():
    cx = _ctx()
    recs = EN.run_arm("D", cx, EN.CONFIGS[0], None)
    nr = NR.noreserve_of(cx)
    assert recs[0]["m10"] == 0                                 # the primary read does not count in m10
    assert NR.m10_rule_mask(recs, nr).tolist() == [False, False]
    assert NR.noreserve_leak_mask(recs, nr).sum() == 1


def test_arm_without_errp_never_reads():
    cx = _ctx()
    recs = EN.run_arm("C", cx, EN.CONFIGS[0], None)            # no ErrP: both committed unattended, no read
    assert not NR.noreserve_leak_mask(recs, NR.noreserve_of(cx)).any()
    assert np.array_equal(NR.noreserve_of(cx, cx["slots"][::-1]), np.array([False, True]))
