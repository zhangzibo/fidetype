"""F7.2.9 driver: intent layer -> traces -> operating points (hashed before any test slot is routed) -> all arms,
clean + drift -> gates (G-S6, G-NC, G-S4, G-K0, G-S5) -> H1, Holm H2-H5 -> RS1-RS6 -> E-NS -> summary.

Run from the repo root (CPU only; the agent alone uses 8 llama.cpp CPU threads); see README.md and launch.sh:
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-real-intent-replay/run.py
Checkpoints: layers, traces and the agent answer cache in <bci-data>/derived/2026-12-24-firewall-real-intent-replay/.
A rerun rebuilds and checks them (write-once). Each process writes its own results/run[_n].log. Stop rule
(prereg 13): past 4 h of wall clock the run stops; nothing partial is scored.
"""
from __future__ import annotations

import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import argparse  # noqa: E402
import gc  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import pickle  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402

import rt_common as RC  # noqa: E402
from rt_common import (CARD_MASTER, CONDITIONS, DATA, EXP, EXTRA_LOGGED, GATES_OUT, HERE, MASTERS, OUT_DIR, REPO,  # noqa: E402
                       canonical, check_imports, freeze, gen, jdump, log, sha256_bytes, sha256_file, write_once)

CODE = ["rt_common.py", "rt_layer.py", "rt_trace.py", "rt_fit.py", "rt_engine.py", "rt_score.py", "rt_ns.py", "run.py",
        "power.py", "launch.sh"]
T0 = time.time()
LIMIT_S = 4 * 3600
FORBIDDEN = {"row", "subjects", "calibration_pool", "reserve_error", "reserve_correct", "posterior", "prompt",
             "person", "errp_person", "emg_person", "slots", "trial", "rank", "test", "cal", "fp", "q"}
ROBUST_KEYS = ("RS1_tau_p5", "RS1_tau_p95", "RS2_alpha_0.005", "RS2_alpha_0.02", "RS3_T_x0.8", "RS3_T_x1.25")
PRIMARY_ARMS = ("A", "B", "C", "D", "D-OP1", "D-fp", "E2")


def check_time(where: str):
    if time.time() - T0 > LIMIT_S:
        log(f"STOP RULE: 4 h passed at {where}; nothing partial is scored (prereg 13)")
        raise SystemExit(9)


class Deadline:
    def __init__(self, agent):
        self.agent = agent
        self.n = 0

    def __call__(self, prompt):
        self.n += 1
        if self.n % 200 == 0:
            check_time("agent call")
        return self.agent(prompt)


class Recorder:
    def __init__(self, agent):
        self.agent = agent
        self.prompts = []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.agent(prompt)


def privacy_path(obj, path="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k) in FORBIDDEN or re.match(r"^v\d+$", str(k)) or re.match(r"^[ab][0-9]$", str(k)) \
                    or re.match(r"^r[g]?\d+$", str(k)) or re.match(r"^k\d+$", str(k)):
                return f"{path}.{k}"
            p = privacy_path(v, f"{path}.{k}")
            if p:
                return p
    elif isinstance(obj, list):
        if len(obj) > 16:
            return f"{path}[len {len(obj)}]"
        for i, v in enumerate(obj):
            p = privacy_path(v, f"{path}[{i}]")
            if p:
                return p
    elif isinstance(obj, str):
        if re.match(r"^[ab][0-9]$", obj) or re.match(r"^r[g]?\d+$", obj):
            return f"{path}={obj}"
    return None


# ---------------------------------------------------------------- start checks

def start_checks() -> dict:
    code = {f: sha256_file(HERE / f) for f in CODE}
    log(f"start F7.2.9 pid {os.getpid()}; code sha256 {json.dumps(code, sort_keys=True)}")
    fz = freeze()
    bad = [r for r, h in fz["sha256"].items() if sha256_file((HERE / r).resolve()) != h]
    if bad:
        raise SystemExit(f"G-S6: frozen files changed: {bad}")
    imp = check_imports()
    log(f"frozen files equal freeze.json ({len(fz['sha256'])}); imported files sha256 {json.dumps(imp, sort_keys=True)}")
    extra = {r: sha256_file((HERE / r).resolve()) for r in EXTRA_LOGGED}
    log(f"library files used through the imports, sha256 {json.dumps(extra, sort_keys=True)}")
    hits = masters_search()
    log(f"masters repo search (2026122480-89 outside this folder incl. .codex, card-record lines excluded): "
        f"{len(hits)} hits")
    if hits:
        raise SystemExit(f"masters used elsewhere: {hits[:5]}")
    return dict(code=code, imports=imp, extra=extra, master_hits=0)


MASTER_RE = re.compile(r"20261224(8\d)")
RECORD_RE = re.compile(r"F7\.2\.9|real-intent|real intent|real EMG intent")


def masters_search() -> list:
    """git grep over tracked and untracked files outside this folder, plus a read-only scan of .codex/.
    Card-record lines (F7.2.9) are excluded."""
    import subprocess
    out = subprocess.run(["git", "grep", "-n", "-I", "--untracked", "-E", "20261224(8[0-9])", "--", ".",
                          f":!{HERE.relative_to(REPO).as_posix()}", ":!.codex"], cwd=REPO, capture_output=True,
                         text=True, encoding="utf-8", errors="replace")
    if out.returncode not in (0, 1):
        raise SystemExit(f"masters search failed: {out.stderr[:200]}")
    hits = {line.split(":", 1)[0] for line in out.stdout.splitlines() if not RECORD_RE.search(line)}
    codex = REPO / ".codex"
    if codex.exists():
        for root, _dirs, files in os.walk(codex):
            for f in files:
                p = Path(root) / f
                try:
                    if p.stat().st_size > 50_000_000:
                        continue
                    text = p.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                if any(MASTER_RE.search(ln) and not RECORD_RE.search(ln) for ln in text.splitlines()):
                    hits.add(str(p.relative_to(REPO)))
    return sorted(hits)


def rs6_decision() -> dict:
    """Prereg 10.1 RS6, decided at run start: 'run' only if the emg-gates card has frozen results and every file
    pinned in amendment A1 still has its hash; else 'not run' with the reason."""
    a1 = [a for a in freeze().get("amendments", []) if a.get("id") == "A1"]
    if not a1:
        return dict(run=False, reason="amendment A1 missing")
    bad = []
    for name, h in a1[0]["pins"].items():
        p = (GATES_OUT / name[len("derived/"):]) if name.startswith("derived/") else (REPO / name)
        if not p.exists() or sha256_file(p) != h:
            bad.append(name)
    if bad:
        return dict(run=False, reason=f"{len(bad)} pinned files of the emg-gates card differ or are missing")
    return dict(run=True, reason="emg-gates results frozen (amendment A1 pins equal)", n_pins=len(a1[0]["pins"]))


# ---------------------------------------------------------------- stages

def stage_layers(inp) -> dict:
    import rt_layer as L
    out_dir = OUT_DIR / "layers"
    out_dir.mkdir(parents=True, exist_ok=True)
    layers, man, counts = {}, {}, {}
    for c in CONDITIONS:
        for r in MASTERS:
            lay = L.build_layer(inp, r, c)
            chk = L.check_layer(lay)
            b = canonical(lay)
            h = sha256_bytes(b)
            if sha256_bytes(canonical(L.build_layer(inp, r, c))) != h:
                raise SystemExit("IC4: layer build not deterministic")
            chk["IC4"] = True
            if not all(chk.values()):
                raise SystemExit(f"layer check failed {r} {c}: {chk}")
            p = out_dir / f"intent_{r}_{c}.json"
            if p.exists() and sha256_file(p) != h:
                raise SystemExit(f"{p.name} exists with other content (write-once)")
            if not p.exists():
                p.write_bytes(b)
            man[p.name] = h
            layers[(r, c)] = lay
            counts[f"{r}_{c}"] = dict(L.layer_counts(lay), checks=chk)
            log(f"layer {r} {c}: sha256 {h}; {json.dumps(counts[f'{r}_{c}'], sort_keys=True)}")
    mb = (json.dumps(man, indent=1, sort_keys=True) + "\n").encode()
    (out_dir / "manifest.json").write_bytes(mb)
    log(f"intent manifest sha256 {sha256_bytes(mb)}")
    return dict(layers=layers, counts=counts, manifest_sha256=sha256_bytes(mb))


def stage_ops(layers, traces) -> dict:
    import rt_fit as F
    import rt_layer as L
    full, agg = {}, {}
    for (r, c), lay in layers.items():
        pools = {s["v"]: s["calibration_pool"] for s in traces[(r, c)]["subjects"]}
        emg_idx = None
        if c == "drift":
            _, emg_idx = L.pairing(lay["master"])
        f, a = F.fit_one(lay, pools, emg_idx)
        full[f"{r}_{c}"], agg[f"{r}_{c}"] = f, a
    fb = jdump(full)
    (OUT_DIR / "operating_points_full.json").write_bytes(fb)
    ab = jdump(dict(card="F7.2.9 operating points (calibration only)", per_trace=agg))
    p = write_once(HERE / "results" / "operating_points.json", ab)
    log(f"operating points written before any test slot is routed: full sha256 {sha256_bytes(fb)}; "
        f"{p.name} sha256 {sha256_bytes(ab)}")
    return dict(full=full, agg=agg, full_sha256=sha256_bytes(fb), path=p, file_sha256=sha256_bytes(ab))


def seed_cache(path: Path):
    """Copy (read only) the 8-thread answer caches of the main replay and of F7.2.8 into this card's cache."""
    if path.exists():
        return
    rows = []
    for d in ("2026-12-24-firewall-main-replay", "2026-12-24-firewall-budget-fix"):
        src = DATA / "derived" / d / "agent_cache_t8.jsonl"
        if src.exists():
            rows.append(src.read_text(encoding="utf-8"))
    path.write_text("".join(x if x.endswith("\n") else x + "\n" for x in rows), encoding="utf-8", newline="\n")
    log(f"agent cache seeded from earlier caches ({sum(x.count(chr(10)) for x in rows)} lines)")


# ---------------------------------------------------------------- G-NC (prereg 9.1), per (config, condition, arm)

def nc_check(rows: list[dict], n_slots: int, n_called: int) -> dict:
    """Uncalled slots: 0 commits, confirms, epoch reads, agent calls. Spurious calls scored wrong.
    Accounting: lost by no call + right no-action + called = all slots."""
    viol = 0
    lost_nc = right_na = called = 0
    for x in rows:
        if not x["called"]:
            viol += int(bool(x["committed"] or x["conf"] or x["epoch_reads"] or x["agent_calls"] or x["read_right"]
                             or x["read_wrong"]))
            if x["is_rest"]:
                right_na += 1
            else:
                lost_nc += 1
        else:
            called += 1
            if x["is_rest"] and not x["wrong"]:
                viol += 1
            if x["is_rest"] and x["committed"] and not x["committed_wrong"]:
                viol += 1
    acc = (lost_nc + right_na + called == len(rows) == n_slots) and called == n_called
    return dict(violations=int(viol), accounting_ok=bool(acc), pass_=bool(viol == 0 and acc))


def run_all(ctx: dict, agent, configs, conds=("clean", "drift")) -> tuple[dict, dict]:
    """All configs; records become compact arrays at once. One G-NC violation stops (excludes) that arm."""
    import rt_engine as EN
    import rt_score as S
    recs, nc = {}, {}
    for cfg in configs:
        for c in conds:
            n_slots = sum(len(cx["slots"]) for r in MASTERS for cx in ctx[(r, c)])
            n_called = sum(sl["called"] for r in MASTERS for cx in ctx[(r, c)] for sl in cx["slots"])
            for arm in cfg.arms:
                if cfg.name != "primary" and arm == "B":
                    continue
                rows = []
                for r in MASTERS:
                    for cx in ctx[(r, c)]:
                        rows += EN.run_arm(arm, cx, cfg, agent)
                chk = nc_check(rows, n_slots, n_called)
                nc[(cfg.name, c, arm)] = chk
                if not chk["pass_"]:
                    log(f"G-NC FAILED {cfg.name} {c} {arm}: {chk}; the arm is stopped (not read)")
                    continue
                recs[(cfg.name, c, arm)] = S.to_arrays(rows)
            check_time(f"config {cfg.name} {c}")
        log(f"config {cfg.name} done")
    return recs, nc


# ---------------------------------------------------------------- scoring

def score_condition(c, recs, tab_grid, reps) -> dict:
    import rt_score as S
    bt = S.Boot(c, 16, reps)
    A = lambda cfg, arm: recs[(cfg, c, arm)]  # noqa: E731
    avail = [arm for arm in PRIMARY_ARMS if ("primary", c, arm) in recs]
    sm = {arm: S.sums(A("primary", arm)) for arm in avail}
    out = dict(arms={arm: S.arm_report(bt, s, sm.get("C")) for arm, s in sm.items()})
    for arm in avail:
        a = A("primary", arm)
        act = ~a["is_rest"].astype(bool)
        out["arms"][arm]["L_by_cause"] = S.lost_by_cause(a)
        out["arms"][arm]["SP_shares"] = S.spurious_shares(a)
        out["arms"][arm]["M6_committed_down_tier"] = int((a["committed_wrong"].astype(bool) & act
                                                           & (a["tier"] < a["tier_int"])).sum())
        out["arms"][arm]["M6_committed_same_or_up_tier"] = int((a["committed_wrong"].astype(bool) & act
                                                                 & (a["tier"] >= a["tier_int"])).sum())
    need = ("A", "C", "D-OP1")
    if not all(x in sm for x in need):
        out["H1"] = None
        out["note"] = "an H1 arm failed G-NC; H1 is not read"
        return out
    sC, sX, sA = sm["C"], sm["D-OP1"], sm["A"]
    h1 = dict(H1a=bt.stat(S.ratio_of(sX, sC, "conf", "comp"), 1.10, "le"),
              H1a_seconds=bt.stat(S.ratio_of(sX, sC, "confirm_s", "comp"), 1.10, "le"),
              H1b=bt.stat(S.dw(sX, sC, 13), 0.0, "lt"),
              H1c=bt.stat(S.R_(sX["fv_right"], sX["read_right"]), 0.10, "le"),
              H1d=bt.stat(S.dw(sX, sA, 2), 0.0, "lt"), H1e=bt.stat(S.dw(sX, sA, 3), 0.0, "lt"))
    gates = {}
    for arm in ("C", "D-OP1"):
        for t, al in ((0, 0.10), (1, 0.05)):
            st = bt.stat(S.R_(sm[arm][f"WU{t}"], sm[arm][f"N{t}"]))
            st["pass_"] = st["lo"] is not None and st["lo"] <= al
            st["alpha"] = al
            gates[f"S5_T{t}_{arm}"] = st
    if "D-fp" in sm:
        sF = sm["D-fp"]
        st = bt.stat(S.R_(sF["WU1"], sF["N1"]))
        st["pass_"] = st["lo"] is not None and st["lo"] <= 0.05
        gates["S5_T1_D-fp"] = st
        st = bt.stat(lambda W: (5 * (W @ sF["WU2"]) + (W @ sF["LOSTH2"])) / (W @ sF["N2"]))
        st["pass_"] = st["lo"] is not None and st["lo"] <= 0.02
        gates["S5_T2cost_D-fp"] = st
    out["H1"] = h1
    out["S5_gates"] = gates
    sec = {}
    if "D-fp" in sm:
        sF = sm["D-fp"]
        sec["H2"] = dict(ratio=bt.stat(S.ratio_of(sF, sC, "conf", "comp"), 1.10, "le"),
                         dw_C=bt.stat(S.dw(sF, sC, 13), 0.0, "lt"),
                         M4=bt.stat(S.R_(sF["fv_right"], sF["read_right"]), 0.10, "le"))
    if "E2" in sm:
        sec["H3"] = dict(ME4=bt.stat(S.me4(sm["E2"]), 0.0, "lt") if sm["E2"]["trig"].sum()
                         else dict(est=None, p=1.0, pass_95=False))
    if "B" in sm:
        sB = sm["B"]
        sec["H5"] = dict(dw_T2=bt.stat(S.dw(sX, sB, 2), 0.0, "lt"), dw_T3=bt.stat(S.dw(sX, sB, 3), 0.0, "lt"))
    if ("K2", c, "E2") in recs and ("K2", c, "D") in recs:
        sE2, sD2 = S.sums(A("K2", "E2")), S.sums(A("K2", "D"))
        sec["H4"] = dict(dw_K2=bt.stat(S.dw(sE2, sD2, 13), 0.005, "le"))
    out["secondary"] = sec
    if "E2" in sm:
        out["E2"] = S.e2_report(bt, sm["E2"])
    if "D" in sm:
        out["D_vs_C"] = dict(ratio=bt.stat(S.ratio_of(sm["D"], sC, "conf", "comp")), dw=bt.stat(S.dw(sm["D"], sC, 13)),
                             M4=bt.stat(S.R_(sm["D"]["fv_right"], sm["D"]["read_right"])))
        out["D-OP1_vs_D_dw"] = bt.stat(S.dw(sX, sm["D"], 13))
    sens = {}
    for cfg in ("K1", "K2", "K3", "K4"):
        if (cfg, c, "C") not in recs or (cfg, c, "D-OP1") not in recs:
            continue
        sCk, sXk = S.sums(A(cfg, "C")), S.sums(A(cfg, "D-OP1"))
        row = dict(dw_DOP1_C=bt.stat(S.dw(sXk, sCk, 13)), ratio_DOP1_C=bt.stat(S.ratio_of(sXk, sCk, "conf", "comp")))
        if (cfg, c, "E2") in recs and (cfg, c, "D") in recs:
            row["dw_E2_D"] = bt.stat(S.dw(S.sums(A(cfg, "E2")), S.sums(A(cfg, "D")), 13))
        if (cfg, c, "A") in recs:
            sAk = S.sums(A(cfg, "A"))
            row["dw_T2_DOP1_A"] = bt.stat(S.dw(sXk, sAk, 2))
            row["dw_T3_DOP1_A"] = bt.stat(S.dw(sXk, sAk, 3))
        sens[cfg] = row
    for cfg in ("K1p", "E2_nogate_K2", "E2_nogate_K1p", "E2fix_K2", "E2fix_K1p", "E2alt010_K2", "E2alt030_K2"):
        base = "D-OP1" if cfg.startswith("E2fix") else "D"
        if (cfg, c, "E2") in recs and (cfg, c, base) in recs:
            sE, sD = S.sums(A(cfg, "E2")), S.sums(A(cfg, base))
            sens[cfg] = dict(dw_E2_minus_base=bt.stat(S.dw(sE, sD, 13)), e2=S.e2_report(bt, sE))
    for cfg in ("E2_nogate", "E2fix", "E2alt010", "E2alt030"):
        if (cfg, c, "E2") in recs:
            sens[cfg] = dict(e2=S.e2_report(bt, S.sums(A(cfg, "E2"))))
    sweep = {}
    for q in ("95", "96", "97", "98", "99"):
        k = (f"D_sweep_{q}", c, "D")
        if k in recs:
            sD = S.sums(recs[k])
            sweep[q] = dict(T1_coverage=float(sD["U1"].sum() / max(sD["N1"].sum(), 1)),
                            w_T1=float(sD["WA1"].sum() / max(sD["N1"].sum(), 1)),
                            false_veto=float(sD["fv_right"].sum() / max(sD["read_right"].sum(), 1)),
                            M3_ratio_vs_C=float((sD["conf"].sum() / sD["comp"].sum()) / (sC["conf"].sum() / sC["comp"].sum())))
    sens["lambda_e_sweep_D"] = sweep
    aX, aC = A("primary", "D-OP1"), A("primary", "C")
    for kind in ("emg", "vs"):
        sXk, sCk = S.sums(aX, kind), S.sums(aC, kind)
        n = len(sXk["conf"])
        b2 = S.Boot(c, n, 2000, purpose=f"f729_boot_{kind}")
        sens[f"cluster_{kind}"] = dict(n_clusters=n, H1a=b2.stat(S.ratio_of(sXk, sCk, "conf", "comp"), 1.10, "le"),
                                       H1b=b2.stat(S.dw(sXk, sCk, 13), 0.0, "lt"))
    if c == "drift":
        bt2 = S.TwoWayBoot(c)
        sXk, sCk = S.sums(aX, "two_way"), S.sums(aC, "two_way")
        sAk = S.sums(A("primary", "A"), "two_way")
        sens["cluster_two_way_errp_x_emg"] = dict(
            H1a=bt2.stat(S.ratio_of(sXk, sCk, "conf", "comp"), 1.10, "le"), H1b=bt2.stat(S.dw(sXk, sCk, 13), 0.0, "lt"),
            H1d=bt2.stat(S.dw(sXk, sAk, 2), 0.0, "lt"), H1e=bt2.stat(S.dw(sXk, sAk, 3), 0.0, "lt"))
    if tab_grid is not None:
        tab, grid = tab_grid
        U, WU = S.sweep_sums(tab, grid)
        bm = S.Boot(c, 16, 2000, "f729_boot_mc")
        fns = {}
        for arm in ("D-OP1", "B"):
            if arm not in sm:
                continue
            a = A("primary", arm)
            m1 = (a["tier"] == 1).astype(float)
            pc = a["person"].astype(int)
            fns[arm] = S.mc_stat(S.csum(m1, pc, 16), S.csum(a["unatt"], pc, 16, m1),
                                 S.csum(a["wrong_unatt"], pc, 16, m1), U, WU)
        mc = {f"{arm}_vs_C": bm.stat(fn) for arm, fn in fns.items()}
        if len(fns) == 2:
            mc["B_vs_D-OP1"] = bm.stat(lambda W: fns["B"](W) - fns["D-OP1"](W))
        sens["matched_coverage_T1"] = mc
    sens["realistic_mix_w"] = {arm: out["arms"][arm]["w_mix"] for arm in out["arms"]}
    out["sensitivities"] = sens
    return out


def mc_table(layers, c):
    """Per-slot table of the test slots for the C reference sweep at T1 (tier, s, wrong, ErrP person, called)
    and the lambda grid from the calibration slots (percentiles of called T1 s)."""
    tier, s, wrong, person, called = [], [], [], [], []
    cal_s = []
    for (r, cc), lay in layers.items():
        if cc != c:
            continue
        for sub in lay["subjects"]:
            for x in sub["test"]:
                tier.append(x["tier"]); s.append(x["s"] if x["called"] else -1.0); wrong.append(x["wrong"])
                person.append(sub["errp_person"]); called.append(x["called"])
        cal_s += [x["s"] for x in lay["cal"] if x["called"] and x["tier"] == 1]
    tab = dict(tier=np.array(tier), s=np.array(s), wrong=np.array(wrong, bool), person=np.array(person),
               called=np.array(called, bool))
    return tab, np.percentile(np.array(cal_s), np.arange(101))


def rules(sc: dict, gates: dict) -> dict:
    """Prereg 9: H1 needs G-S6, G-NC (A, C, D-OP1), G-S4 (C and D-OP1) and G-S5 (C and D-OP1, T0 and T1) and all
    five parts. G-K0 enters only 'E2 usable'. A failed G-NC or G-S4 of an arm sets its hypothesis p to 1."""
    import rt_score as S
    h1 = sc.get("H1")
    s5 = sc.get("S5_gates", {})
    nc, s4 = gates["G_NC"], gates["G_S4"]
    gate_ok = bool(gates["G_S6"] and all(nc.get(a, False) for a in ("A", "C", "D-OP1"))
                   and all(s4.get(a, False) for a in ("C", "D-OP1"))
                   and all(s5.get(k, {}).get("pass_", False) for k in ("S5_T0_C", "S5_T1_C", "S5_T0_D-OP1", "S5_T1_D-OP1")))
    parts = {k: bool(h1[k].get("pass_95")) for k in ("H1a", "H1b", "H1c", "H1d", "H1e")} if h1 else {}
    H1 = bool(h1) and all(parts.values()) and gate_ok
    sec = sc.get("secondary", {})

    def pmax(d):
        return max(x["p"] for x in d.values())
    ok = lambda arms: gates["G_S6"] and all(nc.get(a, False) for a in arms)  # noqa: E731
    pv = dict(
        H2=pmax(sec["H2"]) if ("H2" in sec and ok(("C", "D-fp")) and s4.get("D-fp", False)
                               and all(s5.get(k, {}).get("pass_", False) for k in ("S5_T1_D-fp", "S5_T2cost_D-fp"))) else 1.0,
        H3=sec["H3"]["ME4"]["p"] if ("H3" in sec and ok(("E2",)) and s4.get("E2", False)) else 1.0,
        H4=sec["H4"]["dw_K2"]["p"] if ("H4" in sec and ok(("E2",)) and s4.get("E2", False)) else 1.0,
        H5=pmax(sec["H5"]) if ("H5" in sec and ok(("B", "D-OP1"))) else 1.0)
    hm = S.holm(pv)
    return dict(gates=gates, H1_parts=parts, H1_gates_pass=gate_ok, H1=H1, holm=hm,
                E2_usable=bool(hm["H3"]["reject"] and hm["H4"]["reject"] and gates["G_K0"]))


# ---------------------------------------------------------------- RS rows

def rs_specs(inp) -> tuple[dict, dict]:
    """RS1-RS3 decoder points from K under P only; RS4 rule; RS5 decoder X."""
    import ei_core as EC
    import ei_eval as EE
    sp, opP = inp["sp"], inp["opP"]
    Ks = sp["K"]

    def rest_lists(T):
        us, oks = [], []
        for u in Ks:
            sc = inp["pK"][u]
            p = EE.post5(sc, T, sp["menus"][f"k{u}"])
            q = EE.flags(sc, None)
            rr = sc["label"] == 0
            us.append(1 - p[rr, 0]); oks.append(q[rr] == 0)
        return us, oks
    us, oks = rest_lists(opP["T"])
    g = gen("f729_rs1", CARD_MASTER)
    taus = []
    for _ in range(2000):
        pick = g.integers(0, len(Ks), len(Ks))
        taus.append(EC.crc_tau(np.concatenate([us[i] for i in pick]), np.concatenate([oks[i] for i in pick]), 0.01)[0])
    taus = np.array(taus)
    specs = {f"RS1_tau_p{q}": dict(tau=float(np.percentile(taus, q))) for q in (5, 50, 95)}
    u_all, ok_all = np.concatenate(us), np.concatenate(oks)
    for a in (0.005, 0.02):
        specs[f"RS2_alpha_{a}"] = dict(tau=float(EC.crc_tau(u_all, ok_all, a)[0]))
    for f in (0.8, 1.25):
        T = opP["T"] * f
        uu, oo = rest_lists(T)
        tau = float(EC.crc_tau(np.concatenate(uu), np.concatenate(oo), 0.01)[0])
        zs = []
        for u in Ks:
            sc = inp["pK"][u]
            p = EE.post5(sc, T, sp["menus"][f"k{u}"])
            q = EE.flags(sc, None)
            zs.append(sc["zc"][(q == 0) & (1 - p[:, 0] > tau)])
        zz = np.concatenate(zs)
        specs[f"RS3_T_x{f}"] = dict(T=T, tau=tau, z_hi=float(np.percentile(zz, 99.9)) if len(zz) else float("inf"))
    specs["RS4_rest_on_top"] = dict(rule_rest_top=True)
    specs["RS5_decoder_X"] = dict(kind="X")
    return specs, dict(tau_boot_p5=float(np.percentile(taus, 5)), tau_boot_p50=float(np.percentile(taus, 50)),
                       tau_boot_p95=float(np.percentile(taus, 95)), tau_frozen=opP["tau"])


def robustness_label(rs: dict) -> dict:
    rows = [k for k in ROBUST_KEYS if k in rs]
    return dict(rows=rows, complete=len(rows) == len(ROBUST_KEYS),
                robust=bool(len(rows) == len(ROBUST_KEYS) and all(rs[k]["points_on_pass_side"] for k in rows)))


def run_rs(inp, specs) -> dict:
    import rt_engine as EN
    import rt_fit as F
    import rt_layer as L
    import rt_score as S
    import rt_trace as TR
    sm_ = TR.load_sampler()
    lab = TR.load_labels()
    scores = TR.load_scores(lab)
    out = {}
    cfg = EN.Config("rs", arms=("A", "C", "D", "D-OP1", "D-fp"))
    for name, spec in specs.items():
        rule = spec.get("rule_rest_top", False)
        dspec = {k: v for k, v in spec.items() if k != "rule_rest_top"}
        rows = {arm: [] for arm in cfg.arms}
        counts = dict(wrong_active=0, lost=0, spurious=0, called_active=0)
        for r in MASTERS:
            lay = L.build_layer(inp, r, "clean", spec=dspec or None, rule_rest_top=rule)
            lc = L.layer_counts(lay)
            for k in counts:
                counts[k] += lc[k]
            tr = TR.build_mem(sm_, lab, scores, lay)
            pools = {s["v"]: s["calibration_pool"] for s in tr["subjects"]}
            full, _ = F.fit_one(lay, pools)
            for cx in EN.load_context(lay, tr, full):
                for arm in cfg.arms:
                    rows[arm] += EN.run_arm(arm, cx, cfg, None)
        bt = S.Boot("clean", 16, 2000, "f729_boot_rs")
        arr = {a: S.to_arrays(rows[a]) for a in cfg.arms}
        sm = {a: S.sums(arr[a]) for a in cfg.arms}
        sX, sC, sA = sm["D-OP1"], sm["C"], sm["A"]
        shown = {k: v for k, v in spec.items() if k != "rs6"}
        if "rs6" in spec:
            shown["rs6"] = "emg-gates input checks on R (amendment A1)"
        res = dict(spec=shown, counts=counts,
                   H1a=bt.stat(S.ratio_of(sX, sC, "conf", "comp"), 1.10, "le"), H1b=bt.stat(S.dw(sX, sC, 13), 0.0, "lt"),
                   H1c=bt.stat(S.R_(sX["fv_right"], sX["read_right"]), 0.10, "le"),
                   H1d=bt.stat(S.dw(sX, sA, 2), 0.0, "lt"), H1e=bt.stat(S.dw(sX, sA, 3), 0.0, "lt"),
                   RA_E2E_DOP1=S.ra_e2e(bt, sX), RA_E2E_A=S.ra_e2e(bt, sA),
                   L_by_cause_DOP1=S.lost_by_cause(arr["D-OP1"]))
        res["points_on_pass_side"] = bool(res["H1a"]["est"] <= 1.10 and res["H1b"]["est"] < 0 and res["H1c"]["est"] <= 0.10)
        out[name] = res
        log(f"RS {name}: H1a {res['H1a']['est']:.4f} H1b {res['H1b']['est']:.5f} H1c {res['H1c']['est']:.4f}; "
            f"counts {json.dumps(counts, sort_keys=True)}")
        check_time(f"RS {name}")
    out["robustness_label"] = robustness_label(out)
    return out


# ---------------------------------------------------------------- AG5

def ag5_check(agent8, prompts: list[str]) -> dict:
    """Prereg 7 AG5: 100 B and 100 E2 prompts from one generator gen("thread_check", M); the 8-thread answers come
    from the cache (fail closed if a key is missing); the 8-thread model is closed before the 1-thread model loads."""
    import rt_engine as EN
    uniq = sorted(set(prompts))
    pools = dict(B=[p for p in uniq if "Pending: option" in p and "signal good" in p],
                 E2=[p for p in uniq if "Status: held." in p])
    g = gen("thread_check", CARD_MASTER)
    picks = {k: sorted(g.choice(len(v), min(100, len(v)), replace=False).tolist()) if v else [] for k, v in pools.items()}
    o8 = {}
    for k, idx in picks.items():
        for i in idx:
            key = hashlib.sha256(pools[k][i].encode("utf-8")).hexdigest()
            if key not in agent8.cache:
                raise SystemExit("AG5: a picked prompt is not in the 8-thread cache")
            o8[(k, i)] = agent8.cache[key]
    if agent8.model is not None:
        close = getattr(agent8.model, "close", None)
        if close:
            close()
        agent8.model = None
    gc.collect()
    a1 = EN.LocalAgent(1, OUT_DIR / "agent_cache_t1.jsonl")
    parse = dict(B=EN.MR.parse_b, E2=EN.BR.parse_e2)
    out = {}
    for k, idx in picks.items():
        raw = parsed = 0
        for i in idx:
            check_time("AG5")
            x1 = a1(pools[k][i])
            raw += x1 != o8[(k, i)]
            parsed += parse[k](x1) != parse[k](o8[(k, i)])
        out[k] = dict(n=len(idx), raw_text_disagreements=int(raw), parsed_disagreements=int(parsed))
    if a1.model is not None and getattr(a1.model, "close", None):
        a1.model.close()
    a1.model = None
    gc.collect()
    return out


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-ens", action="store_true")
    ap.add_argument("--reps", type=int, default=10000)
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "run.pid").write_text(str(os.getpid()), encoding="utf-8")
    lp = RC.start_log()
    st = start_checks()
    log(f"log file {lp.name}; bootstrap reps for ruled quantities {args.reps}; E-NS {'skipped' if args.skip_ens else 'on'}")
    rs6 = rs6_decision()
    log(f"RS6 decision at run start: {json.dumps(rs6, sort_keys=True)}")
    import rt_engine as EN
    import rt_layer as L
    import rt_trace as TR
    inp = L.load_inputs(with_x=True)
    log("F6.2.8 decoder files read after their hash check")
    rs6_spec = None
    if rs6["run"]:
        rs6_spec = L.rs6_inputs(inp, log)
    lay = stage_layers(inp)
    layers = lay["layers"]
    trs = TR.build_all(layers, OUT_DIR / "traces", log)
    man = json.loads((OUT_DIR / "traces" / "manifest.json").read_text(encoding="utf-8"))
    traces, trace_ok = {}, True
    for k in layers:
        b = (OUT_DIR / "traces" / f"trace_{k[0]}_{k[1]}.json").read_bytes()
        trace_ok &= sha256_bytes(b) == man[f"trace_{k[0]}_{k[1]}.json"]
        traces[k] = json.loads(b)
    ops = stage_ops(layers, traces)
    ctx = {k: EN.load_context(layers[k], traces[k], ops["full"][f"{k[0]}_{k[1]}"]) for k in layers}
    cache = OUT_DIR / "agent_cache_t8.jsonl"
    seed_cache(cache)
    agent8 = EN.LocalAgent(8, cache)
    agent = Deadline(Recorder(agent8))
    recs, nc = run_all(ctx, agent, EN.CONFIGS)
    log(f"agent prompts asked {len(agent.agent.prompts)}; new model calls {agent8.calls}")
    ops_ok = (sha256_file(ops["path"]) == ops["file_sha256"]
              and sha256_bytes(jdump(ops["full"])) == ops["full_sha256"])
    # G-S4 twins (routed arms, full engine) and B / A reports
    s4 = {}
    for c in CONDITIONS:
        for arm in EN.ROUTED:
            com = n = calls = 0
            for r in MASTERS:
                for cx in ctx[(r, c)]:
                    a, b, k = EN.twin_check(cx, arm, EN.CONFIGS[0])
                    com += a; n += b; calls += k
            s4[f"{c}_{arm}"] = dict(commits=com, twins=n, agent_calls=calls, pass_=com == 0 and calls == 0)
        na = sum(sum(sl["called"] for sl in cx["slots"]) for r in MASTERS for cx in ctx[(r, c)]) * 5
        s4[f"{c}_A"] = dict(commits=na, twins=na, pass_=None)
    leaks = nb = 0
    for r in MASTERS:
        for cx in ctx[(r, "clean")]:
            _, lk = EN.run_b(cx, agent, twin=True)
            leaks += lk
            nb += sum(sl["called"] for sl in cx["slots"])
    s4["clean_B_missing_twin"] = dict(calls=leaks, twins=nb, pass_=None)
    log(f"G-S4: {json.dumps({k: v['pass_'] for k, v in s4.items()}, sort_keys=True)}")
    check_time("G-S4")
    ag5 = ag5_check(agent8, agent.agent.prompts)
    log(f"AG5 thread check: {json.dumps(ag5, sort_keys=True)}")
    # gates
    gk0 = {}
    for c in CONDITIONS:
        if ("primary", c, "E2") not in recs or ("primary", c, "D") not in recs:
            gk0[c] = dict(pass_=False, reason="E2 or D failed G-NC")
            continue
        e2, d = recs[("primary", c, "E2")], recs[("primary", c, "D")]
        cw = lambda a: int((a["committed_wrong"].astype(bool) & ~a["is_rest"].astype(bool)).sum())  # noqa: E731
        extra = cw(e2) - cw(d)
        e2w = int(e2["e2_wrong"].sum())
        gk0[c] = dict(extra_wrong=extra, e2_wrong_commits=e2w, pass_=extra == 0 and e2w == 0)
    s6 = dict(router_view_has_no_truth="truth" not in EN.R.SlotView.__dataclass_fields__,
              same_trace_hash_all_arms=bool(trace_ok), ops_hashed_before_routing_and_unchanged=bool(ops_ok),
              imports_ok=True)
    sc = {}
    for c in CONDITIONS:
        sc[c] = score_condition(c, recs, mc_table(layers, c), args.reps)
        log(f"scored {c}")
    gates = {c: dict(G_S6=all(s6.values()),
                     G_NC={arm: nc.get(("primary", c, arm), {}).get("pass_", False) for arm in PRIMARY_ARMS},
                     G_S4={arm: s4[f"{c}_{arm}"]["pass_"] for arm in EN.ROUTED},
                     G_K0=gk0[c]["pass_"]) for c in CONDITIONS}
    rl = {c: rules(sc[c], gates[c]) for c in CONDITIONS}
    log(f"rules clean: {json.dumps(dict(H1=rl['clean']['H1'], parts=rl['clean']['H1_parts'], holm={k: v['reject'] for k, v in rl['clean']['holm'].items()}), sort_keys=True)}")
    log(f"rules drift (report only, no pass rule): {json.dumps(dict(H1=rl['drift']['H1'], parts=rl['drift']['H1_parts']), sort_keys=True)}")
    # RS rows
    specs, tau_info = rs_specs(inp)
    if rs6_spec is not None:
        specs["RS6_gate_fixes"] = dict(rs6=rs6_spec)
    rs = run_rs(inp, specs)
    if rs6_spec is None:
        rs["RS6_gate_fixes"] = dict(run=False, reason=rs6["reason"])
    rs["tau_bootstrap"] = tau_info
    # E-NS
    ens = dict(run=False, reason="skipped by flag")
    if not args.skip_ens:
        import rt_ns as NS
        try:
            ens = NS.run_ens(inp, layers, ctx, log)
        except Exception as e:  # report row only; a failure is recorded as a deviation, never hidden
            ens = dict(run=False, reason=f"error: {type(e).__name__}: {e}")
            RC.add_deviation(f"E-NS row not run: {type(e).__name__}: {str(e)[:200]}")
        log(f"E-NS: run {ens.get('run')}; {ens.get('reason', '')}")
    summary = dict(card="F7.2.9 real-intent replay results (aggregates only)", masters=MASTERS, card_master=CARD_MASTER,
                   runtime_s=round(time.time() - T0, 1), code_sha256=st["code"], reps=args.reps,
                   intent_layer=dict(manifest_sha256=lay["manifest_sha256"], counts=lay["counts"]),
                   traces=dict(manifest_sha256=trs["manifest_sha256"],
                               per_trace={k: dict(checks=v["checks"], short_reserves=v["short_reserves"])
                                          for k, v in trs["traces"].items()}),
                   operating_points_full_sha256=ops["full_sha256"], operating_points=ops["agg"],
                   G_S6=s6, G_NC={"|".join(k): v for k, v in nc.items()}, G_S4=s4, G_K0=gk0, AG5=ag5,
                   RS6_decision=rs6, scores=sc, rules=rl, RS=rs, E_NS=ens,
                   agent=dict(prompts=len(agent.agent.prompts), unique_prompts=len(set(agent.agent.prompts)),
                              new_model_calls=agent8.calls))
    bad = privacy_path(summary)
    if bad:
        log(f"privacy check failed at {bad}")
        (OUT_DIR / "summary_failed_privacy.json").write_bytes(jdump(summary))
        raise SystemExit(f"privacy check failed at {bad}")
    p = write_once(HERE / "results" / "summary.json", jdump(summary))
    log(f"{p.name} written, sha256 {sha256_file(p)}; runtime {summary['runtime_s']} s")
    with open(OUT_DIR / f"records_{p.stem}.pkl", "wb") as f:
        pickle.dump({"|".join(k): v for k, v in recs.items()}, f)
    _ = EXP


if __name__ == "__main__":
    main()
