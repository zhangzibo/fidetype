"""One model snapshot for the live viewer: layer diagram + activations of ONE validation sentence. CPU only.

Light by design: no GPU (CUDA_VISIBLE_DEVICES / HIP_VISIBLE_DEVICES are set to -1 before torch loads), one CPU
thread, IDLE process priority (below the trainer's own BELOW_NORMAL), so the training job always comes first.

Checkpoint access never blocks the trainer. While a job is live, only checkpoints that the writer rewrites IN
PLACE are opened (best.pt; finished-run final.pt): an open read handle makes os.replace onto that file fail on
Windows, and train.py replaces latest.pt that way (see the SAFETY RULE in jobs.py). The file is opened with
FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, so torch.save can still rewrite it. For a live job the
checkpoint is first copied to the viewer's own folder; the copy is kept only if the source size and mtime did
not change during the copy (else retry after 20 s), then it is loaded read-only and deleted.

PRIVACY: activations and the decoded sentence come from participant recordings. All outputs go to
~/bci-data/derived/live-view/<job>/ only. Never commit them; never share screenshots of them.

    python tools/live_view/snapshot.py --job p15-49            # snapshot (active job: copy first)
    python tools/live_view/snapshot.py --job p15-54 --model-only
"""

from __future__ import annotations

import os

for _v in ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES"):
    os.environ[_v] = "-1"  # an empty value does not hide the GPU on this ROCm build
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import base64  # noqa: E402
import ctypes  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "src"))
import jobs as J  # noqa: E402
import logparse as LP  # noqa: E402

MAX_COLS = 240
MAX_ROWS = 128
KEEP_SNAPSHOTS = 600


# ---------------------------------------------------------------------------
# low priority, share-all file access (Windows)
# ---------------------------------------------------------------------------


def low_priority() -> None:
    if sys.platform != "win32":
        try:
            os.nice(19)
        except OSError:
            pass
        return
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    h = k32.GetCurrentProcess()
    k32.SetPriorityClass(h, 0x00000040)  # IDLE_PRIORITY_CLASS (below the trainer's BELOW_NORMAL)
    # Not PROCESS_MODE_BACKGROUND_BEGIN: measured 2026-11-28, it trims the working set so hard that one snapshot
    # took 75 s of CPU (page faults) instead of about 15 s.


def open_shared(path: Path):
    """A binary file object opened with share read / write / delete (the writer is never blocked)."""
    if sys.platform != "win32":
        return open(path, "rb")
    import msvcrt
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                wintypes.DWORD, wintypes.HANDLE]
    GENERIC_READ, SHARE_ALL, OPEN_EXISTING, SEQUENTIAL = 0x80000000, 0x7, 3, 0x08000000
    h = k32.CreateFileW(str(path), GENERIC_READ, SHARE_ALL, None, OPEN_EXISTING, SEQUENTIAL, None)
    if h in (None, wintypes.HANDLE(-1).value, -1):
        raise OSError(ctypes.get_last_error(), f"cannot open {path}")
    fd = msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY)
    return os.fdopen(fd, "rb")


def copy_stable(src: Path, dst: Path, tries: int = 4, wait_s: float = 20.0) -> dict:
    """Copy src to dst; keep the copy only if size and mtime of src did not change during the copy."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    last = None
    for attempt in range(tries):
        try:
            s0 = src.stat()
            t0 = time.time()
            with open_shared(src) as fi, open(dst.with_suffix(".part"), "wb") as fo:
                while True:
                    b = fi.read(8 << 20)
                    if not b:
                        break
                    fo.write(b)
                    time.sleep(0.01)  # spread the reads a little
            s1 = src.stat()
            n = dst.with_suffix(".part").stat().st_size
            if s0.st_size == s1.st_size == n and s0.st_mtime_ns == s1.st_mtime_ns:
                os.replace(dst.with_suffix(".part"), dst)
                return {"bytes": n, "seconds": round(time.time() - t0, 2), "attempts": attempt + 1,
                        "mtime": s1.st_mtime}
            last = "changed during copy"
        except OSError as ex:
            last = repr(ex)
        time.sleep(wait_s)
    try:
        dst.with_suffix(".part").unlink()
    except OSError:
        pass
    raise RuntimeError(f"copy failed after {tries} tries: {last}")


def peak_memory_mb() -> float | None:
    if sys.platform != "win32":
        return None
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    psapi = ctypes.WinDLL("psapi")
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), wintypes.DWORD]
    if psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
        return round(pmc.PeakWorkingSetSize / 2**20, 1)
    return None


def save_json(obj, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8")
    for i in range(20):  # the server may be reading the old file (a read blocks a rename on Windows)
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.25)
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# layer diagram from a state_dict
# ---------------------------------------------------------------------------

GRU_DESC = "Recurrent layer (GRU): keeps a memory of the past and updates it at each time step."
LOOKAHEAD_DESC = {
    "day_W": ("Day layers", "One input transform per recording day. It corrects the drift of the signals from day to day."),
    "kern": ("Smoothing", "A fixed causal filter. It smooths each input channel over time (no trained weights)."),
    "la_in": ("Look-ahead input", "Look-ahead branch: projects future bins. At look-ahead 0 it gets no input."),
    "la_out": ("Look-ahead output", "Look-ahead branch: maps the projected future bins to the hidden size."),
    "la_emb": ("Look-ahead embedding", "One vector per look-ahead length."),
    "out": ("Output layer", "Maps each time step to scores for 41 classes: blank, silence and 39 phonemes."),
}


def group_key(name: str) -> str:
    parts = name.split(".")
    if name in ("day_W", "day_b"):
        return "day_W"
    if len(parts) >= 2 and parts[1].isdigit():
        return ".".join(parts[:2])
    if len(parts) >= 3 and parts[2].isdigit():
        return ".".join(parts[:3])
    return parts[0]


def layer_table(sd: dict) -> list[dict]:
    groups: dict[str, dict] = {}
    order: list[str] = []
    for name, t in sd.items():
        if not hasattr(t, "shape"):
            continue
        g = group_key(name)
        if g not in groups:
            groups[g] = {"key": g, "params": 0, "tensors": []}
            order.append(g)
        n = int(t.numel())
        groups[g]["params"] += n
        groups[g]["tensors"].append({"name": name, "shape": list(t.shape), "params": n})
    out = []
    for g in order:
        e = groups[g]
        if g.startswith("grus."):
            i = int(g.split(".")[1])
            e["label"], e["desc"] = f"GRU layer {i + 1}", GRU_DESC
            w = next((x for x in e["tensors"] if x["name"].endswith("weight_ih_l0")), None)
            if w:
                e["io"] = f"{w['shape'][1]} in -> {w['shape'][0] // 3} out"
        elif g in LOOKAHEAD_DESC:
            e["label"], e["desc"] = LOOKAHEAD_DESC[g]
        else:
            e["label"], e["desc"] = g, ""
        if g == "kern":
            e["params_trained"] = 0
        out.append(e)
    # data-flow order for the look-ahead GRU decoder
    rank = {"day_W": 0, "kern": 1}
    if any(g.startswith("grus.") for g in order):
        out.sort(key=lambda e: rank.get(e["key"], 2 if e["key"].startswith("grus.") else
                                        (3 if e["key"].startswith("la_") else 4)))
    return out


def ckpt_meta(ck: dict, path: Path, mtime: float) -> dict:
    st = ck.get("state") if isinstance(ck.get("state"), dict) else {}
    step = st.get("step", ck.get("step"))
    meta = {"file": path.name, "folder": path.parent.name, "mtime": mtime, "step": step,
            "val_per": ck.get("val_per"), "best_per": st.get("best_per"), "which": ck.get("which")}
    return {k: v for k, v in meta.items() if v is not None}


# ---------------------------------------------------------------------------
# activations (look-ahead GRU decoder of M4-13 / E2)
# ---------------------------------------------------------------------------


def pick_sentence(job: dict, ck: dict, live_dir: Path) -> dict | None:
    """The fixed validation sentence of this job (chosen once, then kept, so snapshots compare)."""
    p = live_dir / "sentence.json"
    old = LP.read_json(p)
    if old:
        return old
    import numpy as np
    data_dir = None
    keep = None
    e2cfg = LP.read_json(REPO / "experiments" / "2026-11-23-e2-self-teaching-t15" / "config.json", {}) or {}
    m4cfg = LP.read_json(REPO / "experiments" / "2026-11-15-m4-13-long-train" / "config.json", {}) or {}
    if job["kind"] == "e2":
        data_dir = e2cfg.get("t15_derived")
        keep = (e2cfg.get("sessions") or {}).get("base")
    data_dir = data_dir or m4cfg.get("derived_dir")
    if not data_dir:
        return None
    data_dir = Path(data_dir)
    sessions = ck.get("sessions") or json.loads((data_dir / "sessions.json").read_text(encoding="utf-8"))
    for si, s in enumerate(sessions):
        if keep is not None and si not in keep:
            continue
        f = data_dir / f"{s}.npz"
        if not f.exists():
            continue
        z = np.load(f)
        n = int(z["val_select_n"]) if "val_select_n" in z.files else 0
        for i in range(n):
            if bool(z["val_select_known"][i]):
                rec = {"session_index": si, "session": s, "part": "val_select", "item": i, "data_dir": str(data_dir)}
                save_json(rec, p)
                return rec
    return None


def load_sentence(rec: dict):
    import numpy as np
    d = Path(rec["data_dir"])
    z = np.load(d / f"{rec['session']}.npz")
    i = rec["item"]
    x = z[f"{rec['part']}_X{i}"].astype(np.float32)
    ph = z[f"{rec['part']}_ph{i}"].astype(np.int64)
    text = None
    try:
        texts = json.loads((d / "texts.json").read_text(encoding="utf-8"))
        text = texts[rec["session"]][rec["part"]][i]
    except (OSError, KeyError, IndexError, ValueError):
        pass
    return x, ph, text


def quantise(a, lo: float, hi: float) -> dict:
    """(time x units) -> uint8 grid (rows = units, cols = time), base64. Time is mean-pooled to MAX_COLS;
    units are a fixed even subset (every k-th unit), so the same rows show the same units in every snapshot."""
    import numpy as np
    a = np.asarray(a, np.float32)
    T, U = a.shape
    pool = max(1, int(np.ceil(T / MAX_COLS)))
    Tp = T // pool * pool if T >= pool else T
    a2 = a[:Tp].reshape(-1, pool, U).mean(1) if pool > 1 else a
    stride = max(1, int(np.ceil(U / MAX_ROWS)))
    units = list(range(0, U, stride))
    a3 = a2[:, units].T  # rows = units
    q = np.clip((a3 - lo) / max(1e-9, hi - lo), 0, 1)
    q = (q * 255 + 0.5).astype(np.uint8)
    return {"rows": int(q.shape[0]), "cols": int(q.shape[1]), "lo": lo, "hi": hi, "time_pool": pool,
            "unit_stride": stride, "units_total": U, "data": base64.b64encode(q.tobytes()).decode("ascii")}


def stats(a, sat: float | None = 0.95) -> dict:
    import numpy as np
    a = np.asarray(a, np.float32)
    out = {"mean": float(a.mean()), "std": float(a.std()), "mean_abs": float(np.abs(a).mean()),
           "min": float(a.min()), "max": float(a.max())}
    if sat is not None:
        out["saturated"] = float((np.abs(a) > sat).mean())
    # units that never move on this sentence ("dead"): std over time below 1e-3
    out["flat_units"] = float((a.std(0) < 1e-3).mean())
    return out


def activations(model, cfg, x, ph, si: int, text, vocab) -> dict:
    import numpy as np
    import torch
    import torch.nn.functional as F
    caps: dict = {}
    hooks = []
    for i, g in enumerate(model.grus):
        hooks.append(g.register_forward_hook(lambda m, inp, out, i=i: caps.__setitem__(f"gru{i}", out[0].detach())))
    hooks.append(model.out.register_forward_hook(lambda m, inp, out: caps.__setitem__("out", out.detach())))
    orig = model.features

    def feat(xx, ss):
        z = orig(xx, ss)
        caps["day"] = z.detach()
        return z
    model.features = feat
    X = torch.from_numpy(x)[None]
    with torch.inference_mode():
        logits = model(X, torch.tensor([si]), 0, torch.tensor([x.shape[0]]))
    model.features = orig
    for h in hooks:
        h.remove()
    lp = logits.log_softmax(-1)[0].numpy()
    probs = np.exp(lp)
    # greedy CTC decode
    a = lp.argmax(-1)
    hyp, prev = [], -1
    for t in a:
        if t != prev and t != 0:
            hyp.append(int(t))
        prev = t
    ref = [int(v) for v in ph]
    d = list(range(len(hyp) + 1))
    for i in range(1, len(ref) + 1):
        prev_d, d[0] = d[0], i
        for j in range(1, len(hyp) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev_d + (ref[i - 1] != hyp[j - 1]))
            prev_d, d[j] = d[j], cur
    per = d[-1] / max(1, len(ref))
    xs = x
    lo, hi = float(np.percentile(xs, 1)), float(np.percentile(xs, 99))
    layers = [{"key": "input", "label": "Input: neural features", "unit": "channel",
               "desc": "The recorded signal: 512 features (spike-band power and threshold crossings), 20 ms bins.",
               "map": quantise(xs, lo, hi), "stats": stats(xs, None), "time_ms": 20}]
    layers.append({"key": "day", "label": "After the day layer and smoothing", "unit": "channel",
                   "desc": "The day-specific transform and softsign; values in -1..1.", "map": quantise(caps["day"][0].numpy(), -1, 1),
                   "stats": stats(caps["day"][0].numpy()), "time_ms": 20})
    for i in range(len(model.grus)):
        h = caps[f"gru{i}"][0].numpy()
        layers.append({"key": f"gru{i}", "label": f"GRU layer {i + 1}", "unit": "unit",
                       "desc": "Hidden state of each unit at each step (80 ms). Values in -1..1.",
                       "map": quantise(h, -1, 1), "stats": stats(h), "time_ms": 20 * cfg.stride})
    layers.append({"key": "out", "label": "Output: class probabilities", "unit": "class",
                   "desc": "Probability of each class at each step. Row 1 is 'blank' (no new phoneme).",
                   "map": quantise(probs, 0, 1), "stats": {"blank_share": float((a == 0).mean()),
                                                         "mean_max_prob": float(probs.max(-1).mean())},
                   "row_labels": list(vocab), "time_ms": 20 * cfg.stride})
    return {"layers": layers, "decoded": {"hyp": [vocab[i] for i in hyp], "ref": [vocab[i] for i in ref],
                                          "per": per, "text": text, "frames": int(lp.shape[0]),
                                          "bins": int(x.shape[0])}}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def load_ckpt(path: Path):
    import torch
    try:
        return torch.load(path, map_location="cpu", weights_only=True, mmap=True)
    except Exception:  # noqa: BLE001 - older pickles: our own files, loaded read-only
        return torch.load(path, map_location="cpu", weights_only=False, mmap=True)


def run(job_id: str, model_only: bool = False, force: bool = False) -> dict:
    t_wall, t_cpu = time.time(), time.process_time()
    low_priority()
    import torch
    torch.set_num_threads(1)
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        pass
    jobs = J.discover()
    if job_id not in jobs:
        raise SystemExit(f"unknown job {job_id}")
    job = jobs[job_id]
    live_dir = J.LIVE / job_id
    assert J.LIVE in live_dir.parents and live_dir.name == job_id
    live_dir.mkdir(parents=True, exist_ok=True)
    live = J.is_live(job)
    cks = J.checkpoints(job, live)
    if not cks:
        return {"job": job_id, "result": "no checkpoint"}
    src = cks[0]
    s = src.stat()
    sig = f"{src}|{s.st_size}|{s.st_mtime_ns}"
    idx_path = live_dir / "snapshots" / "index.json"
    idx = LP.read_json(idx_path, {"snapshots": []}) or {"snapshots": []}
    mj = LP.read_json(live_dir / "model.json") or {}
    if model_only and mj.get("sig") == sig and not force:
        return {"job": job_id, "result": "model.json up to date"}
    if not model_only and idx["snapshots"] and idx["snapshots"][-1].get("sig") == sig and not force:
        return {"job": job_id, "result": "same checkpoint as the last snapshot"}
    alive = live
    copy_info = None
    copy_path = live_dir / "ckpt" / "copy.pt"
    if alive:
        copy_info = copy_stable(src, copy_path)
        ck = load_ckpt(copy_path)
    else:
        ck = load_ckpt(src)  # no writer: the job is not live
    sd = ck["model"] if isinstance(ck, dict) and "model" in ck else ck
    meta = ckpt_meta(ck if isinstance(ck, dict) else {}, src, s.st_mtime)
    layers = layer_table(sd)
    model_json = {"job": job_id, "sig": sig, "checkpoint": meta, "layers": layers,
                  "total_params": sum(e["params"] for e in layers),
                  "model_config": ck.get("model_config") if isinstance(ck, dict) else None,
                  "kind": "lookahead_gru" if any(k.startswith("grus.") for k in sd) and "day_W" in sd else "other",
                  "time": time.time()}
    save_json(model_json, live_dir / "model.json")
    result = {"job": job_id, "result": "model.json written", "checkpoint": meta}
    if not model_only:
        if model_json["kind"] != "lookahead_gru" or not model_json["model_config"]:
            result["result"] = "model.json written; activations are not supported for this model type yet"
        else:
            from fidetype.adapters import b2t25 as B
            from fidetype.decoders.lookahead_gru import LookaheadGRUConfig, build_torch_model
            cfg = LookaheadGRUConfig(**model_json["model_config"])
            model = build_torch_model(cfg)
            model.load_state_dict(sd)
            model.eval()
            sent = pick_sentence(job, ck, live_dir)
            if sent is None:
                result["result"] = "no validation sentence found"
            else:
                x, ph, text = load_sentence(sent)
                t_fwd = time.time()
                act = activations(model, cfg, x, ph, sent["session_index"], text, B.VOCAB)
                fwd_s = time.time() - t_fwd
                n = (idx["snapshots"][-1]["n"] + 1) if idx["snapshots"] else 1
                name = f"{n:04d}-step{meta.get('step', 0)}.json"
                snap = {"n": n, "time": time.time(), "checkpoint": meta, "sentence": {k: sent[k] for k in
                        ("session_index", "session", "part", "item")}, **act}
                save_json(snap, live_dir / "snapshots" / name)
                cost = {"wall_s": round(time.time() - t_wall, 2), "cpu_s": round(time.process_time() - t_cpu, 2),
                        "forward_s": round(fwd_s, 3), "peak_mb": peak_memory_mb(), "copy": copy_info}
                entry = {"n": n, "file": name, "time": snap["time"], "step": meta.get("step"),
                         "ckpt": meta.get("file"), "per": act["decoded"]["per"], "sig": sig, "cost": cost,
                         "mean_abs": {L["key"]: L["stats"].get("mean_abs") for L in act["layers"]},
                         "saturated": {L["key"]: L["stats"].get("saturated") for L in act["layers"]}}
                idx["snapshots"].append(entry)
                for old in idx["snapshots"][:-KEEP_SNAPSHOTS]:
                    try:
                        (live_dir / "snapshots" / old["file"]).unlink()
                    except OSError:
                        pass
                idx["snapshots"] = idx["snapshots"][-KEEP_SNAPSHOTS:]
                save_json(idx, idx_path)
                result.update(result="snapshot written", file=name, per=act["decoded"]["per"])
    del ck, sd
    import gc
    gc.collect()
    if copy_path.exists():
        try:
            copy_path.unlink()
        except OSError:
            pass
    result["cost"] = {"wall_s": round(time.time() - t_wall, 2), "cpu_s": round(time.process_time() - t_cpu, 2),
                      "peak_mb": peak_memory_mb(), "copy": copy_info}
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--model-only", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if not LP.safe_id(a.job):
        raise SystemExit("bad job id")
    res = run(a.job, a.model_only, a.force)
    print(json.dumps(res, default=str))


if __name__ == "__main__":
    main()
