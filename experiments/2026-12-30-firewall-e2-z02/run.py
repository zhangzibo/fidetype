"""F7.2.14 driver (prereg 1-10). Our own code, Apache-2.0.

Order: G-S6 pins -> stress frame (child process: test (1), G-EQ, G-RP, G-Z, G-W, rules N0-N4) -> replay frame
(child process: test (2), G-RP, G-I, G-EQ, AG5) -> gates -> H1-H3 (Holm) -> report rows -> summary.json.

Run from the repo root (CPU only; see README.md and launch.sh):
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-30-firewall-e2-z02/run.py [--mode run|smoke|dry]
  run   : the real run (live model for uncached prompts, within the prereg 8 cap); writes results/ write-once.
  dry   : every run with a stub agent (cached answers, else 'none'); counts the uncached prompts (prereg 8 rule);
          writes <OUT>/dry/dry_count.json only; no score is computed or printed.
  smoke : a small subset with a stub agent; prints checks, shapes and timings only; writes under <OUT>/smoke/.
The two frames run in separate child processes (ez_common docstring); a child writes <out>/frame_<name>.pkl
(reused by a rerun of the real run).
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
import subprocess  # noqa: E402
import time  # noqa: E402

import ez_common as C  # noqa: E402
import ez_core as Z  # noqa: E402

FORBIDDEN = {"person", "errp_person", "emg_person", "posterior", "prompt", "prompts", "subjects", "slots", "v", "u",
             "row", "trial", "dry_prompts", "e2_prompts", "prompt_keys"}
SEC_PER_CALL = 0.51          # stress card measure (8 threads), for the dry-count time estimate


def privacy_path(obj, path="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k) in FORBIDDEN:
                return f"{path}.{k}"
            p = privacy_path(v, f"{path}.{k}")
            if p:
                return p
    elif isinstance(obj, (list, tuple)):
        if len(obj) > 64:
            return f"{path} (list of {len(obj)})"
        for i, v in enumerate(obj):
            p = privacy_path(v, f"{path}[{i}]")
            if p:
                return p
    return None


def code_hashes() -> dict:
    return {f: C.sha256_file(C.HERE / f) for f in C.OWN if (C.HERE / f).exists()}


def frame_reusable(saved: dict) -> bool:
    """A frame_*.pkl is reused only if every frame module (ez_*.py) has the bytes it was written with. run.py may
    differ only by a dated deviation that names the earlier run.py hash (freeze.json deviations, 'run_py_reuse':
    the change touches the parent's aggregation only, never a child function)."""
    now = code_hashes()
    frame = [f for f in now if f.startswith("ez_")]
    if any(saved.get(f) != now[f] for f in frame):
        return False
    if saved.get("run.py") == now.get("run.py"):
        return True
    ok = {d.get("run_py_reuse", {}).get("from") for d in C.freeze().get("deviations", [])}
    return saved.get("run.py") in ok


def g_ag(st: dict, rp: dict, mode: str) -> dict:
    """G-AG (prereg 3): every E2 / E2Z prompt key collected in the live runs of both frames is in the 8-thread
    caches after the run (the earlier caches plus this card's own), and every parse failure is an abstain
    (F7.2.8 AG4). Read from disk after the frames end."""
    cache = {}
    for p in C.READ_CACHES + (C.OUT / "agent_cache_t8.jsonl",):
        cache.update(C._read_cache(p))
    keys = set(st["prompt_keys"]) | set(rp["prompt_keys"])
    missing = sum(1 for k in keys if k not in cache)
    pf = {f: st["parse_rule"][f] + rp["parse_rule"][f] for f in ("parse_failures", "violations")}
    return dict(n_keys_checked=len(keys), n_missing_from_t8_cache=int(missing), n_parse_failures=pf["parse_failures"],
                n_parse_rule_violations=pf["violations"], stress_live_exact=bool(st["gates"]["exact_live"]),
                pass_=bool(mode == "run" and st["gates"]["exact_live"] and len(keys) > 0 and missing == 0
                           and pf["violations"] == 0))


def _env():
    e = dict(os.environ)
    e.update(OMP_NUM_THREADS="1", HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1")
    return e


# ---------------------------------------------------------------- child: stress frame

def child_stress(mode: str, spent: float) -> None:
    import ez_stress as ES
    C.log_script_hashes()
    F = ES.Frame(smoke=mode == "smoke")
    store = C.Store(C.OUT / "agent_cache_t8.jsonl" if mode == "run" else None)
    store.spent_s = spent
    C.log(f"agent store: {len(store.cache)} cached answers ({json.dumps(store.read_counts)}; own {store.own_rows})")
    out = F.run(store, live=mode == "run")
    g = F.gates(out, live=mode == "run")
    res = dict(gates=g, info=out["info"], raises=out["raises"], dry_unique=out["dry_unique"],
               dry_prompts=out["dry_prompts"], live_calls=store.live_calls, live_seconds=store.live_seconds,
               n_configs=len(out["res"]), prompt_keys=out["prompt_keys"], parse_rule=out["parse_rule"],
               code_sha256=code_hashes())
    store.close()
    C.save(C.out_dir() / "frame_stress.pkl", res)
    C.log(f"stress frame: {res['n_configs']} configurations; G-EQ {g['G_EQ']['pass_']}, G-RP {g['G_RP']['pass_']}, "
          f"G-Z {g['G_Z']['pass_']}; uncached prompts {out['dry_unique']}; live calls {store.live_calls}; "
          f"peak RAM {C.peak_gb():.2f} GB")


# ---------------------------------------------------------------- child: replay frame

def ag5_check(store: C.Store, prompts: list[str]) -> dict:
    """F7.2.8 AG5: 100 E2 prompts picked by gen('ez_thread', M) (amendment A1); 8-thread answers from the cache
    (fail closed if a key is missing); the 8-thread model is closed before the 1-thread model loads."""
    g = Z.gen("ez_thread", Z.M)
    uniq = sorted(set(prompts))
    idx = sorted(g.choice(len(uniq), min(100, len(uniq)), replace=False).tolist()) if uniq else []
    o8 = {}
    for i in idx:
        key = hashlib.sha256(uniq[i].encode("utf-8")).hexdigest()
        if key not in store.cache:
            raise SystemExit("AG5: a picked prompt is not in the 8-thread cache")
        o8[i] = store.cache[key]
    store.close()
    gc.collect()
    s1 = C.Store(C.OUT / "agent_cache_t1.jsonl", n_threads=1, read_caches=())
    s1.own_rows += store.own_rows + store.live_calls          # AG5 live calls count against the prereg 8 cap
    s1.spent_s = store.spent_s + store.live_seconds
    parse = C.Replay.EN.BR.parse_e2            # F7.2.8 parser (unchanged)
    raw = parsed = 0
    for i in idx:
        x1 = s1.live(uniq[i])
        raw += x1 != o8[i]
        parsed += parse(x1) != parse(o8[i])
    s1.close()
    return dict(n=len(idx), raw_text_disagreements=int(raw), parsed_disagreements=int(parsed))


def child_replay(mode: str, spent: float) -> None:
    import ez_replay as ER
    import ez_score as SCR
    F = ER.Frame(smoke=mode == "smoke")
    C.log_script_hashes()
    built = C.stage("built", F.build) if mode != "run" else F.build()
    store = C.Store(C.OUT / "agent_cache_t8.jsonl" if mode == "run" else None)
    store.spent_s = spent
    C.log(f"agent store: {len(store.cache)} cached answers; own {store.own_rows}")
    out = F.run(built, store, live=mode == "run")
    rp = F.g_rp_counts(out, built["ref"]) if mode != "smoke" else {}
    gi = dict(built["gi"], flags_unchanged_after_routing=bool(out["gi_after"]))
    res = dict(man=built["man"], g4iii=built["g4iii"], gi=gi, geq=out["geq"], rp_counts=rp, nc=out["nc"],
               dry_unique=out["dry_unique"], dry_prompts=out["dry_prompts"], n_ctx=out["n_ctx"],
               shapes={f"{k[0]}|{k[1]}|{k[2]:.2f}": int(len(v["person"])) for k, v in out["arrays"].items()},
               live_calls=store.live_calls, live_seconds=store.live_seconds, prompt_keys=out["prompt_keys"],
               parse_rule=out["parse_rule"], code_sha256=code_hashes())
    if mode != "dry":
        res["score"] = SCR.score(F.R.S, out["arrays"], out["raises"], smoke=mode == "smoke")
        res["parse"] = {f"{k[0]}|{k[2]:.2f}": dict(parse_failures=int(v["parse_fail"].sum()),
                                                    out_of_range=int(v["out_of_range"].sum()))
                        for k, v in out["arrays"].items() if k[1] == "E2Z"}
    res["AG5"] = ag5_check(store, out["e2_prompts"]) if mode == "run" else dict(status="not run (no live model)")
    store.close()
    C.save(C.out_dir() / "frame_replay.pkl", res)
    C.log(f"replay frame: {res['n_ctx']} virtual subjects; G-EQ {json.dumps({k: v['differences'] for k, v in out['geq'].items()})}; "
          f"G-I {gi}; uncached prompts {out['dry_unique']}; live calls {store.live_calls}; peak RAM {C.peak_gb():.2f} GB")


# ---------------------------------------------------------------- parent

def spawn(frame: str, mode: str, logp: Path, spent: float) -> int:
    cmd = [sys.executable, "-I", str(Path(__file__).resolve()), "--frame", frame, "--mode", mode, "--log", str(logp),
           "--spent", f"{spent:.1f}"]
    return subprocess.run(cmd, env=_env(), cwd=str(C.REPO)).returncode


def gates_of(st: dict, rp: dict, mode: str) -> dict:
    g = st["gates"]
    geq_r = all(v["differences"] == 0 for v in rp["geq"].values())
    rp_layers = all(v["layer_equal"] and v["trace_equal"] and v["layer_checks"] for v in rp["man"].values())
    rp_counts = bool(rp["rp_counts"]) and all(v["K0_equal"] and v["K2_equal"] for v in rp["rp_counts"].values())
    nc_ok = all(v["pass_"] for v in rp["nc"].values())
    gag = g_ag(st, rp, mode)
    return {"G-EQ": dict(pass_=bool(g["G_EQ"]["pass_"] and geq_r), stress=g["G_EQ"], replay=rp["geq"]),
            "G-RP": dict(pass_=bool(g["G_RP"]["pass_"] and rp_layers and rp_counts and all(rp["g4iii"].values())),
                         stress=g["G_RP"], replay_layers=rp["man"], replay_counts=rp["rp_counts"], stack=rp["g4iii"]),
            "G-Z": g["G_Z"], "G-I": dict(pass_=bool(all(rp["gi"].values())), **rp["gi"]),
            "G-NC": dict(pass_=nc_ok), "G-AG": gag}


def parent(mode: str) -> None:
    t0 = time.time()
    logp = C.init_log(mode)
    if mode == "run":
        C.OUT.mkdir(parents=True, exist_ok=True)
        (C.OUT / "run.pid").write_text(str(os.getpid()), encoding="utf-8")
    C.log(f"start mode={mode} log={logp.name} pid={os.getpid()} OMP={os.environ.get('OMP_NUM_THREADS')} "
          f"HIP={os.environ.get('HIP_VISIBLE_DEVICES')} CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    pins = C.check_own_pins()
    C.log(f"G-S6 own pins: {pins['n_pins']} equal; wiki pins equal {sum(pins['wiki_pins_equal'].values())} of "
          f"{len(pins['wiki_pins_equal'])} (record)")
    for f in C.OWN:
        p = C.HERE / f
        C.log(f"G-S6 script sha256 {f} {C.sha256_file(p) if p.exists() else 'absent'}")
    for f in C.FROZEN:
        C.log(f"G-S6 frozen sha256 {f} {C.sha256_file(C.HERE / f)}")
    d = C.out_dir()
    spent = 0.0
    for frame in ("stress", "replay"):
        pk = d / f"frame_{frame}.pkl"
        if mode == "run" and pk.exists() and not frame_reusable(C.load(pk).get("code_sha256", {})):
            C.log(f"frame {frame}: {pk.name} was written by other code (hash differs); the frame runs again")
            pk.unlink()
        if mode == "run" and pk.exists():
            C.log(f"reuse frame {frame} ({pk.name}; frame code hashes equal; run.py "
                  f"{'equal' if C.load(pk)['code_sha256'].get('run.py') == code_hashes().get('run.py') else 'changed by a recorded deviation'})")
        else:
            if pk.exists():
                pk.unlink()
            rc = spawn(frame, mode, logp, spent)
            if rc != 0:
                C.log(f"frame {frame} stopped with exit code {rc}; nothing is scored")
                raise SystemExit(rc)
        if frame == "stress":
            spent = float(C.load(pk)["live_seconds"])
    st, rp = C.load(d / "frame_stress.pkl"), C.load(d / "frame_replay.pkl")
    if mode == "dry":
        u = set(st["dry_prompts"]) | set(rp["dry_prompts"])
        dc = dict(card="F7.2.14 dry agent-prompt count (prereg 8 rule; stub agent, no model)",
                  stress_uncached_unique=st["dry_unique"], replay_uncached_unique=rp["dry_unique"],
                  union_unique=len(u), estimate_model_s=round(len(u) * SEC_PER_CALL, 1),
                  cap_prompts=Z.CAP_PROMPTS, cap_model_s=Z.CAP_MODEL_S,
                  within_cap=bool(len(u) <= Z.CAP_PROMPTS and len(u) * SEC_PER_CALL <= Z.CAP_MODEL_S),
                  prompt_keys_sha256=C.sha256_bytes("\n".join(sorted(u)).encode("utf-8")),
                  gates_preview=dict(stress_G_EQ=st["gates"]["G_EQ"]["pass_"], stress_G_RP=st["gates"]["G_RP"]["pass_"],
                                     replay_G_EQ={k: v["differences"] for k, v in rp["geq"].items()},
                                     replay_layers_equal=all(v["layer_equal"] and v["trace_equal"] for v in rp["man"].values()),
                                     replay_counts=rp["rp_counts"], G_I=rp["gi"]),
                  runtime_s=round(time.time() - t0), peak_ram_gb_parent=round(C.peak_gb(), 2))
        (C.OUT / "dry" / "dry_count.json").write_bytes(C.jbytes(dc))
        C.log("dry count: " + json.dumps({k: dc[k] for k in ("stress_uncached_unique", "replay_uncached_unique",
                                                             "union_unique", "estimate_model_s", "within_cap")}))
        C.log("dry gates preview: " + json.dumps(dc["gates_preview"], default=str))
        C.log(f"dry done in {time.time() - t0:.0f} s")
        return
    if mode == "smoke":
        C.log(f"smoke shapes: replay {json.dumps(rp['shapes'])}; stress configurations {st['n_configs']}")
        C.log(f"smoke checks: stress G-EQ {st['gates']['G_EQ']['pass_']} ({st['gates']['G_EQ']['n_configs']} configs), "
              f"G-Z {st['gates']['G_Z']['pass_']}; replay G-EQ {json.dumps({k: v['differences'] for k, v in rp['geq'].items()})}; "
              f"G-I {rp['gi']}; scoring keys {sorted(rp['score'])}, H keys {sorted(rp['score']['H'])}")
        C.log(f"smoke done in {time.time() - t0:.0f} s")
        return
    gates = gates_of(st, rp, mode)
    stress_ok = all(v is True or v == "pass" for v in st["gates"]["verdict"].values())
    closes = bool(gates["G-EQ"]["pass_"] and gates["G-RP"]["pass_"] and gates["G-Z"]["pass_"] and stress_ok)
    read_h = closes and gates["G-I"]["pass_"] and gates["G-NC"]["pass_"] and gates["G-AG"]["pass_"]
    sc = rp["score"]
    verdict = dict(gap_closes=closes, H_read=bool(read_h),
                   H=({h: dict(est=sc["H"][h]["est"], lo=sc["H"][h].get("lo"), hi=sc["H"][h].get("hi"),
                               pass_95=sc["H"][h].get("pass_95"), holm_reject=sc["holm"][h]["reject"]) for h in sc["H"]}),
                   keeps_e2_usable=bool(read_h and all(sc["holm"][h]["reject"] for h in sc["holm"])))
    fz = C.freeze()
    summ = dict(card="F7.2.14 the Z02 raise in E2 (aggregates only)", card_master=Z.M,
                prereg_sha256=fz["sha256"]["prereg.md"], amendments=[a.get("id") for a in fz["amendments"]],
                deviations=[x.get("id") for x in fz["deviations"]], verdict=verdict, gates=gates,
                stress=dict(rules=st["gates"]["rules"], verdict=st["gates"]["verdict"],
                            no_regression=st["gates"]["no_regression"], G_W=st["gates"]["G_W"], live=st["info"],
                            raise_rows=st["raises"]),
                replay=dict(H=sc["H"], holm=sc["holm"], report=sc["report"], AG5=rp["AG5"]),
                agent=dict(stress_live_calls=st["live_calls"], stress_live_s=round(st["live_seconds"], 1),
                           replay_live_calls=rp["live_calls"], replay_live_s=round(rp["live_seconds"], 1)),
                runtime_s=round(time.time() - t0), peak_ram_gb_parent=round(C.peak_gb(), 2))
    bad = privacy_path(summ)
    if bad:
        raise SystemExit(f"privacy check failed at {bad}")
    sb = C.jbytes(summ)
    p = C.write_once(C.RESULTS / "summary.json", sb)
    C.log(f"{p.name} written sha256 {C.sha256_bytes(sb)}; privacy check pass")
    C.log("verdict: " + json.dumps(verdict, default=str))
    C.log(f"done in {time.time() - t0:.0f} s")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("run", "smoke", "dry"), default="run")
    ap.add_argument("--frame", choices=("stress", "replay"))
    ap.add_argument("--log")
    ap.add_argument("--spent", type=float, default=0.0)
    a = ap.parse_args()
    if a.frame is None:
        parent(a.mode)
        return
    C.init_log(a.mode, a.log)
    C.log(f"child {a.frame} pid={os.getpid()} mode={a.mode}")
    if a.frame == "stress":
        child_stress(a.mode, a.spent)
    else:
        child_replay(a.mode, a.spent)


if __name__ == "__main__":
    main()
