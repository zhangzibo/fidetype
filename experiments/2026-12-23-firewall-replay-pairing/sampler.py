"""Card F2.2.3: epoch sampler of the replay harness on Iwane 2023. Follows prereg.md (frozen 2026-12-23).

The draw part (gen ... build_trace, the checks) uses numpy and the standard library only. main() adds the
scoring step: it scores every S2 and S3 epoch with the existing G1.1.10 detector (parent run.py recipe,
M0 Platt p), then builds one frozen trace per (replicate, condition).

Dataset: Iwane et al. 2023, Zenodo 6415455, CC BY 4.0. No weights are saved.
Traces, scores and the manifest go to <bci-data>/derived/2026-12-23-firewall-replay-pairing/.
Only counts, hashes and check flags go to results/summary.json; the console output goes to results/run.log.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-23-firewall-replay-pairing/sampler.py
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
OUT = DATA / "derived" / "2026-12-23-firewall-replay-pairing"
MASTERS = {f"r{i}": 2026122300 + i for i in range(5)}
COND = {"clean": 0, "drift": 1, "xperson": 2}
BUILT = ("clean", "drift")
N_SLOTS = 40
RHO = 0.10
RHO_DRY = (0.05, 0.10, 0.20)
SMALL = 20.0
N_PEOPLE = 16


class PoolExhausted(RuntimeError):
    """A draw needed an epoch that the pool does not have (prereg R7)."""


# --------------------------------------------------------------------------- seeds


def gen(purpose: str, master: int, key: tuple[int, ...] = ()) -> np.random.Generator:
    """Harness seed table 2.4 + prereg 4.2."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    ss = np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)
    return np.random.Generator(np.random.PCG64(ss))


def pair(master: int, n: int = N_PEOPLE) -> np.ndarray:
    """v -> ErrP person index (V1, V3). The EMG permutation is a later draw from the same generator."""
    return gen("pair", master).permutation(n)


def standin_truth(master: int, c: int, v: int, n: int = N_SLOTS, rho: float = RHO) -> np.ndarray:
    """Prereg 4.3: bool array, True = wrong slot; exactly round(rho * n) wrong slots."""
    n_w = int(round(rho * n))
    pos = np.sort(gen("truth_standin", master, (c, v)).choice(n, n_w, replace=False))
    w = np.zeros(n, dtype=bool)
    w[pos] = True
    return w


# --------------------------------------------------------------------------- pools


def clean_cal_runs(master: int, p: int, runs: np.ndarray) -> np.ndarray:
    perm = gen("split_errp", master, (COND["clean"], p)).permutation(len(runs))
    return np.sort(runs[perm[: len(runs) // 2]])


def pools(lab: dict, condition: str, master: int, p: int) -> tuple[np.ndarray, np.ndarray]:
    """Prereg 3: (calibration rows, test rows) of ErrP person p, as sorted cache rows."""
    P, S, R, ar = lab["person"], lab["session"], lab["run"], np.abs(lab["rot"])
    s2 = (P == p) & (S == 2)
    if condition == "clean":
        cal_runs = clean_cal_runs(master, p, np.unique(R[s2]))
        inA = np.isin(R, cal_runs)
        return np.flatnonzero(s2 & inA), np.flatnonzero(s2 & ~inA)
    if condition == "drift":
        s3 = (P == p) & (S == 3) & ((ar == 0) | (ar >= SMALL))
        return np.flatnonzero(s2), np.flatnonzero(s3)
    raise ValueError(f"condition {condition!r} is not built by this card")


# --------------------------------------------------------------------------- draws


def draw_subject(test_rows: np.ndarray, y: np.ndarray, wrong: np.ndarray, master: int, c: int, v: int) -> dict:
    """Prereg 4.4. Returns cache rows for primary, reserve_error, reserve_correct (one per slot)."""
    rows = np.sort(np.asarray(test_rows))
    err, cor = rows[y[rows] == 1], rows[y[rows] == 0]
    n, n_w = len(wrong), int(wrong.sum())
    if n_w + n > len(err) or (n - n_w) + n > len(cor):
        raise PoolExhausted(f"v{v} c{c}: need {n_w + n} errors / {2 * n - n_w} correct, pool has {len(err)} / {len(cor)}")
    pe = err[gen("errp_error", master, (c, v)).permutation(len(err))]
    pc = cor[gen("errp_correct", master, (c, v)).permutation(len(cor))]
    prim = np.empty(n, dtype=np.int64)
    prim[wrong] = pe[:n_w]
    prim[~wrong] = pc[: n - n_w]
    rest_e, rest_c = np.sort(pe[n_w:]), np.sort(pc[n - n_w :])
    g = gen("reserve", master, (c, v))
    re_ = rest_e[g.permutation(len(rest_e))][:n]
    rc_ = rest_c[g.permutation(len(rest_c))][:n]
    return {"primary": prim, "reserve_error": re_, "reserve_correct": rc_}


def build_trace(lab: dict, scores: np.ndarray, master: int, condition: str, n: int = N_SLOTS, rho: float = RHO) -> dict:
    """One frozen trace for all virtual subjects of one (replicate, condition). Raises PoolExhausted (R7)."""
    c = COND[condition]
    y = (lab["rot"] != 0).astype(int)
    perm = pair(master, len(np.unique(lab["person"])))
    subjects = []
    for v, p in enumerate(perm.tolist()):
        cal, test = pools(lab, condition, master, p)
        wrong = standin_truth(master, c, v, n, rho)
        d = draw_subject(test, y, wrong, master, c, v)
        ref = lambda i: {"row": int(i), "session": int(lab["session"][i]), "run": int(lab["run"][i]),  # noqa: E731
                         "trial_in_run": int(lab["trial_in_run"][i]), "e": float(scores[i]), "q_errp": "good"}
        slots = [{"k": k, "truth": "wrong" if wrong[k] else "right", "primary": ref(d["primary"][k]),
                  "reserve_error": ref(d["reserve_error"][k]), "reserve_correct": ref(d["reserve_correct"][k])} for k in range(n)]
        subjects.append({"v": v, "errp_person": int(p), "emg_person": None,
                         "calibration_pool": [{"row": int(i), "label": int(y[i]), "e": float(scores[i])} for i in cal],
                         "test_pool_size": [int(len(test)), int(y[test].sum())], "slots": slots})
    return {"card": "F2.2.3", "master": master, "condition": condition, "n_slots": n, "rho": rho,
            "truth_key": "stand-in (prereg 4.3)", "subjects": subjects}


def canonical(trace: dict) -> bytes:
    return (json.dumps(trace, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# --------------------------------------------------------------------------- checks (prereg 5)


def check_trace(trace: dict, lab: dict, master: int) -> dict:
    """G2-G6, G8 on one trace. Returns {check id: bool}."""
    y = (lab["rot"] != 0).astype(int)
    ar = np.abs(lab["rot"])
    P, S, R = lab["person"], lab["session"], lab["run"]
    cond = trace["condition"]
    n = trace["n_slots"]
    n_w = int(round(trace["rho"] * n))
    g2 = g3 = g4 = g5 = g8 = True
    persons = []
    for sub in trace["subjects"]:
        p = sub["errp_person"]
        persons.append(p)
        cal, test = pools(lab, cond, master, p)
        cal_s, test_s = set(cal.tolist()), set(test.tolist())
        refs = []
        for s in sub["slots"]:
            pr, re_, rc = s["primary"]["row"], s["reserve_error"]["row"], s["reserve_correct"]["row"]
            g2 &= y[pr] == (1 if s["truth"] == "wrong" else 0) and y[re_] == 1 and y[rc] == 0
            refs += [pr, re_, rc]
        g3 &= len(set(refs)) == 3 * n
        r = np.array(refs)
        g4 &= set(refs) <= test_s and not (set(refs) & cal_s) and bool(np.all(P[r] == p))
        g4 &= not bool(np.any((S[r] == 3) & (ar[r] > 0) & (ar[r] < SMALL)))
        g4 &= [c["row"] for c in sub["calibration_pool"]] == cal.tolist()
        cal_runs = {(int(S[i]), int(R[i])) for i in cal}
        test_runs = {(int(S[i]), int(R[i])) for i in test}
        g5 &= not (cal_runs & test_runs)
        if cond == "clean":  # half-A rule coded again here, independent of pools() (prereg 3)
            perm = gen("split_errp", master, (COND["clean"], p)).permutation(10)
            g5 &= cal_runs == {(2, int(r)) for r in perm[:5] + 1}
        for runs, rows in ((cal_runs, cal), (test_runs, test)):
            for ss, rr in runs:
                full = np.flatnonzero((P == p) & (S == ss) & (R == rr) & ((ss != 3) | (ar == 0) | (ar >= SMALL)))
                g5 &= set(full.tolist()) <= set(rows.tolist())
        truth = [s["truth"] == "wrong" for s in sub["slots"]]
        g8 &= len(truth) == n and sum(truth) == n_w
    g6 = sorted(persons) == list(range(len(persons)))
    return {"G2": bool(g2), "G3": bool(g3), "G4": bool(g4), "G5": bool(g5), "G6": bool(g6), "G8": bool(g8)}


PID = re.compile(r"^[ab][0-9]$")


def privacy_ok(obj) -> bool:
    """G12: no person ID, no virtual-subject key, no ref list, no score array in a published object."""
    if isinstance(obj, dict):
        return all(not PID.match(str(k)) and not re.match(r"^v\d+$", str(k)) and k not in ("row", "e", "subjects", "calibration_pool", "primary", "reserve_error", "reserve_correct")
                   and privacy_ok(v) for k, v in obj.items())
    if isinstance(obj, list):
        return len(obj) <= 16 and all(privacy_ok(v) for v in obj)
    if isinstance(obj, str):
        return not PID.match(obj)
    return True


# --------------------------------------------------------------------------- build and write


def trace_counts(tr: dict, b: bytes) -> dict:
    n = len(tr["subjects"]) * tr["n_slots"]
    used_e = sum(1 for s in tr["subjects"] for sl in s["slots"] if sl["truth"] == "wrong")
    return {"virtual_subjects": len(tr["subjects"]), "slots": n, "wrong_slots": used_e,
            "epochs_drawn": {"primary_error_n": used_e, "primary_correct_n": n - used_e, "reserve_error_n": n, "reserve_correct_n": n},
            "test_pool_total": [int(sum(s["test_pool_size"][0] for s in tr["subjects"])), int(sum(s["test_pool_size"][1] for s in tr["subjects"]))],
            "calibration_pool_total": [int(sum(len(s["calibration_pool"]) for s in tr["subjects"])),
                                       int(sum(c["label"] for s in tr["subjects"] for c in s["calibration_pool"]))],
            "sha256": sha(b)}


def build_and_write(lab: dict, scores: np.ndarray, masters: dict, conds, out_dir: Path, log=print, extra: dict | None = None) -> dict:
    """Build and check every (replicate, condition) in memory. Write the traces and manifest.json only if every
    build succeeds and every check passes (prereg R5, R7). Returns the result; never raises PoolExhausted."""
    built, per_trace, checks_all = {}, {}, {}
    for rk, master in masters.items():
        for cond in conds:
            try:
                tr = build_trace(lab, scores, master, cond)
                tr2 = build_trace(lab, scores, master, cond)
            except PoolExhausted:
                log(f"build stopped: {rk} {cond}: pool exhausted")
                return {"stopped": True, "failed": [rk, cond], "reason": "pool exhausted (R7)",
                        "written": False, "checks": checks_all, "traces": per_trace}
            b = canonical(tr)
            chk = check_trace(tr, lab, master)
            chk["G7_same_seed_same_hash"] = sha(b) == sha(canonical(tr2))
            checks_all[f"{rk}_{cond}"] = chk
            built[f"trace_{rk}_{cond}.json"] = b
            per_trace[f"{rk}_{cond}"] = trace_counts(tr, b)
            log(f"{rk} {cond}: sha256 {sha(b)}; checks {chk}")
    g7_diff = all(sha(built[f"trace_r0_{c}.json"]) != sha(built[f"trace_r1_{c}.json"]) for c in conds) if {"r0", "r1"} <= set(masters) else True
    ok = g7_diff and all(all(c.values()) for c in checks_all.values())
    res = {"stopped": not ok, "failed": None if ok else [k for k, c in checks_all.items() if not all(c.values())],
           "reason": None if ok else "check failed", "written": False, "checks": checks_all, "g7_diff": g7_diff, "traces": per_trace}
    if not ok:
        log("checks failed; no trace written")
        return res
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {name: sha(b) for name, b in built.items()}
    manifest.update(extra or {})
    for name, b in built.items():
        (out_dir / name).write_bytes(b)
    (out_dir / "manifest.json").write_bytes((json.dumps(manifest, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    res["written"] = True
    return res


# --------------------------------------------------------------------------- run


def main() -> int:  # pragma: no cover - needs the local data
    import importlib.util

    t_start = time.time()
    (HERE / "results").mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    logf = (HERE / "results" / "run.log").open("w", encoding="utf-8", newline="\n")

    def log(s: str) -> None:
        print(s, flush=True)
        logf.write(s + "\n")
        logf.flush()

    log(f"F2.2.3 replay epoch sampler; Iwane 2023 (Zenodo 6415455, CC BY 4.0); {time.strftime('%Y-%m-%d %H:%M:%S')}")
    fz = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    h = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()  # noqa: E731
    g0 = {k: h((HERE / k).resolve()) == v for k, v in fz["sha256"].items()}
    g0["label_counts_output"] = h(OUT / "label_counts.txt") == fz["label_counts_output"]["sha256"]
    g0["parent_summary"] = h((HERE / fz["parent_results_seen"]["path"]).resolve()) == fz["parent_results_seen"]["sha256"]

    sys.path.insert(0, str(REPO / "src"))
    spec = importlib.util.spec_from_file_location("parent_run", REPO / "experiments" / "2026-12-21-ghost-iwane-fresh" / "run.py")
    par = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(par)
    from fidetype.ghost.detectors.errp import ErrPDetector

    dl = par.LOG_DL.read_text(encoding="utf-8")
    g0["md5_verified_copy"] = f"md5 OK {par.MD5}" in dl and "EXTRACT DONE" in dl
    log(f"G0 freeze hashes and data: {g0}")
    if not all(g0.values()):
        log("G0 failed; stop")
        logf.close()
        return 2

    def stop_summary(info: dict) -> None:
        s = {"stopped": True, "sampler_py_sha256": h(Path(__file__)), **info}
        (HERE / "results" / "summary.json").write_bytes((json.dumps(s, indent=1) + "\n").encode("utf-8"))

    d, meta = par.build_cache(log)
    cache_sha = h(par.OUT / "epochs_cache.npz")
    lab = {k: d[k] for k in ("person", "session", "run", "trial_in_run", "rot")}
    y = (lab["rot"] != 0).astype(int)
    ar = np.abs(lab["rot"])
    P, S, R = lab["person"], lab["session"], lab["run"]

    # G1: counts vs prereg 2b / entity page / label_counts.txt
    def cnt(m):
        return int(m.sum()), int(y[m].sum())

    g1 = {"S2": cnt(S == 2) == (6400, 1915), "S3": cnt(S == 3) == (6400, 1976),
          "S3_ge20": int(((S == 3) & (ar >= SMALL)).sum()) == 1392, "S3_3_17": int(((S == 3) & (ar > 0) & (ar < SMALL)).sum()) == 584}
    per_s2 = [cnt((P == p) & (S == 2)) for p in range(N_PEOPLE)]
    per_s3 = [int(((P == p) & (S == 3) & (ar >= SMALL)).sum()) for p in range(N_PEOPLE)]
    g1["per_person_S2"] = all(t == 400 and 110 <= e <= 140 for t, e in per_s2)
    g1["per_person_S3_ge20"] = min(per_s3) == 70 and max(per_s3) == 108
    g1["runs_10"] = all(len(np.unique(R[(P == p) & (S == s)])) == 10 for p in range(N_PEOPLE) for s in (1, 2, 3))
    lc = json.loads((OUT / "label_counts.txt").read_text(encoding="utf-8"))
    ok = True
    for rk, master in MASTERS.items():
        for p in range(N_PEOPLE):
            want = lc["pools"][rk][str(p)]
            for cond in BUILT:
                cal, test = pools(lab, cond, master, p)
                ok &= [len(cal), int(y[cal].sum())] == want[f"{cond}_cal"] and [len(test), int(y[test].sum())] == want[f"{cond}_test"]
    g1["pools_eq_label_counts"] = bool(ok)
    log(f"G1 counts: {g1}")

    # scores (prereg 4.1), exactly as parent run_window("primary")
    L = par.WIN["primary"]
    x = d["x"]
    valid = (d["samples_before"] >= L) & (d["samples_after"] >= L)
    assert valid.all()
    det0 = ErrPDetector(channels=par.C2_CH, reference=(), window=(0.0, L / par.FS), calibration="platt")
    post = x[:, :, par.MAXW : par.MAXW + L]
    prep = np.stack([det0.preprocess(post[i], par.FS, par.NAMES) for i in range(len(x))])
    log(f"preprocessed {len(prep)} epochs")
    scores = np.full(len(x), np.nan)
    raw = np.full(len(x), np.nan)
    for p in range(N_PEOPLE):
        s1 = np.flatnonzero((P == p) & (S == 1))
        nrun = int(R[s1].max())
        fit, cal = s1[R[s1] <= nrun - 2], s1[R[s1] > nrun - 2]
        det = ErrPDetector(channels=par.C2_CH, reference=(), window=(0.0, L / par.FS), calibration="platt")
        det.fit_classifier_arrays(prep[fit], y[fit])
        det.calibrate_arrays(prep[cal], y[cal])
        rows = np.flatnonzero((P == p) & (S >= 2))
        scores[rows] = det.predict_arrays(prep[rows])[0]
        raw[rows] = det._scores(prep[rows])
    # G11
    g11 = {}
    for sn, k in (("S2", 2), ("S3", 3)):
        z = np.load(par.OUT / f"per_trial_primary_{sn}.npz")
        g11[f"{sn}_max_abs_dp"] = float(np.max(np.abs(scores[z["index"]] - z["M0__p"])))
        aucs = []
        for p in range(N_PEOPLE):
            tr = np.flatnonzero((P == p) & (S == k) & ((ar == 0) | (ar >= SMALL)))
            aucs.append(par.c2b.auc(raw[tr], y[tr]))
        g11[f"{sn}_mean_auc"] = float(np.mean(aucs))
    g11_pass = (g11["S2_max_abs_dp"] <= 1e-9 and g11["S3_max_abs_dp"] <= 1e-9
                and round(g11["S2_mean_auc"], 4) == 0.8978 and round(g11["S3_mean_auc"], 4) == 0.9202)
    log(f"G11 detector equals parent: {g11} pass={g11_pass}")
    np.savez(OUT / "scores.npz", e=scores, raw=raw, person=P, session=S, run=R, trial_in_run=lab["trial_in_run"], y=y)

    if not (all(g1.values()) and g11_pass):
        log("G1 or G11 failed; stop")
        stop_summary({"G1": g1, "G11_pass": g11_pass})
        logf.close()
        return 3

    # G9 dry builds
    g9, g9_fail = {}, []
    for rho in RHO_DRY:
        okr = True
        for rk, master in MASTERS.items():
            for cond in BUILT:
                try:
                    build_trace(lab, scores, master, cond, N_SLOTS, rho)
                except PoolExhausted:
                    okr = False
                    g9_fail.append([rk, cond, rho])
                    log(f"G9 dry build failed {rk} {cond} rho {rho}: pool exhausted")
        g9[str(rho)] = okr
    log(f"G9 dry builds: {g9}")
    if g9_fail:
        stop_summary({"G9": g9, "failed": g9_fail, "reason": "pool exhausted (R7)"})
        logf.close()
        return 4

    # G10 runtime echo of the unit test: a too-small pool raises and writes nothing
    tiny = np.arange(10)
    ytiny = np.r_[np.ones(3, int), np.zeros(7, int)]
    try:
        draw_subject(tiny, ytiny, standin_truth(MASTERS["r0"], 0, 0), MASTERS["r0"], 0, 0)
        g10 = False
    except PoolExhausted:
        g10 = True

    # build and check everything in memory; write only if all pass
    extra = {"epoch_cache_sha256": cache_sha, "scores_npz_sha256": h(OUT / "scores.npz")}
    res = build_and_write(lab, scores, MASTERS, BUILT, OUT, log, extra)
    if res["stopped"]:
        stop_summary({"failed": res["failed"], "reason": res["reason"], "checks": res["checks"]})
        logf.close()
        return 5
    checks_all, per_trace, g7_diff = res["checks"], res["traces"], res["g7_diff"]

    agg = {cid: all(c[cid] for c in checks_all.values()) for cid in next(iter(checks_all.values()))}
    checks = {"G0": all(g0.values()), "G1": all(g1.values()), "G2": agg["G2"], "G3": agg["G3"], "G4": agg["G4"], "G5": agg["G5"],
              "G6": agg["G6"], "G7": bool(agg["G7_same_seed_same_hash"] and g7_diff), "G8": agg["G8"], "G9": all(g9.values()),
              "G10": g10, "G11": bool(g11_pass)}
    summary = {
        "card": "F2.2.3 (epoch sampler on Iwane 2023 with the G1.1.10 detector)",
        "label": "Iwane 2023 (Zenodo 6415455, CC BY 4.0)",
        "prereg_sha256": fz["sha256"]["prereg.md"],
        "sampler_py_sha256": h(Path(__file__)),
        "hash_note": "SHA-256 over working-tree bytes as read from disk; trace hashes over the canonical JSON bytes",
        "settings": {"replicates": list(MASTERS), "conditions_built": list(BUILT), "n_slots": N_SLOTS, "rho": RHO,
                     "truth_key": "stand-in (prereg 4.3)", "detector": "G1.1.10 primary, M0 Platt, S1 runs 1-8 fit, 9-10 cal"},
        "counts_G1": {"S2": [6400, 1915], "S3": [6400, 1976], "S3_ge20_errors": 1392, "S3_3_17_errors": 584, "flags": g1},
        "detector_G11": {k: round(v, 6) if "auc" in k else v for k, v in g11.items()},
        "dry_builds_G9": g9,
        "inputs_sha256": extra,
        "traces": per_trace,
        "checks": checks,
        "runtime_s": round(time.time() - t_start, 1),
    }
    checks["G12"] = privacy_ok(summary)
    summary["checks"] = checks
    summary["all_pass"] = all(checks.values())
    (HERE / "results" / "summary.json").write_bytes((json.dumps(summary, indent=1) + "\n").encode("utf-8"))
    log(f"checks: {checks}")
    log(f"all pass: {summary['all_pass']}; runtime {summary['runtime_s']} s")
    logf.close()
    return 0 if summary["all_pass"] else 6


if __name__ == "__main__":
    raise SystemExit(main())
