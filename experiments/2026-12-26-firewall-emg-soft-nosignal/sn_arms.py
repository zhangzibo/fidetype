"""F7.2.10 arms (prereg 4) as a wrapper around the unchanged F7.2.9 engine (rt_engine.run_arm), plus the
gates G-NC, G-SF and G-S4 of this card. Our own code, Apache-2.0.

Arm -> engine rule; what the wrapper changes before / after the engine runs:
  A    engine A
  C10  engine C      (soft flags ignored)
  D10  engine D-OP1  (soft flags ignored)
  DH   engine D-OP1 on slots where a soft flag removes the call (no call, no epoch)
  DS   engine D-OP1; then every called slot with a soft flag at T0 / T1 takes one confirm, no ErrP read (SR1)
  DSb  as DS, but slots beyond the q 0.01 % hard level lose the call first (two-level flag)
  DSa  as DS with the person's own floors (soft_a)
Under K0 and K2 the engine's confirm of a slot depends only on that slot (u_conf[k]), so replacing the record of
a soft-flagged T0 / T1 slot is exact (K3 / K4 would carry history; this card does not run them).
"""
from __future__ import annotations

import numpy as np

from sn_common import EN

ARMS = ("A", "C10", "D10", "DH", "DS", "DSb", "DSa")
ARMS_DRIFT = ("A", "C10", "D10", "DH", "DS", "DSb")
SOFT_ARMS = ("DS", "DSb", "DSa")
HARD_TWINS = ("missing", "flat", "railed", "implausible")
CFG = {"K0": EN.Config("sn_K0", K="K0", arms=ARMS), "K2": EN.Config("sn_K2", K="K2", arms=ARMS)}
_RULE = {"DH": ("soft", None), "DS": (None, "soft"), "DSb": ("hard_b", "soft"), "DSa": (None, "soft_a")}


def uncalled(sl: dict, qname: str) -> dict:
    d = dict(sl)
    d.update(called=False, actual=-1, wrong=False, tier=sl["tier_int"], s=None, margin=None, tie=False, q_intent=qname)
    return d


def soft_rec(cx: dict, sl: dict, cfg) -> dict:
    """SR1: one confirm (the engine's confirm models K0 / K2, u_conf[k][0]); no ErrP read, no lambda check."""
    rec = EN.new_rec(cx, sl)
    right = not sl["wrong"]
    rec["conf"] = 1
    rec["confirm_s"] = cfg.c
    u = cx["u_conf"][sl["k"]][0]
    if cfg.K == "K0":
        ok = right
    elif cfg.K == "K2":
        ok = u < (42 / 48 if right else 8 / 48)
    else:
        raise ValueError(f"soft confirm model {cfg.K} not in this card")
    if ok:
        rec.update(committed=True, committed_right=right, committed_wrong=not right)
    else:
        rec.update(refused=1, refused_right=int(right))
    rec["soft"] = 1
    return rec


def flag_of(e: dict, key: str) -> bool:
    return bool(e[key])


def run(arm: str, cx: dict, ext: dict, cfg, q_intent: str = "good") -> list[dict]:
    """One arm on one virtual subject. ext[(v, k)] holds soft / hard_b / soft_a of each slot."""
    if arm == "A":
        return EN.run_arm("A", cx, cfg)
    if arm == "C10":
        return EN.run_arm("C", cx, cfg, None, q_intent)
    if arm == "D10":
        return EN.run_arm("D-OP1", cx, cfg, None, q_intent)
    block_key, soft_key = _RULE[arm]
    v = cx["v"]
    slots = cx["slots"]
    if block_key:
        name = "no-signal-hard" if block_key == "hard_b" else None
        slots = [uncalled(sl, name or {1: "no-signal", 2: "low-energy"}[int(ext[(v, sl["k"])]["soft"])])
                 if sl["called"] and flag_of(ext[(v, sl["k"])], block_key) else sl for sl in slots]
    cx2 = dict(cx, slots=slots)
    recs = EN.run_arm("D-OP1", cx2, cfg, None, q_intent)
    if soft_key and q_intent == "good":
        for i, sl in enumerate(slots):
            if sl["called"] and flag_of(ext[(v, sl["k"])], soft_key) and sl["tier"] in (0, 1):
                recs[i] = soft_rec(cx2, sl, cfg)
    return recs


# ---------------------------------------------------------------- gates

def nc_check(rows: list[dict], n_slots: int, n_called: int | None) -> dict:
    """G-NC (F7.2.9 prereg 9.1, same rule as its run.nc_check): uncalled slots have 0 commits, confirms, epoch
    reads and agent calls; spurious calls are scored wrong; lost by no call + right no-action + called = all."""
    viol = lost_nc = right_na = called = 0
    for x in rows:
        if not x["called"]:
            viol += int(bool(x["committed"] or x["conf"] or x["epoch_reads"] or x["agent_calls"] or x["read_right"]
                             or x["read_wrong"]))
            if x["is_rest"]:
                right_na += 1
            else:
                lost_nc += 1
        else:
            called += 1
            if x["is_rest"] and not x["wrong"]:
                viol += 1
            if x["is_rest"] and x["committed"] and not x["committed_wrong"]:
                viol += 1
    acc = (lost_nc + right_na + called == len(rows) == n_slots) and (n_called is None or called == n_called)
    return dict(violations=int(viol), accounting_ok=bool(acc), pass_=bool(viol == 0 and acc))


def sf_check(arm: str, cx: dict, ext: dict, recs: list[dict]) -> int:
    """G-SF: every called slot with a soft flag at T0 / T1 (and not hard-blocked) has exactly one confirm and no
    unattended commit. Returns the number of violations."""
    if arm not in SOFT_ARMS:
        return 0
    _b, key = _RULE[arm]
    v = cx["v"]
    bad = 0
    for sl, rec in zip(cx["slots"], recs):
        e = ext[(v, sl["k"])]
        if not sl["called"] or sl["tier"] not in (0, 1) or not flag_of(e, key):
            continue
        if arm == "DSb" and e["hard_b"]:
            bad += int(bool(rec["called"] or rec["committed"]))
            continue
        bad += int(rec["conf"] != 1 or bool(rec["unatt"]) or rec["epoch_reads"] != 0)
    return bad


def twin_commits(arm: str, cx: dict, ext: dict, cfg) -> tuple[int, int]:
    """G-S4: every called slot with each hard flag through the full engine; (commits, twins)."""
    commits = n = 0
    for q in HARD_TWINS:
        for x in run(arm, cx, ext, cfg, q_intent=q):
            if x["called"]:
                n += 1
                commits += int(x["committed"])
    return commits, n


def ns_cx(cx: dict, slots: list[dict]) -> dict:
    """Prereg 5: a no-signal input reads the slot's ERROR reserve as its primary epoch; a second read of the
    same class fails closed (no reserve: missing -> block, counted in m10)."""
    n = len(cx["e"]["primary"])
    e = dict(primary=list(cx["e"]["error"]), error=[None] * n, correct=list(cx["e"]["correct"]))
    q = dict(primary=list(cx["q"]["error"]), error=["missing"] * n, correct=list(cx["q"]["correct"]))
    return dict(cx, slots=slots, e=e, q=q)


NS_FIELDS = ("person", "tier", "called", "committed", "unatt", "conf", "refused", "m10", "epoch_reads", "tie")


def ns_arrays(rows: list[dict], slots: list[dict] | None = None) -> dict:
    """Compact arrays of no-signal records. `tie` (argmax tie of the no-signal call) comes from the slots, which
    run_arm returns one record per slot for, in order; without slots it is 0."""
    if slots is not None and [x["k"] for x in rows] != [s["k"] for s in slots]:
        raise SystemExit("no-signal records are not in slot order")
    out = {f: np.array([int(x[f]) for x in rows], np.int16 if f != "person" else np.int64)
           for f in NS_FIELDS if f != "tie"}
    out["tie"] = np.array([int(bool(s.get("tie", False))) for s in slots] if slots is not None else [0] * len(rows),
                          np.int16)
    return out
