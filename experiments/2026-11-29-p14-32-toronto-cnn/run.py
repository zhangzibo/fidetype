r"""P14-32: the Toronto sEMG key-press CNN in the pretrained registry, and the rerun of its card metric (CPU only).

The model is the cross-session CNN of ``experiments/2026-11-11-emg-toronto`` (run ``xsession``: trained
on day 1 of all 19 participants, tested on day 2; key accuracy 0.168 on 14,929 day-2 key presses).
Runtime: ``key-cnn`` (NumPy, ``fidetype.pretrained._cnn``); reader:
``fidetype.pretrained.readers.read_toronto_session``.

Stages (in this order; each is safe to rerun):

- ``export``: ``tools/pretrained/export_weights.py toronto-semg-cnn`` (needs torch, CPU) ->
  ``<cache>/toronto-semg-cnn/toronto-semg-cnn.weights.npz``.
- ``patch``: the manifest (status ``available``, runtime ``key-cnn``, the weights entry). ``--apply``
  writes ``src/fidetype/pretrained/manifests/toronto-semg-cnn.json``; without it the patched manifest
  goes to ``results/toronto-semg-cnn.manifest-patched.json`` only.
- ``torch``: the NumPy runtime on the stored training-cache windows against the stored PyTorch logits
  of the run (``preds.npz``): max abs logit difference and argmax agreement.
- ``rerun``: ``load("toronto-semg-cnn").decode_file(<CleanData/P<n>/T2>)`` for the 19 participants
  from the raw RHD files; key accuracy (card 0.168, n 14,929) and the ``provenance`` level of every
  stream. This is the done-when check.

Reads (read only): ``<bci-data>/runs/emg-toronto/xsession``, ``<bci-data>/cache/toronto-semg/v1``,
``<bci-data>/raw/toronto-semg/extracted/CleanData``. Writes: the weights in the local cache,
aggregates in ``results/`` (no per-trial text).

Run (repo root, CPU; a GPU job may run in parallel)::

    set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=1
    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments/2026-11-29-p14-32-toronto-cnn/run.py export
    .venv\Scripts\python.exe -I experiments/2026-11-29-p14-32-toronto-cnn/run.py patch torch rerun [--apply]
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from runpy import run_path as _run_path

for _v in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
    os.environ[_v] = "-1"
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().absolute()
os.environ.setdefault("FIDETYPE_PRETRAINED_DIR", str(DATA_ROOT / "pretrained"))

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))

import fidetype.conformance as C  # noqa: E402
import fidetype.pretrained as ftp  # noqa: E402
from fidetype.adapters import toronto_semg as T  # noqa: E402
from fidetype.pretrained import _cnn  # noqa: E402

_staged = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]

DATA = DATA_ROOT
CACHE = Path(os.environ["FIDETYPE_PRETRAINED_DIR"])
EXP = REPO / "experiments/2026-11-11-emg-toronto"
CFG = json.loads((EXP / "config.json").read_text(encoding="utf-8"))
RUN = Path(CFG["runs"]) / "xsession"
RAW = Path(CFG["raw_root"]) / "CleanData"
OUT = HERE / "results"
MANIFEST = REPO / "src/fidetype/pretrained/manifests/toronto-semg-cnn.json"
PATCHED = OUT / "toronto-semg-cnn.manifest-patched.json"
WEIGHTS = "toronto-semg-cnn.weights.npz"
CARD_ACC = 0.16772724228012592  # experiments/2026-11-11-emg-toronto/results/decoder.json, runs.xsession.acc
CARD_N = 14929


def log(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    OUT.mkdir(exist_ok=True)
    with open(OUT / "run.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def save(name: str, obj: dict) -> None:
    OUT.mkdir(exist_ok=True)
    p = OUT / "results.json"
    allr = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    allr[name] = obj
    with _staged(p) as _tmp:
        _tmp.write_text(json.dumps(allr, indent=1), encoding="utf-8")


def stage_export() -> dict:
    r = subprocess.run([sys.executable, "-I", str(REPO / "tools/pretrained/export_weights.py"), "toronto-semg-cnn",
                        "--out", str(CACHE)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"export failed:\n{r.stdout}\n{r.stderr}")
    res = json.loads(r.stdout)[0]
    log(f"export: {res}")
    return res


def stage_patch(apply: bool) -> dict:
    exp = json.loads((OUT / "results.json").read_text(encoding="utf-8"))["export"]
    f = next(x for x in exp["files"] if x["role"] == "weights")
    doc = json.loads(MANIFEST.read_text(encoding="utf-8"))
    new = copy.deepcopy(doc)
    new.update({
        "version": "1",
        "title": "Forearm sEMG typing (Toronto sEMG): key-press CNN, cross-session",
        "status": "available",
        "runtime": "key-cnn",
        "input": {
            "kind": "forearm surface EMG, one window per key press (oracle key timing from the keylogger)",
            "channels": 16, "sample_rate_hz": 1000.0, "raw_sample_rate_hz": 2000.0,
            "features": ("high-pass 20 Hz, notch 60 Hz, low-pass 450 Hz (zero phase), decimate to 1 kHz; each "
                         "channel divided by its median std over the session's recordings; window -0.35 .. +0.35 s "
                         "around the aligned key time (float16 grid); the model reads the centre 0.5 s"),
            "file_format": "toronto-semg-rhd",
            "file_note": "one session folder CleanData/P<n>/T<m> (Data/*.rhd, Keylogs.txt, LAG_TIMINGS.csv) or one .rhd file in it",
        },
        "output": {"vocab_type": "key", "vocab_id": T.KEY_VOCAB_ID, "frame": "one frame per key press",
                   "latency_s": None},
        "architecture": {"channels": [16, 64, 96, 128, 128], "kernels": [7, 5, 5, 3], "stride": 2,
                         "pool": "mean + max over time", "classes": 27, "crop_s": 0.5, "window_s": [-0.35, 0.35],
                         "code": "experiments/2026-11-11-emg-toronto/train.py ConvNet (training); "
                                 "fidetype.pretrained._cnn (this runtime, NumPy)"},
        "files": [{"role": "weights", "name": WEIGHTS, "sha256": f["sha256"], "size": f["size"], "url": None}],
        "training": {"data": "Toronto sEMG typing (Achituve et al. 2025), day 1 (T1) of all 19 participants",
                     "doi": "10.5683/SP3/KV65VI",
                     "split": "xsession: train T1 (val = 10 % of the T1 files by hash); test = all T2 key presses",
                     "run": "runs/emg-toronto/xsession (experiments/2026-11-11-emg-toronto), best validation epoch",
                     "checkpoint_sha256": exp.get("checkpoint_sha256")},
        "metrics": [{"name": "key accuracy (27 classes, oracle key timing)", "split": "day 2 (T2), 19 participants, "
                     "14,929 key presses", "value": 0.168, "source": "experiments/2026-11-11-emg-toronto/results.md"},
                    {"name": "letter accuracy", "split": "same, letters only", "value": 0.249,
                     "source": "experiments/2026-11-11-emg-toronto/results.md"}],
        "limits": [
            "Weak decoder: about one key in six is right on a new day (space only 0.010). Use it with an LM and the trust layer, not alone.",
            "Oracle key timing: the key times come from the keylogger, so it is not a real-time decoder.",
            "Isolated, metronome-paced key presses (5 spaces, then 10 presses of one letter per recording), not free typing.",
            "Not causal: the filters are zero phase over the whole recording, and the window ends 0.25 s after the press.",
            "The 19 participants of the dataset only; a new person or electrode position needs new training.",
        ],
        "trust": None,
        "trust_note": ("No packaged guard: the Toronto experiment calibrated its guards on composed sentences "
                       "(not on recordings). Calibrate your own with fidetype.trust.calibrate."),
        "hosting": {"host": None, "release": None,
                    "notes": "no download URL; release of these weights is not decided yet"},
    })
    new["licence"] = {**doc["licence"], "weights_status": (
        "not released; CC BY 4.0 proposed (keeps the dataset attribution); not in the release decision of "
        "2026-11-22 yet (docs/weights-licence-audit.md)")}
    new.pop("status_note", None)
    ftp.manifest.parse_manifest(new, "toronto-semg-cnn (patched)")
    OUT.mkdir(exist_ok=True)
    with _staged(PATCHED) as _tmp:
        _tmp.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if apply:
        with _staged(MANIFEST) as _tmp:
            _tmp.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"patch: written to {PATCHED.name}{' and the packaged manifest' if apply else ''}")
    return {"applied": apply, "sha256": f["sha256"], "size": f["size"]}


def load_model():
    p = MANIFEST if json.loads(MANIFEST.read_text(encoding="utf-8")).get("status") == "available" else PATCHED
    return ftp.load(str(p))


def stage_torch() -> dict:
    m = load_model()
    cache = Path(CFG["cache"])
    z = np.load(cache / "windows.npz", allow_pickle=False)
    pr = np.load(RUN / "preds.npz", allow_pickle=False)
    idx = pr["idx"]
    X = z["X"]
    diff = 0.0
    agree = 0
    for a in range(0, len(idx), 512):
        ii = idx[a:a + 512]
        lg = m.logits(X[ii].astype(np.float32))
        ref = pr["logits"][a:a + 512]
        diff = max(diff, float(np.abs(_cnn.log_softmax(lg) - _cnn.log_softmax(ref)).max()))  # logits or log-probs
        agree += int((lg.argmax(1) == ref.argmax(1)).sum())
    out = {"n": int(len(idx)), "max_abs_logprob_diff": diff, "argmax_equal": agree,
           "acc_numpy": float((np.concatenate([m.logits(X[idx[a:a + 512]].astype(np.float32)).argmax(1)
                                               for a in range(0, len(idx), 512)]) == z["label"][idx]).mean())}
    log(f"torch: {out}")
    return out


def stage_rerun() -> dict:
    m = load_model()
    t0 = time.time()
    n = right = prov = streams = 0
    by_p: dict[str, float] = {}
    for pdir in sorted(RAW.glob("P*"), key=lambda q: int(q.name[1:])):
        s = pdir / "T2"
        if not s.is_dir():
            continue
        pn = pr = 0
        for it, st in m.decode_file(s, with_items=True):
            pred = m.text(st)
            pr += sum(a == b for a, b in zip(pred, it.truth))
            pn += len(it.truth)
            prov += C.check(st).passes("provenance")
            streams += 1
        n, right = n + pn, right + pr
        by_p[pdir.name] = pr / max(pn, 1)
        log(f"rerun: {pdir.name} acc {by_p[pdir.name]:.4f} ({pn} keys, {time.time() - t0:.0f} s)")
    out = {"n": n, "acc": right / max(n, 1), "card_acc": CARD_ACC, "card_n": CARD_N,
           "abs_diff": abs(right / max(n, 1) - CARD_ACC), "streams": streams, "provenance_pass": prov,
           "acc_by_participant": by_p, "seconds": round(time.time() - t0, 1)}
    out["pass"] = out["n"] == CARD_N and out["abs_diff"] <= 0.002 and prov == streams
    log(f"rerun: {out}")
    return out


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    apply = "--apply" in sys.argv
    stages = {"export": stage_export, "patch": lambda: stage_patch(apply), "torch": stage_torch, "rerun": stage_rerun}
    for st in args or list(stages):
        save(st, stages[st]())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
