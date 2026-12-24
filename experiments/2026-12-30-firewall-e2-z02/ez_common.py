"""F7.2.14 shared setup: paths, write-once logs and files, stages, hash pins, the agent store, and the read-only,
hash-pinned imports of the earlier cards. Our own code, Apache-2.0.

Two frames, two processes (run.py starts each as a child process):
  stress : the stress card F7.3.3/F7.3.4 (st_*.py, its run.py) with the F7.2.8 budget-fix code (bf_*.py) and the
           main replay (common.py, routers.py, replay.py). st_e2 replaces bf_replay.view_of on import (per-slot
           q_intent); that change must never reach the F7.2.10 frame, so the frames never share a process.
  replay : the F7.2.10 card (sn_*.py, its run.py), which loads the F7.2.9 engine (rt_*.py) and F6.2.11 / F6.2.10.
Each earlier file loads by path under a unique name (f733_st_*, f734_run, f710_sn_*, f710_run); the bare names the
earlier modules use among themselves are aliases of the same objects. No earlier run.py is registered as `run`.
Every pin is checked BEFORE the file executes. Every earlier writer is blocked; every earlier logger writes to
this card's log; no earlier derived folder is written.
"""
from __future__ import annotations

import datetime
import hashlib
import importlib.util
import json
import os
import pickle
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXP = REPO / "experiments"
ST_DIR = EXP / "2026-12-24-firewall-stress"
BF_DIR = EXP / "2026-12-24-firewall-budget-fix"
MR_DIR = EXP / "2026-12-24-firewall-main-replay"
F729_DIR = EXP / "2026-12-24-firewall-real-intent-replay"
F710_DIR = EXP / "2026-12-26-firewall-emg-soft-nosignal"
F611_DIR = EXP / "2026-12-25-firewall-emg-nosignal"
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT = DATA / "derived" / "2026-12-30-firewall-e2-z02"
RESULTS = HERE / "results"
DER = DATA / "derived"
READ_CACHES = (DER / "2026-12-24-firewall-main-replay" / "agent_cache_t8.jsonl",
               DER / "2026-12-24-firewall-budget-fix" / "agent_cache_t8.jsonl",
               DER / "2026-12-24-firewall-real-intent-replay" / "agent_cache_t8.jsonl",
               DER / "2026-12-24-firewall-stress" / "agent_cache_t8.jsonl")
MODEL_PATH = DATA / "models" / "qwen2.5-1.5b-instruct-gguf" / "qwen2.5-1.5b-instruct-q4_k_m.gguf"
MODEL_SHA = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import ez_core as Z  # noqa: E402

OWN = ("ez_core.py", "ez_common.py", "ez_engine.py", "ez_stress.py", "ez_replay.py", "ez_score.py", "run.py",
       "launch.sh")
FROZEN = ("prereg.md", "power.py", "results/power.json")

_STATE = dict(log=None, mode="run", t0=time.time())


# ---------------------------------------------------------------- logs, write-once files, stages

def _excl(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    cand, n = path, 1
    while True:
        try:
            with open(cand, "x", encoding="utf-8", newline="\n"):
                pass
            return cand
        except FileExistsError:
            cand = path.with_name(f"{path.stem}_{n}{path.suffix}")
            n += 1


def init_log(mode: str, path: str | None = None) -> Path:
    """mode run: results/run.log, then run_<n>.log; smoke / dry: <OUT>/<mode>/<mode>[_n].log. A child process
    gets the parent's log path and appends to it."""
    _STATE["mode"] = mode
    _STATE["t0"] = time.time()
    if path:
        _STATE["log"] = Path(path)
    else:
        _STATE["log"] = _excl(RESULTS / "run.log") if mode == "run" else _excl(OUT / mode / f"{mode}.log")
    return _STATE["log"]


def log(msg: str) -> None:
    line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}"
    if _STATE["log"] is not None:
        with open(_STATE["log"], "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
    print(line, flush=True)


def mode() -> str:
    return _STATE["mode"]


def out_dir() -> Path:
    return OUT if _STATE["mode"] == "run" else OUT / _STATE["mode"]


def save(path: Path, obj) -> None:
    assert OUT == path or OUT in path.parents, path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)


def load(path: Path):
    with open(path, "rb") as f:
        return pickle.load(f)


def stage(name: str, fn, *a, **k):
    """Checkpoint of one stage under out_dir(); a smoke run never reuses a stage."""
    p = out_dir() / f"{name}.pkl"
    if p.exists() and _STATE["mode"] == "run":
        log(f"reuse stage {name}")
        return load(p)
    t0 = time.time()
    r = fn(*a, **k)
    save(p, r)
    log(f"stage {name} done in {time.time() - t0:.0f} s; peak RAM {peak_gb():.2f} GB")
    return r


def write_once(path: Path, b: bytes) -> Path:
    if _STATE["mode"] != "run":
        raise RuntimeError(f"{_STATE['mode']} run: no result file")
    path.parent.mkdir(parents=True, exist_ok=True)
    cand, n = path, 1
    while True:
        try:
            with open(cand, "xb") as f:
                f.write(b)
            return cand
        except FileExistsError:
            cand = path.with_name(f"{path.stem}_{n}{path.suffix}")
            n += 1


def check_time(where: str) -> None:
    if time.time() - _STATE["t0"] > Z.LIMIT_S:
        log(f"STOP RULE: {Z.LIMIT_S} s passed at {where}; nothing partial is scored")
        raise SystemExit(4)


def _np(o):
    import numpy as np
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def jbytes(obj) -> bytes:
    return (json.dumps(obj, indent=1, sort_keys=True, default=_np) + "\n").encode("utf-8")


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def freeze() -> dict:
    return json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))


def freeze_ref_f710() -> dict:
    """The committed F7.2.10 summary (pinned in this card's freeze.json; G-RP reference)."""
    return json.loads((F710_DIR / "results" / "summary.json").read_text(encoding="utf-8"))


def _forbidden(*_a, **_k):
    raise RuntimeError("earlier cards' files and derived folders are read-only in F7.2.14")


def peak_gb() -> float:
    """Peak working set of this process in GB (Windows, psapi); NaN elsewhere."""
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        c = PMC()
        c.cb = ctypes.sizeof(PMC)
        k32 = ctypes.WinDLL("kernel32")
        psapi = ctypes.WinDLL("psapi")
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
        return c.PeakWorkingSetSize / 1e9
    except Exception:
        return float("nan")


# ---------------------------------------------------------------- pins (checked before any earlier file runs)

def check_own_pins() -> dict:
    """Every file pinned in this card's freeze.json equals its bytes on disk. A changed wiki page is a record."""
    fz = freeze()["sha256"]
    rec, bad = {}, []
    for k, v in fz.items():
        p = (HERE / k).resolve()
        ok = p.exists() and sha256_file(p) == v
        if k.startswith("../../wiki/"):
            rec[k] = ok
        elif not ok:
            bad.append(k)
    if bad:
        raise SystemExit(f"G-S6: pinned files differ from freeze.json: {bad}")
    return dict(n_pins=len(fz), wiki_pins_equal=rec)


def check_earlier_pins(dirs) -> dict:
    """The code and data pins of the earlier freeze files. Record only: wiki and docs pages, and other cards'
    freeze.json files (they take dated records after their runs; this card pins their current bytes itself)."""
    n, rec = 0, {}
    for d in dirs:
        for k, v in json.loads((d / "freeze.json").read_text(encoding="utf-8"))["sha256"].items():
            p = (d / k).resolve()
            ok = p.exists() and sha256_file(p) == v
            n += 1
            if k.startswith("../../wiki/") or k.startswith("../../docs/") or k.endswith("/freeze.json"):
                rec[f"{d.name}:{k}"] = ok
            elif not ok:
                raise SystemExit(f"G-S6: {d.name} pin {k} differs")
    return dict(n_earlier_pins=n, wiki_pins_equal=rec)


def check_inputs(names) -> dict:
    """Derived inputs of earlier cards (bytes only), pinned in freeze.json 'inputs' (amendment A1)."""
    inp = freeze()["inputs"]
    out = {}
    for k in names:
        p = DATA / inp[k]["path"].replace("<bci-data>/", "")
        if not p.exists() or sha256_file(p) != inp[k]["sha256"]:
            raise SystemExit(f"G-S6: input {k} differs from freeze.json")
        out[k] = True
    return out


def _load(unique: str, path: Path, bare: str | None = None):
    rel = os.path.relpath(path, HERE).replace("\\", "/")
    want = freeze()["sha256"].get(rel)
    if want is None or sha256_file(path) != want:
        raise SystemExit(f"G-S6: {rel} is not pinned or differs from freeze.json")
    if bare is not None and bare in sys.modules:
        mod = sys.modules[bare]
        if Path(getattr(mod, "__file__", "")).resolve() != path.resolve():
            raise SystemExit(f"module name {bare} is taken by {getattr(mod, '__file__', None)}")
        sys.modules.setdefault(unique, mod)
        return mod
    if unique in sys.modules:
        return sys.modules[unique]
    spec = importlib.util.spec_from_file_location(unique, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[unique] = mod
    if bare is not None:
        sys.modules[bare] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(unique, None)
        if bare is not None:
            sys.modules.pop(bare, None)
        raise
    return mod


def _same_file(name: str, path: Path) -> None:
    m = sys.modules.get(name)
    if m is None or Path(m.__file__).resolve() != path.resolve():
        raise SystemExit(f"module {name} is not {path.name} of {path.parent.name}")


class Stress:
    """Handles of the stress frame (set by load_stress)."""
    STC = TT = FA = SC = EN = E2 = RUN = BR = BC = BFIT = None


def load_stress() -> type:
    if Stress.STC is not None:
        return Stress
    check_own_pins()
    check_earlier_pins((ST_DIR, BF_DIR, MR_DIR))
    STC = _load("f733_st_common", ST_DIR / "st_common.py", "st_common")
    TT = _load("f733_st_tiering", ST_DIR / "st_tiering.py", "st_tiering")
    FA = _load("f733_st_faults", ST_DIR / "st_faults.py", "st_faults")
    RS = _load("f733_st_rescore", ST_DIR / "st_rescore.py", "st_rescore")
    SC = _load("f733_st_score", ST_DIR / "st_score.py", "st_score")
    EN = _load("f733_st_engine", ST_DIR / "st_engine.py", "st_engine")          # loads common, routers, replay
    for nm, f in (("common", "common.py"), ("routers", "routers.py"), ("replay", "replay.py")):
        _same_file(nm, MR_DIR / f)
    _load("f733_st_agent", ST_DIR / "st_agent.py", "st_agent")
    E2 = _load("f733_st_e2", ST_DIR / "st_e2.py", "st_e2")                      # loads bf_common, bf_replay, bf_fit
    for nm in ("bf_common", "bf_replay", "bf_fit"):
        _same_file(nm, BF_DIR / f"{nm}.py")
    RUN = _load("f734_run", ST_DIR / "run.py")                                    # helpers only; main() never runs
    if "run" in sys.modules and Path(sys.modules["run"].__file__).resolve().parent == ST_DIR:
        raise SystemExit("the stress run.py is registered as `run`")
    RS.build_all = _forbidden                     # the faulted-epoch tables exist; never rebuilt or written
    for m in (RUN,):
        m.log = log
        m.LOG = OUT / "never_written.log"
        for nm in ("sweep", "agent_phase", "main", "n0a"):
            setattr(m, nm, _forbidden)
    BR = sys.modules["bf_replay"]
    BR.LocalAgent = _forbidden                    # the F7.2.8 cache writer; this card has its own agent store
    Stress.STC, Stress.TT, Stress.FA, Stress.SC, Stress.EN, Stress.E2, Stress.RUN = STC, TT, FA, SC, EN, E2, RUN
    Stress.RS, Stress.BR, Stress.BC, Stress.BFIT = RS, BR, sys.modules["bf_common"], sys.modules["bf_fit"]
    Stress.RP = EN.RP
    return Stress


class Replay:
    """Handles of the F7.2.10 frame (set by load_replay)."""
    C10 = ST = SL = A = SS = R10 = TT = None


def load_replay() -> type:
    if Replay.C10 is not None:
        return Replay
    check_own_pins()
    check_earlier_pins((F710_DIR, F729_DIR, F611_DIR))
    TT = _load("f733_st_tiering", ST_DIR / "st_tiering.py")      # pure module (dataclasses only), no bare alias
    C10 = _load("f710_sn_common", F710_DIR / "sn_common.py", "sn_common")
    ST = _load("f710_sn_stack", F710_DIR / "sn_stack.py", "sn_stack")
    SL = _load("f710_sn_layer", F710_DIR / "sn_layer.py", "sn_layer")
    A = _load("f710_sn_arms", F710_DIR / "sn_arms.py", "sn_arms")
    SS = _load("f710_sn_score", F710_DIR / "sn_score.py", "sn_score")
    R10 = _load("f710_run", F710_DIR / "run.py")                  # helpers only; main() is never called
    if "run" in sys.modules and Path(sys.modules["run"].__file__).resolve().parent == F710_DIR:
        raise SystemExit("the F7.2.10 run.py is registered as `run`")
    if "st_e2" in sys.modules or "bf_replay" in sys.modules and \
            getattr(sys.modules["bf_replay"].view_of, "__name__", "") == "_view_of_slot":
        raise SystemExit("the stress E2 view patch is loaded in the replay frame")
    for m in (C10,):
        m.save = m.write_once = m.stage = m.init_log = m.log_script_hashes = _forbidden
        m.OUT = OUT
        m.out_dir = out_dir
    for m in (ST, SL):
        for nm in ("save", "stage", "write_once"):
            if hasattr(m, nm):
                setattr(m, nm, _forbidden)
        if hasattr(m, "out_dir"):
            m.out_dir = out_dir
        if hasattr(m, "OUT"):
            m.OUT = OUT
    R10.main = _forbidden
    for m in (C10, ST, SL, A, SS, R10, C10.RTC, C10.L, C10.TR, C10.FIT, C10.EN, C10.S, C10.RNS):
        if hasattr(m, "log"):
            m.log = log
    C10.EN.LocalAgent = _forbidden                # the F7.2.8 cache writer; this card has its own agent store
    Replay.C10, Replay.ST, Replay.SL, Replay.A, Replay.SS, Replay.R10, Replay.TT = C10, ST, SL, A, SS, R10, TT
    Replay.L, Replay.TR, Replay.FIT, Replay.EN, Replay.S = C10.L, C10.TR, C10.FIT, C10.EN, C10.S
    Replay.RTC, Replay.NC = C10.RTC, C10.NC
    return Replay


def route_logs() -> None:
    """After init_log in the replay frame: the F7.2.10 and F6.2.11 loggers write to this card's log file."""
    Replay.C10._STATE["log"] = _STATE["log"]
    Replay.C10._STATE["smoke"] = _STATE["mode"] != "run"
    Replay.NC._STATE["log"] = _STATE["log"]


def log_script_hashes() -> None:
    """G-S6: own scripts, frozen files and every imported earlier module (at frame start, before any data read)."""
    for f in OWN:
        p = HERE / f
        log(f"G-S6 script sha256 {f} {sha256_file(p) if p.exists() else 'absent'}")
    for f in FROZEN:
        log(f"G-S6 frozen sha256 {f} {sha256_file(HERE / f)}")
    seen = set()
    for name, mod in sorted(sys.modules.items()):
        fp = getattr(mod, "__file__", None)
        if not fp:
            continue
        p = Path(fp).resolve()
        if (EXP in p.parents or (REPO / "src") in p.parents) and HERE not in p.parents and p not in seen:
            seen.add(p)
            log(f"G-S6 imported module sha256 {p.relative_to(REPO).as_posix()} ({name}) {sha256_file(p)}")


# ---------------------------------------------------------------- agent (prereg 8)

def _read_cache(path: Path) -> dict:
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                out[row["key"]] = row["out"]
    return out


class Store:
    """Answer store: the earlier caches (read only) and this card's own cache (append-only JSONL, the checkpoint).
    live() loads the pinned model on demand (main AR8 + A1: CPU, n_threads, seed 24, temperature 0, 8 tokens)."""

    def __init__(self, own: Path | None, n_threads: int = 8, read_caches=READ_CACHES):
        self.cache: dict[str, str] = {}
        self.read_counts = {}
        for p in read_caches:
            c = _read_cache(Path(p))
            self.read_counts[Path(p).parent.name] = len(c)
            self.cache.update(c)
        self.own = own
        self.own_rows = 0
        if own is not None:
            c = _read_cache(own)
            self.own_rows = len(c)
            self.cache.update(c)
        self.spent_s = 0.0          # model seconds of earlier processes of this run (run.py passes them)
        self.n_threads = n_threads
        self.model = None
        self.live_calls = 0
        self.live_seconds = 0.0

    def _load(self):
        import llama_cpp
        with open(MODEL_PATH, "rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != MODEL_SHA:
                raise SystemExit("unexpected model digest")
        self.model = llama_cpp.Llama(model_path=str(MODEL_PATH), n_ctx=2048, n_threads=self.n_threads,
                                     n_threads_batch=self.n_threads, n_gpu_layers=0, seed=24, verbose=False)

    def live(self, prompt: str) -> str:
        if _STATE["mode"] != "run" or self.own is None:
            raise RuntimeError("live model calls only in the real run")
        key = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        if key in self.cache:
            return self.cache[key]
        if self.own_rows + self.live_calls >= Z.CAP_PROMPTS or self.spent_s + self.live_seconds > Z.CAP_MODEL_S:
            raise SystemExit("agent cap reached (prereg 8)")
        if self.model is None:
            self._load()
        t = time.perf_counter()
        out = self.model.create_completion(prompt, temperature=0.0, max_tokens=8, seed=24)["choices"][0]["text"]
        self.live_seconds += time.perf_counter() - t
        self.live_calls += 1
        self.cache[key] = out
        self.own.parent.mkdir(parents=True, exist_ok=True)
        with open(self.own, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(dict(key=key, out=out)) + "\n")
        return out

    def close(self):
        if self.model is not None and getattr(self.model, "close", None):
            self.model.close()
        self.model = None


class Agent:
    """mode stub: a cached answer, else 'none' and the prompt is counted (dry count); mode live: cached or model."""

    def __init__(self, store: Store, mode: str):
        self.store, self.mode = store, mode
        self.calls = 0
        self.misses: set[str] = set()
        self.prompts: set[str] = set()

    def __call__(self, prompt: str) -> str:
        self.calls += 1
        self.prompts.add(prompt)
        key = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        if key in self.store.cache:
            return self.store.cache[key]
        if self.mode == "stub":
            self.misses.add(key)
            return "none"
        return self.store.live(prompt)
