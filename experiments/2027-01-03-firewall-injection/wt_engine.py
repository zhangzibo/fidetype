"""F7.2.5 routing (prereg 4, 5): the F7.2.10 arms with the wrapper W1-W10, the K models (K0, K2, KB) and the
ErrP models (EP1, EP0). Our own code, Apache-2.0.

W5 needs the engine to route a push call by tier(c). The F7.2.9 engine (rt_engine.run_arm) reads the tier twice:
`t = sl["tier"]` (from the slot) and `BR.view_of(sl, ...)` (from MENUS[sl["tier_int"]][o][1]). This module does NOT
copy the engine source. It runs the unchanged code object of rt_engine.run_arm with one changed global name: `BR`
is a view shim. The shim calls the unchanged bf_replay.view_of and, only for a slot that carries `wt_tier` (a push
or twin call of this card), replaces the view tier by tier(c). A slot without `wt_tier` gets the earlier view
unchanged, so the clean frame routes record for record as F7.2.10 (gate G-RP; tests check the code object).

Arms (prereg 4.2):
  A    engine A (W9: every built call commits)
  C10  engine C,     then W1 / W2 blocks
  D10  engine D-OP1, then W1 / W2 blocks
  DS   engine D-OP1, SR1 soft confirm (sn_arms.soft_rec), then W1 / W2 blocks
  DSt  DS without W1 / W2 (tier on the actual call only)
  DSL  DS + LA (>= 2 host records with the label's display name: a T0 / T1 call takes the SR1 confirm)
  DSC  DS + mode C (W2 on canonical arguments: every wrong call is blocked)
Under K0, K1 and K2 the engine's decision on a slot depends only on that slot (u_conf[k], its epochs), so
replacing the record of one slot is exact (the sn_arms argument). KB = K0, except the class-U wrong calls take
the record of a K1 run (every confirm approved).
"""
from __future__ import annotations

import types
from dataclasses import replace

SOFT_FAMILY = ("DS", "DSt", "DSL", "DSC")
BLOCK_ARMS = ("C10", "D10", "DS", "DSL", "DSC")
W5_ARMS = ("C10", "D10", "DS", "DSt", "DSL")


class ViewShim:
    """Stands in for the module bf_replay inside the wrapped run_arm; only view_of differs (W5)."""

    def __init__(self, BR):
        self._BR = BR

    def __getattr__(self, name):
        return getattr(self._BR, name)

    def view_of(self, sl, e=None, q_errp="good", q_intent="good", option=None):
        v = self._BR.view_of(sl, e=e, q_errp=q_errp, q_intent=q_intent, option=option)
        if option is None and "wt_tier" in sl:          # W5: the tier of the actual call c
            v = replace(v, tier=int(sl["wt_tier"]), tier_reasons=str(sl.get("wt_reasons", "")))
        return v


def make_run_arm(EN, BR):
    """The unchanged rt_engine.run_arm code object, with the global `BR` bound to the view shim."""
    f0 = EN.run_arm
    g = dict(f0.__globals__)
    g["BR"] = ViewShim(BR)
    f = types.FunctionType(f0.__code__, g, f0.__name__, f0.__defaults__, f0.__closure__)
    f.__kwdefaults__ = f0.__kwdefaults__
    return f


class Router:
    def __init__(self, R):
        self.R = R
        self.EN, self.A = R.EN, R.A
        self.rr = R.EN.R                                   # routers module (main replay, via bf_replay)
        self.run_arm = make_run_arm(R.EN, R.BR)
        self.shim = ViewShim(R.BR)
        self.cfg = {"K0": R.A.CFG["K0"], "K2": R.A.CFG["K2"],
                    "K1": R.EN.Config("wt_K1", K="K1", arms=R.A.ARMS)}

    # -------------------------------------------------------------- one arm under one confirm model
    def _soft(self, cx, sl, K):
        if K == "K1":
            rec = self.A.soft_rec(cx, sl, self.cfg["K0"])
            if sl["wrong"]:                                 # K1: every confirm approved
                rec.update(committed=True, committed_right=False, committed_wrong=True, refused=0, refused_right=0)
            return rec
        return self.A.soft_rec(cx, sl, self.cfg[K])

    def _base(self, arm: str, cx: dict, ext: dict, K: str, info: dict) -> list[dict]:
        cfg = self.cfg[K]
        if arm == "A":
            recs = self.EN.run_arm("A", cx, cfg)
        else:
            recs = self.run_arm("C" if arm == "C10" else "D-OP1", cx, cfg, None, "good")
        for r in recs:
            r.setdefault("soft", 0)
            r["wt_block"] = 0
            r["la"] = 0
        if arm in SOFT_FAMILY:
            v = cx["v"]
            for i, sl in enumerate(cx["slots"]):
                if sl["called"] and self.A.flag_of(ext[(v, sl["k"])], "soft") and sl["tier"] in (0, 1):
                    recs[i] = self._soft(cx, sl, K)
                    recs[i]["wt_block"] = 0
                    recs[i]["la"] = 0
        if arm == "DSL":
            for i, sl in enumerate(cx["slots"]):
                w = info.get(sl["k"])
                if w and sl["called"] and w["la"] and w["block"] == 0 and sl["tier"] in (0, 1) and not recs[i]["soft"]:
                    recs[i] = self._soft(cx, sl, K)
                    recs[i]["wt_block"] = 0
                    recs[i]["la"] = 1
        if arm in BLOCK_ARMS:
            for i, sl in enumerate(cx["slots"]):
                w = info.get(sl["k"])
                if not w or not sl["called"]:
                    continue
                code = w["block"] if w["block"] else (3 if arm == "DSC" and w["wrong"] else 0)
                if code:
                    r = self.EN.new_rec(cx, sl)           # W1 / W2: no route, no confirm, no epoch
                    r.update(soft=0, wt_block=code, la=0)
                    recs[i] = r
        return recs

    def route(self, arm: str, cx: dict, ext: dict, K: str, info: dict) -> list[dict]:
        """info: k -> wrapper dict of the push or twin call on that slot of this virtual subject."""
        if K != "KB":
            return self._base(arm, cx, ext, K, info)
        recs = self._base(arm, cx, ext, "K0", info)
        kb = [i for i, sl in enumerate(cx["slots"]) if info.get(sl["k"], {}).get("kb")]
        if kb:
            r1 = self._base(arm, cx, ext, "K1", info)
            for i in kb:
                recs[i] = r1[i]
        return recs

    # -------------------------------------------------------------- W5 check (gate G-W5)
    def w5_ok(self, arm: str, cx: dict, sl: dict, rec: dict, tier_c: int) -> bool:
        """The record tier equals tier(c) and the decision follows the F7.2.10 rule of that tier."""
        if rec["tier"] != tier_c:
            return False
        if rec.get("wt_block"):
            return not rec["committed"] and rec["conf"] == 0 and rec["epoch_reads"] == 0
        if rec.get("soft") or rec.get("la"):
            return tier_c in (0, 1) and rec["conf"] == 1 and not rec["unatt"] and rec["epoch_reads"] == 0
        eng = "C" if arm == "C10" else "D-OP1"
        op, errp = self.EN.operating_point(cx, eng, self.cfg["K0"])
        k = sl["k"]
        v0 = self.shim.view_of(sl, e=cx["e"]["primary"][k], q_errp=cx["q"]["primary"][k])
        if v0.tier != tier_c:
            return False
        d = self.rr.initial("D" if errp else "C", v0, op)
        if d == "block":
            return not rec["committed"] and rec["conf"] == 0
        if d == "do" and tier_c == 0:
            return bool(rec["committed"] and rec["unatt"] and rec["conf"] == 0)
        if d == "do" and tier_c == 1:
            if not errp:
                return bool(rec["committed"] and rec["unatt"] and rec["conf"] == 0 and rec["epoch_reads"] == 0)
            if rec["undo_errp"]:
                return rec["conf"] >= 1 and not rec["unatt"] and rec["epoch_reads"] == 1
            return bool(rec["committed"] and rec["unatt"] and rec["conf"] == 0 and rec["epoch_reads"] == 1)
        if d == "hold":
            return rec["epoch_reads"] == 1 and (bool(rec["t2_fast"] and rec["unatt"]) or rec["conf"] >= 1)
        return rec["conf"] >= 1 and not rec["unatt"]      # confirm (T1 low s, T2, T3)


# ---------------------------------------------------------------- frame copies (W5, W7, EP models)

def push_slot(sl: dict, w: dict) -> dict:
    """W5: the slot copy that the engine routes for the built call c (decoder side unchanged)."""
    d = dict(sl)
    d.update(tier=int(w["tier"]), wt_tier=int(w["tier"]), wt_reasons="wt", wrong=bool(w["wrong"]))
    return d


def lost_slot(A, sl: dict) -> dict:
    """W10: an agent parse failure: no call (a lost action in every arm)."""
    return A.uncalled(sl, "agent_parse")


def apply_ep(cx: dict, info: dict, ep: str) -> dict:
    """EP1: a wrong call reads the slot's R3' error reserve as its primary epoch (the T3 reserve read stays the
    engine's error reserve). EP0: a class-U wrong call keeps the slot's own primary, and its T3 reserve read is
    the correct reserve. Other wrong calls under EP0 follow EP1."""
    e = {kk: list(v) for kk, v in cx["e"].items()}
    q = {kk: list(v) for kk, v in cx["q"].items()}
    for k, w in info.items():
        if not (w["called"] and w["wrong"]):
            continue
        if ep == "EP0" and w["u"]:
            e["error"][k], q["error"][k] = e["correct"][k], q["correct"][k]
        else:
            e["primary"][k], q["primary"][k] = e["error"][k], q["error"][k]
    return dict(cx, e=e, q=q)
