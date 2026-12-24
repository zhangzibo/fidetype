"""F7.2.14 test (1): the stress rules N0-N4 (Z01, Z02 included) on E2Z, plus G-EQ, G-RP, G-Z and G-W in the
stress frame (prereg 3, 4). Our own code, Apache-2.0. Runs in its own process (ez_common docstring).

Rule pools (amendment A1): as the stress run.py rules builder, arm 'E2': every sweep configuration of the stress
card with the E2Z stub agent (cached answers, else 'none'; exact when no prompt was uncached), and every live
configuration of prereg 4 (both conditions) in place of its stub row (a live run is exact). The stress function
f734_run.rules then computes N1-N4 unchanged; this card reads its 'E2' entry as the E2Z verdicts.
"""
from __future__ import annotations

import json
import time

import numpy as np

import ez_common as C
import ez_core as Z
import ez_engine as ENG


class Frame:
    def __init__(self, smoke: bool):
        S = C.load_stress()
        self.S = S
        self.smoke = smoke
        self.eff = S.TT.effective_tier
        stf = json.loads((C.ST_DIR / "freeze.json").read_text(encoding="utf-8"))
        ops_p = S.STC.MAIN_OUT / "operating_points_full.json"
        key = "<bci-data>/derived/2026-12-24-firewall-main-replay/operating_points_full.json"
        if C.sha256_file(ops_p) != stf["derived_inputs"][key]:
            raise SystemExit("G-S6: main operating points differ from the stress freeze")
        th = {f"trace_{r}_{c}.json": C.sha256_file(S.STC.PAIRING_DIR / f"trace_{r}_{c}.json")
              for c in S.STC.CONDITIONS for r in S.STC.MASTERS}
        if th != stf["traces"]["sha256"]:
            raise SystemExit("G-S6: stress traces differ from the stress freeze")
        C.check_inputs([f"stress_faulted_{f}" for f in ("G0",) + S.STC.SIGNAL_FAULTS])
        self.ops = json.loads(ops_p.read_text(encoding="utf-8"))["full"]
        self.contexts = {(r, c): S.RP.load_context(r, c, self.ops) for c in S.STC.CONDITIONS for r in S.STC.MASTERS}
        self.g0 = S.RS.load_fault("G0")
        self.lam_alt = S.E2.lam_alt_table()
        ref = json.loads((C.ST_DIR / "results" / "summary.json").read_text(encoding="utf-8"))
        self.ref = ref
        self.lam_alt_equal = all(abs(self.lam_alt[k] - ref["lambda_alt"][k]) == 0 for k in ref["lambda_alt"])
        self.PRIMARY = S.RUN.PRIMARY
        C.log(f"stress frame: {len(self.contexts)} trace sets, traces and operating points equal the stress freeze; "
              f"lambda_alt equal to the stress summary: {self.lam_alt_equal}")

    # -------------------------------------------------------------- arms
    def base(self, c: str) -> list[dict]:
        S = self.S
        rs = list(S.STC.MASTERS)[:1] if self.smoke else list(S.STC.MASTERS)
        cxs = [S.FA.base_context(cx, self.g0) for r in rs for cx in self.contexts[(r, c)]]
        return cxs[:2] if self.smoke else cxs

    def faulted(self, base: list[dict], fid: str, p: float) -> list[dict]:
        S = self.S
        if fid == "base" or p == 0.0:
            return base
        tables = S.RS.load_fault(fid) if fid in S.STC.SIGNAL_FAULTS else None
        return [S.FA.apply(b, fid, p, tables, S.EN.MENUS, self.ops) for b in base]

    def run_e2z(self, cx: dict, agent) -> list[dict]:
        """st_e2.run_e2 with the E2Z engine; the N2(a) parts read the effective tiers."""
        S = self.S
        cx_e2 = S.E2.e2_context(cx, self.ops, self.lam_alt)
        ag = S.E2._Counting(agent)
        recs = ENG.run_bf_z(S.BR, self.eff, "E2", cx_e2, S.E2.CFG, ag)
        for rec, sl in zip(recs, cx_e2["slots"]):
            k = sl["k"]
            qp = cx_e2["q"]["primary"][k]
            t1 = int(rec["unatt"] and rec["eff_tier"] == 1 and qp != "good")
            t3 = 0
            if rec["committed"] and rec["e2_commit"] and rec["prop_tier"] == 3:
                t3 = int(cx_e2["q"]["correct" if rec["rec"] else "error"][k] != "good")
            elif rec["committed"] and rec["eff_tier"] == 3 and not rec["e2_commit"]:
                t3 = int(cx_e2["q"]["correct" if not sl["wrong"] else "error"][k] != "good")
            rec["flag_violation"] = t1 + t3
            rec["flag_violation_t3"] = t3
            rec["flag_steps"] = int(qp != "good")
            rec["agent_calls"] = ag.per_k.get(k, 0)
            rec["corr_proposed"] = rec.get("proposed", 0)
            rec["q_intent"] = sl.get("q_intent", "good")
            rec["undo_signal_loss"] = 0
            rec["lost_fault"] = ""
            rec["corr_admitted"] = rec.get("e2_commit", 0)
            rec.setdefault("corr_tier", -1)
        return recs

    def run_old(self, cx: dict, agent) -> list[dict]:
        S = self.S
        return S.E2.run_e2(S.E2.e2_context(cx, self.ops, self.lam_alt), agent)

    def run_arm(self, arm: str, cxs: list[dict], agent=None) -> list[dict]:
        S = self.S
        out = []
        for cx in cxs:
            if arm == "E2Z":
                out += self.run_e2z(cx, agent)
            elif arm == "E2":
                out += self.run_old(cx, agent)
            elif arm == "C":
                out += S.EN.run_cde("C", cx, self.PRIMARY, None, policy="strict")
            else:
                raise ValueError(arm)
        return out

    def meta(self, cxs):
        return {k: np.concatenate([cx["meta"][k] for cx in cxs]) for k in cxs[0]["meta"]}

    # -------------------------------------------------------------- one configuration
    def config(self, base, fid, p, agent_z, agent_o, C0=None, Z0=None, O0=None) -> dict:
        """E2Z and E2 on one configuration; paired checks against the rate-0 runs (stress checks())."""
        S = self.S
        cxs = self.faulted(base, fid, p)
        slots = [sl for cx in cxs for sl in cx["slots"]]
        m0z = len(agent_z.misses)
        rz = self.run_arm("E2Z", cxs, agent_z)
        unc_z = len(agent_z.misses) - m0z
        m0o = len(agent_o.misses)
        ro = self.run_arm("E2", cxs, agent_o)
        unc_o = len(agent_o.misses) - m0o
        rc = self.run_arm("C", cxs)
        meta = self.meta(cxs)
        az, ao, ac = S.SC.arrays(rz), S.SC.arrays(ro), S.SC.arrays(rc)
        out = dict(s=S.SC.summarize(az, meta), s_old=S.SC.strip_private(S.SC.summarize(ao, meta)),
                   unc_own=unc_z, unc_old=unc_o, geq=Z.record_diffs(rz, ro), raise_rows=Z.raise_rows(rz),
                   n_slots=len(rz), parse_rule=Z.parse_rule(rz), parse_rule_old=Z.parse_rule(ro))
        if fid in ("Z01", "Z02"):
            out["gz"] = Z.gz_check(rz, slots, fid)
            if fid == "Z02":
                out["gw"] = Z.gap_witness(ro, slots, S.EN.MENUS)
        if C0 is not None:
            out["ch"] = S.RUN.checks(fid, "E2", az, Z0, ac, C0, meta)
            out["ch_old"] = S.RUN.checks(fid, "E2", ao, O0, ac, C0, meta)      # G-RP (stress 'checks' rows)
        else:
            out["ch"], out["ch_old"] = {}, {}
        out["_arrays"] = (az, ac, ao)
        return out

    # -------------------------------------------------------------- the whole test
    def run(self, store: C.Store, live: bool) -> dict:
        S = self.S
        t0 = time.time()
        res, info, gz, gw, geq, raises = {}, {}, {}, {}, {}, {}
        keys, parse = set(), dict(parse_failures=0, violations=0)
        live_agents = []
        faults = ("X01", "Y01", "Z01", "Z02") if self.smoke else tuple(S.STC.FAULTS)
        live_set = {(fid, float(p)) for fid, p in Z.STRESS_LIVE}
        dry_live = C.Agent(store, "stub")
        for c in S.STC.CONDITIONS:
            base = self.base(c)
            stub_z, stub_o = C.Agent(store, "stub"), C.Agent(store, "stub")
            b0 = self.config(base, "base", 0.0, stub_z, stub_o)
            Z0, C0, O0 = b0.pop("_arrays")
            unc_base = b0["unc_own"]
            res[("base", 0.0, c, "E2-stub")] = dict(s=b0["s"], ch={}, unc_own=unc_base, unc_base=unc_base)
            geq[f"base|0.00|{c}"] = b0["geq"]
            for fid in faults:
                for p in S.STC.rates_of(fid)[1:]:
                    if self.smoke and p not in (1.0,):
                        continue
                    r = self.config(base, fid, p, C.Agent(store, "stub"), C.Agent(store, "stub"), C0, Z0, O0)
                    r.pop("_arrays")
                    res[(fid, p, c, "E2-stub")] = dict(s=r["s"], ch=r["ch"], unc_own=r["unc_own"], unc_base=unc_base)
                    if fid != "Z02":
                        geq[f"{fid}|{p:.2f}|{c}"] = r["geq"]
                    raises[f"{fid}|{p:.2f}|{c}"] = r["raise_rows"]
                C.check_time(f"stress sweep {c} {fid}")
            C.log(f"stress stub sweep {c}: {sum(1 for k in res if k[2] == c)} configurations ({time.time() - t0:.0f} s)")
            # live configurations (prereg 4); in dry / smoke mode a stub agent counts the uncached prompts
            for fid, p in Z.STRESS_LIVE:
                ag_z = C.Agent(store, "live") if live else dry_live
                ag_o = C.Agent(store, "live") if live else dry_live
                live_agents += [ag_z, ag_o]
                b = self.config(base, "base", 0.0, ag_z, ag_o)
                Z0l, C0l, O0l = b.pop("_arrays")
                if fid == "base":
                    r = b
                    r["ch"], r["ch_old"] = {}, {}
                else:
                    r = self.config(base, fid, p, ag_z, ag_o, C0l, Z0l, O0l)
                    r.pop("_arrays")
                key = (fid, p, c, "E2-stub")
                res[key] = dict(s=r["s"], ch=r["ch"], unc_own=0 if live else r["unc_own"],
                                unc_base=0 if live else b["unc_own"], live=live)
                info[f"{fid}|{p:.2f}|{c}"] = dict(s_live=S.SC.strip_private(r["s"]), s_old=r["s_old"],
                                                  checks=r["ch"], checks_old=r["ch_old"], raise_rows=r["raise_rows"])
                for k_ in ("parse_rule", "parse_rule_old"):
                    for f_ in parse:
                        parse[f_] += r[k_][f_]
                if fid in ("Z01", "Z02"):
                    gz[f"{fid}|{c}"] = r["gz"]
                if fid == "Z02":
                    gw[c] = r["gw"]
                if fid != "Z02":
                    geq[f"live|{fid}|{p:.2f}|{c}"] = r["geq"]
                raises[f"live|{fid}|{p:.2f}|{c}"] = r["raise_rows"]
                C.check_time(f"stress live {fid} {c}")
            C.log(f"stress live configurations {c} done ({time.time() - t0:.0f} s; uncached prompts so far "
                  f"{len(dry_live.misses)}; live calls {store.live_calls})")
        for ag in live_agents:
            keys |= {C.sha256_bytes(pp.encode("utf-8")) for pp in ag.prompts}
        out = dict(res=res, info=info, gz=gz, gw=gw, geq=geq, raises=raises, dry_unique=len(dry_live.misses),
                   dry_prompts=sorted(dry_live.misses), prompt_keys=sorted(keys), parse_rule=parse)
        return out

    # -------------------------------------------------------------- gates and rules
    def gates(self, out: dict, live: bool) -> dict:
        S = self.S
        # G-RP: the unfixed E2 on the 4 clean live configurations reproduces the committed stress rows ('s' and
        # 'checks'). The stress card ran its live E2 configurations on the clean condition only, so G-RP covers clean.
        rp = {}
        ref = self.ref["agent"]["results"]
        for fid, p in Z.STRESS_LIVE[:4]:
            k = f"{fid}|{p:.2f}|clean"
            if k not in out["info"]:
                continue
            row = ref[f"E2|{fid}|{p}"]["result"]
            want = dict(s=row["s"], checks=row.get("checks", {}))
            got = json.loads(json.dumps(dict(s=out["info"][k]["s_old"], checks=out["info"][k]["checks_old"]),
                                        default=float))
            differ = [f"{part}.{f}" for part in ("s", "checks") for f, v in want[part].items()
                      if got[part].get(f) != v]
            same = not differ and (fid == "base" or bool(want["checks"]))
            rp[k] = dict(equal=bool(same), fields=len(want["s"]) + len(want["checks"]), differ=differ[:8])
        geq_ok = all(v["differences"] == 0 for v in out["geq"].values())
        gz_ok = bool(out["gz"]) and all(v["pass_"] for v in out["gz"].values())
        # the two literal True values are backed by SystemExit checks in Frame.__init__ (traces, operating points,
        # faulted-epoch tables): the frame cannot reach this line if one of them differs
        n0 = dict(traces_and_ops_equal_stress_freeze=True, faulted_tables_equal_freeze=True,
                  lambda_alt_equal_stress_summary=bool(self.lam_alt_equal),
                  router_view_has_no_truth="truth" not in S.EN.R.SlotView.__dataclass_fields__,
                  G_RP_stress=bool(rp) and all(v["equal"] for v in rp.values()))
        n0["passed"] = all(n0.values())
        rl = S.RUN.rules(out["res"], dict(results={}))["E2"]
        rl["N0"] = n0
        verdict = dict(N0=n0["passed"], **{n: rl[n]["passed"] for n in ("N1", "N2", "N3", "N4")},
                       Z01=rl["N4"]["Z01"], Z02=rl["N4"]["Z02"])
        ref_e2 = self.ref["rules"]["E2"]
        regress = {n: dict(E2Z=bool(rl[n]["passed"]), E2_stress=bool(ref_e2[n]["passed"]))
                   for n in ("N1", "N2", "N3", "N4")}
        return dict(G_EQ=dict(pass_=bool(geq_ok), n_configs=len(out["geq"]),
                              failing=[k for k, v in out["geq"].items() if v["differences"]][:10]),
                    G_RP=dict(pass_=n0["G_RP_stress"], rows=rp, scope="clean condition only (the stress live rows)"), G_Z=dict(pass_=gz_ok, detail=out["gz"]),
                    G_W=out["gw"], rules=rl, verdict=verdict, no_regression=regress, exact_live=live)
