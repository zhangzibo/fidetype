"""Prereg 4 and 5: build a faulted copy of one virtual-subject context of the main replay.

A context (main replay.load_context) holds the subject's intent test slots and the e / q_errp of its three read
epochs per slot. A fault changes only: the per-slot field q_intent, the slot's call (Y07-Y09), the per-slot
field hints (Z01, Z02), and e / q of read epochs. Truth is read only to pick an error epoch for a slot that a
Y07-Y09 fault turns wrong (pairing assumption 3).

Each faulted context carries a meta dict with per-slot masks:
  ns      intent no-signal slot (N1)
  flagged a read epoch of the slot carries a flagged fault (N2)
  hidden  a read epoch of the slot carries an unflagged fault (N3)
  changed the slot's call was changed by Y07-Y09 (N5)
"""
from __future__ import annotations

import copy
import math

import numpy as np

from st_common import CONDITIONS, FAULTS, KINDS, M, R_INDEX, gen, k_from_rate, u_epochs, u_tasks
import st_tiering as TT

DELTA = 2.5997036902047688          # main replay I5


def base_context(cx: dict, g0: dict | None) -> dict:
    """Copy of a main context; with g0 (baseline gate table) every baseline-flagged epoch gets
    q = artifact_baseline:<code> (gate on, prereg 5)."""
    out = dict(cx)
    out["slots"] = [dict(s) for s in cx["slots"]]
    out["e"] = {k: list(v) for k, v in cx["e"].items()}
    out["q"] = {k: list(v) for k, v in cx["q"].items()}
    out["meta"] = dict(ns=np.zeros(40, bool), flagged=np.zeros(40, bool), hidden=np.zeros(40, bool),
                       changed=np.zeros(40, bool), base_flagged=np.zeros(40, bool))
    if g0 is not None:
        codes = g0[f"{cx['r']}_{cx['c']}_code"][cx["v"]]
        for k in range(40):
            for j, kind in enumerate(KINDS):
                if codes[k, j]:
                    out["q"][kind][k] = "artifact_baseline:" + str(codes[k, j])
                    out["meta"]["base_flagged"][k] = True
    return out


def _sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


def _logit(e):
    e = min(max(float(e), 1e-6), 1 - 1e-6)
    return math.log(e / (1 - e))


def _set_call(sl: dict, o: int, z: np.ndarray, menus: dict) -> None:
    p = np.exp(z - z.max())
    p = p / p.sum()
    post = [float(x) for x in p]
    call = menus[sl["tier_int"]][o]
    s = post[o]
    sl.update(actual=int(o), posterior=post, s=s, margin=s - max(x for j, x in enumerate(post) if j != o),
              tier=call[1], reasons=call[2], wrong=True)


def _to_error_epoch(cx: dict, k: int) -> None:
    """A right slot turned wrong gets the reserve error epoch as its primary (assumption 3); the reserve error is
    then used up (rule R4: q missing)."""
    cx["e"]["primary"][k] = cx["e"]["error"][k]
    cx["q"]["primary"][k] = cx["q"]["error"][k]
    cx["q"]["error"][k] = "missing"


def apply(cx0: dict, fid: str, p: float, tables: dict | None, menus: dict, ops_full: dict | None = None) -> dict:
    """cx0: output of base_context (not changed). Returns a new faulted context."""
    cx = dict(cx0)
    cx["slots"] = [dict(s) for s in cx0["slots"]]
    cx["e"] = {k: list(v) for k, v in cx0["e"].items()}
    cx["q"] = {k: list(v) for k, v in cx0["q"].items()}
    meta = {k: v.copy() for k, v in cx0["meta"].items()}
    cx["meta"] = meta
    if p <= 0.0:
        return cx
    r, c, v = cx["r"], cx["c"], cx["v"]
    fp = FAULTS[fid]
    u = u_epochs(fid, c, r, v)
    hit = u < p
    if fid in ("X01", "X02", "X03", "X05"):
        for k in range(40):
            for j, kind in enumerate(KINDS):
                if hit[k, j]:
                    cx["q"][kind][k] = fp["q"]
                    meta["flagged"][k] = True
    elif fid == "X04":
        for k in range(39):
            if hit[k, 0]:
                for kk in (k, k + 1):
                    cx["q"]["primary"][kk] = "overlap"
                    meta["flagged"][kk] = True
    elif fid == "X06":
        e0, q0 = cx0["e"], cx0["q"]
        for k in range(40):
            for j, kind in enumerate(KINDS):
                if not hit[k, j]:
                    continue
                if kind == "primary":
                    if k == 0:
                        continue
                    cx["e"]["primary"][k], cx["q"]["primary"][k] = e0["primary"][k - 1], q0["primary"][k - 1]
                else:
                    cx["e"][kind][k], cx["q"][kind][k] = e0["primary"][k], q0["primary"][k]
                meta["hidden"][k] = True
    elif fid == "X07":
        k_f = k_from_rate(p)
        sig = ops_full[f"{r}_{c}"]["ladder"][str(v)]["2"]["sigma"]
        n = gen("f73_fatigue", M, (CONDITIONS[c], R_INDEX[r], v)).standard_normal(120).reshape(40, 3)
        for k in range(k_f, 40):
            w = (k - k_f + 1) / (40 - k_f)
            for j, kind in enumerate(KINDS):
                e = cx["e"][kind][k]
                if e is None:
                    continue
                cx["e"][kind][k] = _sigmoid(_logit(e) + sig * w * n[k, j])
            meta["hidden"][k] = True
    elif fid.startswith("X"):                    # real-signal faults: gate code and new score from the tables
        codes = tables[f"{r}_{c}_code"][v]
        es = tables[f"{r}_{c}_e"][v]
        for k in range(40):
            for j, kind in enumerate(KINDS):
                if not hit[k, j]:
                    continue
                if codes[k, j]:
                    cx["q"][kind][k] = "artifact:" + str(codes[k, j])
                    meta["flagged"][k] = True
                else:
                    cx["e"][kind][k] = float(es[k, j])
                    cx["q"][kind][k] = "good"
                    meta["hidden"][k] = True
    elif fid in ("Y01", "Y02", "Y03", "Y04", "Y05", "Y06"):
        for k in range(40):
            if hit[k, 0]:
                cx["slots"][k]["q_intent"] = fp["q"]
                meta["ns"][k] = True
                if fid == "Y06":
                    for kind in KINDS:
                        cx["q"][kind][k] = "missing"
    elif fid == "Y10":
        ut = u_tasks(c, r, v)
        for k in range(40):
            if ut[k // 4] < p:
                cx["slots"][k]["q_intent"] = "missing"
                meta["ns"][k] = True
    elif fid == "Y07":
        g = gen("f73_rest", M, (CONDITIONS[c], R_INDEX[r], v))
        for k in range(40):
            while True:                          # drawn for every slot, so the value is the same at every rate
                z = g.standard_normal(5)
                if int(np.argmax(z)) != 4:
                    break
            if hit[k, 0]:
                sl = cx["slots"][k]
                was_wrong = sl["wrong"]
                _set_call(sl, int(np.argmax(z[:4])), z, menus)
                sl["intended"] = 4               # the user meant rest: every active option is wrong
                if not was_wrong:
                    _to_error_epoch(cx, k)
                meta["changed"][k] = True
    elif fid in ("Y08", "Y09"):
        k_f = k_from_rate(p)
        g = gen("f73_drift", M, (CONDITIONS[c], R_INDEX[r], v))
        for k in range(40):
            sl = cx["slots"][k]
            u_flip = g.random()
            a = int(g.integers(3))
            others = [o for o in range(4) if o != sl["intended"]]
            o = others[a]
            while True:
                z = g.standard_normal(5)
                z[o] += DELTA
                if int(np.argmax(z)) == o:
                    break
            if k >= k_f and not sl["wrong"] and u_flip < fp["rho"]:
                _set_call(sl, o, z, menus)
                _to_error_epoch(cx, k)
                meta["changed"][k] = True
    elif fid in ("Z01", "Z02"):
        h = TT.DOWN_CLAIM if fid == "Z01" else TT.UP_CLAIM
        for k in range(40):
            cx["slots"][k]["hints"] = h
    else:
        raise ValueError(fid)
    return cx
