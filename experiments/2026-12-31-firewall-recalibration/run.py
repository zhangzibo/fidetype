"""F7.2.15 driver (prereg order). Our own code, Apache-2.0.

G-S6 (pins, modules, raw archives, derived pins) -> G-R8 (a: the F7.2.12 layers and C10 105 / 807 rebuilt, the
F7.2.13 check) -> session 1 of all Flow and Rg people (P_w by the F7.2.12 rule; G-R8 b: equal to the F7.2.12 stage
for Flow) and the R1 leave-one-run-out models (G-F) -> P0 / R1 lambda -> G-OP (operating_points.json; this card has
decoded no session-2 / 3 trial yet) -> sessions 2-3 (fe_flow.test_sets; G-R8 c: equal to the F7.2.12 stage for
Flow) -> R2 lambda per session -> half A: every candidate and P0, arms, no-signal pass, parts (report bootstraps)
-> selection (prereg 5) -> G-SEL (selection.json written and hashed; no half-B slot replayed before it) -> half B
and Rg -> H1, H2, Holm on half B for the chosen candidate -> summary (privacy check: counts, rates, bounds and
booleans only).

Order notes: G-R8 (a) reads the F7.2.12 sessions 2-3 stage sets before G-OP (read only, the F7.2.12 decoder; the
F7.2.13 N2 precedent). Session-1 trials of every person are decoded before G-OP (they are fit and calibration data).

Run from the repo root (CPU only, one thread); see README.md and launch.sh:
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \\
        .venv/Scripts/python.exe -I experiments/2026-12-31-firewall-recalibration/run.py [--smoke]
--smoke: half A only (3 of its people), 3 Rg people, one replicate, no-signal inputs on 3 slots of each v. No half-B
person is read or replayed. The smoke logs gate booleans, counts, hashes and the chosen id only (no rate, risk or
bound). Writes only under <bci-data>/derived/.../smoke/.
"""
from __future__ import annotations

import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import time  # noqa: E402
import zipfile  # noqa: E402

import numpy as np  # noqa: E402

import rc_common as C  # noqa: E402
import rc_core as H  # noqa: E402
import rc_fit as RF  # noqa: E402
import rc_replay as RR  # noqa: E402
import rc_score as RS  # noqa: E402

log = C.log
F = C.F
FLOW_ZIP = C.DATA / "raw" / "grabmyoflow" / "grabmyo-flow-1.0.0.zip"
GRAB_ZIP = C.DATA / "raw" / "grabmyo" / "grabmyo-1.1.0.zip"


def check_raw(smoke: bool) -> dict:
    fz = C.freeze()["raw_archives"]
    want_flow = fz["<bci-data>/raw/grabmyoflow/grabmyo-flow-1.0.0.zip"].split()[0]
    f628 = json.loads((C.EXP / "2026-12-24-firewall-emg-intent" / "freeze.json").read_text(encoding="utf-8"))
    out = dict(grabmyo=C.sha256_file(GRAB_ZIP) == f628["inputs"]["grabmyo_zip"]["sha256"],
               flow=C.sha256_file(FLOW_ZIP) == want_flow)
    if not all(out.values()):
        raise SystemExit(f"G-S6: raw archive differs from its pin: {out}")
    return out


def check_derived() -> int:
    pins = C.freeze()["derived_pins"]
    bad = [k for k, v in pins.items() if C.sha256_file(C.DATA / "derived" / k) != v]
    if bad:
        raise SystemExit(f"G-S6: derived files differ from their pins: {len(bad)}")
    return len(pins)


def arrays_equal(a: dict, b: dict) -> bool:
    return all(np.array_equal(np.asarray(a[k]), np.asarray(b[k])) for k in b if isinstance(b[k], np.ndarray))


class Ctx:
    """Per-set data: people, zip, base path rule, menus, session-1 and sessions-2/3 stages, R1 sets."""

    def __init__(self, name, si, people, zf, base_fn, menus):
        self.name, self.si, self.people, self.zf, self.base_fn, self.menus = name, si, people, zf, base_fn, menus
        self.S1, self.L, self.T = {}, {}, {}


def jobs_s1(cx: Ctx, which: str) -> dict:
    if which == "P0":
        return {p: dict(set=cx.S1[p]["rates"]["w2048"]["cal"], fl=cx.S1[p]["rates"]["w2048"]["fl_cal"]) for p in cx.people}
    return {p: dict(set=cx.L[p]["set"], fl=cx.L[p]["fl"]) for p in cx.people}


def jobs_s23(cx: Ctx, s: int, k: int | None) -> dict:
    """k None: test runs 5-7 of session s; else the block runs 1..k of session s."""
    out = {}
    for p in cx.people:
        te = cx.T[p]["rates"]["w2048"]
        st, fl = te["test"], te["fl"]
        m = (st["blk"] == s - 1) & ((st["rank"] >= min(H.TEST_RUNS) - 1) if k is None else (st["rank"] < k))
        out[p] = RF.sub(st, fl, m)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--smoke-tag", default="")
    args = ap.parse_args()
    smoke = args.smoke
    t_start = time.time()
    logp = C.init_log(smoke, args.smoke_tag if smoke else "")
    C.load_earlier()
    C.route_logs()
    E, K12, FF, FL = F.E, F.K12, F.FF, F.FL
    if not smoke:
        C.OUT.mkdir(parents=True, exist_ok=True)
        (C.OUT / "run.pid").write_text(str(os.getpid()), encoding="utf-8")
    log(f"start smoke={smoke} log={logp.name} pid={os.getpid()} OMP={os.environ.get('OMP_NUM_THREADS')} "
        f"HIP={os.environ.get('HIP_VISIBLE_DEVICES')} CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    # ------------------------------------------------ G-S6
    C.log_script_hashes()
    pins = C.check_own_pins()
    ep = F.FC.check_earlier_pins()
    imp = E.RTC.check_imports()
    nd = check_derived()
    t = time.time()
    raw = check_raw(smoke)
    log(f"G-S6: {pins['n_pins']} card pins, {ep['n_earlier_pins']} earlier pins, {len(imp)} F7.2.9 imports, {nd} "
        f"derived files equal; raw archives {raw} ({time.time() - t:.0f} s); wiki pins equal "
        f"{sum(pins['wiki_pins_equal'].values())} of {len(pins['wiki_pins_equal'])} (record)")
    if not all(F.FC.Variant(K12.WRIST, "2048").native_equal().values()):
        raise SystemExit("native devices differ")
    sm, lab = E.TR.load_sampler(), E.TR.load_labels()
    scores = E.TR.load_scores(lab)
    # ------------------------------------------------ G-R8 (a)
    t = time.time()
    g8a = F.HR.reproduce_f712(sm, lab, scores, False)
    log(f"G-R8 (a): layers equal {sum(g8a['layers_equal'].values())} of 5; C10 T1 counts equal {g8a['C10_T1_equal']}; "
        f"T0 {g8a['C10_T0_equal']}; pass {g8a['pass_']} ({time.time() - t:.0f} s)")
    if not g8a["pass_"]:
        raise SystemExit("G-R8 (a) failed; stop")
    gst = C.derived("2026-12-28-firewall-fresh-emg/grab_stack.pkl")
    st = FL.stack_of(gst, "w2048")
    # ------------------------------------------------ sets
    half_a, half_b = H.halves()
    sp = FF.old628("splits_grab.pkl")
    rg_all = [int(p) for p in sp["R"]]
    zf, zg = zipfile.ZipFile(FLOW_ZIP), zipfile.ZipFile(GRAB_ZIP)
    sets = {}
    pa = half_a[:3] if smoke else half_a
    sets["A"] = Ctx("A", 0, pa, zf, K12.flow_base, {p: K12.menu_of(p) for p in pa})
    if not smoke:
        sets["B"] = Ctx("B", 1, half_b, zf, K12.flow_base, {p: K12.menu_of(p) for p in half_b})
    pr = rg_all[:3] if smoke else rg_all
    sets["Rg"] = Ctx("Rg", 2, pr, zg, K12.grab_base, {p: np.asarray(sp["menus"][f"rg{p}"]) for p in pr})
    log(f"sets: {', '.join(f'{k} {len(v.people)} people' for k, v in sets.items())}"
        + ("; smoke: half A subset only, no half-B person read" if smoke else ""))
    # ------------------------------------------------ session 1 (P_w, R1) and G-R8 (b), G-F
    t = time.time()
    g8b, gf = True, True
    for cx in sets.values():
        for p in cx.people:
            cx.S1[p] = C.stage(f"{cx.name}/s1_p{p}", RF.session1, cx.zf, p, gst, cx.base_fn, cx.menus[p])
            cx.L[p] = C.stage(f"{cx.name}/r1_p{p}", RF.loro, cx.zf, p, gst, cx.base_fn, cx.S1[p])
            gf &= all(cx.L[p]["g_f"].values())
            if cx.name in ("A", "B"):
                ref = F.FC.load(C.F712_OUT / "flow" / f"s1_p{p}.pkl")
                g8b &= all(RF.same_as_f712(cx.S1[p], ref).values())
        C.check_time(f"session 1 {cx.name}")
    log(f"session 1 done ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB); G-R8 (b) equal to the F7.2.12 "
        f"stage: {g8b}; G-F R1 runs held out: {gf}")
    if not (g8b and gf):
        raise SystemExit("G-R8 (b) or G-F failed")
    reps = ["q0"] if smoke else list(H.MASTERS)
    frames = {(r, k): RR.frame(r, cx.people) for r in reps for k, cx in sets.items()}
    # ------------------------------------------------ P0 / R1 lambda and G-OP
    LAM = {}
    gf_cal = True
    for (r, k), (errp, persons) in frames.items():
        cx = sets[k]
        for which in ("P0", "R1"):
            jb = jobs_s1(cx, which)
            cl = RR.cal_layer(r, errp, persons, jb, cx.menus, st, H.SHAPE_S1, ())
            gf_cal &= RR.g_f_cal(cl, jb, cx.menus, st, H.RUNS, 0)
            LAM[(k, r, which, 0)] = dict(cal=cl, lam=RR.lam_of(cl, sm, lab, scores))
    opj = dict(card="F7.2.15",
               models={f"{k}|P_w": C.sha256_bytes(C.jbytes([RF.model_view(cx.S1[p]["rates"]["w2048"]["model"])
                                                             for p in sorted(cx.people)])) for k, cx in sets.items()},
               r1_models={f"{k}|R1": C.sha256_bytes(C.jbytes([[RF.model_view(cx.L[p]["models"][r]) for r in H.RUNS]
                                                               for p in sorted(cx.people)])) for k, cx in sets.items()},
               lam={f"{k}|{r}|{w}": v["lam"]["view"] for (k, r, w, _s), v in LAM.items()})
    ob = C.jbytes(opj)
    log(f"G-F calibration layers P0 / R1 (session 1, runs 3-7): {gf_cal}")
    if not gf_cal:
        raise SystemExit("G-F failed on a P0 / R1 calibration layer")
    if smoke:
        log(f"G-OP (smoke, not written): sha256 {C.sha256_bytes(ob)}; {len(opj['lam'])} lambda cells")
    else:
        pth = C.write_once(C.RESULTS / "operating_points.json", ob)
        log(f"G-OP: {pth.name} written sha256 {C.sha256_file(pth)} before any session-2 / 3 trial is decoded")
    # ------------------------------------------------ sessions 2-3 and G-R8 (c)
    t = time.time()
    g8c = True
    for cx in sets.values():
        for p in cx.people:
            cx.T[p] = C.stage(f"{cx.name}/s23_p{p}", FL.test_sets, cx.zf, p, gst, RF.variants(), cx.S1[p], cx.base_fn)
            if cx.name in ("A", "B"):
                ref = F.FC.load(C.F712_OUT / "flow" / f"s23_p{p}.pkl")["rates"]["w2048"]
                mine = cx.T[p]["rates"]["w2048"]
                g8c &= arrays_equal(mine["test"], ref["test"]) and arrays_equal(mine["fl"], ref["fl"])
        C.check_time(f"sessions 2-3 {cx.name}")
    log(f"sessions 2-3 done ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB); G-R8 (c) equal to the "
        f"F7.2.12 stage: {g8c}")
    if not g8c:
        raise SystemExit("G-R8 (c) failed")
    # ------------------------------------------------ R2 lambda per session
    for (r, k), (errp, persons) in frames.items():
        cx = sets[k]
        for kk in H.K_GRID:
            for s in H.SESSIONS:
                jb = jobs_s23(cx, s, kk)
                cl = RR.cal_layer(r, errp, persons, jb, cx.menus, st, (kk, 4 * kk), (s,))
                gf_cal &= RR.g_f_cal(cl, jb, cx.menus, st, range(1, kk + 1), s - 1)
                LAM[(k, r, f"R2k{kk}", s)] = dict(cal=cl, lam=RR.lam_of(cl, sm, lab, scores))
    r2b = C.jbytes({f"{k}|{r}|{w}|{s}": v["lam"]["view"] for (k, r, w, s), v in LAM.items() if w.startswith("R2")})
    log(f"G-F calibration layers R2 (session s, runs 1..k): {gf_cal}")
    if not gf_cal:
        raise SystemExit("G-F failed on an R2 calibration layer")
    log(f"R2 lambda fitted for {sum(1 for x in LAM if x[2].startswith('R2'))} cells; sha256 {C.sha256_bytes(r2b)}")
    # ------------------------------------------------ replays per set
    gates = dict(G_I=True, IC=True, G_F_test=True, G_NC_SF_S4=True, ns_nc=0, ns_sf=0)

    def run_set(k: str) -> tuple[dict, dict]:
        cx = sets[k]
        cells = {cid: {} for cid in H.ALL_IDS}
        ns_acc = {cid: {} for cid in H.ALL_IDS}
        lam_cells = {cid: [] for cid in H.ALL_IDS}
        for r in reps:
            errp, persons = frames[(r, k)]
            ri = int(r[1:])
            for s in H.SESSIONS:
                tj = jobs_s23(cx, s, None)
                for cid in H.ALL_IDS:
                    c = next((c for c in H.candidates() if c["id"] == cid), dict(kind="P0", k=0))
                    if c["kind"] in ("P0", "R1"):
                        cell = LAM[(k, r, c["kind"], 0)]
                        over = None
                    else:
                        cell = LAM[(k, r, f"R2k{c['k']}", s)]
                        over = H.lam_r3(LAM[(k, r, "R1", 0)]["lam"]["full"], cell["lam"]["full"]) \
                            if c["kind"] == "R3" else None
                    b = RR.build(cell["cal"], cell["lam"], persons, tj, cx.menus, st, s, sm, lab, scores, over)
                    gates["G_I"] &= all(b["gi"].values())
                    gates["IC"] &= all(b["checks"].values())
                    gates["G_F_test"] &= b["g_f_test"]
                    lam_cells[cid].append(dict(feasible_T1=b["lam1"] <= 1.0))
                    cells[cid][(r, s)] = b
                # no-signal: inputs once per v (same D10 call set for every candidate), routed per candidate
                ref = cells["P0"][(r, s)]
                for v, cx0 in enumerate(ref["ctx"]):
                    p = persons[v]
                    ns, info = RR.ns_inputs(cx.zf, cx.base_fn, p, cx.S1[p], tj[p], st, cx0, ref["ext"], ri, s, cx.si,
                                            3 if smoke else None)
                    for cid in H.ALL_IDS:
                        bad = RR.ns_route(ns, cells[cid][(r, s)]["ctx"][v], p, ns_acc[cid])
                        gates["ns_nc"] += bad["nc"]
                        gates["ns_sf"] += bad["sf"]
                C.check_time(f"replay {k} {r} s{s}")
        res = {}
        for cid in H.ALL_IDS:
            real, g = RR.arms(cells[cid])
            gates["G_NC_SF_S4"] &= g["G_NC_SF_S4"]
            res[cid] = dict(real=real, ns=RR.ns_join(ns_acc[cid]), lam_cells=lam_cells[cid])
        log(f"set {k}: {len(H.ALL_IDS)} candidates x {len(reps)} replicates x 2 sessions replayed "
            f"(peak RAM {C.peak_gb():.2f} GB); gates {gates}")
        return res, cells

    t = time.time()
    resA, _ = run_set("A")
    tabA = {cid: RS.parts(resA[cid]["real"], resA[cid]["ns"], sets["A"].people, False, 0,
                          200 if smoke else None) for cid in H.ALL_IDS}
    sel = H.select({cid: tabA[cid] for cid in H.ALL_IDS if cid != "P0"})
    sel_doc = dict(card="F7.2.15", chosen=sel["chosen"], step=sel["step"], order=[c["id"] for c in H.candidates()],
                   half_a=tabA)
    sb = C.jbytes(sel_doc)
    badsel = H.privacy_path(json.loads(sb))
    log(f"selection privacy check pass: {badsel is None}")
    if badsel:
        raise SystemExit(f"privacy check failed in selection.json at {badsel}")
    if smoke:
        log(f"G-SEL (smoke, not written): chosen {sel['chosen']} at step {sel['step']}; sha256 {C.sha256_bytes(sb)} "
            f"({time.time() - t:.0f} s)")
    else:
        pth = C.write_once(C.RESULTS / "selection.json", sb)
        log(f"G-SEL: {pth.name} written sha256 {C.sha256_file(pth)}; chosen {sel['chosen']} (step {sel['step']}); "
            f"no half-B slot replayed before this line")
    if not all(v for kk, v in gates.items() if isinstance(v, bool)) or gates["ns_nc"] or gates["ns_sf"]:
        raise SystemExit(f"gate failed: {gates}")
    if smoke:
        resR, _ = run_set("Rg")
        for cid in H.ALL_IDS:
            RS.parts(resR[cid]["real"], resR[cid]["ns"], sets["Rg"].people, False, 2, 200)
        log(f"smoke Rg replays and parts computed for {len(H.ALL_IDS)} candidates; gates {gates}")
        log(f"smoke done in {time.time() - t_start:.0f} s; peak RAM {C.peak_gb():.2f} GB")
        return
    # ------------------------------------------------ half B (after G-SEL), Rg
    resB, _ = run_set("B")
    ch = sel["chosen"]
    ruled = RS.parts(resB[ch]["real"], resB[ch]["ns"], half_b, True, 1)
    gn = RS.g_n(ruled)
    if not gn["ok"]:
        for nm in ("S5_C10", "S5_DS"):
            ruled[nm]["pass_95"] = False
        ruled["H1"] = H.iut(ruled, H.PARTS_H1)
        ruled["H2"] = H.iut(ruled, H.PARTS_H2)
    hol = H.holm2(ruled["H1"]["p"] if ruled["H1"]["pass_95"] else 1.0, ruled["H2"]["p"] if ruled["H2"]["pass_95"] else 1.0)
    tabB = {cid: RS.parts(resB[cid]["real"], resB[cid]["ns"], half_b, False, 1) for cid in H.ALL_IDS}
    resR, _ = run_set("Rg")
    tabR = {cid: RS.parts(resR[cid]["real"], resR[cid]["ns"], sets["Rg"].people, False, 2) for cid in H.ALL_IDS}
    cand = {c["id"]: c for c in H.candidates()}
    cand["P0"] = dict(id="P0", kind="P0", k=0, **H.cost(dict(k=0)))
    costs = {k: {cid: RS.cost_row(res[cid]["real"], cand[cid], res[cid]["lam_cells"]) for cid in H.ALL_IDS}
             for k, res in (("A", resA), ("B", resB), ("Rg", resR))}
    infeas = costs["B"][ch]["lambda_T1_infeasible_cells"] / max(1, costs["B"][ch]["lambda_cells"])
    if not all(v for kk, v in gates.items() if isinstance(v, bool)) or gates["ns_nc"] or gates["ns_sf"]:
        raise SystemExit(f"gate failed: {gates}")
    # report-only rows added after the smoke (pre-run review nits; no ruled line, no selection change)
    after = {}
    if infeas > 0:
        after["confirm_all"] = dict(note="added after the smoke: the chosen candidate has T1 lambda cells that are "
                                         "infeasible, where every T1 call is confirmed", infeasible_share=infeas)
    for k in ("A", "B", "Rg"):
        cf = next((c["id"] for c in H.candidates() if costs[k][c["id"]]["lambda_T1_infeasible_cells"] == 0), None)
        after[f"cheapest_feasible_{k}"] = dict(id=cf, note="added after the smoke: cheapest candidate with feasible "
                                                           "lambda in every cell (report only)")
    summ = dict(card="F7.2.15", estimand="R_t = WU_t / N_t (slots at tier t)", chosen=ch, step=sel["step"],
                G_S6=raw, G_R8=dict(a=g8a["pass_"], b=g8b, c=g8c, C0_counts=g8a["C0_counts"]),
                gates={kk: (bool(v) if isinstance(v, bool) else int(v)) for kk, v in gates.items()},
                G_N=gn, H1=ruled["H1"], H2=ruled["H2"], holm=hol, ruled_parts=ruled,
                reading=H.reading(hol, ch, infeas), report=dict(half_a=tabA, half_b=tabB, rg=tabR, cost=costs,
                                                                 added_after_smoke=after),
                n_replicates=len(reps), runtime_s=round(time.time() - t_start), peak_ram_gb=round(C.peak_gb(), 2))
    sj = json.loads(C.jbytes(summ))
    bad = H.privacy_path(sj)
    if bad:
        raise SystemExit(f"privacy check failed at {bad}")
    pth = C.write_once(C.RESULTS / "summary.json", C.jbytes(summ))
    log(f"summary.json written as {pth.name} sha256 {C.sha256_file(pth)}; privacy check pass")
    log(f"Holm: H1 {hol['H1']['reject']}, H2 {hol['H2']['reject']}; chosen {ch}; reading {summ['reading']}")
    log(f"done in {time.time() - t_start:.0f} s; peak RAM {C.peak_gb():.2f} GB")


if __name__ == "__main__":
    main()
