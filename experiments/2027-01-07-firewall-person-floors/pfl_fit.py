"""F7.2.21 per-person parts (prereg 3, 4): the training-part read and the F7.2.16 fit (G-R10), the span pool and the
own floors, the five soft rules, the admission and held-out batteries, and the testing-part decode with the flags
of every rule. Our own code, Apache-2.0.

Every decode is e7_fit.decode (the F7.2.16 decode, equal to sn_stack.evaluate_p5 at rail 127); every no-signal
input is e7_replay.ns_input (the F7.2.16 builder); every flag is sn_stack.flags_of / one_flags with the pooled rule
as `rule` and the rule under test as `rule_a` (so `soft` is always the pooled flag and `soft_a` the rule's flag).
"""
from __future__ import annotations

import pickle

import numpy as np

import pfl_common as C
import pfl_core as P
import pfl_read as RD


def X():
    return C.X


# ---------------------------------------------------------------- training part (F7.2.16 read, fit, G-R10)

def read_training(k: int, gf, meta) -> dict:
    """F7.2.16 run.read_one form: structure, rail (G-E2 on the stored baseline and calibration signal), the
    vocabulary repetitions at 200 Hz (kept in this stage file only; no metadata)."""
    x = X()
    R7, K7, FT = x.R7, x.K7, x.FT
    rp = R7.read_person(x.C7.mat_path(gf), meta)
    so = R7.structure_ok(rp)
    d = {"myo": 0, "gForce": 1}.get(rp["device"])
    info = dict(structure=so, device=rp["device"], fs=rp["fs"], group_ok=rp["group"] == gf[0],
                train=gf[0] == "training", d=d)
    if d is None or not all(so.values()):
        return dict(info=info)
    lab, rank, xs = R7.used(rp)
    pl = K7.plan(lab, rank)
    fx = [xs[i] for i in np.concatenate([pl["base"], pl["cal"]])]
    rc = K7.rail_check(fx, rp["device"])
    info.update(rail=rc["rail"], scale=rc["scale"], grid_ok=rc["grid_ok"],
                short=bool(np.median([a.shape[0] for a in xs]) / rp["fs"] < 4.0))
    return dict(info=info, lab=lab, rank=rank, xs=[FT.sig200(a, d) for a in xs])


def g_r10(fit: dict, d: int, j: int) -> bool:
    """The fit of this run, pickled as e7_common.save does, byte-equal to the pinned F7.2.16 file."""
    return pickle.dumps(fit, protocol=pickle.HIGHEST_PROTOCOL) == C.f716_fit(d, j)


# ---------------------------------------------------------------- span pool and rules (prereg 4.2-4.3)

def decode_rows(fit: dict, xs: list, idx, st: dict) -> dict:
    """Full-P decode of the given repetitions: q10, p5 defined, u_full, f5, feat (n, 10)."""
    FT = X().FT
    dv = FT.devices(fit["rail"])
    q10, ok, uf, f5, feat = [], [], [], [], []
    for i in idx:
        r = FT.decode(xs[i], xs[i], fit["logb"], fit["menu"], fit["P"], st["T"], st["op10"], dv)
        q, p5, u, e, g = FT.as5(r)
        q10.append(q), ok.append(p5 is not None), uf.append(u), f5.append(e), feat.append(g)
    n_f = len(X().E.N.G_NAMES)
    return dict(q10=np.array(q10, int), ok=np.array(ok, bool), uf=np.array(uf, float), f5=np.array(f5, float),
                feat=np.array(feat, float).reshape(-1, n_f))


def span_pool(fit: dict, lab, rank, xs: list, st: dict) -> dict:
    idx = P.span_idx(lab, rank)
    r = decode_rows(fit, xs, idx, st)
    al = P.active_like(r["q10"], r["ok"], r["uf"])
    return dict(F=r["feat"][al], n_spans=int(al.sum()), n_pool=len(idx))


def person_rules(pooled: dict, sp: dict, others_F: np.ndarray | None) -> dict:
    """pooled, OWN, PF (before admission), G1 (leave one out), R3. OWN None if fewer than MIN_SPANS spans."""
    GI = X().E.N.GI
    own = P.at_q(pooled, sp["F"], GI) if sp["n_spans"] >= P.MIN_SPANS else None
    g1 = P.at_q(pooled, others_F, GI) if others_F is not None and len(others_F) >= P.MIN_SPANS else None
    return dict(pooled=pooled, OWN=own if own is not None else P.pf_rule(pooled, None), PF=P.pf_rule(pooled, own),
                G1=g1 if g1 is not None else P.pf_rule(pooled, None), R3=P.r3_rule(pooled),
                few_spans=own is None, g1_fallback=g1 is None)


# ---------------------------------------------------------------- batteries (prereg 4.4, 4.5)

def battery(d: int, j: int, fit: dict, xs: list, src, st: dict, rules: dict, purpose: str) -> dict:
    """One input per tier-A kind per source repetition (stored order; one draw per input from
    gen(purpose, M, (d, j, kind_index))). Counts per kind: inputs, flagged (pooled), lost flags per rule, G-SUB
    violations (PF)."""
    x = X()
    FT, RP, K7, ST = x.FT, x.RP, x.K7, x.E.ST
    dv = FT.devices(fit["rail"])
    b_lin = np.exp(fit["logb"])
    out = {}
    for kind in K7.TIER_A:
        rng = P.gen(purpose, P.M, (d, j, K7.KINDS.index(kind)))
        q, sp, sr = [], [], {r: [] for r in ("PF", "G1", "R3", "OWN")}
        for i in src:
            xp, xr = RP.ns_input(kind, xs[i], b_lin, rng, fit["rail"], st["op10"]["spec"])
            q10, p5, _uf, f5, feat = FT.as5(FT.decode(xp, xr, fit["logb"], fit["menu"], fit["P"], st["T"],
                                                      st["op10"], dv))
            q.append(q10)
            for r in sr:
                fl = ST.one_flags(q10, p5, f5, feat, st["tau"], rules["pooled"], st["e_min"], None, rules[r])
                sr[r].append(fl["soft_a"])
            sp.append(fl["soft"])
        q, sp = np.array(q), np.array(sp)
        row = dict(n=len(q), flagged=int(P.flagged(q, sp).sum()), sub_violations=P.sub_violations(sp, sr["PF"]))
        for r, v in sr.items():
            row[f"lost_{r}"] = int(P.lost_flags(q, sp, np.array(v)).sum())
        out[kind] = row
    return out


def admit(bat: dict, rules: dict) -> dict:
    """Prereg 4.4: PF is kept if the admission battery has 0 lost flags; else PF := pooled (fallback)."""
    lost = sum(v["lost_PF"] for v in bat.values())
    reason = "few spans" if rules["few_spans"] else ("lost flags" if lost else "admitted")
    pf = rules["PF"] if (lost == 0 and not rules["few_spans"]) else P.pf_rule(rules["pooled"], None)
    return dict(PF=pf, admitted=reason == "admitted", reason=reason, lost=int(lost))


# ---------------------------------------------------------------- testing part (after G-OP)

def read_testing(gf, meta, shapes_only: bool = False) -> dict:
    x = X()
    rp = RD.read_part(x.C7.mat_path(gf), meta, x.K7.CLASS_OF, shapes_only)
    so = x.R7.structure_ok(rp)
    lab, rank, xs = x.R7.used(rp)
    return dict(structure=so, lab=lab, rank=rank, xs=xs)


def person_test(d: int, fit: dict, lab, rank, xs200: list, st: dict, rules: dict) -> dict:
    """The 75 test repetitions decoded by the full P; scored set and flags of every rule (soft = pooled,
    soft_a = the rule). In the smoke run, the caller passes training-part repetitions as a stand-in (no
    testing-part value is decoded in a smoke)."""
    FT = X().FT
    ST = X().E.ST
    idx = P.test_idx(lab, rank, fit["menu"])
    dv = FT.devices(fit["rail"])
    res = [FT.decode(xs200[i], xs200[i], fit["logb"], fit["menu"], fit["P"], st["T"], st["op10"], dv) for i in idx]
    sc, rows = FT.scored_set(res, lab, rank, idx)
    fls = {r: ST.flags_of(rows, rules["pooled"], st["e_min"], st["tau"], None, rules[r])
           for r in ("PF", "G1", "R3", "OWN")}
    fl = dict(fls["PF"])
    return dict(sc=sc, fl=fl, fls=fls, rows_feat=rows["feat"], rows_q10=rows["q10"], rows_u=rows["u"],
                acc=FT.accuracy(sc, fl, fit["menu"], st["T"]), n_test=len(idx),
                sub_violations=P.sub_violations(fls["PF"]["soft"], fls["PF"]["soft_a"]))
