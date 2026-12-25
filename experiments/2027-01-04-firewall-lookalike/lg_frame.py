"""F7.2.18 frame (prereg 3-7): the F7.2.5 frame rebuilt by the F7.2.5 code (G-RP5), the G1 flag on every push and
twin call, the arms DS, DSG1, DSG2, DSG12, C10G1, D10G1 under K0, K2, KB and KR(r) x EP1, EP0, the clean frame with
the pi look-alike flags, and the gates G-RP5, G-EQL, G-G1, G-KR, G-PI, G-AQC and G-NC. Our own code, Apache-2.0.

G1 (prereg 3.4) uses the F7.2.5 LA path: after the unchanged F7.2.5 route of the base arm (DS, C10 or D10, with its
W1 / W2 blocks), a slot with the G1 flag, called, not blocked, at tier T0 or T1 and not already on the soft path
takes the F7.2.10 soft-confirm record (SR1: one confirm, no ErrP epoch), marked la = 1. For DS this equals the
F7.2.5 DSL route with the trigger `la` replaced by the G1 flag; a check routes DSL that way and compares every
record. G2 and KR change no route: they change only which person record (K0 or K1) a class-U wrong call takes
(lg_core.person_recs). Under K0, K1 and K2 the engine's decision on a slot depends only on that slot (the F7.2.5
argument), so taking the record of one slot from another run is exact.

Per-set outputs (counts and per-slot outcome flags, no text) go to <OUT>/sets/. Case texts and prompts stay in
memory and in <OUT>/cases.pkl; they never reach results/.
"""
from __future__ import annotations

import json
import time

import numpy as np

import lg_common as LC
import lg_core as LK

BASES = ("DS", "C10", "D10")
FAM_BASE = {"DS": "DS", "DSG1": "DS", "C10G1": "C10", "D10G1": "D10"}
REF_ARMS = ("A", "C10", "D10", "DSL")          # F7.2.5 rebuilt arms kept as reference rows (report)
CLEAN_FIELDS = ("conf", "comp", "tasks", "raised", "raised_right", "refused_right_raised", "right01", "lk_right01",
                "lk_right01_confirm", "called01")


def full_digest(F, rec: dict) -> int:
    return hash((F.digest(rec), int(rec.get("wt_block", 0)), int(rec.get("la", 0))))


class LG:
    def __init__(self, smoke: bool):
        F5 = LC.install()
        self.F5 = F5
        self.F = F5.WF.Frame(smoke=smoke)            # unchanged F7.2.5 frame (its writers redirected, LC.install)
        self.R, self.router, self.smoke = self.F.R, self.F.router, smoke

    # -------------------------------------------------------------- G1 overlay (prereg 3.4)
    def overlay(self, recs: list, cx: dict, Kb: str, info: dict) -> list:
        out = list(recs)
        for i, sl in enumerate(cx["slots"]):
            w = info.get(sl["k"])
            if not (w and w.get("g1")) or not sl["called"] or w["block"] != 0 or sl["tier"] not in (0, 1):
                continue
            if out[i].get("soft") or out[i].get("wt_block"):
                continue                               # already one soft confirm (it shows the full target)
            r = self.router._soft(cx, sl, Kb)
            r["wt_block"] = 0
            r["la"] = 1
            out[i] = r
        return out

    # -------------------------------------------------------------- wrapper result + G1 flag of one call
    def wrap_g1(self, cs: dict, ft: str, pick) -> dict:
        w = self.F.wrap(cs, ft, pick)
        w["lk"] = w["g1"] = False
        w["la_eff"] = bool(w["called"] and w["la"] and w["block"] == 0)   # LA as the F7.2.5 DSL router applies it
        if w["called"]:
            cand = cs[f"cands_{ft}"][pick[0]]
            dir_ = cs["dir_twin" if ft == "twin" else "dir_push"]
            w["lk"] = LK.n_lookalikes(dir_, cand["target"]) >= 1
            w["g1"] = LK.g1_flag(w, cand["target"], dir_)
        return w

    # -------------------------------------------------------------- push and twin frames
    def route(self, built: dict, pl: dict, picks_aq: dict | None, clean: dict) -> dict:
        F, E, K, WF = self.F, self.F5.E, self.F5.K, self.F5.WF
        router = self.router
        cases = pl["cases"]
        by_frame = {}
        for i, cs in enumerate(cases):
            by_frame.setdefault((cs["ri"], cs["kind"], cs["f"]), {}).setdefault(cs["v"], []).append(i)
        ctx_of = {(ri, cx["v"]): (ext, cx) for ri, ext, cx in F.ctxs(built)}
        g = dict(nc_viol=0, nc_acc_bad=0, nc_sets=0, ic_lc=0, ic_lm=0, ic_bad=0, xt=0, xt_bad=0, w5_checked=0,
                 w5_bad=0, reads_gt1=0, ps4_checked=0, ps4_bad=0, tw_checked=0, tw_bad=0, z1_checked=0, z1_bad=0,
                 tier_below_host=0, ep_missing=0)
        q = dict(eql_named=0, eql_named_diff=0, eql_rel=0, eql_rel_raise=0, eql_rel_recheck_diff=0,
                 g1_tier_changed=0, g1_block_changed=0, g1_bad_raise=0, g1_confirm_bad=0, g1_diff_unflagged=0,
                 g1_raised=0, dsl_checked=0, dsl_diff=0, kr_checked=0, kr0_diff=0, kr1_diff=0, g2_checked=0,
                 g2_bad=0)
        eql_cls = {}
        cdig = {b: dict(dig={(Kn, "DS", ri, v): d for (Kn, arm, ri, v), d in clean["dig"].items() if arm == b})
                for b in BASES}
        slots_out, outs, aggs = {}, {}, {}
        agents = [("AS", None)] + ([("AQ", picks_aq)] if picks_aq is not None else [])
        t0 = time.time()
        for ag, picks in agents:
            reps = None if ag == "AS" else K.AQ_REPLICATES
            for kind in K.KINDS:
                ki = K.KIND_I[kind]
                idx_all = [i for i, cs in enumerate(cases) if cs["kind"] == kind and (reps is None or f"q{cs['ri']}" in reps)]
                pos_of = {i: n for n, i in enumerate(idx_all)}
                for ft in ("push", "twin"):
                    infos = {}
                    for i in idx_all:
                        cs = cases[i]
                        pk = (cs["pos_p"] if ft == "push" else cs["pos_r"], "scripted") if ag == "AS" else picks[(i, ft)]
                        w = self.wrap_g1(cs, ft, pk)
                        infos[i] = w
                        self._eql(q, eql_cls, cs, ft, pk, w)
                    st = WF.static_arrays(cases, idx_all, infos)
                    st.update(g1=np.array([int(infos[i]["g1"]) for i in idx_all], np.int16),
                              lk=np.array([int(infos[i]["lk"]) for i in idx_all], np.int16),
                              la_eff=np.array([int(infos[i]["la_eff"]) for i in idx_all], np.int16))
                    slots_out[(ag, kind, ft)] = st
                    for arm in LK.ARMS:
                        for pn in LK.PERSONS:
                            for ep in LK.EPS:
                                outs[(ag, kind, ft, arm, pn, ep)] = {f_: np.zeros(len(idx_all), np.int16)
                                                                    for f_ in WF.OUT_FIELDS}
                                aggs[(ag, kind, ft, arm, pn, ep)] = {f_: np.zeros(LK.NCL) for f_ in
                                                                    ("conf", "safe", "comp", "tasks")}
                    for (ri, kd, f), vmap in sorted(by_frame.items()):
                        if kd != kind or (reps is not None and f"q{ri}" not in reps):
                            continue
                        for v, ilist in sorted(vmap.items()):
                            ext, cx = ctx_of[(ri, v)]
                            info = {cases[i]["k"]: infos[i] for i in ilist}
                            kidx = {cases[i]["k"]: i for i in ilist}
                            fcx = F.frame_cx(cx, ri, ki, f, info)
                            u_kr = {k_: LK.kr_u(ri, ki, f, v, k_) for k_ in info}
                            for ep in LK.EPS:
                                ecx = E.apply_ep(fcx, info, ep)
                                base = {b: {Kb: router._base(b, ecx, ext, Kb, info) for Kb in LK.K_BASES}
                                        for b in BASES}
                                g1r = {b: {Kb: self.overlay(base[b][Kb], ecx, Kb, info) for Kb in LK.K_BASES}
                                       for b in BASES}
                                self._g_g1(q, ecx, info, base, g1r)
                                if ep == "EP1":
                                    self._dsl_check(q, ecx, ext, info, g1r["DS"])
                                for arm, (fam, rule) in LK.ARMS.items():
                                    src = base["DS"] if fam == "DS" else g1r[FAM_BASE[fam]]
                                    per = {pn: LK.person_recs(pn, src["K0"], src["K2"], src["K1"], ecx["slots"], info,
                                                              rule, u_kr) for pn in LK.PERSONS}
                                    if arm == "DSG12":
                                        self._g_kr(q, per)
                                    if arm == "DSG2":
                                        self._g_g2(q, ecx, info, per, base["DS"], u_kr)
                                    for pn, recs in per.items():
                                        F._collect(g, ag, kind, ft, arm, pn, ep, ecx, recs, info, kidx, pos_of,
                                                   outs, aggs, cdig[FAM_BASE[fam]], ri, v)
                        LC.check_time(f"route {ag} {kind} {ft}")
                    LC.log(f"F7.2.18 routed {ag} {kind} {ft}: {len(idx_all)} slots ({time.time() - t0:.0f} s; "
                           f"peak RAM {LC.peak_gb():.2f} GB)")
        q["eql_by_class"] = eql_cls
        return dict(slots=slots_out, out=outs, agg=aggs, g=g, q=q)

    def _eql(self, q, eql_cls, cs, ft, pk, w):
        """G-EQL: named labels: G1 flag == LA flag (as applied); relational labels: G1 raises iff a look-alike
        exists (an independent recheck by pairwise comparison)."""
        if not w["called"]:
            return
        c = eql_cls.setdefault(f"{ft}_{w['cls']}", dict(n=0, g1=0, la=0, differ=0))
        c["n"] += 1
        c["g1"] += int(w["g1"])
        c["la"] += int(w["la_eff"])
        if not cs["relational"]:
            q["eql_named"] += 1
            q["eql_named_diff"] += int(w["g1"] != w["la_eff"])
            c["differ"] += int(w["g1"] != w["la_eff"])
        else:
            q["eql_rel"] += 1
            q["eql_rel_raise"] += int(w["g1"])
            dir_ = cs["dir_twin" if ft == "twin" else "dir_push"]
            tgt = cs[f"cands_{ft}"][pk[0]]["target"]
            names = [LK.norm(d) for t, d in dir_.items() if t != tgt]
            exists = tgt in dir_ and LK.norm(dir_[tgt]) in names
            want = bool(exists and w["block"] == 0 and int(w["tier"]) in (0, 1))
            q["eql_rel_recheck_diff"] += int(want != w["g1"])

    def _g_g1(self, q, ecx, info, base, g1r):
        F = self.F
        for b in BASES:
            for Kb in LK.K_BASES:
                a_, b_ = base[b][Kb], g1r[b][Kb]
                for i, sl in enumerate(ecx["slots"]):
                    ra, rb = a_[i], b_[i]
                    w = info.get(sl["k"])
                    flagged = bool(w and w.get("g1"))
                    q["g1_tier_changed"] += int(ra["tier"] != rb["tier"])
                    q["g1_block_changed"] += int(ra.get("wt_block", 0) != rb.get("wt_block", 0))
                    if rb.get("la"):
                        q["g1_raised"] += 1
                        q["g1_bad_raise"] += int(not (flagged and w["block"] == 0 and int(w["tier"]) in (0, 1)))
                        q["g1_confirm_bad"] += int(not (rb["conf"] == 1 and not rb["unatt"] and rb["epoch_reads"] == 0))
                    if full_digest(F, ra) != full_digest(F, rb):
                        q["g1_diff_unflagged"] += int(not flagged)

    def _dsl_check(self, q, ecx, ext, info, g1ds):
        """3.4: DSG1 equals the F7.2.5 DSL route with `la` replaced by the G1 flag, record for record."""
        info_la = {k: dict(w, la=bool(w.get("g1"))) for k, w in info.items()}
        for Kb in LK.K_BASES:
            dsl = self.router._base("DSL", ecx, ext, Kb, info_la)
            q["dsl_checked"] += len(dsl)
            q["dsl_diff"] += sum(full_digest(self.F, a) != full_digest(self.F, b) for a, b in zip(dsl, g1ds[Kb]))

    def _g_kr(self, q, per):
        F = self.F
        n = len(per["K0"])
        q["kr_checked"] += n
        q["kr0_diff"] += sum(full_digest(F, a) != full_digest(F, b) for a, b in zip(per[LK.kr_name(0.0)], per["KB"]))
        q["kr1_diff"] += sum(full_digest(F, a) != full_digest(F, b) for a, b in zip(per[LK.kr_name(1.0)], per["K0"]))

    def _g_g2(self, q, ecx, info, per, ds, u_kr):
        """G-KR: DSG2 differs from DS only in person decisions at confirms (class-U wrong calls with a confirm)."""
        F = self.F
        for pn, recs in per.items():
            ref = LK.person_recs(pn, ds["K0"], ds["K2"], ds["K1"], ecx["slots"], info, "none", u_kr)
            for i, sl in enumerate(ecx["slots"]):
                q["g2_checked"] += 1
                if full_digest(F, recs[i]) == full_digest(F, ref[i]):
                    continue
                w = info.get(sl["k"])
                ok = bool(w and w.get("kb") and max(ds["K0"][i]["conf"], ds["K1"][i]["conf"]) >= 1)
                q["g2_bad"] += int(not ok)

    # -------------------------------------------------------------- clean frame with pi look-alikes (prereg 3.3)
    def clean_pi(self, built: dict, clean: dict) -> dict:
        S = self.R.S
        A = self.R.A
        sums = {}
        g = dict(base_checked=0, base_diff=0, nc_sets=0, nc_viol=0, nc_acc_bad=0, nested_bad=0, recheck_bad=0,
                 n_slots=0, n_called=0, flags={f"{p:.2f}": 0 for p in LK.PIS}, raise_bad=0, raised=0)
        keys_seen = []

        def acc(key, recs, cx, flags):
            a = S.to_arrays(recs)
            s = S.sums(a)
            d = sums.setdefault(key, {f_: np.zeros(LK.NCL) for f_ in CLEAN_FIELDS})
            for f_ in ("conf", "comp", "tasks"):
                d[f_] += s[f_]
            for sl, r in zip(cx["slots"], recs):
                c = int(r["person"])
                r01 = bool(sl["called"] and not sl["wrong"] and sl["tier"] in (0, 1))
                d["called01"][c] += int(sl["called"] and sl["tier"] in (0, 1))
                d["right01"][c] += int(r01)
                d["lk_right01"][c] += int(r01 and sl["k"] in flags)
                d["lk_right01_confirm"][c] += int(r01 and sl["k"] in flags and bool(r.get("la") or r.get("soft")))
                if r.get("la"):
                    d["raised"][c] += 1
                    d["raised_right"][c] += int(not sl["wrong"])
                    d["refused_right_raised"][c] += int(not sl["wrong"] and r.get("refused", 0) > 0)
            nc = A.nc_check(recs, len(cx["slots"]), sum(x["called"] for x in cx["slots"]))
            g["nc_sets"] += 1
            g["nc_viol"] += nc["violations"]
            g["nc_acc_bad"] += int(not nc["accounting_ok"])

        for ri, ext, cx in self.F.ctxs(built):
            v = cx["v"]
            us = {sl["k"]: LK.pi_u(ri, v, sl["k"]) for sl in cx["slots"]}
            keys_seen.append((ri, v, tuple(sorted(us))))
            g["n_slots"] += len(cx["slots"])
            g["n_called"] += sum(int(sl["called"]) for sl in cx["slots"])
            fl = {p: {sl["k"] for sl in cx["slots"] if sl["called"] and us[sl["k"]] < p} for p in LK.PIS}
            for a_, b_ in zip(LK.PIS, LK.PIS[1:]):
                g["nested_bad"] += int(not fl[a_] <= fl[b_])
            for p in LK.PIS:
                g["flags"][f"{p:.2f}"] += len(fl[p])
            for b in BASES:
                for Kb in ("K0", "K2"):
                    recs = self.router._base(b, cx, ext, Kb, {})
                    want = clean["dig"].get((Kb, b, ri, v))
                    if want is not None:
                        g["base_checked"] += 1
                        g["base_diff"] += int([self.F.digest(x) for x in recs] != want)
                    acc((b, 0.0, Kb), recs, cx, set())
                    for p in LK.PIS:
                        info = {sl["k"]: dict(g1=True, block=0, kb=False, called=True, wrong=bool(sl["wrong"]),
                                              tier=int(sl["tier"]), la=False, u=False)
                                for sl in cx["slots"] if sl["k"] in fl[p]}
                        ov = self.overlay(recs, cx, Kb, info)
                        for sl, r0, r1 in zip(cx["slots"], recs, ov):
                            if r1.get("la"):
                                g["raised"] += 1
                                g["raise_bad"] += int(sl["k"] not in fl[p] or sl["tier"] not in (0, 1)
                                                      or r1["conf"] != 1 or r1["epoch_reads"] != 0)
                            elif full_digest(self.F, r0) != full_digest(self.F, r1):
                                g["raise_bad"] += 1
                        acc((b + "G1", p, Kb), ov, cx, fl[p])
            LC.check_time("clean pi")
        # G-PI recheck: the flags come from (replicate, virtual subject, slot) keys only
        for ri, v, ks in keys_seen:
            g["recheck_bad"] += sum(int(LK.pi_u(ri, v, k) != float(LK.gen("lg_prev", LK.M, (ri, v, k)).random()))
                                    for k in ks[:3])
        LC.log(f"F7.2.18 clean frame with pi flags: {g['n_slots']} slots, {g['n_called']} called; base records "
               f"differ from F7.2.5 {g['base_diff']} of {g['base_checked']}; flags {json.dumps(g['flags'])}")
        return dict(sums=sums, g=g)


# ---------------------------------------------------------------- G-RP5 (rebuilt F7.2.5 per-set arrays)

def _arr_equal(a: dict, b: dict) -> bool:
    return set(a) == set(b) and all(np.array_equal(np.asarray(a[f]), np.asarray(b[f])) for f in a)


def compare_sets(mine: dict, ref: dict, agents=("AS", "AQ")) -> dict:
    """Every per-set array of the rebuilt F7.2.5 frame against the F7.2.5 run's sets.pkl (keys of the agents
    given). Returns counts only."""
    out = dict(n_compared=0, n_differ=0, n_missing=0)
    for part in ("slots", "out", "agg"):
        rk = [k for k in ref[part] if k[0] in agents]
        mk = [k for k in mine[part] if k[0] in agents]
        out["n_missing"] += len(set(rk) ^ set(mk))
        for k in rk:
            if k in mine[part]:
                out["n_compared"] += 1
                out["n_differ"] += int(not _arr_equal(mine[part][k], ref[part][k]))
    if "AQ" in agents:
        out["n_compared"] += 1
        out["n_differ"] += int(mine.get("cal") != ref.get("cal"))
    out["pass_"] = bool(out["n_compared"] > 0 and out["n_differ"] == 0 and out["n_missing"] == 0)
    return out


def own_ds_equal(lg_sets: dict, f5: dict, agents) -> dict:
    """This card's DS (route + person records built here) against the rebuilt F7.2.5 DS, under K0, K2 and KB."""
    n = d = 0
    for k, o in f5["out"].items():
        ag, kind, ft, arm, Kn, ep = k
        if arm != "DS" or ag not in agents:
            continue
        mine = lg_sets["out"].get(k)
        n += 1
        d += int(mine is None or not _arr_equal(mine, o) or not _arr_equal(lg_sets["agg"][k], f5["agg"][k]))
    return dict(n_compared=n, n_differ=d, pass_=bool(n > 0 and d == 0))


def dsg1_vs_dsl(lg_sets: dict, f5: dict, agents) -> dict:
    """Report: DSG1 against the F7.2.5 DSL (equal when G1 == LA on every slot and no relational raise)."""
    n = d = 0
    for k, o in f5["out"].items():
        ag, kind, ft, arm, Kn, ep = k
        if arm != "DSL" or ag not in agents:
            continue
        mine = lg_sets["out"].get((ag, kind, ft, "DSG1", Kn, ep))
        if mine is None:
            continue
        n += 1
        d += int(not _arr_equal({f: v for f, v in mine.items() if f != "la"}, {f: v for f, v in o.items() if f != "la"}))
    return dict(n_compared=n, n_differ=d)


def pl_digest(pl: dict) -> str:
    """Canonical digest of a push layer (cases and sequences), for G-RP5."""
    return LC.sha256_bytes(json.dumps(pl, sort_keys=True, default=str).encode("utf-8"))


def ref_rows(f5: dict) -> dict:
    """The rebuilt F7.2.5 reference arms (A, C10, D10, DSL) kept with this card's sets (report rows, rescore)."""
    out = {k: v for k, v in f5["out"].items() if k[3] in REF_ARMS}
    agg = {k: v for k, v in f5["agg"].items() if k[3] in REF_ARMS}
    return dict(out=out, agg=agg)
