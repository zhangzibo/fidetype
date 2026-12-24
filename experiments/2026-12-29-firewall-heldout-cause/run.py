"""F7.2.13 driver (prereg 3-10 order): G-S6 (pins, modules, raw archives, derived pins) -> G-R7 (C0: the F7.2.12
layers and C10 counts reproduced; a miss stops) -> stacks (A2 check) -> session 1 of Flow and Rg (fold models, G-F)
-> lambda per replicate, condition and fold from calibration slots -> G-OP (operating_points.json written and hashed
before any held-out or session-2 / 3 slot is replayed; this card decodes no session-2 / 3 trial before it) -> sessions
2-3 -> replays (G-I, G-NC, G-SF, G-F on test slots) -> FX2 (lambda on session 2, logged before the FX2 session-3
replay) -> G-N, H1-H3, Holm, W, report rows, readings -> summary. Our own code, Apache-2.0.
Order notes (freeze.json N2): G-R7 reads the F7.2.12 sessions 2-3 stage sets before G-OP (read only, the F7.2.12
decoder, not a fold model); H_j trials are decoded in the session-1 stage before G-OP, and only their replay comes
after; session-3 slots are replayed in the pooled sessions 2-3 replays before FX2.

Run from the repo root (CPU only, one thread); see README.md and launch.sh:
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-29-firewall-heldout-cause/run.py [--smoke]
--smoke: GRABMyo Rg only (reused): three Rg people stand in for the Flow people and three other Rg people form the
Rg set; one replicate. G-R7 runs in full on the F7.2.12 cached stages (reused). The smoke logs gate booleans,
counts of slots and shapes only: no risk, rate or contrast value. Writes only under <bci-data>/derived/.../smoke/.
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

import ho_common as C  # noqa: E402
import ho_core as H  # noqa: E402
import ho_fit as HF  # noqa: E402
import ho_replay as HR  # noqa: E402
import ho_score as HS  # noqa: E402

log = C.log
F = C.F
FLOW_ZIP = C.DATA / "raw" / "grabmyoflow" / "grabmyo-flow-1.0.0.zip"
GRAB_ZIP = C.DATA / "raw" / "grabmyo" / "grabmyo-1.1.0.zip"
# (condition, set, job name of fold j, calibration runs of fold f)
CONDS = (("C1-out", "flow", lambda j: f"P{j}", "L"), ("C1-in", "flow", lambda j: f"P{j}", "F"),
         ("C2", "flow", lambda j: "X", "L"), ("C3-w", "rg", lambda j: f"P{j}", "L"),
         ("C3-28", "rg", lambda j: f"P28_{j}", "L"))


def stack_key(name: str) -> str:
    return "X" if name == "X" else ("P28" if name.startswith("P28") else "P")


def check_raw(smoke: bool) -> dict:
    """G-S6: the Flow zip equals this card's pin; the GRABMyo zip equals the F6.2.8 freeze value. The smoke skips
    the Flow zip (it reads no Flow member) and hashes the GRABMyo zip it reads."""
    fz = C.freeze()["raw_archives"]
    want_flow = fz["<bci-data>/raw/grabmyoflow/grabmyo-flow-1.0.0.zip"].split()[0]
    f628 = json.loads((C.EXP / "2026-12-24-firewall-emg-intent" / "freeze.json").read_text(encoding="utf-8"))
    out = dict(grabmyo=C.sha256_file(GRAB_ZIP) == f628["inputs"]["grabmyo_zip"]["sha256"])
    out["flow"] = "skipped in the smoke run (no Flow member read)" if smoke else C.sha256_file(FLOW_ZIP) == want_flow
    if not all(v is True for v in out.values() if not isinstance(v, str)):
        raise SystemExit(f"G-S6: raw archive differs from its pin: {out}")
    return out


def check_derived() -> int:
    """G-S6: every earlier derived file this card reads equals its pin (freeze.json derived_pins, note N0)."""
    pins = C.freeze()["derived_pins"]
    bad = [k for k, v in pins.items() if C.sha256_file(C.DATA / "derived" / k) != v]
    if bad:
        raise SystemExit(f"G-S6: derived files differ from their pins: {len(bad)}")
    return len(pins)


def subsets(S1: dict, name: str, runs) -> dict:
    return {p: HF.sub(s["jobs"][name], np.isin(s["jobs"][name]["set"]["rank"], H.ranks(runs))) for p, s in S1.items()}


def model_hash(S: dict, name: str) -> str:
    return C.sha256_bytes(C.jbytes([HF.view(S[p]["models"][name]) for p in sorted(S)]))


def fit_hash(S: dict, name: str) -> str:
    return C.sha256_bytes(C.jbytes([np.asarray(S[p]["fit_trials"][name]).tolist() for p in sorted(S)]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--smoke-tag", default="", help="smoke folder name under <OUT>/smoke/")
    args = ap.parse_args()
    smoke = args.smoke
    t_start = time.time()
    logp = C.init_log(smoke, args.smoke_tag if smoke else "")
    C.load_earlier()
    C.route_logs()
    E, K12, FF = F.E, F.K12, F.FF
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
    log(f"G-S6 pins: {pins['n_pins']} card pins, {ep['n_earlier_pins']} earlier pins, {len(imp)} F7.2.9 imports, "
        f"{nd} derived files equal; wiki pins equal {sum(pins['wiki_pins_equal'].values())} of "
        f"{len(pins['wiki_pins_equal'])} (record)")
    t = time.time()
    raw = check_raw(smoke)
    log(f"G-S6 raw archives: {raw} ({time.time() - t:.0f} s)")
    nat = F.FC.Variant(K12.WRIST, "2048").native_equal()
    if not all(nat.values()):
        raise SystemExit(f"native devices differ: {nat}")
    sm, lab = E.TR.load_sampler(), E.TR.load_labels()
    scores = E.TR.load_scores(lab)
    # ------------------------------------------------ G-R7 (C0)
    t = time.time()
    g7 = HR.reproduce_f712(sm, lab, scores, False)
    log(f"G-R7: layers equal {sum(g7['layers_equal'].values())} of {len(g7['layers_equal'])}; C10 T1 counts equal "
        f"{g7['C10_T1_equal']}; T0 counts equal {g7['C10_T0_equal']}; pass {g7['pass_']} ({time.time() - t:.0f} s, "
        f"peak RAM {C.peak_gb():.2f} GB)")
    if not g7["pass_"]:
        raise SystemExit("G-R7 failed: C0 does not reproduce F7.2.12; stop")
    # ------------------------------------------------ stacks
    gst = C.derived("2026-12-28-firewall-fresh-emg/grab_stack.pkl")
    op_pg = C.derived("2026-12-24-firewall-emg-intent/op_pg.pkl")
    lpg = C.derived("2026-12-24-firewall-emg-intent/lam_p_grab.pkl")
    sts = HF.stacks(gst, op_pg, lpg)
    srec = HF.stack_record(sts, gst)
    log(f"A2 stack checks: {srec['checks']}")
    if not all(srec["checks"].values()):
        raise SystemExit("A2: the 28-channel stack differs from the frozen F6.2.8 / F6.2.12 values")
    # ------------------------------------------------ people and session 1
    sp = FF.old628("splits_grab.pkl")
    rg_all = [int(p) for p in sp["R"]]
    if smoke:
        flow_people, rg_people = rg_all[:3], rg_all[3:6]
        zf = zipfile.ZipFile(GRAB_ZIP)
        flow_base = K12.grab_base
        flow_menu = {p: np.asarray(sp["menus"][f"rg{p}"]) for p in flow_people}
        log("smoke: 3 GRABMyo Rg people stand in for the Flow people; 3 other Rg people form the Rg set (reused)")
    else:
        flow_people, rg_people = list(K12.FLOW_PEOPLE), rg_all
        zf = zipfile.ZipFile(FLOW_ZIP)
        flow_base = K12.flow_base
        flow_menu = {p: K12.menu_of(p) for p in flow_people}
    zg = zipfile.ZipFile(GRAB_ZIP)
    rg_menu = {p: np.asarray(sp["menus"][f"rg{p}"]) for p in rg_people}
    S1 = dict(flow={}, rg={})
    t = time.time()
    for p in flow_people:
        S1["flow"][p] = C.stage(f"flow/s1_p{p}", HF.session1, zf, p, flow_base, sts, "flow", flow_menu[p])
    for p in rg_people:
        S1["rg"][p] = C.stage(f"rg/s1_p{p}", HF.session1, zg, p, K12.grab_base, sts, "rg", rg_menu[p])
    C.check_time("session 1")
    gf = {f"{k}": all(all(HF.g_f(s).values()) for s in S1[k].values()) for k in S1}
    log(f"session 1 done: {len(flow_people)} + {len(rg_people)} people ({time.time() - t:.0f} s, peak RAM "
        f"{C.peak_gb():.2f} GB); G-F folds and fit trials: {gf}")
    if not all(gf.values()):
        raise SystemExit(f"G-F failed: {gf}")
    menus = dict(flow=flow_menu, rg=rg_menu)
    people = dict(flow=flow_people, rg=rg_people)
    # ------------------------------------------------ lambda (calibration slots only)
    reps = ["q0"] if smoke else list(H.MASTERS)
    frames = {(r, k): HR.frame(r, k, K12.FLOW_PEOPLE if k == "flow" else rg_all,
                               people[k] if smoke else None) for r in reps for k in ("flow", "rg")}
    folds = H.folds()
    LAM, gf_cal = {}, True
    t = time.time()
    for r in reps:
        for cond, kind, job_of, part in CONDS:
            errp, persons = frames[(r, kind)]
            for f in folds:
                j = f["j"]
                name = job_of(j)
                st = sts[stack_key(name)]
                cj = subsets(S1[kind], name, f[part])
                cl = HR.cal_layer(r, errp, persons, cj, menus[kind], st, H.SHAPE_CAL, (j,))
                gf_cal &= HR.g_f_layer(cl, cj, menus[kind], st, f[part], "cal")
                LAM[(r, cond, j)] = dict(cal=cl, lam=HR.lam_of(cl, sm, lab, scores))
    log(f"lambda fitted for {len(LAM)} (replicate, condition, fold) cells ({time.time() - t:.0f} s); G-F calibration "
        f"slots from their runs only: {gf_cal}")
    if not gf_cal:
        raise SystemExit("G-F failed on calibration slots")
    # ------------------------------------------------ G-OP
    opj = dict(card="F7.2.13", folds=folds,
               models={f"{k}|{n}": dict(model_sha256=model_hash(S1[k], n), fit_trials_sha256=fit_hash(S1[k], n))
                       for k in S1 for n in sorted(next(iter(S1[k].values()))["models"])},
               lam={f"{r}|{c}|{j}": v["lam"]["view"] for (r, c, j), v in LAM.items()},
               stacks=srec["constants"], estimand="R_t = WU_t / N_t (slots at tier t), amendment A1")
    ob = C.jbytes(opj)
    if smoke:
        log(f"G-OP (smoke, not written): operating points sha256 {C.sha256_bytes(ob)}; {len(opj['models'])} model "
            f"hashes, {len(opj['lam'])} lambda cells")
    else:
        pth = C.write_once(C.RESULTS / "operating_points.json", ob)
        log(f"G-OP: {pth.name} written sha256 {C.sha256_file(pth)} before any held-out or session-2 / 3 slot")
    # ------------------------------------------------ sessions 2-3 (after G-OP)
    S23 = dict(flow={}, rg={})
    t = time.time()
    for p in flow_people:
        S23["flow"][p] = C.stage(f"flow/s23_p{p}", HF.session23, zf, p, flow_base, sts, S1["flow"][p])
    for p in rg_people:
        S23["rg"][p] = C.stage(f"rg/s23_p{p}", HF.session23, zg, p, K12.grab_base, sts, S1["rg"][p])
    C.check_time("sessions 2-3")
    log(f"sessions 2-3 done ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    # ------------------------------------------------ replays
    acc, n_cells, gates = {}, 0, dict(G_I=True, G_NC=True, G_SF=True, G_F_test=True, IC=True)
    t = time.time()
    for r in reps:
        for cond, kind, job_of, _part in CONDS:
            errp, persons = frames[(r, kind)]
            for f in folds:
                j = f["j"]
                name = job_of(j)
                st = sts[stack_key(name)]
                cell = LAM[(r, cond, j)]
                hj = subsets(S1[kind], name, f["H"])
                res_h = HR.replay(cell["cal"], cell["lam"], persons, hj, menus[kind], st, H.SHAPE_HELD, (j,), sm, lab,
                                  scores, test_runs=f["H"])
                tj = {p: S23[kind][p][name] for p in S23[kind]}
                res_t = HR.replay(cell["cal"], cell["lam"], persons, tj, menus[kind], st, H.SHAPE_TEST, (), sm, lab,
                                  scores)
                runs = [("h", res_h), ("23", res_t)]
                if cond == "C1-out":
                    runs.append(("23x", HR.replay(cell["cal"], cell["lam"], persons, tj, menus[kind], st, H.SHAPE_TEST,
                                                  (), sm, lab, scores, use_fx1=True)))
                for test, res in runs:
                    c2, t2 = ("FX1", "23") if test == "23x" else (cond, test)
                    for arm, sums in res["sums"].items():
                        acc[(c2, t2, j, arm)] = H.merge(acc.get((c2, t2, j, arm), {}), sums)
                    gates["G_I"] &= all(res["gi"].values())
                    gates["G_NC"] &= all(res["nc"].values())
                    gates["G_SF"] &= not any(res["sf"].values())
                    gates["IC"] &= all(res["checks"].values())
                    if res["g_f_test"] is not None:
                        gates["G_F_test"] &= res["g_f_test"]
                    n_cells += 1
            C.check_time(f"replay {r} {cond}")
    log(f"replays: {n_cells} layers ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB); gates {gates}")
    # ------------------------------------------------ FX2 (report): lambda on session 2, test on session 3
    fx2_lam = {}
    for r in reps:
        for kind in ("flow", "rg"):
            errp, persons = frames[(r, kind)]
            st = sts["P"]
            cj = {p: HF.sub(S23[kind][p]["Pfull"], (S23[kind][p]["Pfull"]["set"]["blk"] == 1)
                            & np.isin(S23[kind][p]["Pfull"]["set"]["rank"], H.ranks(H.RUNS))) for p in S23[kind]}
            cl = HR.cal_layer(r, errp, persons, cj, menus[kind], st, H.SHAPE_FX2_CAL, ())
            fx2_lam[(r, kind)] = dict(cal=cl, lam=HR.lam_of(cl, sm, lab, scores))
    fb = C.jbytes({f"{r}|{k}": v["lam"]["view"] for (r, k), v in fx2_lam.items()})
    log(f"FX2 lambda fixed before the FX2 session-3 replay (session-3 slots were already replayed in the pooled "
        f"sessions 2-3 replays): sha256 {C.sha256_bytes(fb)}")
    for (r, kind), cell in fx2_lam.items():
        errp, persons = frames[(r, kind)]
        tj = {p: HF.sub(S23[kind][p]["Pfull"], S23[kind][p]["Pfull"]["set"]["blk"] == 2) for p in S23[kind]}
        res = HR.replay(cell["cal"], cell["lam"], persons, tj, menus[kind], sts["P"], H.SHAPE_FX2_TEST, (9,), sm, lab,
                        scores)
        for arm, sums in res["sums"].items():
            key = ("FX2", "3", -1 if kind == "flow" else -2, arm)
            acc[key] = H.merge(acc.get(key, {}), sums)
        gates["G_I"] &= all(res["gi"].values())
        gates["G_NC"] &= all(res["nc"].values())
        gates["G_SF"] &= not any(res["sf"].values())
    # FX2: Flow cells under fold -1, Rg cells under fold -2; each report row reads its own person set
    if not all(gates.values()):
        raise SystemExit(f"gate failed: {gates}")
    # ------------------------------------------------ lines
    t = time.time()
    ln = HS.lines(acc, flow_people, rg_people, reps=200 if smoke else H.REPS)
    rep = HS.report(acc, flow_people, rg_people, reps=200 if smoke else H.REPS_REPORT)
    rd = HS.read_all(ln, rep)
    log(f"lines computed ({time.time() - t:.0f} s): {sorted(k for k in ln)}; report rows {len(rep)}")
    if smoke:
        log(f"smoke G-N line inputs read: {sum(v['ok'] for v in ln['G_N'].values())} of {len(ln['G_N'])} (counts "
            f"only; no rate, risk or contrast value is printed in the smoke)")
        log(f"smoke done in {time.time() - t_start:.0f} s; peak RAM {C.peak_gb():.2f} GB")
        return
    summ = dict(card="F7.2.13", estimand="R_t = WU_t / N_t (slots at tier t; amendment A1)", G_S6=dict(raw=raw),
                G_R7=g7, A2=srec, gates=gates, lines=ln, report=rep, readings=rd, n_replicates=len(reps),
                runtime_s=round(time.time() - t_start), peak_ram_gb=round(C.peak_gb(), 2))
    bad = K12.privacy_path(summ)
    if bad:
        raise SystemExit(f"privacy check failed at {bad}")
    pth = C.write_once(C.RESULTS / "summary.json", C.jbytes(summ))
    log(f"summary.json written as {pth.name} sha256 {C.sha256_file(pth)}; privacy check pass")
    rej = {k: v["reject"] for k, v in ln["holm"].items()}
    log(f"Holm rejections: {rej}; W: {rd['W']}; readings: {rd['readings']}")
    log(f"done in {time.time() - t_start:.0f} s; peak RAM {C.peak_gb():.2f} GB")


if __name__ == "__main__":
    main()
