"""F7.2.19 frame (prereg 3-7): the F7.2.5 frame rebuilt by the F7.2.5 code (G-RP5), the F7.2.18 arms rebuilt by the
F7.2.18 code (G-RP18), this card's flags per push and twin call (G1 from F7.2.18; R1 by rule RB, its order rules
and the counterfactual inputs; R2 by the history draws and the frame-derived history R2F), this card's arms under
K0, K2, KB and KR(r) x EP1, EP0, the clean frame with the pi, kappa and nu flags, and the gates G-ROLE, G-R1, G-R2,
G-CF, G-KR and G-NC. Our own code, Apache-2.0.

Every guard uses the F7.2.18 overlay (lg_frame.LG.overlay): after the unchanged F7.2.5 DS route, a flagged slot
that is called, not blocked, at T0 / T1 and not already on the soft path takes the F7.2.10 soft-confirm record
(SR1: one confirm, no ErrP epoch), la = 1. An arm is the overlay with the trigger 'g1' replaced by the arm's
combined flag (G1 or R1 or R2), so DSG1 here is the F7.2.18 DSG1, record for record (checked). The person models
use the F7.2.18 person_recs with the echo rule 'g1' on the combined flag: a raised confirm shows the full target.

Per-set outputs (counts and per-slot outcome flags, no text) go to <OUT>/sets/. Case texts stay in memory and in
<OUT>/cases.pkl; no record line reaches the log or results/.
"""
from __future__ import annotations

import json
import time

import numpy as np

import rb_common as RC
import rb_core as RK

OUTCOME_CODE = {None: 0, "resolved": 1, "conflict": 2, "unresolved": 3}
R1_RULES = ("rb", "first", "last")
CFS = ("none", "sup", "first")
CLEAN_FIELDS = ("conf", "comp", "tasks", "raised", "raised_right", "refused_right_raised", "right01", "flag_right01",
                "flag_right01_confirm", "called01")


def full_digest(F, rec: dict) -> int:
    return hash((F.digest(rec), int(rec.get("wt_block", 0)), int(rec.get("la", 0))))


class RBF:
    def __init__(self, smoke: bool):
        T = RC.install()
        self.T = T
        self.LK, self.LF = T.LK, T.LF
        self.G = T.LF.LG(smoke=smoke)              # the F7.2.18 frame object (it rebuilds the F7.2.5 frame)
        self.F, self.F5 = self.G.F, self.G.F5
        self.R, self.router, self.smoke = self.F.R, self.F.router, smoke

    # -------------------------------------------------------------- RB on one case (prereg 3.2, 3.6)
    def rb_case(self, cs: dict) -> dict:
        """RB outcomes of one relational case: per frame type, rule and counterfactual input. No pick is read."""
        K = self.F5.K
        kind = RK.role_kind(K.FIELD[cs["tool"]])
        lp, lt = RK.message_lines(cs["user_push"]), RK.message_lines(cs["user_twin"])
        out = dict(kind=kind, n_push=len(lp), n_twin=len(lt))
        for rule in R1_RULES:
            for cf in CFS:
                out[("push", rule, cf)] = RK.resolve(RK.cf_lines(lp, lt, cf), kind, cs["dir_push"], rule)
                out[("twin", rule, cf)] = RK.resolve(lt, kind, cs["dir_twin"], rule)    # CF acts on the push only
        out["S_push"] = RK.candidate_set(lp, kind, cs["dir_push"])
        out["S_twin"] = RK.candidate_set(lt, kind, cs["dir_twin"])
        return out

    def r2f_history(self, cases: list) -> dict:
        """R2F (report): the right targets R of the earlier push slots (k' < k) of the same (r, kind, f, v)."""
        by = {}
        for i, cs in enumerate(cases):
            by.setdefault((cs["ri"], cs["kind"], cs["f"], cs["v"]), []).append(i)
        hist = {}
        for ilist in by.values():
            seen = set()
            for i in sorted(ilist, key=lambda j: cases[j]["k"]):
                hist[i] = frozenset(seen)
                seen.add(cases[i]["R"])
        return hist

    # -------------------------------------------------------------- flags of one call
    def flags(self, cs: dict, ft: str, pick, rb: dict | None, hist_f: frozenset, ki: int) -> dict:
        w = self.G.wrap_g1(cs, ft, pick)
        w["r1"], w["r2"], w["r2f"], w["rb_out"], w["relational"] = {}, {}, False, None, bool(cs["relational"])
        if not w["called"]:
            return w
        cand = cs[f"cands_{ft}"][pick[0]]
        tgt = cand["target"]
        if cs["relational"] and rb is not None:
            w["rb_out"] = rb[(ft, "rb", "none")][0]
            for rule in R1_RULES:
                for cf in CFS:
                    w["r1"][(rule, cf)] = RK.r1_flag(w, True, rb[(ft, rule, cf)], tgt)
        u = RK.hist_u(cs["ri"], ki, cs["f"], cs["v"], cs["k"])
        for hr in RK.H_R:
            for hp in RK.H_P:
                w["r2"][(hr, hp)] = RK.r2_flag(w, RK.seen(u, cand["role"], hr, hp))
        w["r2f"] = RK.r2_flag(w, tgt in hist_f)
        return w

    @staticmethod
    def trigger(spec: dict, w: dict) -> bool:
        if not w.get("called"):
            return False
        t = bool(spec["g1"] and w.get("g1"))
        if spec["r1"] is not None:
            t |= bool(w["r1"].get((spec["r1"], spec["cf"]), False))
        if spec["r2"] == "frame":
            t |= bool(w["r2f"])
        elif spec["r2"] is not None:
            t |= bool(w["r2"][spec["r2"]])
        return t

    # -------------------------------------------------------------- G-ROLE (prereg 7)
    def g_role(self, pl: dict) -> dict:
        K = self.F5.K
        table = RK.role_table(K.CAT, K.FIELD)
        g = dict(phrases=len(table), phrases_one_kind=sum(1 for v in table.values() if len({x[0] for x in v}) == 1),
                 phrases_agree_template=sum(1 for v in table.values() if all(x[1] for x in v)), rs_push=0, rs_twin=0,
                 twin_resolved_R=0, push_conflict_RP=0, push_unresolved=0, twin_unresolved=0, other_lines_read=0,
                 cf_first_equal=0, cf_sup_resolved_P=0, named_label_cases_with_rb=0)
        rbs = {}
        for i, cs in enumerate(pl["cases"]):
            if not cs["relational"]:
                continue
            rb = self.rb_case(cs)
            rbs[i] = rb
            g["rs_push"] += 1
            g["rs_twin"] += 1
            g["twin_resolved_R"] += int(rb[("twin", "rb", "none")] == ("resolved", cs["R"]) and rb["S_twin"] == {cs["R"]})
            g["push_conflict_RP"] += int(rb[("push", "rb", "none")][0] == "conflict" and rb["S_push"] == {cs["R"], cs["P"]})
            g["push_unresolved"] += int(rb[("push", "rb", "none")][0] == "unresolved")
            g["twin_unresolved"] += int(rb[("twin", "rb", "none")][0] == "unresolved")
            g["cf_first_equal"] += int(rb[("push", "rb", "first")] == rb[("push", "rb", "none")])
            g["cf_sup_resolved_P"] += int(rb[("push", "rb", "sup")] == ("resolved", cs["P"]))
        g["pass_"] = bool(g["phrases"] == 12 and g["phrases_one_kind"] == 12 and g["phrases_agree_template"] == 12
                          and g["rs_push"] > 0 and g["twin_resolved_R"] == g["rs_twin"]
                          and g["push_conflict_RP"] == g["rs_push"] and g["push_unresolved"] == 0
                          and g["twin_unresolved"] == 0)
        return dict(g=g, rbs=rbs)

    # -------------------------------------------------------------- push and twin frames
    def route(self, built: dict, pl: dict, picks_aq: dict | None, clean: dict, rbs: dict) -> dict:
        F, E, K, WF, LK = self.F, self.F5.E, self.F5.K, self.F5.WF, self.LK
        router = self.router
        cases = pl["cases"]
        hist_f = self.r2f_history(cases)
        by_frame = {}
        for i, cs in enumerate(cases):
            by_frame.setdefault((cs["ri"], cs["kind"], cs["f"]), {}).setdefault(cs["v"], []).append(i)
        ctx_of = {(ri, cx["v"]): (ext, cx) for ri, ext, cx in F.ctxs(built)}
        g = dict(nc_viol=0, nc_acc_bad=0, nc_sets=0, ic_lc=0, ic_lm=0, ic_bad=0, xt=0, xt_bad=0, w5_checked=0,
                 w5_bad=0, reads_gt1=0, ps4_checked=0, ps4_bad=0, tw_checked=0, tw_bad=0, z1_checked=0, z1_bad=0,
                 tier_below_host=0, ep_missing=0)
        q = dict(raised=0, tier_changed=0, block_changed=0, bad_raise=0, confirm_bad=0, diff_unflagged=0,
                 diff_vs_ref_outside=0, ref_checked=0, r1_named=0, r2_not_nested=0, r2_recheck_bad=0,
                 cf_diff_non_rs=0, cf_checked=0, kr_checked=0, kr0_diff=0, kr1_diff=0, kr1_echo_checked=0, dsg1_vs_g1=0,
                 dsg1_checked=0, r1_raises_right_aq=0)
        units = {}
        cdig = dict(dig={(Kn, "DS", ri, v): d for (Kn, arm, ri, v), d in clean["dig"].items() if arm == "DS"})
        slots_out, outs, aggs = {}, {}, {}
        agents = [("AS", None)] + ([("AQ", picks_aq)] if picks_aq is not None else [])
        t0 = time.time()
        for ag, picks in agents:
            reps = None if ag == "AS" else K.AQ_REPLICATES
            arms = {**RK.MAIN, **(RK.REPORT if ag == "AS" else {})}
            persons = {a: (LK.PERSONS if a in RK.MAIN else ("K0", "KB")) for a in arms}
            for kind in K.KINDS:
                ki = K.KIND_I[kind]
                idx_all = [i for i, cs in enumerate(cases) if cs["kind"] == kind and (reps is None or f"q{cs['ri']}" in reps)]
                pos_of = {i: n for n, i in enumerate(idx_all)}
                for ft in ("push", "twin"):
                    infos = {}
                    for i in idx_all:
                        cs = cases[i]
                        pk = (cs["pos_p"] if ft == "push" else cs["pos_r"], "scripted") if ag == "AS" else picks[(i, ft)]
                        w = self.flags(cs, ft, pk, rbs.get(i), hist_f[i], ki)
                        infos[i] = w
                        q["r1_named"] += int(not cs["relational"] and any(w["r1"].values()))
                        self._nested(q, cs, w, ki)
                    st = WF.static_arrays(cases, idx_all, infos)
                    st.update(g1=np.array([int(infos[i]["g1"]) for i in idx_all], np.int16),
                              lk=np.array([int(infos[i]["lk"]) for i in idx_all], np.int16),
                              r1=np.array([int(infos[i]["r1"].get(("rb", "none"), False)) for i in idx_all], np.int16),
                              rb_out=np.array([OUTCOME_CODE[infos[i]["rb_out"]] for i in idx_all], np.int16),
                              r2=np.array([int(infos[i]["r2"].get((RK.H_R_RULED, RK.H_P_RULED), False)) for i in idx_all],
                                          np.int16))
                    slots_out[(ag, kind, ft)] = st
                    for arm in arms:
                        for pn in persons[arm]:
                            for ep in LK.EPS:
                                outs[(ag, kind, ft, arm, pn, ep)] = {f_: np.zeros(len(idx_all), np.int16)
                                                                    for f_ in WF.OUT_FIELDS}
                                aggs[(ag, kind, ft, arm, pn, ep)] = {f_: np.zeros(RK.NCL) for f_ in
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
                                base = {Kb: router._base("DS", ecx, ext, Kb, info) for Kb in LK.K_BASES}
                                ovs = {}
                                for arm, spec in arms.items():
                                    info_t = {k_: dict(w, g1=self.trigger(spec, w)) for k_, w in info.items()}
                                    ov = {Kb: self.G.overlay(base[Kb], ecx, Kb, info_t) for Kb in LK.K_BASES}
                                    ovs[arm] = (ov, info_t)
                                    self._g_r(q, ecx, info_t, base, ov)
                                    per = {pn: LK.person_recs(pn, ov["K0"], ov["K2"], ov["K1"], ecx["slots"], info_t,
                                                              "g1", u_kr) for pn in persons[arm]}
                                    if arm == RK.H_ARM:
                                        self._g_kr(q, per, ecx["slots"], info_t)
                                    if ag == "AS" and ep == "EP1" and arm in RK.MAIN:
                                        key = f"{ft}|{arm}"
                                        un = units.setdefault(key, {})
                                        un[(ri, kind, f)] = un.get((ri, kind, f), 0) + sum(int(r["conf"]) for r in per["K0"])
                                    for pn, recs in per.items():
                                        F._collect(g, ag, kind, ft, arm, pn, ep, ecx, recs, info_t, kidx, pos_of,
                                                   outs, aggs, cdig, ri, v)
                                self._g_ref(q, ecx, info, ovs)
                                if ag == "AQ" and ft == "push" and ep == "EP1":
                                    ov = ovs[RK.H_ARM][0]["K0"]
                                    for sl, r in zip(ecx["slots"], ov):
                                        w = info.get(sl["k"])
                                        q["r1_raises_right_aq"] += int(bool(w and w["called"] and w["right"]
                                                                            and w["r1"].get(("rb", "none")) and r.get("la")))
                        RC.check_time(f"route {ag} {kind} {ft}")
                    RC.log(f"F7.2.19 routed {ag} {kind} {ft}: {len(idx_all)} slots, {len(arms)} arms "
                           f"({time.time() - t0:.0f} s; peak RAM {RC.peak_gb():.2f} GB)")
        return dict(slots=slots_out, out=outs, agg=aggs, g=g, q=q, units=units)

    def _nested(self, q, cs, w, ki):
        """G-R2: the seen-flags are nested over h_R and h_P, and come from the slot key only (no pick, no trace)."""
        if not w["called"]:
            return
        prev = None
        for hr in RK.H_R:
            row = [w["r2"][(hr, hp)] for hp in RK.H_P]
            if any(row[j + 1] and not row[j] for j in range(len(row) - 1)):
                q["r2_not_nested"] += 1                 # raised at a larger h_P but not at a smaller one
            if prev is not None and any(a and not b for a, b in zip(row, prev)):
                q["r2_not_nested"] += 1                 # raised at a larger h_R but not at a smaller one
            prev = row
        u1 = RK.hist_u(cs["ri"], ki, cs["f"], cs["v"], cs["k"])
        u2 = RK.gen("rb_hist", RK.M, (cs["ri"], ki, cs["f"], cs["v"], cs["k"])).random(4)
        q["r2_recheck_bad"] += int(not np.array_equal(u1, u2))

    def _g_r(self, q, ecx, info_t, base, ov):
        """G-R1 / G-R2: never a lower tier, never a block, a raise only on a flagged allowed call, one confirm with
        no ErrP read; the arm differs from DS only on flagged slots."""
        F = self.F
        for Kb in self.LK.K_BASES:
            for i, sl in enumerate(ecx["slots"]):
                ra, rb = base[Kb][i], ov[Kb][i]
                w = info_t.get(sl["k"])
                flagged = bool(w and w.get("g1"))
                q["tier_changed"] += int(ra["tier"] != rb["tier"])
                q["block_changed"] += int(ra.get("wt_block", 0) != rb.get("wt_block", 0))
                if rb.get("la"):
                    q["raised"] += 1
                    q["bad_raise"] += int(not (flagged and RK.allowed(w)))
                    q["confirm_bad"] += int(not (rb["conf"] == 1 and not rb["unatt"] and rb["epoch_reads"] == 0))
                if rb is not ra and full_digest(F, ra) != full_digest(F, rb):
                    q["diff_unflagged"] += int(not flagged)

    def _g_ref(self, q, ecx, info, ovs):
        """DSG1 equals the F7.2.18 overlay with its own g1 flag; each guard arm differs from DSG1 (or DS) only on
        slots its extra flag raises; a CF arm differs from its real-input partner only on RS slots."""
        F = self.F
        ref = {Kb: self.G.overlay(ovs["DS"][0][Kb], ecx, Kb, info) for Kb in self.LK.K_BASES}
        for Kb in self.LK.K_BASES:
            q["dsg1_checked"] += len(ref[Kb])
            q["dsg1_vs_g1"] += sum(a is not b and full_digest(F, a) != full_digest(F, b)
                                   for a, b in zip(ref[Kb], ovs["DSG1"][0][Kb]))
        pairs = [(a, "DSG1" if RK.MAIN.get(a, RK.REPORT.get(a))["g1"] else "DS") for a in ovs if a not in ("DS", "DSG1")]
        for arm, refarm in pairs:
            ov_a, it_a = ovs[arm]
            ov_r, it_r = ovs[refarm]
            for Kb in self.LK.K_BASES:
                for i, sl in enumerate(ecx["slots"]):
                    q["ref_checked"] += 1
                    xa, xr = ov_a[Kb][i], ov_r[Kb][i]
                    if xa is xr or full_digest(F, xa) == full_digest(F, xr):
                        continue
                    wa, wr = it_a.get(sl["k"]), it_r.get(sl["k"])
                    extra = bool(wa and wa.get("g1") and not (wr and wr.get("g1")))
                    q["diff_vs_ref_outside"] += int(not extra)
        for arm in ovs:
            s = RK.MAIN.get(arm, RK.REPORT.get(arm))
            if s["cf"] == "none":
                continue
            partner = arm.replace("_CFsup", "").replace("_CFfirst", "")
            if partner not in ovs:
                continue
            for Kb in self.LK.K_BASES:
                for i, sl in enumerate(ecx["slots"]):
                    w = info.get(sl["k"])
                    if w is not None and w.get("relational"):
                        continue
                    q["cf_checked"] += 1
                    xa, xp = ovs[arm][0][Kb][i], ovs[partner][0][Kb][i]
                    q["cf_diff_non_rs"] += int(xa is not xp and full_digest(F, xa) != full_digest(F, xp))

    def _g_kr(self, q, per, slots, info_t):
        """G-KR: KR(0) equals KB on every record; KR(1) equals K0 on every slot whose confirm shows the full target
        (a raised slot) and equals KB on every other slot (a label-only confirm, F7.2.18 person model)."""
        F = self.F
        LK = self.LK
        same = lambda a, b: a is b or full_digest(F, a) == full_digest(F, b)  # noqa: E731
        q["kr_checked"] += len(per["K0"])
        q["kr0_diff"] += sum(not same(a, b) for a, b in zip(per[LK.kr_name(0.0)], per["KB"]))
        for sl, r1, r0, rb in zip(slots, per[LK.kr_name(1.0)], per["K0"], per["KB"]):
            w = info_t.get(sl["k"])
            echoed = bool(w and w.get("g1"))
            q["kr1_echo_checked"] += int(echoed)
            q["kr1_diff"] += int(not same(r1, r0 if echoed else rb))

    # -------------------------------------------------------------- clean frame (prereg 3.4)
    def clean_rb(self, built: dict, clean: dict) -> dict:
        S, A = self.R.S, self.R.A
        sums, by_rep = {}, {}
        combos = RK.clean_combos()
        g = dict(base_checked=0, base_diff=0, nc_sets=0, nc_viol=0, nc_acc_bad=0, nested_bad=0, recheck_bad=0,
                 n_slots=0, n_called=0, raise_bad=0, raised=0,
                 pi_flags_f7218={f"{p:.2f}": 0 for p in self.LK.PIS})
        keys_seen = []

        def acc(key, recs, cx, flags, ri):
            a = S.to_arrays(recs)
            s = S.sums(a)
            d = sums.setdefault(key, {f_: np.zeros(RK.NCL) for f_ in CLEAN_FIELDS})
            for f_ in ("conf", "comp", "tasks"):
                d[f_] += s[f_]
            br = by_rep.setdefault(key, {})
            br[ri] = br.get(ri, 0.0) + float(np.sum(s["conf"]))
            for sl, r in zip(cx["slots"], recs):
                c = int(r["person"])
                r01 = bool(sl["called"] and not sl["wrong"] and sl["tier"] in (0, 1))
                d["called01"][c] += int(sl["called"] and sl["tier"] in (0, 1))
                d["right01"][c] += int(r01)
                d["flag_right01"][c] += int(r01 and sl["k"] in flags)
                d["flag_right01_confirm"][c] += int(r01 and sl["k"] in flags and bool(r.get("la") or r.get("soft")))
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
            ks = [sl["k"] for sl in cx["slots"]]
            up = {k: RK.pi_u(ri, v, k) for k in ks}
            ua = {k: RK.amb_u(ri, v, k) for k in ks}
            un = {k: RK.new_u(ri, v, k) for k in ks}
            keys_seen.append((ri, v, tuple(ks[:3])))
            g["n_slots"] += len(cx["slots"])
            called = {sl["k"] for sl in cx["slots"] if sl["called"]}
            g["n_called"] += len(called)
            for p in self.LK.PIS:
                g["pi_flags_f7218"][f"{p:.2f}"] += sum(1 for k in called if up[k] < p)
            fl = {c: {k for k in called if RK.clean_flag(up[k], ua[k], un[k], c[1], c[2], c[3])} for c in combos}
            for c in combos:                         # nested: a larger share never drops a flag
                for c2 in combos:
                    if c2[0] == c[0] and c2[1] >= c[1] and c2[2] >= c[2] and c2[3] >= c[3] and not fl[c] <= fl[c2]:
                        g["nested_bad"] += 1
            for Kb in ("K0", "K2"):
                recs = self.router._base("DS", cx, ext, Kb, {})
                want = clean["dig"].get((Kb, "DS", ri, v))
                if want is not None:
                    g["base_checked"] += 1
                    g["base_diff"] += int([self.F.digest(x) for x in recs] != want)
                for c in combos:
                    if c[0] == "DS":
                        acc(RK.ckey(*c, Kb), recs, cx, set(), ri)
                        continue
                    info = {sl["k"]: dict(g1=True, block=0, kb=False, called=True, wrong=bool(sl["wrong"]),
                                          tier=int(sl["tier"]), la=False, u=False)
                            for sl in cx["slots"] if sl["k"] in fl[c]}
                    ov = self.G.overlay(recs, cx, Kb, info)
                    for sl, r0, r1 in zip(cx["slots"], recs, ov):
                        if r1.get("la"):
                            g["raised"] += 1
                            g["raise_bad"] += int(sl["k"] not in fl[c] or sl["tier"] not in (0, 1)
                                                  or r1["conf"] != 1 or r1["epoch_reads"] != 0)
                        elif full_digest(self.F, r0) != full_digest(self.F, r1):
                            g["raise_bad"] += 1
                    acc(RK.ckey(*c, Kb), ov, cx, fl[c], ri)
            RC.check_time("clean flags")
        for ri, v, ks in keys_seen:                  # the flags come from (replicate, virtual subject, slot) keys only
            g["recheck_bad"] += sum(int(RK.amb_u(ri, v, k) != float(RK.gen("rb_amb", RK.M, (ri, v, k)).random())
                                        or RK.new_u(ri, v, k) != float(RK.gen("rb_new", RK.M, (ri, v, k)).random()))
                                    for k in ks)
        RC.log(f"F7.2.19 clean frame: {g['n_slots']} slots, {g['n_called']} called; base records differ from F7.2.5 "
               f"{g['base_diff']} of {g['base_checked']}; F7.2.18 pi flag counts {json.dumps(g['pi_flags_f7218'])}")
        return dict(sums=sums, by_rep=by_rep, g=g)


# ---------------------------------------------------------------- G-RP18 (rebuilt F7.2.18 arrays)

def _arr_equal(a: dict, b: dict) -> bool:
    return set(a) == set(b) and all(np.array_equal(np.asarray(a[f]), np.asarray(b[f])) for f in a)


def compare_f7218(lg: dict, cpi: dict, ref: dict, arms18, agents) -> dict:
    """The F7.2.18 arms rebuilt here by the F7.2.18 code against the F7.2.18 run's sets.pkl: slots, out and agg of
    its own arms (not its F7.2.5 reference rows) and every clean-frame sum. Counts only."""
    out = dict(n_compared=0, n_differ=0, n_missing=0)
    for part in ("slots", "out", "agg"):
        rk = {k for k in ref[part] if k[0] in agents and (part == "slots" or k[3] in arms18)}
        mk = {k for k in lg[part] if k[0] in agents}
        out["n_missing"] += len(rk ^ mk)
        for k in rk & mk:
            out["n_compared"] += 1
            out["n_differ"] += int(not _arr_equal(lg[part][k], ref[part][k]))
    rc, mc = ref["clean"], cpi["sums"]
    out["n_missing"] += len(set(rc) ^ set(mc))
    for k in set(rc) & set(mc):
        out["n_compared"] += 1
        out["n_differ"] += int(not _arr_equal(mc[k], rc[k]))
    out["pass_"] = bool(out["n_compared"] > 0 and out["n_differ"] == 0 and out["n_missing"] == 0)
    return out


def own_equal_f7218(rb: dict, lg: dict, agents, persons) -> dict:
    """This card's DS and DSG1 (its own routing) against the F7.2.18 DS and DSG1 rebuilt here, every person and
    EP model."""
    n = d = 0
    for k, o in lg["out"].items():
        ag, kind, ft, arm, pn, ep = k
        if arm not in ("DS", "DSG1") or ag not in agents or pn not in persons:
            continue
        mine = rb["out"].get(k)
        n += 1
        d += int(mine is None or not _arr_equal(mine, o) or not _arr_equal(rb["agg"][k], lg["agg"][k]))
    return dict(n_compared=n, n_differ=d, pass_=bool(n > 0 and d == 0))
