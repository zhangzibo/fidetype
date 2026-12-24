"""F6.2.11 driver: gates G-S, G-E0, G-R3, G-I, G-OP in prereg order; EMG-EPN-612 part; GRABMyo part; scoring.

CPU only, one thread. Checkpoints in <bci-data>/derived/2026-12-25-firewall-emg-nosignal/ (person files, stages); a
restart reuses every finished step. Result files are write-once; every process writes its own log
(results/run.log, then run_<n>.log). `--smoke` runs the code path on one person per role into the derived smoke
folder, prints only checks, shapes and timings, and writes no result file.

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-25-firewall-emg-nosignal/run.py [--part all|epn|grab|score]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402

import ns_common as NC  # noqa: E402
from ns_common import (EC, F10, G10, GATES, HERE, OUT8, OUT10, RESULTS, S10, freeze, init_log, json_bytes, load,  # noqa: E402
                       log, log_script_hashes, out_dir, peak_gb, sha256_file, stage, tree_hash, write_once)

SMOKE = dict(on=False)


# ---------------------------------------------------------------- gates

def gate_e0(grab: bool, zips: bool) -> None:
    fz = freeze()
    for f in NC.FROZEN:
        if sha256_file(HERE / f) != fz["sha256"][f]:
            raise SystemExit(f"G-E0 fail: {f} changed after the freeze")
    for f, want in fz["sha256"].items():
        if f in NC.FROZEN:
            continue
        now = sha256_file((HERE / f).resolve())
        if f.startswith("../../wiki/"):
            if now != want:
                log(f"G-E0 record: wiki page {f} differs from the freeze (text only; not a run input)")
        elif now != want:
            raise SystemExit(f"G-E0 fail: dependency {f} changed after the freeze")
    f9 = json.loads((GATES / "freeze.json").read_text(encoding="utf-8"))
    for name, want in f9["f628_stage_files"]["sha256"].items():
        if sha256_file(OUT8 / name) != want:
            raise SystemExit(f"G-E0 fail: F6.2.8 stage file {name} changed")
    if zips:
        if sha256_file(EC.EPN_ZIP) != fz["inputs"]["emg_epn_612_zip"]["sha256"]:
            raise SystemExit("G-E0 fail: EMG-EPN-612 zip")
        if grab and sha256_file(EC.GRAB_ZIP) != fz["inputs"]["grabmyo_zip"]["sha256"]:
            raise SystemExit("G-E0 fail: GRABMyo zip")
    h, n = tree_hash(OUT10)
    log(f"G-E0 record: F6.2.10 derived folder, {n} .pkl files, tree sha256 {h}")
    log(f"G-E0 pass: frozen files, {len(fz['sha256']) - 3} dependencies, "
        f"{len(f9['f628_stage_files']['sha256'])} F6.2.8 stage files"
        + (f", zip SHA-256 ({'both zips' if grab else 'EMG-EPN-612 zip'})" if zips else ", zips not hashed (smoke)"))


def write_ops(name: str, obj: dict) -> None:
    if SMOKE["on"]:
        log(f"G-OP (smoke): {name} not written; {len(json_bytes(obj))} bytes")
        return
    p = RESULTS / name
    b = json_bytes(obj)
    if p.exists():
        if p.read_bytes() != b:
            raise SystemExit(f"G-OP fail: {name} exists with other content")
        log(f"G-OP: {name} exists, same bytes, sha256 {sha256_file(p)}")
        return
    q = write_once(p, b)
    log(f"G-OP: {q.name} sha256 {sha256_file(q)} (before any test trial is scored with a new flag)")


def people_of(sp: dict) -> dict:
    """Full run: every person of every role. Smoke: the first person of each role."""
    if not SMOKE["on"]:
        return sp
    s = dict(sp)
    for r in ("T", "K", "R", "Q"):
        s[r] = list(sp[r])[:1]
    return s


# ---------------------------------------------------------------- rows from caches

def rows_epn(c: dict, sp: dict, roles=("T", "K", "R", "Q")) -> tuple[dict, dict]:
    import ns_epn as NE
    import ns_score as SC
    op10 = c["op10"]
    TX, TP = op10["X"]["T"], op10["P"]["T"]
    full = np.arange(5)
    rows, sets = {}, {}
    for role in roles:
        rows[role], sets[role] = {}, {}
        for u in sp[role]:
            f10 = NE.f10_person(role, u)
            mine = load(NE.person_path(role, u))
            menu = full if role == "T" else sp["menus"][f"{role.lower()}{u}"]
            rows[role][u], sets[role][u] = {}, {}
            for s in NE.SETS:
                if s in f10:
                    T = TP if s.endswith("P") else TX
                    rows[role][u][s] = SC.real_rows(f10[s], mine["gf"][s], T, menu, op10)
                    sets[role][u][s] = f10[s]
    return rows, sets


# ---------------------------------------------------------------- EMG-EPN-612

def epn_part() -> dict:
    import ns_epn as NE
    import ns_score as SC
    c = NE.ctx()
    sp = people_of(c["sp"])
    c = dict(c, sp=sp)
    log(f"people: T {len(sp['T'])}, K {len(sp['K'])}, R {len(sp['R'])}, Q {len(sp['Q'])}")
    t0 = time.time()
    NE.raw_pass(c)
    log(f"timing: raw pass {time.time() - t0:.0f} s")

    # ---- G-R3 (reader): F6.2.10 rf / pf recomputed bitwise; K P refit equals the cached logits
    agg = dict(sets=0, n=0, rf_equal=0, pf_equal=0, p_k=0, p_k_ok=0, p_k_zmax=0.0)
    for role in ("T", "K", "R", "Q"):
        for u in sp[role]:
            r = load(NE.person_path(role, u))
            for s, eq in r["checks"].items():
                if s == "P_refit":
                    agg["p_k"] += 1
                    agg["p_k_ok"] += int(eq["lo_equal"] and eq["trials_equal"])
                    agg["p_k_zmax"] = max(agg["p_k_zmax"], eq["z_maxabs"])
                else:
                    agg["sets"] += 1
                    for k in ("n", "rf_equal", "pf_equal"):
                        agg[k] += eq[k]
    ok = agg["rf_equal"] == agg["n"] == agg["pf_equal"] and agg["p_k_ok"] == agg["p_k"] and agg["p_k_zmax"] <= 1e-6
    log(f"G-R3 (reader): {agg['sets']} sets, rf equal {agg['rf_equal']}/{agg['n']}, pf equal {agg['pf_equal']}/"
        f"{agg['n']}; K P refit {agg['p_k_ok']}/{agg['p_k']}, max |dZ| {agg['p_k_zmax']:.3g} -> "
        f"{'pass' if ok else 'FAIL'}")
    if not ok:
        raise SystemExit("G-R3 fail: reader")

    # ---- G-R3 (counts): F6.2.10 rest-as-active and H5 from its caches and operating points
    op10 = c["op10"]
    s10 = json.loads((GATES / "results" / "summary.json").read_text(encoding="utf-8"))
    QX = {u: NE.f10_person("Q", u)["X"] for u in sp["Q"]}
    QBX = {u: NE.f10_person("Q", u)["QB_X"] for u in sp["Q"]}
    St = S10.stats_for(QX, sp["menus"], "q", lambda s: S10.q_of(s, op10), op10["X"]["T"], op10["X"]["tau_v0"])
    b5 = S10.blk_rate(QBX, op10["X"]["T"], op10, 2)
    got = (int(St["k_ra"].sum()), int(St["n_rest"].sum()), b5["k"], b5["n"])
    want = (s10["EQ_X_new_v0"]["rest_as_active"]["k"], s10["EQ_X_new_v0"]["rest_as_active"]["n"],
            s10["H5"]["k"], s10["H5"]["n"])
    if SMOKE["on"]:
        log(f"G-R3 (counts, smoke): computed on {len(sp['Q'])} person(s); not compared (full run only)")
    else:
        log(f"G-R3 (counts): rest-as-active {got[0]}/{got[1]} (F6.2.10 {want[0]}/{want[1]}), H5 {got[2]}/{got[3]} "
            f"(F6.2.10 {want[2]}/{want[3]}) -> {'pass' if got == want else 'FAIL'}")
        if got != want:
            raise SystemExit("G-R3 fail: counts")

    # ---- G-R3 (no-signal): F6.2.10 loop, generator and arms unchanged
    t0 = time.time()
    NE.repro_pass(c)
    log(f"timing: G-R3 no-signal reproduction {time.time() - t0:.0f} s")

    def ns_sum():
        tot = {}
        for u in sp["Q"]:
            r = load(out_dir() / "repro" / f"Q_{u}.pkl")
            for s, kinds in r.items():
                for k, v in kinds.items():
                    e = tot.setdefault(s, {}).setdefault(k, dict(n=0, calls_v0=0, calls_v1=0, flags=[0] * 5))
                    for kk in ("n", "calls_v0", "calls_v1"):
                        e[kk] += v[kk]
                    e["flags"] = [a + b for a, b in zip(e["flags"], v["flags"])]
        return tot
    tot = ns_sum()
    if SMOKE["on"]:
        log(f"G-R3 (no-signal, smoke): sets {sorted(tot)}, kinds per set {[len(v) for v in tot.values()]}; "
            "not compared (full run only)")
    else:
        bad = []
        for s, kinds in s10["NS"].items():
            for k, v in kinds.items():
                m = tot[s][k]
                if not (m["n"] == v["n"] and m["calls_v0"] == v["calls_v0"] and m["calls_v1"] == v["calls_v1"]
                        and m["flags"] == [v["flags"][f] for f in F10.FLAG_NAMES]):
                    bad.append(f"{s}/{k}")
        n_all = sum(len(v) for v in s10["NS"].values())
        log(f"G-R3 (no-signal): {n_all - len(bad)}/{n_all} set-kinds equal F6.2.10 -> "
            f"{'pass' if not bad else 'FAIL ' + str(bad)}")
        if bad:
            raise SystemExit("G-R3 fail: no-signal reproduction")

    # ---- G-I (before G-OP)
    gi = SC.integrity(c, None)
    log(f"G-I: {gi} -> {'pass' if all(gi.values()) else 'FAIL'}")
    if not all(gi.values()):
        raise SystemExit("G-I fail")

    # ---- K no-signal set, operating points, the pick
    t0 = time.time()
    NE.k_ns_pass(c)
    log(f"timing: K no-signal pass {time.time() - t0:.0f} s")
    rows, _sets = rows_epn(c, sp, ("T", "K"))
    Tr = {u: rows["T"][u] for u in sp["T"]}
    Kr = {u: rows["K"][u] for u in sp["K"]}
    kns = {u: load(out_dir() / "ns_k" / f"K_{u}.pkl") for u in sp["K"]}
    op = stage("ops_epn", SC.op_epn, c, Tr, Kr, kns)
    write_ops("operating_points.json", SC.op_json(op))
    if SMOKE["on"]:
        log(f"ops (smoke): {len(op['rules'])} candidates, pick table rows {len(op['table'])}, "
            f"T spans {op['fit']['n_T_spans']}, K spans {op['fit']['n_K_spans']}")
    else:
        log(f"op epn: choice {op['choice']}, e_min {op['e_min']:.4f}, tau_off X {op['tau']['X']['tau_off']:.6f} "
            f"({op['tau']['X']['exceed']} of {op['tau']['X']['n_rest']}), P {op['tau']['P']['tau_off']:.3g}")
        for row in op["table"]:
            log(f"pick row {row}")

    # ---- test no-signal and adversarial sets (after G-OP)
    t0 = time.time()
    NE.test_ns_pass(c)
    log(f"timing: test no-signal pass {time.time() - t0:.0f} s; peak RAM {peak_gb():.2f} GB")
    return dict(c=c, op=op, gi=gi, checks=dict(reader=agg))


# ---------------------------------------------------------------- GRABMyo

def grab_part(name: str) -> dict:
    import ns_grab as NG
    cg = NG.ctx()
    sp = dict(cg["sp"])
    if SMOKE["on"]:
        for r in ("T", "K", "R"):
            sp[r] = list(sp[r])[:1]
    cg = dict(cg, sp=sp)
    t0 = time.time()
    NG.tk_pass(cg)
    T = {p: load(NG.path("T", p)) for p in sp["T"]}
    K = {p: load(NG.path("K", p)) for p in sp["K"]}
    agg = dict(n=0, rf_equal=0, pf_equal=0)
    for p in sp["T"]:
        for eq in T[p]["checks"]["sets"]:
            for k in agg:
                agg[k] += eq[k]
    for p in sp["K"]:
        for k in agg:
            agg[k] += K[p]["checks"]["X"][k]
    ok = agg["n"] == agg["rf_equal"] == agg["pf_equal"]
    log(f"G-R3 (GRABMyo reader): rf equal {agg['rf_equal']}/{agg['n']}, pf equal {agg['pf_equal']}/{agg['n']} -> "
        f"{'pass' if ok else 'FAIL'}; timing {time.time() - t0:.0f} s")
    if not ok:
        raise SystemExit("G-R3 fail: GRABMyo reader")
    Tr, Kr = NG.real_rows_tk(cg, T, K)
    gop = stage("ops_grab", NG.op_grab, cg, Tr, Kr, name)
    import ns_score as SC
    write_ops("operating_points_grab.json", dict(menu_index=name, rule=SC.rule_json(gop["rule"]), e_min=gop["e_min"],
                                                 tau_off=gop["tau_off"], exceed=gop["exceed"], n_rest=gop["n_rest"],
                                                 fit=gop["fit"]))
    t0 = time.time()
    NG.r_pass(cg, gop)
    log(f"timing: GRABMyo Rg and G-F29 pass {time.time() - t0:.0f} s; peak RAM {peak_gb():.2f} GB")
    return dict(cg=cg, gop=gop, Tr=Tr, Kr=Kr)


# ---------------------------------------------------------------- scoring

def score_all(ep: dict, gp: dict | None) -> None:
    import ns_grab as NG
    import ns_score as SC
    c, op = ep["c"], ep["op"]
    sp = c["sp"]
    rows, sets = rows_epn(c, sp, ("Q", "R"))
    P = dict(Q=rows["Q"], QS=sets["Q"], R=rows["R"], RS=sets["R"])
    pooled = SC.pool_files([out_dir() / "ns_q" / f"Q_{u}.pkl" for u in sp["Q"]])
    log(f"pooled test no-signal rows: {sum(len(v) for ks in pooled.values() for v in ks.values())}; "
        f"peak RAM {peak_gb():.2f} GB")
    grab = None
    gi = ep["gi"]
    if gp is not None:
        grab = NG.grab_summary(gp["cg"], gp["gop"], gp["Tr"], gp["Kr"])
        gi = dict(gi, **{k: v for k, v in SC.integrity(c, gp["cg"]).items() if k.startswith("grab")})
    if SMOKE["on"]:
        import ns_common
        ns_common.write_once = lambda *_a, **_k: Path("smoke-not-written")
        SC.write_once = ns_common.write_once
        out = SC.summarise(c, op, P, pooled, grab, gi, ep["checks"])
        log(f"summary (smoke): {len(out)} top-level keys; no file written; no metric printed")
        return
    out = SC.summarise(c, op, P, pooled, grab, gi, ep["checks"])
    for k in ("H1c", "H2", "H3", "H3b", "H4", "H5", "S1", "S2", "holm_FX", "S3", "S4", "holm_FP"):
        log(f"{k}: {out[k]}")
    log(f"composite N {out['composite_N']}")
    if grab is not None:
        log(f"G1: {grab['G1']}")
        log(f"G2: {grab['G2']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", default="all", choices=["all", "epn", "grab", "score"])
    ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args()
    SMOKE["on"] = a.smoke
    lp = init_log(a.smoke)
    od = out_dir()
    od.mkdir(parents=True, exist_ok=True)
    (od / "run.pid").write_text(str(os.getpid()))
    log_script_hashes()
    log(f"start part={a.part} smoke={a.smoke} log={lp.name} pid={os.getpid()} OMP={os.environ.get('OMP_NUM_THREADS')} "
        f"HIP={os.environ.get('HIP_VISIBLE_DEVICES')} CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    if os.environ.get("OMP_NUM_THREADS") != "1" or os.environ.get("HIP_VISIBLE_DEVICES") != "-1" \
            or os.environ.get("CUDA_VISIBLE_DEVICES") != "-1":
        raise SystemExit("CPU env not set: OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1")
    t_all = time.time()
    gate_e0(grab=a.part in ("all", "grab"), zips=not a.smoke)
    ep = epn_part()
    gp = None
    if a.part in ("all", "grab", "score"):
        gp = grab_part(ep["op"]["choice"]["candidate"])
    if a.part in ("all", "score"):
        score_all(ep, gp)
    log(f"finished in {time.time() - t_all:.0f} s; peak RAM {peak_gb():.2f} GB")
    _ = (G10, EC)


if __name__ == "__main__":
    main()
