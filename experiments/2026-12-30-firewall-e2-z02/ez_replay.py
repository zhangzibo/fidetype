"""F7.2.14 test (2): E2Z end to end in the F7.2.10 replay frame (prereg 5, 6), with G-RP, G-I, G-EQ and the
Z02 hint layer. Our own code, Apache-2.0. Runs in its own process (ez_common docstring).

The F7.2.10 clean traces are rebuilt with the F7.2.10 builder (replicates q0-q4, clean condition) and must equal
its committed layer and trace hashes (G-RP). Arms: C10 and D10 (F7.2.10 sn_arms.run), the unfixed E2 on D-OP1
(F7.2.9 rt_engine.run_arm, for G-EQ), E2Z and D10Z (ez_engine.run_rt_z). Hints: Z02 up-tier claims on a
Bernoulli share p of the called active slots (ez_core.hint_mask), p in {0, 0.10, 1.0}.
"""
from __future__ import annotations

import time

import numpy as np

import ez_common as C
import ez_core as Z
import ez_engine as ENG

# (K, arm, p): the runs of prereg 5 / 6.1
RUNS = ([("K0", a, 0.0) for a in ("C10", "D10", "E2", "E2Z", "D10Z")]
        + [("K0", a, p) for p in (0.10, 1.0) for a in ("D10Z", "E2Z")]
        + [("K2", a, 0.0) for a in ("C10", "D10", "E2", "E2Z")] + [("K2", a, 0.10) for a in ("D10Z", "E2Z")]
        + [("K1p", a, 0.0) for a in ("D10", "E2Z")] + [("K1p", a, 0.10) for a in ("D10Z", "E2Z")])
AGENT_ARMS = ("E2", "E2Z")


class Frame:
    def __init__(self, smoke: bool):
        R = C.load_replay()
        C.route_logs()
        self.R = R
        self.smoke = smoke
        self.eff = R.TT.effective_tier
        self.up = R.TT.UP_CLAIM
        self.cfg = {K: R.EN.Config(f"ez_{K}", K=K, base="D-OP1", arms=("C", "D-OP1", "E2")) for K in ("K0", "K2", "K1p")}

    # -------------------------------------------------------------- build (F7.2.10 main, clean part)
    def build(self) -> dict:
        R = self.R
        C10, L, NC, ST, SL, TR, RTC, R10 = R.C10, R.L, R.NC, R.ST, R.SL, R.TR, R.RTC, R.R10
        imp = RTC.check_imports()
        C.log(f"G-S6 F7.2.9 imported files equal its freeze: {len(imp)}")
        t = time.time()
        inp = L.load_inputs()
        op10 = NC.old10("ops_epn")
        oe = ST.ops_epn()
        consts = dict(T_P_equal=float(op10["P"]["T"]) == float(inp["opP"]["T"]),
                      tau_P_equal=float(oe["tau_P"]) == float(inp["opP"]["tau"]), menu_index=oe["name"] == "M3b")
        C.log(f"inputs loaded ({time.time() - t:.0f} s); constants {consts}")
        if not all(consts.values()):
            raise SystemExit(f"constants differ: {consts}")
        sm, lab = TR.load_sampler(), TR.load_labels()
        scores = TR.load_scores(lab)
        ppl = None
        if self.smoke:
            sp = inp["sp"]
            _e, emg = L.pairing(C10.MASTERS["q0"])
            ppl = {"R": [sp["R"][int(emg[0])], sp["R"][int(emg[1])]], "K": [sp["K"][0]]}
        est = C.stage("stack_epn", ST.epn_stack, inp, op10, oe, ppl)
        stack = dict(per=est["per"], tau=oe["tau_P"], rule=oe["rule"], e_min=oe["e_min"], rule_b=est["rule_b"],
                     rules_a=est["rules_a"])
        g4iii = dict(refit_ok=bool(est["refit_ok"]), trials_equal=bool(est["trials_equal"]),
                     fit_set=bool(all(est["fit_chk"].values())))
        fr = floors_ready(stack)
        C.log(f"G-RP stack (F7.2.10 G-R4 iii): {g4iii}; G-I floors ready before any layer: {fr}")
        if not all(fr.values()):
            raise SystemExit(f"G-I: floors missing before the layers: {fr}")
        ref = C.freeze_ref_f710()
        reps = ["q0"] if self.smoke else list(C10.MASTERS)
        layers, man, lam_ok = {}, {}, []
        for r in reps:
            lay, ext = SL.build_layer(inp, r, "clean", C10.MASTERS[r], stack)
            chk = L.check_layer(lay)
            h = C.sha256_bytes(RTC.canonical(lay))
            tr, full, _agg, ctx = SL.trace_and_ops(lay, sm, lab, scores)
            th = C.sha256_bytes(RTC.canonical(tr))
            lam_ok.append(R10.lam_only_cal(lay, tr, full))
            want = ref["layers"][f"{r}_clean"]
            man[r] = dict(layer_equal=h == want["layer"], trace_equal=th == want["trace"],
                          layer_checks=bool(all(chk.values())), lam_alt=float(full["lam_alt"]["0.2"]))
            layers[r] = dict(ext=ext, ctx=ctx)
            C.log(f"layer {r} clean: layer equal F7.2.10 {man[r]['layer_equal']}, trace equal {man[r]['trace_equal']}, "
                  f"checks {man[r]['layer_checks']}")
        gi = dict(floors_ready_before_layers=all(fr.values()), lambda_from_cal_and_fp_slots_only=bool(all(lam_ok)))
        frozen = flag_hash(stack, layers)
        return dict(layers=layers, man=man, g4iii=g4iii, gi=gi, stack=stack, frozen=frozen, ref=ref)

    # -------------------------------------------------------------- arms
    def run_one(self, K: str, arm: str, p: float, cx: dict, ext: dict, ri: int, agent) -> list[dict]:
        R = self.R
        cfg = self.cfg[K]
        if arm in ("C10", "D10"):
            return R.A.run(arm, cx, ext, cfg)
        if arm == "E2":
            return R.EN.run_arm("E2", cx, cfg, agent)
        cxh = cx
        if p > 0:
            mask = Z.hint_mask(ri, cx["v"], [s["called"] for s in cx["slots"]], [s["is_rest"] for s in cx["slots"]], p)
            cxh = Z.with_hints(cx, mask, self.up)
        if arm == "E2Z":
            return ENG.run_rt_z(R.EN, self.eff, "E2", cxh, cfg, agent)
        if arm == "D10Z":
            return ENG.run_rt_z(R.EN, self.eff, "D-OP1", cxh, cfg, None)
        raise ValueError(arm)

    def run(self, built: dict, store: C.Store, live: bool) -> dict:
        R = self.R
        t0 = time.time()
        ctxs = [(int(r[1:]), L_["ext"], cx) for r, L_ in sorted(built["layers"].items()) for cx in L_["ctx"]]
        if self.smoke:
            ctxs = ctxs[:2]
        agent = C.Agent(store, "live" if live else "stub")
        arrays, raises, recs_keep, nc = {}, {}, {}, {}
        parse = dict(parse_failures=0, violations=0)
        n_slots = sum(len(cx["slots"]) for _ri, _e, cx in ctxs)
        n_called = sum(sl["called"] for _ri, _e, cx in ctxs for sl in cx["slots"])
        for K, arm, p in RUNS:
            rows = []
            for ri, ext, cx in ctxs:
                rows += self.run_one(K, arm, p, cx, ext, ri, agent if arm in AGENT_ARMS else None)
            key = (K, arm, p)
            nc[f"{K}|{arm}|{p:.2f}"] = R.A.nc_check(rows, n_slots, n_called)
            if arm in AGENT_ARMS:
                pr = Z.parse_rule(rows)
                for f_ in parse:
                    parse[f_] += pr[f_]
            arrays[key] = R.S.to_arrays(rows)
            if arm in ("E2Z", "D10Z"):
                raises[f"{K}|{arm}|{p:.2f}"] = Z.raise_rows(rows)
                arrays[key]["t3_reads"] = np.array([x["t3_reads"] for x in rows], np.int16)
                arrays[key]["raised"] = np.array([x["raised"] for x in rows], np.int8)
            if (K, arm, p) in (("K0", "E2", 0.0), ("K0", "E2Z", 0.0), ("K0", "D10", 0.0), ("K0", "D10Z", 0.0),
                               ("K2", "E2", 0.0), ("K2", "E2Z", 0.0)):
                recs_keep[key] = rows
            C.check_time(f"replay {K} {arm} {p}")
            C.log(f"replay {K} {arm} p={p:.2f}: {len(rows)} records ({time.time() - t0:.0f} s; uncached prompts "
                  f"{len(agent.misses)}; live calls {store.live_calls}; peak RAM {C.peak_gb():.2f} GB)")
        geq = {"K0|E2Z_vs_E2": Z.record_diffs(recs_keep[("K0", "E2Z", 0.0)], recs_keep[("K0", "E2", 0.0)]),
               "K2|E2Z_vs_E2": Z.record_diffs(recs_keep[("K2", "E2Z", 0.0)], recs_keep[("K2", "E2", 0.0)]),
               "K0|D10Z_vs_D10": Z.record_diffs(recs_keep[("K0", "D10Z", 0.0)], recs_keep[("K0", "D10", 0.0)])}
        gi_after = flag_hash(built["stack"], built["layers"]) == built["frozen"]
        prompts = [pp for pp in agent.prompts if "Status: held." in pp]
        keys = sorted({C.sha256_bytes(pp.encode("utf-8")) for pp in agent.prompts})
        return dict(arrays=arrays, raises=raises, geq=geq, nc=nc, gi_after=gi_after, dry_unique=len(agent.misses),
                    prompt_keys=keys, parse_rule=parse,
                    dry_prompts=sorted(agent.misses), e2_prompts=sorted(prompts), n_ctx=len(ctxs))

    # -------------------------------------------------------------- G-RP counts
    def g_rp_counts(self, out: dict, ref: dict) -> dict:
        S = self.R.S
        sc = ref["results"]["clean"]["score"]
        res = {}
        for arm in ("C10", "D10"):
            a = out["arrays"][("K0", arm, 0.0)]
            s = S.sums(a)
            want = sc["arms"][arm]
            got = dict(confirms=int(s["conf"].sum()), completed_tasks=int(s["comp"].sum()), tasks=int(s["tasks"].sum()),
                       **{f"T{t}": dict(N=int(s[f"N{t}"].sum()), wrong_commits=int(s[f"WA{t}"].sum()),
                                        wrong_unattended_n=int(s[f"WU{t}"].sum())) for t in range(4)})
            ok = all(got[k] == want[k] for k in ("confirms", "completed_tasks", "tasks")) and all(
                got[f"T{t}"][f] == want[f"T{t}"][f] for t in range(4) for f in ("N", "wrong_commits", "wrong_unattended_n"))
            a2 = out["arrays"][("K2", arm, 0.0)]
            k2 = dict(attended_wrong_commits_real=int(((a2["committed_wrong"] > 0) & (a2["unatt"] == 0)).sum()),
                      unattended_wrong_commits_real=int((a2["wrong_unatt"] > 0).sum()))
            wk2 = sc["report"]["K2"][arm]
            ok2 = all(k2[k] == wk2[k] for k in k2)
            res[arm] = dict(K0_equal=bool(ok), K2_equal=bool(ok2))
        return res


def floors_ready(stack: dict) -> dict:
    """G-I (F7.2.10 rule, clean part): every floor the arms use exists before any layer is built."""
    rk = ("kind", "q", "floors", "ceils")
    ok = lambda r: isinstance(r, dict) and all(k in r for k in rk)  # noqa: E731
    return dict(M3b_epn=ok(stack["rule"]), DSb_epn=ok(stack["rule_b"]),
                DSa_rules=len(stack["rules_a"]) > 0 and all(v is None or ok(v) for v in stack["rules_a"].values()),
                e_min=bool(np.isfinite(stack["e_min"])), flags_per_trial=len(stack["per"]) > 0)


def flag_hash(stack: dict, layers: dict) -> str:
    """G-I: sha256 of the per-trial flags, the floors and every layer's extra flags (F7.2.10 flag_hashes, clean)."""
    per = {f"{k[0]}{k[1]}": {f: np.asarray(v[f]).tolist() for f in sorted(v) if f in
                             ("base", "soft", "hard_b", "soft_a", "q10")} for k, v in sorted(stack["per"].items())}
    obj = dict(per=per, floors=dict(a=stack["rule"], b=stack["rule_b"],
                                    r=sorted((f"{k[0]}{k[1]}", v) for k, v in stack["rules_a"].items()),
                                    e=(stack["e_min"], stack["tau"])),
               ext={r: sorted((f"{k[0]}_{k[1]}", e) for k, e in L_["ext"].items()) for r, L_ in sorted(layers.items())})
    return C.sha256_bytes(C.jbytes(obj))
