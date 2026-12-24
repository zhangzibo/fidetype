"""F6.2.10 driver: gates G-S, G-E0, G-R1, G-R2, G-I, G-OP in order; EMG-EPN-612 part; GRABMyo part; scoring.

CPU only. Checkpoints in <bci-data>/derived/2026-12-24-firewall-emg-gates/ (person files, stages); a restart reuses
every finished step. Result files are write-once.

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-emg-gates/eg_run.py [--part all|epn|grab|score]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import argparse  # noqa: E402
import os  # noqa: E402

import numpy as np  # noqa: E402

from eg_common import (EC, HERE, OLD_OUT, OUT9, RESULTS, freeze, json_bytes, load, log, log_script_hashes,  # noqa: E402
                       sha256_file, stage, write_once)


def gate_e0(grab: bool) -> None:
    fz = freeze()
    for f in ("prereg.md", "power.py", "results/power.json"):
        if sha256_file(HERE / f) != fz["sha256"][f]:
            raise SystemExit(f"G-E0 fail: {f} changed after the freeze")
    for name, want in fz["f628_stage_files"]["sha256"].items():
        if sha256_file(OLD_OUT / name) != want:
            raise SystemExit(f"G-E0 fail: F6.2.8 stage file {name} changed")
    if sha256_file(EC.EPN_ZIP) != fz["inputs"]["emg_epn_612_zip"]["sha256"]:
        raise SystemExit("G-E0 fail: EMG-EPN-612 zip")
    if grab and sha256_file(EC.GRAB_ZIP) != fz["inputs"]["grabmyo_zip"]["sha256"]:
        raise SystemExit("G-E0 fail: GRABMyo zip")
    log(f"G-E0 pass: frozen files, {len(fz['f628_stage_files']['sha256'])} F6.2.8 stage files, zip SHA-256 "
        f"({'both zips' if grab else 'EMG-EPN-612 zip'}) equal freeze.json")


def write_ops(name: str, obj: dict) -> None:
    p = RESULTS / name
    b = json_bytes(obj)
    if p.exists():
        if p.read_bytes() != b:
            raise SystemExit(f"G-OP fail: {name} exists with other content")
        log(f"G-OP: {name} exists, same bytes, sha256 {sha256_file(p)}")
        return
    q = write_once(p, b)
    log(f"G-OP: {q.name} sha256 {sha256_file(q)} (before any E-Q, E-QB, R or Rg score with a new flag)")


def epn_part() -> dict:
    import eg_epn as P
    import eg_score as S
    c = P.ctx()
    sp = c["sp"]
    log(f"splits: T {len(sp['T'])}, K {len(sp['K'])}, R {len(sp['R'])}, Q {len(sp['Q'])}")
    P.raw_pass(c)

    def checks():
        out = dict(feat_equal_people=0, people=0, x_lo_equal=0, x_span_equal=0, x_z_maxabs=0.0, p_refit_lo_equal=0,
                   p_refit_trials_equal=0, p_refit_z_maxabs=0.0, sets=0)
        for role in ("T", "K", "R", "Q"):
            for u in sp[role]:
                r = load(P.person_path(role, u))
                out["people"] += 1
                out["feat_equal_people"] += int(r["feat_equal"])
                if "X" in r["checks"]:
                    out["sets"] += 1
                    out["x_lo_equal"] += int(r["checks"]["X"]["lo_equal"])
                    out["x_span_equal"] += int(r["checks"]["X"]["span_equal"])
                    out["x_z_maxabs"] = max(out["x_z_maxabs"], r["checks"]["X"]["z_maxabs"])
                if "P_refit" in r["checks"]:
                    pr = r["checks"]["P_refit"]
                    out["p_refit_lo_equal"] += int(pr["lo_equal"])
                    out["p_refit_trials_equal"] += int(pr["trials_equal"])
                    out["p_refit_z_maxabs"] = max(out["p_refit_z_maxabs"], pr["z_maxabs"])
        return out
    ch = stage("checks_epn", checks)
    g_r1 = ch["feat_equal_people"] == ch["people"] and ch["x_lo_equal"] == ch["sets"] == ch["x_span_equal"] \
        and ch["x_z_maxabs"] == 0.0
    log(f"G-R1 (reader): features equal {ch['feat_equal_people']}/{ch['people']}, X span start equal "
        f"{ch['x_lo_equal']}/{ch['sets']}, span stats equal {ch['x_span_equal']}/{ch['sets']}, "
        f"max |dZ| {ch['x_z_maxabs']:.3g} -> {'pass' if g_r1 else 'FAIL'}")
    if not g_r1:
        raise SystemExit("G-R1 fail")
    g_r2 = ch["p_refit_z_maxabs"] <= 1e-6 and ch["p_refit_lo_equal"] == ch["p_refit_trials_equal"] == len(sp["Q"])
    log(f"G-R2: P refit max |dZ| {ch['p_refit_z_maxabs']:.3g}, span start equal {ch['p_refit_lo_equal']}/{len(sp['Q'])}"
        f" -> {'pass' if g_r2 else 'FAIL'}")
    if not g_r2:
        raise SystemExit("G-R2 fail")

    def ops():
        T = P.load_people("T", sp["T"])
        K = P.load_people("K", sp["K"])
        return S.ops_epn(c, T, K)
    op = stage("ops_epn", ops)
    if not op["checks"]["T_equal"]:
        raise SystemExit(f"G-R1 fail: temperatures {op['checks']}")
    log(f"G-R1 (temperatures) pass: X {op['X']['T']:.6f}, P {op['P']['T']:.6f}")
    write_ops("operating_points.json", S.op_json({"epn": op}))
    log(f"op epn: rail {op['rail']}, theta {op['theta']:.3f}, X tau V0 {op['X']['tau_v0']:.5f} "
        f"({op['X']['exceed_v0']} of {op['X']['n_rest']}), V1 {op['X']['tau_v1']:.5f}; "
        f"P tau V0 {op['P']['tau_v0']:.3g}, V1 {op['P']['tau_v1']:.3g}")
    pmodels = {u: load(P.person_path("Q", u))["P_model"] for u in sp["Q"]}
    P.ns_pass(c, {"epn": op}, pmodels)

    def ns_sum():
        tot = {}
        for u in sp["Q"]:
            r = load(OUT9 / "ns" / f"Q_{u}.pkl")
            for s, kinds in r.items():
                for k, v in kinds.items():
                    e = tot.setdefault(s, {}).setdefault(k, {kk: ([0] * len(vv) if isinstance(vv, list) else 0)
                                                             for kk, vv in v.items()})
                    for kk, vv in v.items():
                        if isinstance(vv, list):
                            e[kk] = [a + b for a, b in zip(e[kk], vv)]
                        else:
                            e[kk] += vv
        return tot
    ns = stage("ns_epn_sum", ns_sum)
    f8 = load(OLD_OUT / "no_signal.pkl")
    bad = [k for k, v in f8.items() if not (ns["EQ_X"][k]["n"] == v["n"] and ns["EQ_X"][k]["calls_old"] == v["calls"]
                                             and ns["EQ_X"][k]["flags_old"] == list(v["flags"])
                                             and ns["EQ_X"][k]["gated_rest_old"] == v["gated_rest"])]
    log(f"G-R1 (no-signal reproduction, old flags): {len(f8) - len(bad)}/{len(f8)} kinds equal F6.2.8 "
        f"-> {'pass' if not bad else 'FAIL ' + str(bad)}")
    if bad:
        raise SystemExit("G-R1 fail: no-signal reproduction")
    return dict(c=c, op=op, ns=ns, checks=ch)


def grab_part() -> dict:
    import eg_grab as GG
    import eg_score as S
    c = GG.ctx()
    GG.raw_pass(c)
    sp = c["sp"]
    feq = [load(GG.path(r, p))["feat_equal"] for r in ("T", "K", "R") for p in sp[r]]
    log(f"G-R1 (GRABMyo reader): features equal {sum(feq)}/{len(feq)} -> {'pass' if all(feq) else 'FAIL'}")
    if not all(feq):
        raise SystemExit("G-R1 fail: GRABMyo reader")
    op = stage("ops_grab", lambda: S.ops_grab(c, GG.load_people("T", sp["T"]), GG.load_people("K", sp["K"])))
    if not op["checks"]["T_equal"]:
        raise SystemExit(f"G-R1 fail: X_G temperature {op['checks']}")
    write_ops("operating_points_grab.json", S.op_json({"grab": op}))
    log(f"op grab: rail {op['rail']}, theta {op['theta']:.3f}, tau V0 {op['X']['tau_v0']:.4f}, V1 {op['X']['tau_v1']:.4f}")
    gop = dict(model=c["mx"], T=op["X"]["T"], tau_v0=op["X"]["tau_v0"], tau_v1=op["X"]["tau_v1"], rail=op["rail"],
               plaus=op["plaus"], theta=op["theta"], spec=op["spec"])
    ns = stage("ns_grab", GG.ns_pass, c, gop)
    return dict(c=c, op=op, ns=ns)


def score_all() -> None:
    import eg_epn as P
    import eg_grab as GG
    import eg_score as S
    c = P.ctx()
    sp = c["sp"]
    ppl = {r: P.load_people(r, sp[r]) for r in ("K", "R", "Q")}
    ops = {"epn": load(OUT9 / "ops_epn.pkl")}
    ns = load(OUT9 / "ns_epn_sum.pkl")
    ch = load(OUT9 / "checks_epn.pkl")
    cg = gppl = nsg = None
    if (OUT9 / "ns_grab.pkl").exists():
        cg = GG.ctx()
        gppl = {"R": GG.load_people("R", cg["sp"]["R"])}
        ops["grab"] = load(OUT9 / "ops_grab.pkl")
        nsg = load(OUT9 / "ns_grab.pkl")
    out = S.summarise(c, ppl, ops, ns, ch, cg, gppl, nsg)
    log(f"G-I: {out['G_I']}")
    log(f"G-R1 counts: {out['G_R1_counts']['pass_']}")
    for k in ("H1r", "H1_fitness", "H2", "H3", "H4", "H5", "S1", "S2"):
        log(f"{k}: {out[k]}")
    log(f"composite A {out['composite_A_input_checks_fixed']}, composite B {out['composite_B_X_fit_for_replay']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", default="all", choices=["all", "epn", "grab", "score"])
    a = ap.parse_args()
    OUT9.mkdir(parents=True, exist_ok=True)
    (OUT9 / "run.pid").write_text(str(os.getpid()))
    log_script_hashes()
    log(f"start part={a.part} pid={os.getpid()} OMP={os.environ.get('OMP_NUM_THREADS')} "
        f"HIP={os.environ.get('HIP_VISIBLE_DEVICES')} CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    if a.part != "score":
        gate_e0(grab=a.part in ("all", "grab"))
    if a.part in ("all", "epn"):
        epn_part()
    if a.part in ("all", "grab"):
        grab_part()
    if a.part in ("all", "score"):
        score_all()
    log("finished")
    _ = np


if __name__ == "__main__":
    main()
