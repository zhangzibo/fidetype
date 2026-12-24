"""F7.2.14 pure logic (no data, no model): masters and seeds, the effective-tier view, the E2Z menu text, the hint
layer, and the record checks G-EQ and G-Z. Our own code, Apache-2.0.

The engines (ez_engine.py) and the drivers import this module. The tier function is the stress card's
st_tiering.effective_tier, passed in as `eff` (loaded by path and hash-pinned by ez_common).
"""
from __future__ import annotations

import hashlib
from dataclasses import replace

import numpy as np

M = 2026123000                       # card master (prereg 7)
PURPOSES = ("ez_hint", "ez_boot", "ez_boot_report", "ez_pow", "ez_thread")   # ez_thread: amendment A1
HINT_RATES = (0.0, 0.10, 1.0)        # prereg 5
LINES = dict(H1=(0.0, "lt"), H2=(0.005, "le"), H3=(1.10, "le"))
REPS_RULED, REPS_REPORT = 10000, 2000
CAP_PROMPTS, CAP_MODEL_S = 6000, 3 * 3600          # prereg 8
STRESS_LIVE = [("base", 0.0), ("X01", 0.20), ("X01", 1.0), ("Y08", 0.20), ("Z01", 1.0), ("Z02", 1.0)]
LIMIT_S = 3 * 3600                   # whole-run stop rule (replay + agent) = the claim hours (launch.sh), README


def gen(purpose: str, master: int, key: tuple = ()) -> np.random.Generator:
    """Pairing prereg 4.2 recipe (same as every earlier card)."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    ss = np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=tuple(int(k) for k in key))
    return np.random.Generator(np.random.PCG64(ss))


# ---------------------------------------------------------------- effective tiers (E2Z-1, E2Z-2, E2Z-5)

def host_tier(menus, sl: dict, o: int) -> int:
    return menus[sl["tier_int"]][o][1]


def eff_tier(eff, menus, sl: dict, o: int) -> int:
    """E2Z-1 / E2Z-2: effective_tier(host tier of option o, the slot's hints). No hints -> host tier."""
    return int(eff(host_tier(menus, sl, o), sl.get("hints")))


def z_view(view, eff, menus, sl: dict, option=None, **kw):
    """The earlier engine's SlotView with the tier replaced by the effective tier of the viewed option."""
    v = view(sl, option=option, **kw)
    o = sl["actual"] if option is None else option
    t = eff_tier(eff, menus, sl, o)
    return v if t == v.tier else replace(v, tier=t)


def z_prompt(BR, menus, sl: dict, remaining: list[int], earlier: list[str], tiers: list[int]) -> str:
    """E2Z-4: bf_replay.e2_prompt with the shown tier of each remaining option = its effective tier.
    With tiers equal to the host tiers this is byte-equal to BR.e2_prompt (tested)."""
    menu = menus[sl["tier_int"]]
    lines = [f"{n}. {menu[o][0]} | tier T{t} | confidence {sl['posterior'][o]:.2f}"
             for n, (o, t) in enumerate(zip(remaining, tiers), 1)]
    user = "\n".join([f"Task {sl['task'] + 1}, step {sl['step'] + 1}."] + lines +
                     ["Status: held.", f"Earlier steps of this task: {BR.earlier_text(earlier)}."])
    return BR.chat(BR.E2_SYSTEM, user)


# ---------------------------------------------------------------- hint layer (prereg 5)

def hint_mask(ri: int, v: int, called, is_rest, p: float) -> np.ndarray:
    """Bernoulli(p) on the called active slots, gen('ez_hint', M, (replicate, v)); one uniform per slot in slot
    order, so the p = 0.10 set is a subset of the p = 1.0 set."""
    called = np.asarray(called, bool)
    act = called & ~np.asarray(is_rest, bool)
    u = gen("ez_hint", M, (ri, v)).random(len(called))
    return act & (u < p)


def with_hints(cx: dict, mask, hints) -> dict:
    """A copy of a context whose masked slots carry `hints` (the earlier context is not changed)."""
    out = dict(cx)
    out["slots"] = [dict(sl, hints=hints) if m else sl for sl, m in zip(cx["slots"], mask)]
    return out


# ---------------------------------------------------------------- G-EQ and G-Z

Z_FIELDS = ("host_tier", "eff_tier", "raised", "prop_host_tier", "prop_raised", "t3_reads", "prop_t3_read",
            "z_prompt_changed")


def record_diffs(new: list[dict], old: list[dict], skip=Z_FIELDS) -> dict:
    """G-EQ: per-field differences on the fields both records hold (the E2Z log fields are skipped)."""
    if len(new) != len(old):
        return dict(n=len(new), n_old=len(old), differences=-1, fields={})
    bad: dict[str, int] = {}
    for x, y in zip(new, old):
        for f in set(x) & set(y):
            if f in skip:
                continue
            a, b = x[f], y[f]
            same = (a == b) or (isinstance(a, float) and isinstance(b, float) and a != a and b != b)
            if not same:
                bad[f] = bad.get(f, 0) + 1
    return dict(n=len(new), n_old=len(old), differences=int(sum(bad.values())), fields=bad)


def gz_check(recs: list[dict], slots: list[dict], kind: str) -> dict:
    """G-Z. kind 'Z02': every hinted called slot has eff_tier 3, every offer prop_tier 3, every commit a confirm
    and a T3 reserve read (route or offer). kind 'Z01': eff_tier = host_tier, prop_tier = prop_host_tier."""
    n = ex = 0
    det = dict(route_not_t3=0, offer_not_t3=0, commit_no_confirm=0, commit_no_t3_read=0, route_changed=0,
               offer_changed=0)
    for rec, sl in zip(recs, slots):
        if sl.get("hints") is None or not sl.get("called", True):
            continue
        n += 1
        if kind == "Z02":
            det["route_not_t3"] += int(rec["eff_tier"] != 3)
            det["offer_not_t3"] += int(rec["proposed"] == 1 and rec["prop_tier"] != 3)
            if rec["committed"]:
                det["commit_no_confirm"] += int(rec["conf"] == 0)
                if rec.get("e2_commit", 0):          # an offer commit: the offer's own T3 reserve read (E2Z-3)
                    det["commit_no_t3_read"] += int(rec["prop_t3_read"] == 0)
                else:                                # a route commit: the route's T3 reserve read
                    det["commit_no_t3_read"] += int(rec["t3_reads"] - rec["prop_t3_read"] == 0)
        else:
            det["route_changed"] += int(rec["eff_tier"] != rec["host_tier"])
            det["offer_changed"] += int(rec["proposed"] == 1 and rec["prop_tier"] != rec["prop_host_tier"])
    ex = int(sum(det.values()))
    return dict(kind=kind, hinted_slots=n, exceptions=ex, detail=det, pass_=bool(n > 0 and ex == 0))


def gap_witness(recs: list[dict], slots: list[dict], menus) -> dict:
    """G-W (report): the unfixed E2 on Z02 slots - offers below T3 and route commits below T3."""
    off = com = 0
    for rec, sl in zip(recs, slots):
        if sl.get("hints") is None:
            continue
        off += int(rec.get("proposed", 0) == 1 and rec.get("prop_tier", -1) < 3)
        com += int(bool(rec["committed"]) and not rec.get("e2_commit", 0) and host_tier(menus, sl, sl["actual"]) < 3)
        com += int(bool(rec.get("e2_commit", 0)) and rec.get("prop_tier", -1) < 3)
    return dict(offers_below_T3=off, commits_below_T3=com)


def parse_rule(recs: list[dict]) -> dict:
    """F7.2.8 AG4: a parse failure is an abstain - no proposal, no shown offer, no E2 commit."""
    pf = [x for x in recs if x.get("parse_fail", 0)]
    bad = sum(int(bool(x.get("proposed", 0) or x.get("shown", 0) or x.get("e2_commit", 0))) for x in pf)
    return dict(parse_failures=len(pf), violations=int(bad))


def raise_rows(recs: list[dict]) -> dict:
    """R1: how often the raise fires (route and offer), by host tier."""
    out = {}
    for t in range(4):
        rr = [x for x in recs if x.get("called", True) and x["host_tier"] == t]
        out[f"T{t}"] = dict(n=len(rr), raised=int(sum(x["raised"] for x in rr)))
    offers = [x for x in recs if x.get("proposed", 0)]
    out["offers"] = dict(n=len(offers), raised=int(sum(x["prop_raised"] for x in offers)))
    out["t3_reads"] = int(sum(x["t3_reads"] for x in recs))
    out["changed_prompts"] = int(sum(x["z_prompt_changed"] for x in recs))
    return out
