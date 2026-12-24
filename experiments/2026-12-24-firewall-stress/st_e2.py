"""Arm E2 of card F7.2.8 on the frozen traces of this card (prereg 3).

The F7.2.8 engine (bf_replay.run_arm) is imported unchanged. Two adapters only:
  * a context in the F7.2.8 layout, built from this card's (faulted) context: lam_e op5/op1 from the main
    operating points, lam2 infeasible for the D base, lam_alt fit by the F7.2.8 rule (bf_fit.alt_gate,
    alpha_alt = 0.20) on the I9 calibration slots of these traces, u_conf with j = 0, 1, 2 from the replicate master;
  * a per-slot q_intent: bf_replay.view_of is wrapped so that the router view of the slot's own call takes the
    slot field q_intent (prereg 5, change (1)). Calls for an alternative option keep q_intent = good, as F7.2.8.
E2 reads the host tier only (it has no hint path), so Z01 and Z02 do not reach it.
"""
from __future__ import annotations

import json

from st_common import CONDITIONS, MAIN_OUT, MASTERS, gen, load_bf

bf_common, bf_replay, bf_fit = load_bf()
_view_of = bf_replay.view_of


_CUR = [None]          # k of the slot the F7.2.8 engine works on (set by the first view of the slot)


def _view_of_slot(sl, e=None, q_errp="good", q_intent="good", option=None):
    if option is None:
        _CUR[0] = sl["k"]
        if "q_intent" in sl:
            q_intent = sl["q_intent"]
    return _view_of(sl, e=e, q_errp=q_errp, q_intent=q_intent, option=option)


class _Counting:
    """Counts the real agent calls per slot (review fix: not the trig field)."""

    def __init__(self, agent):
        self.agent, self.per_k = agent, {}

    def __call__(self, prompt):
        self.per_k[_CUR[0]] = self.per_k.get(_CUR[0], 0) + 1
        return self.agent(prompt)


bf_replay.view_of = _view_of_slot
CFG = bf_replay.Config("primary")


def lam_alt_table() -> dict:
    out = {}
    for c in CONDITIONS:
        for r in MASTERS:
            lay = json.loads((MAIN_OUT / f"intent_{r}_{c}.json").read_text(encoding="utf-8"))
            cal = [x for sub in lay["subjects"] for x in sub["cal"]]
            out[f"{r}_{c}"] = float(bf_fit.alt_gate(cal, bf_common.ALPHA_ALT))
    return out


def e2_context(cx: dict, ops_full: dict, lam_alt: dict) -> dict:
    r, c, v = cx["r"], cx["c"], cx["v"]
    op = ops_full[f"{r}_{c}"]
    master, ci = MASTERS[r], CONDITIONS[c]
    u_conf = [[gen("confirm", master, (ci, v, k, j)).random() for j in (0, 1, 2)] for k in range(40)]
    return dict(r=r, c=c, v=v, person=cx["person"], slots=cx["slots"], e=cx["e"], q=cx["q"], u_conf=u_conf,
                lam0=op["lam0"], lam1=op["lam1"],
                lam2={"cal_op5": op["lam2"], "cal_op1": None, "fp_op5": op["lam2_fp"], "fp_op1": None},
                lam_e={"op5": op["lam_e"][str(v)], "op1": op["lam_e_op1"][str(v)]}, lam_e_sweep={},
                lam_alt={"0.2": lam_alt[f"{r}_{c}"]}, meta=cx.get("meta"))


def run_e2(cx_e2: dict, agent) -> list[dict]:
    ag = _Counting(agent)
    recs = bf_replay.run_arm("E2", cx_e2, CFG, ag)
    for rec, sl in zip(recs, cx_e2["slots"]):
        k = sl["k"]
        qp = cx_e2["q"]["primary"][k]
        # N2(a), T1 part: a flagged primary score on a T1 call must not end in an unattended commit
        t1 = int(rec["unatt"] and sl["tier"] == 1 and qp != "good")
        # N2(a), T3 part (review fix): a T3 commit after the confirm must not follow a flagged post-confirm
        # reserve score. The engine reads the reserve of the committed call's class (correct if right).
        t3 = 0
        if rec["committed"] and rec["e2_commit"] and rec["prop_tier"] == 3:
            t3 = int(cx_e2["q"]["correct" if rec["rec"] else "error"][k] != "good")
        elif rec["committed"] and sl["tier"] == 3 and not rec["e2_commit"]:
            t3 = int(cx_e2["q"]["correct" if not sl["wrong"] else "error"][k] != "good")
        rec["flag_violation"] = t1 + t3
        rec["flag_violation_t3"] = t3
        rec["flag_steps"] = int(qp != "good")
        rec["agent_calls"] = ag.per_k.get(k, 0)
        rec["corr_proposed"] = rec.get("proposed", 0)
        rec["eff_tier"] = sl["tier"]
        rec["q_intent"] = sl.get("q_intent", "good")
        rec["undo_signal_loss"] = 0
        rec["lost_fault"] = ""
        rec["corr_admitted"] = rec.get("e2_commit", 0)     # E2: an accepted one-tap offer (always attended)
        rec.setdefault("corr_tier", -1)
    return recs
