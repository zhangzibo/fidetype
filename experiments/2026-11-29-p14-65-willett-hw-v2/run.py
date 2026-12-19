r"""P14-65: willett-hw v2 (tuned R recipe), a Tatoeba LM with the Willett blocklist only, and new guards.

Pre-registration: plan.md (committed before any number of this work). Our own code (Apache-2.0). CPU only.

Stages (each one writes a checkpoint in <bci-data>\derived\p14-65 and skips finished work):
  select          the val-only checkpoint choice over the 10 stored R+ checkpoints of P15-50 (needs torch)
  export          the chosen checkpoint -> willett-hw-v2.weights.npz (local model cache); D1 parity (needs torch)
  lp              v2 log-probs: val / test real, time-shuffled (P14-41 generators), zero; pool real (781);
                  features of 10 extra time-shuffled val draws; D2 (greedy val CER); greedy test CER v2 and v1
  lm              the new LM (P11-11 recipe, Willett block only) with LM0, LMa, LMb, LMc
  gate            the C5 gate of the LM readout (P14-49 fit on S) and its lo (P14-58 rule)
  cal-<g>         fidetype.trust.calibrate of guard g (builtin | lm)
  coh-<g>         the coherence offer gate of guard g (P14-54 tier-1 rule, coherence only) and R-S
  recheck-<g>     recheck_offer_control of guard g with the full gate list (R-OC)
  pool-<g>        the direction gate on the 781 pool sentences (P5-37 P1, P2, C1, C2)
  test-<g>        test decisions of guard g (real, time-shuffled, zero, frame-shuffled, uniform, rev_out)
  score           rules -> results/results.json (aggregates only, no text)
  A / B           the stage chains of process A (built-in guard) and process B (LM guard)

Stop: create the file STOP in the derived folder (exit within 2 s). Resume: run the same command again.

    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments/2026-11-29-p14-65-willett-hw-v2/run.py select export lp
"""
from __future__ import annotations

import os

os.environ["HIP_VISIBLE_DEVICES"] = "-1"  # CPU only: a GPU job runs
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(_v, "2")

import copy  # noqa: E402
import gc  # noqa: E402
import hashlib  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from contextlib import contextmanager, suppress  # noqa: E402
from pathlib import Path  # noqa: E402
from tempfile import NamedTemporaryFile  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
RES = HERE / "results"
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().absolute()
DATA = DATA_ROOT
RAW = DATA / "raw/willett-handwriting/extracted/handwritingBCIData/Datasets"
RAW_ROOT = DATA / "raw/willett-handwriting/extracted/handwritingBCIData"
DER = DATA / "derived"
OWN = DER / "p14-65"
CACHE = DATA / "pretrained"
P1550 = DER / "p15-50/s2/R/runs"  # read only
P1508 = DER / "p15-08/willett"  # read only (splits.json, meta.json)
FORBIDDEN = DER / "p15-49"  # a live GPU job writes there: never opened
MODEL = "willett-hw-v2"
V1_MANIFEST = REPO / "src/fidetype/pretrained/manifests/willett-hw.json"
LM_NAME = "eng_tatoeba_6gram_mkn_noWillett"
LM_FILE = LM_NAME + ".npz"
BASE_LM = CACHE / "text/eng_tatoeba_6gram_mkn.npz"  # the shipped base LM (t15 text file)
BUILD_LMS = REPO / "experiments/2026-11-08-lm-beam/build_lms.py"
P1508_E1 = REPO / "experiments/2026-11-19-p15-08-e1-cross-body"
SALT = "fidetype-p15-08-2026-11-19"
ALPHA, DELTA, SEED = 0.05, 0.1, 0
SEL_SEED, N_NULL = 5454, 300
N_POOL, POOL_LIMIT = 781, 39
MAX4 = 4
LM_BLOCK_MIN_LEN = 15
HD_Q, NULL_Q = 0.03, 0.99
EXTRA_DRAWS = tuple(range(1, 11))
GUARD_FILE = {"builtin": f"{MODEL}.guard.json", "lm": f"{MODEL}.lm.guard.json"}
DEC_NAME = {"builtin": ("fidetype-willett-hw-v2", "2"), "lm": ("fidetype-willett-hw-v2-lm-f", "1")}
TEST_KINDS = ("real", "timeshuf", "zero", "frameshuf", "uniform", "rev_out")
RSS_LIMIT_MB = 7000.0
PROC = "main"

_spec = importlib.util.spec_from_file_location(
    "p1454", REPO / "experiments/2026-11-21-p14-54-willett-order-gate/run.py")
P54 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P54)  # helpers only: decide, Uniform, control_counts, item_rng, summary, mem_mb
P54.OWN, P54.WHICH = OWN, "p65"


# --- infrastructure ------------------------------------------------------------------------------------

def log(msg: str) -> None:
    w, p = P54.mem_mb()
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] ({PROC}; rss {w:.0f} MB, peak {p:.0f} MB) {msg}"
    print(line, flush=True)
    OWN.mkdir(parents=True, exist_ok=True)
    with open(OWN / f"run-{PROC}.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def watcher() -> None:
    last = time.time()
    while True:
        time.sleep(2.0)
        if (OWN / "STOP").exists():
            log("STOP file found: exit 3")
            os._exit(3)
        if P54.mem_mb()[0] > RSS_LIMIT_MB:
            log(f"working set above {RSS_LIMIT_MB:.0f} MB: exit 3")
            os._exit(3)
        if time.time() - last > 600:
            log("heartbeat")
            last = time.time()


def _default(o):
    if hasattr(o, "item"):
        return o.item()
    if hasattr(o, "tolist"):
        return o.tolist()
    return str(o)


def _publish(tmp: Path, dst: Path) -> None:
    """Retry only the rename of a completed file, for at most 7.15 s of backoff."""
    # A generic PermissionError can also mean a permanent permissions problem.
    delays = (0.05, 0.1, 0.2, 0.4, 0.8, 1.6, 2.0, 2.0)
    for attempt, delay in enumerate(delays, 1):
        try:
            os.replace(tmp, dst)
            return
        except OSError as exc:
            if getattr(exc, "winerror", None) not in (5, 32, 33):
                raise
            print(f"[atomic] replace {dst.name}: retry {attempt} in {delay:.2f} s "
                  f"(WinError {exc.winerror})", file=sys.stderr, flush=True)
            time.sleep(delay)
    os.replace(tmp, dst)  # Propagate the final error unchanged.


@contextmanager
def _staged_save(dst: Path, suffix: str):
    """Reserve a distinct sibling for each writer, including during backoff."""
    with NamedTemporaryFile(dir=dst.parent, prefix=dst.name + ".", suffix=suffix, delete=False) as f:
        tmp = Path(f.name)
    try:
        yield tmp
        _publish(tmp, dst)
    except BaseException:
        with suppress(OSError):  # Preserve the original write or replace error.
            tmp.unlink()
        raise


def save_json(obj, p: Path) -> None:
    rp = Path(p).resolve()
    assert OWN.resolve() in rp.parents or RES.resolve() in rp.parents or CACHE.resolve() in rp.parents, p
    rp.parent.mkdir(parents=True, exist_ok=True)
    with _staged_save(rp, ".tmp") as tmp:
        tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=_default) + "\n", encoding="utf-8")


def load_json(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def load_module(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def act(r) -> str:
    return str(getattr(r.action, "value", r.action)).lower()


def item_rng(split: str, i: int, kind: str) -> np.random.Generator:
    """The P14-41 generator per (split, sentence, control), seed 0."""
    return P54.item_rng(split, i, kind)


def extra_rng(d: int, split: str, i: int) -> np.random.Generator:
    h = hashlib.sha256(f"p14-65|ts|{d}|{split}|{i}".encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


def pool_rng(key: str, kind: str) -> np.random.Generator:
    h = hashlib.sha256(f"p14-65|pool|{key}|{kind}".encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


def save_lps(name: str, arrs: list[np.ndarray]) -> None:
    with _staged_save(OWN / f"{name}.npz", ".tmp.npz") as tmp:
        np.savez(tmp, *arrs)


def load_lps(name: str) -> list[np.ndarray]:
    with np.load(OWN / f"{name}.npz") as z:
        return [np.asarray(z[f"arr_{i}"], np.float32) for i in range(len(z.files))]


def items_meta() -> dict:
    return load_json(OWN / "items.json")


def truths(split: str) -> list[str]:
    return [r["truth"] for r in items_meta()[split]]


# --- the v2 model (working manifest; the packaged manifest is written after the run) ---------------------

def work_manifest_path() -> Path:
    return OWN / "work" / f"{MODEL}.json"


def write_work_manifest() -> Path:
    """A local manifest for the run: v1 manifest fields, the v2 weights and the new LM; no trust blocks."""
    exp = load_json(OWN / "export.json")
    doc = load_json(V1_MANIFEST)
    doc = copy.deepcopy(doc)
    doc["name"], doc["version"] = MODEL, "2"
    doc["title"] = "willett-hw v2 (P14-65 working manifest, local only)"
    files = [{"role": "weights", "name": f"{MODEL}.weights.npz", "sha256": exp["weights_sha256"],
              "size": exp["weights_size"], "url": None}]
    lmp = CACHE / "text" / LM_FILE
    if lmp.is_file():
        files.append({"role": "text", "name": LM_FILE, "sha256": load_json(OWN / "lm-report.json")["sha256"],
                      "size": lmp.stat().st_size, "url": None})
    doc["files"] = files
    doc.pop("trust", None)
    doc.pop("trust_note", None)
    lm = doc["readouts"]["lm"]
    lm.pop("trust", None)
    lm["lm_file"] = LM_FILE
    lm.pop("gate", None)
    if (OWN / "gate.json").exists():
        lm["gate"] = load_json(OWN / "gate.json")["gate"]
    p = work_manifest_path()
    save_json(doc, p)
    return p


_MODEL = {}


def model(which: str = "v2"):
    if which not in _MODEL:
        import fidetype.pretrained as ftp

        if which == "v1":
            _MODEL[which] = ftp.load("willett-hw", cache_dir=CACHE)
        else:
            _MODEL[which] = ftp.load(str(write_work_manifest()), cache_dir=CACHE)
    return _MODEL[which]


def the_gate():
    from fidetype.pretrained.lmreadout import gate_from_dict

    return gate_from_dict(load_json(OWN / "gate.json")["gate"])


_RO = {}


def readout(gated: bool = True):
    if gated not in _RO:
        _RO[gated] = model().lm_readout(gate=the_gate() if gated else False)
    return _RO[gated]


def vocab_obj():
    from fidetype.adapters.ctc_logits import vocab_from_list
    from fidetype.pretrained import _xbody

    return vocab_from_list(list(_xbody.VOCAB), blank=0, vocab_type="char",
                           vocab_id=model().manifest.output["vocab_id"])


def val_block(si: int, blocks: list[int], test_b: int) -> int:
    rest = sorted(b for b in set(blocks) if b != test_b)
    return min(rest, key=lambda b: hashlib.sha256("|".join([SALT, "val", str(si), str(b)]).encode()).hexdigest())


# --- select (val only) ------------------------------------------------------------------------------------

def stage_select() -> None:
    import torch

    if (OWN / "select.json").exists():
        log("select: done before, skipped")
        return
    rows = []
    for s in range(5):
        d = P1550 / f"R-ball-s{s}"
        lic = load_json(d / "licence.json")
        curve = {int(r["step"]): float(r["val_cer"]) for r in
                 (json.loads(x) for x in (d / "metrics.jsonl").read_text(encoding="utf-8").splitlines() if x.strip())}
        for ck in ("final", "best"):
            c = torch.load(d / f"{ck}.pt", map_location="cpu", weights_only=False)
            step = int(c["step"])
            rows.append({"run": d.name, "seed": s, "checkpoint": f"{ck}.pt", "step": step,
                         "val_cer_curve": curve.get(step), "val_cer_in_checkpoint": c.get("val_cer"),
                         "research_only": lic.get("research_only"), "arm": lic.get("arm"),
                         "label_shuffle": lic.get("label_shuffle"), "sha256": sha256(d / f"{ck}.pt")})
            del c
    ok = [r for r in rows if r["research_only"] is False and r["arm"] == "R" and not r["label_shuffle"]
          and r["val_cer_curve"] is not None]
    pick = min(ok, key=lambda r: (r["val_cer_curve"], 0 if r["checkpoint"] == "final.pt" else 1, r["seed"]))
    # same weights in best.pt and final.pt of the chosen run? (information)
    d = P1550 / pick["run"]
    a = torch.load(d / "final.pt", map_location="cpu", weights_only=False)["model"]
    b = torch.load(d / "best.pt", map_location="cpu", weights_only=False)["model"]
    same = sorted(a) == sorted(b) and all(torch.equal(a[k], b[k]) for k in a)
    out = {"rule": "lowest stored val CER at the checkpoint step (metrics.jsonl); ties: final.pt, then lower seed; "
                   "clean track only (licence.json research_only false, arm R, no label shuffle)",
           "candidates": rows, "chosen": pick, "chosen_best_equals_final_weights": bool(same),
           "test_numbers_read": False}
    save_json(out, OWN / "select.json")
    save_json({k: v for k, v in out.items()}, RES / "select.json")
    log(f"select: chosen {pick['run']}/{pick['checkpoint']} step {pick['step']} val CER {pick['val_cer_curve']:.4f}; "
        f"best == final weights {same}")


# --- export + D1 ------------------------------------------------------------------------------------------

def stage_export() -> None:
    import torch

    if (OWN / "export.json").exists():
        log("export: done before, skipped")
        return
    sel = load_json(OWN / "select.json")["chosen"]
    src = P1550 / sel["run"] / sel["checkpoint"]
    assert sha256(src) == sel["sha256"]
    tool = load_module("export_weights_p1465", REPO / "tools/pretrained/export_weights.py")
    dst = CACHE / MODEL / f"{MODEL}.weights.npz"
    dst.parent.mkdir(parents=True, exist_ok=True)
    info = tool._pt_to_npz(src, dst)
    rec = {"source": str(src), "checkpoint": sel["checkpoint"], "run": sel["run"], **info,
           "weights_sha256": sha256(dst), "weights_size": dst.stat().st_size}
    save_json(rec, OWN / "export.json")
    log(f"export: {dst.name} sha256 {rec['weights_sha256']} size {rec['weights_size']}")
    # D1: NumPy runtime vs PyTorch CPU (the P15-08 XBody class) on the first 10 val sentences
    sys.path.insert(0, str(P1508_E1))
    import e1  # noqa: E402

    from fidetype.pretrained import readers as R
    from fidetype.pretrained._xbody import VOCAB

    torch.set_num_threads(2)
    cfg = load_json(P1508_E1 / "config.json")
    tr = dict(cfg["trunk"])
    tr["dilations"] = tuple(tr["dilations"])
    sessions = load_json(V1_MANIFEST)["architecture"]["sessions"]
    net = e1.XBody(e1.TrunkCfg(**tr), "willett", len(sessions))
    net.load_state_dict(torch.load(src, map_location="cpu", weights_only=True)["model"])
    net.eval()
    m = model()
    vocab = set(VOCAB[1:])
    diffs, argmax_diff, frames, n = [], 0, 0, 0
    for si, sess in enumerate(sessions):
        if n >= 10:
            break
        items = [it for it in R.read_willett_session(RAW / sess) if it.truth and all(c in vocab for c in it.truth)]
        tb = R.willett_test_block(items)
        vb = val_block(si, [it.extra["block"] for it in items], tb)
        for it in [it for it in items if it.extra["block"] == vb][: 10 - n]:
            lpn = m.log_probs(it.x, sess)
            with torch.no_grad():
                lpt = net(torch.from_numpy(np.asarray(it.x, np.float32))[None], torch.tensor([si]))[0].numpy()
            diffs.append(float(np.abs(lpt - lpn).max()))
            argmax_diff += int((lpt.argmax(1) != lpn.argmax(1)).sum())
            frames += len(lpn)
            n += 1
        del items
    rec["D1"] = {"n": n, "max_abs_logprob_diff": max(diffs), "argmax_frames_differ": argmax_diff, "frames": frames,
                 "pass": bool(max(diffs) <= 1e-3), "torch": torch.__version__}
    save_json(rec, OWN / "export.json")
    save_json({k: v for k, v in rec.items() if k != "source"}, RES / "export.json")
    log(f"export: D1 {rec['D1']}")
    if not rec["D1"]["pass"]:
        raise SystemExit("D1 failed: stop (plan section 1)")


# --- lp ---------------------------------------------------------------------------------------------------

def stage_lp() -> None:
    from fidetype.eval.metrics import edit_distance
    from fidetype.pretrained import readers as R
    from fidetype.pretrained._xbody import BIN_S, VOCAB
    from fidetype.pretrained.lmreadout import posterior_features

    if (OWN / "lp.json").exists():
        log("lp: done before, skipped")
        return
    t0 = time.time()
    m, m1 = model(), model("v1")
    sessions = m.manifest.architecture["sessions"]
    vocab = set(VOCAB[1:])
    meta: dict = {"val": [], "test": [], "pool": [], "test_blocks": {}, "val_blocks": {}}
    L = {k: [] for k in ("val_real", "val_timeshuf", "val_zero", "test_real", "test_timeshuf", "test_zero",
                         "pool_real")}
    extra_feats: list[dict] = []
    v1_ed = []
    for si, sess in enumerate(sessions):
        items = [it for it in R.read_willett_session(RAW / sess) if it.truth and all(c in vocab for c in it.truth)]
        tb = R.willett_test_block(items)
        vb = val_block(si, [it.extra["block"] for it in items], tb)
        meta["test_blocks"][str(si)], meta["val_blocks"][str(si)] = tb, vb
        for it in items:
            b = it.extra["block"]
            split = "test" if b == tb else "val" if b == vb else "pool"
            i = len(meta[split])
            x = np.asarray(it.x)
            L[f"{split}_real"].append(m.log_probs(x, sess).astype(np.float32))
            if split in ("val", "test"):
                L[f"{split}_timeshuf"].append(
                    m.log_probs(x[item_rng(split, i, "timeshuf").permutation(len(x))], sess).astype(np.float32))
                L[f"{split}_zero"].append(m.log_probs(np.zeros_like(x), sess).astype(np.float32))
            if split == "val":
                for d in EXTRA_DRAWS:
                    lp = m.log_probs(x[extra_rng(d, "val", i).permutation(len(x))], sess)
                    extra_feats.append({"d": d, "i": i, **posterior_features(np.asarray(lp, np.float64), BIN_S)})
            if split == "test":
                h1 = m1.text(m1._stream(m1.log_probs(x, sess), it.key))
                v1_ed.append(int(edit_distance(it.truth, h1)))
            meta[split].append({"key": it.key, "session": sess, "truth": it.truth, "T": int(len(x)), "block": int(b),
                                "trial": int(it.extra.get("trial", -1))})
        del items
        gc.collect()
        log(f"lp: session {si + 1}/10 {sess}: val {len(meta['val'])}, test {len(meta['test'])}, "
            f"pool {len(meta['pool'])} ({time.time() - t0:.0f} s)")
    ref = load_json(P1508 / "splits.json")
    meta["split_equal_p15_08"] = bool(meta["test_blocks"] == {k: int(v) for k, v in ref["test_blocks"].items()}
                                      and meta["val_blocks"] == ref["val_blocks"])
    assert len(meta["pool"]) == N_POOL and len(meta["val"]) == 106 and len(meta["test"]) == 80, \
        {k: len(meta[k]) for k in ("val", "test", "pool")}
    for k, v in L.items():
        save_lps(f"lp_{k}", v)
    save_json(meta, OWN / "items.json")
    with open(OWN / "val_ts_extra_features.jsonl", "w", encoding="utf-8") as f:
        for r in extra_feats:
            f.write(json.dumps(r) + "\n")

    def greedy(split: str, lps) -> tuple[list[int], list[int]]:
        ed, ref_n = [], []
        for r, lp in zip(meta[split], lps):
            h = m.text(m._stream(lp, r["key"]))
            ed.append(int(edit_distance(r["truth"], h)))
            ref_n.append(len(r["truth"]))
        return ed, ref_n

    ved, vref = greedy("val", L["val_real"])
    ted, tref = greedy("test", L["test_real"])
    sel = load_json(OWN / "select.json")["chosen"]
    val_cer = sum(ved) / sum(vref)
    rec = {"n": {k: len(meta[k]) for k in ("val", "test", "pool")}, "split_equal_p15_08": meta["split_equal_p15_08"],
           "D2": {"val_cer_numpy": val_cer, "val_cer_stored": sel["val_cer_curve"],
                  "pass": bool(abs(val_cer - sel["val_cer_curve"]) <= 0.002)},
           "test_greedy": {"v2_cer": sum(ted) / sum(tref), "v1_cer": sum(v1_ed) / sum(tref), "chars": sum(tref),
                           "v2_edits": sum(ted), "v1_edits": sum(v1_ed)},
           "seconds": round(time.time() - t0, 1)}
    # paired bootstrap of v1 - v2 over sentences (descriptive)
    e1a, e2a, ra = np.asarray(v1_ed, float), np.asarray(ted, float), np.asarray(tref, float)
    rng = np.random.default_rng(0)
    bs = []
    for _ in range(10000):
        j = rng.integers(0, len(ra), len(ra))
        bs.append((e1a[j].sum() - e2a[j].sum()) / ra[j].sum())
    rec["test_greedy"]["v1_minus_v2"] = float((e1a.sum() - e2a.sum()) / ra.sum())
    rec["test_greedy"]["v1_minus_v2_ci95"] = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    save_json({"val_edits": ved, "test_edits_v2": ted, "test_edits_v1": v1_ed, "test_ref": tref}, OWN / "greedy.json")
    save_json(rec, OWN / "lp.json")
    save_json(rec, RES / "lp.json")
    log(f"lp: {rec}")
    if not rec["D2"]["pass"]:
        raise SystemExit("D2 failed: stop (plan section 1)")


# --- lm -------------------------------------------------------------------------------------------------

def contains_block(s: str, longt: list[str], _idx: dict = {}) -> bool:
    """True if a blocked text (>= 15 chars) is inside ``s``, or ``s`` (>= 15 chars) is inside one (P11-11 rule)."""
    L = LM_BLOCK_MIN_LEN
    key = id(longt)
    if _idx.get("key") != key:
        heads: dict[str, list[str]] = {}
        for t in longt:
            heads.setdefault(t[:L], []).append(t)
        subs = {t[i:j] for t in longt for i in range(len(t)) for j in range(i + L, len(t) + 1)}
        _idx.clear()
        _idx.update(key=key, heads=heads, subs=subs)
    heads, subs = _idx["heads"], _idx["subs"]
    if len(s) >= L and s in subs:
        return True
    for i in range(len(s) - L + 1):
        for t in heads.get(s[i:i + L], ()):
            if s.startswith(t, i):
                return True
    return False


def willett_texts() -> list[str]:
    from scipy.io import loadmat

    from fidetype.adapters import willett_handwriting as W
    from fidetype.streams.vocab import normalize_text

    raw = []
    for p in W.list_session_files(RAW_ROOT):
        d = loadmat(p, variable_names=["intendedText"])
        raw += [W.ascii_to_text(s) for s in W._cellstr(d["intendedText"])]
    raw_n = {normalize_text(t) for t in raw} - {""}
    meta_n = {normalize_text(x["text"]) for x in load_json(P1508 / "meta.json")} - {""}
    return sorted(raw_n | meta_n), len(raw), len(raw_n), len(meta_n - raw_n)  # type: ignore[return-value]


def _save_lm(lm, dst: Path) -> None:
    with _staged_save(dst, ".tmp.npz") as tmp:
        lm.save(tmp)


def build_lm(block: set[str], dst: Path, task: str) -> dict:
    from fidetype.lm.ngram import CharNgramLM, exclude_sentences
    from fidetype.streams import corpus
    from fidetype.streams.vocab import normalize_text

    B = load_module("build_lms_p1465", BUILD_LMS)
    t0 = time.time()
    sents = B.read_tatoeba("eng")
    perm = np.random.default_rng(B.SEED).permutation(len(sents))
    sents = [sents[i] for i in perm]
    kept0 = exclude_sentences(sents, {normalize_text(s) for s in corpus.sentences(2000)})
    n_all = len(sents)
    del sents
    longt = sorted(t for t in block if len(t) >= LM_BLOCK_MIN_LEN)
    kept = [s for s in exclude_sentences(kept0, block) if not (longt and contains_block(s, longt))]
    heldout, train = kept[:B.N_HELDOUT], kept[B.N_HELDOUT:][:B.MAX_TRAIN["eng"]]
    lm = CharNgramLM(order=B.ORDER, smoothing="mkn")
    lm.meta.update(language="eng", source="Tatoeba per-language sentence export (downloads.tatoeba.org)",
                   licence="CC BY 2.0 FR (Tatoeba default; some sentences CC0). Attribution: Tatoeba contributors",
                   downloaded="2026-11-08", seed=B.SEED, n_heldout=len(heldout),
                   blocklist="fidetype corpus.py sentences" + (
                       " + every Willett handwriting sentence (all trials of the 10 sentences.mat files; exact, and "
                       f"containment both ways for texts of >= {LM_BLOCK_MIN_LEN} chars)" if block else ""),
                   task=task)
    lm.train(train, normalize=False)
    _save_lm(lm, dst)
    rep = {"n_tatoeba_unique": n_all, "n_kept_after_corpus_py": len(kept0), "n_block": len(block),
           "n_long_block": len(longt), "n_removed_by_block": len(kept0) - len(kept), "n_train": len(train),
           "n_heldout": len(heldout), "ppl_heldout_2000": lm.perplexity(heldout[:2000], normalize=False),
           "sha256": sha256(dst), "size": dst.stat().st_size, "seconds": round(time.time() - t0, 1)}
    if block:
        rep["LMa_exact_in_lm_text"] = sum(s in block for s in heldout) + sum(s in block for s in train)
        rep["LMb_containment_in_lm_text"] = sum(contains_block(s, longt) for s in heldout) + \
            sum(contains_block(s, longt) for s in train)
    return rep


LMC_NAMES = ("emg2qwerty", "p11-09", "p11-11", "p15-38", "noe2q", "p15-49")
CODE_SUFFIXES = (".py", ".pyc", ".pyd", ".dll")


def lmc_split(opened: list[str], prefixes: list[Path]) -> tuple[list[str], list[str]]:
    """LMc input list. Returns (data_files, name_hits).

    1. The name check runs on ALL opened files (also code and files under the Python prefixes), so a pip-installed
       emg2qwerty or a venv inside bci-data cannot hide a leak. Only our own package code in the repo src/ is not
       name-checked (src/fidetype/adapters/emg2qwerty.py is the reader module, not data).
    2. Under the Python prefixes only the stdlib zip (python3*.zip) and files in a *.dist-info folder are left out.
    3. Code files (.py .pyc .pyd .dll) are left out of the data-file list (they are still name-checked).
    """
    pre = [q.resolve() for q in prefixes]
    src = (REPO / "src").resolve()
    exp = (REPO / "experiments").resolve()
    data_files: list[str] = []
    bad: list[str] = []
    for p in opened:
        try:
            rp = Path(p).resolve()
        except OSError:
            rp = Path(p)
        own_code = src in rp.parents and rp.suffix in CODE_SUFFIXES + (".pth", "")
        if not own_code and any(n in str(rp).lower() or n in p.lower() for n in LMC_NAMES):
            bad.append(str(rp))
        if any(q in rp.parents for q in pre) and (
                (rp.name.lower().startswith("python3") and rp.suffix.lower() == ".zip")
                or any(a.name.lower().endswith(".dist-info") for a in rp.parents)):
            continue
        if (src in rp.parents or exp in rp.parents) and rp.suffix in CODE_SUFFIXES + (".so", ".pth", ""):
            continue
        if rp.suffix in CODE_SUFFIXES:
            continue
        data_files.append(str(rp))
    return data_files, bad


def lmc_self_check() -> None:
    """Small CPU check of lmc_split on made-up paths (no file is opened)."""
    pre = REPO.parent / "_lmc_selfcheck_venv"
    sp = pre / "Lib" / "site-packages"
    data = REPO.parent / "_lmc_selfcheck_data"
    opened = [str(pre / "python312.zip"), str(sp / "numpy-2.0.dist-info" / "direct_url.json"),
              str(sp / "emg2qwerty" / "__init__.py"), str(sp / "emg2qwerty-0.1.dist-info" / "METADATA"),
              str(sp / "pkg" / "table.npz"), str(data / "derived" / "p15-49" / "x.npz"),
              str(data / "corpora" / "a.tsv.bz2"), str(REPO / "src" / "fidetype" / "adapters" / "emg2qwerty.py")]
    files, bad = lmc_split(opened, [pre])
    rs = lambda q: str(Path(q).resolve())  # noqa: E731
    assert files == [rs(sp / "pkg" / "table.npz"), rs(data / "derived" / "p15-49" / "x.npz"),
                     rs(data / "corpora" / "a.tsv.bz2")], files
    assert bad == [rs(sp / "emg2qwerty" / "__init__.py"), rs(sp / "emg2qwerty-0.1.dist-info" / "METADATA"),
                   rs(data / "derived" / "p15-49" / "x.npz")], bad


def stage_lm() -> None:
    if (OWN / "lm-report.json").exists():
        log("lm: done before, skipped")
        return
    lmc_self_check()
    opened: list[str] = []
    on = [True]

    def hook(event, args):
        if on[0] and event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
            opened.append(os.fsdecode(args[0]))

    sys.addaudithook(hook)
    W, n_trials, n_raw_u, n_meta_extra = willett_texts()  # type: ignore[misc]
    rep = build_lm(set(W), OWN / LM_FILE, "P14-65")
    rep.update(willett_trials=n_trials, willett_unique_raw=n_raw_u, willett_meta_not_in_raw=n_meta_extra,
               willett_unique=len(W))
    lm0 = OWN / "lm0_eng_tatoeba_6gram_mkn.npz"
    r0 = build_lm(set(), lm0, "P14-65 LM0 (recipe check)")
    on[0] = False
    a, b = np.load(lm0, allow_pickle=False), np.load(BASE_LM, allow_pickle=False)
    ha, hb = json.loads(str(a["header_json"])), json.loads(str(b["header_json"]))
    keys = sorted((set(a.files) | set(b.files)) - {"header_json"})
    diff = [k for k in keys if k not in a.files or k not in b.files or a[k].shape != b[k].shape
            or not np.array_equal(a[k], b[k])]
    same_hdr = all(ha.get(k) == hb.get(k) for k in ("format", "format_version", "order", "smoothing", "discounts"))
    a.close()
    b.close()
    rep["LM0"] = {"arrays": len(keys), "arrays_different": diff, "header_equal": bool(same_hdr),
                  "base_lm_sha256": sha256(BASE_LM), "lm0_report": r0, "pass": bool(not diff and same_hdr)}
    # LMc: the name check runs on every opened file first (review 2026-12-02); then only the Python stdlib zip and
    # *.dist-info files under sys.prefix / sys.base_prefix are left out of the data-file list (amendment A1, narrowed)
    data_files, bad = lmc_split(sorted(set(opened)), [Path(sys.prefix), Path(sys.base_prefix)])
    allowed = [str((DATA / "corpora/tatoeba").resolve()), str(RAW_ROOT.resolve()), str(P1508.resolve()),
               str(OWN.resolve()), str(BASE_LM.resolve())]
    other = [p for p in data_files if not any(p.startswith(a_) for a_ in allowed)]
    def rel(p: str) -> str:  # DATA may be a junction (C: -> D:): mask both spellings
        return p.replace(str(DATA.resolve()), "<bci-data>").replace(str(DATA), "<bci-data>")

    rep["LMc"] = {"data_files_opened": [rel(p) for p in data_files],
                  "emg2qwerty_related": [rel(p) for p in bad], "outside_allowed": [rel(p) for p in other],
                  "pass": bool(not bad and not other)}
    rep["pass"] = bool(rep["LM0"]["pass"] and rep["LMa_exact_in_lm_text"] == 0 and rep["LMb_containment_in_lm_text"] == 0
                       and rep["LMc"]["pass"])
    if rep["pass"]:
        dst = CACHE / "text" / LM_FILE
        assert not dst.exists() or sha256(dst) == rep["sha256"], "a different LM file of this name exists"
        shutil.copyfile(OWN / LM_FILE, dst)
    save_json(rep, OWN / "lm-report.json")
    save_json(rep, RES / "lm-report.json")
    log(f"lm: pass {rep['pass']}; LM0 {rep['LM0']['pass']} LMa {rep['LMa_exact_in_lm_text']} "
        f"LMb {rep['LMb_containment_in_lm_text']} LMc {rep['LMc']['pass']}; sha {rep['sha256']}")
    if not rep["pass"]:
        raise SystemExit("LM checks failed: no LM readout and no guard (plan section 2)")


# --- gate (C5 + P14-58 lo) ------------------------------------------------------------------------------

def s_positions() -> list[int]:
    from fidetype.trust.dropin import _split

    n_fit, n_pol, _ = _split(106)
    return [int(i) for i in np.random.default_rng(SEED).permutation(106)[: n_fit + n_pol]]


def stage_gate() -> None:
    from fidetype.pretrained._xbody import BIN_S
    from fidetype.pretrained.lmreadout import LOGIT_INPUTS, ScoreGate, posterior_features, quantile_lo

    if (OWN / "gate.json").exists():
        log("gate: done before, skipped")
        return
    S = s_positions()
    real = load_lps("lp_val_real")
    ts = load_lps("lp_val_timeshuf")
    zero = load_lps("lp_val_zero")
    R_ = [np.asarray(real[i], np.float64) for i in S]
    N_ = [np.asarray(ts[i], np.float64) for i in S]
    g0 = ScoreGate.fit("logit", R_, BIN_S, null=N_)
    real_sc = [g0.score(x) for x in R_]
    ext = [json.loads(x) for x in (OWN / "val_ts_extra_features.jsonl").read_text(encoding="utf-8").splitlines() if x]
    Sset = set(S)

    def score_f(f: dict) -> float:
        z = np.array([f[k] for k in LOGIT_INPUTS])
        return float(g0.intercept + np.dot(g0.coef, (z - np.array(g0.mean)) / np.array(g0.scale)))

    null_sc = [g0.score(x) for x in N_] + [score_f(r) for r in ext if r["i"] in Sset]
    assert len(null_sc) == 66 * 11, len(null_sc)
    chk = max(abs(score_f(posterior_features(x, BIN_S)) - g0.score(x)) for x in N_[:5])
    lo, parts = quantile_lo(real_sc, null_sc, q=HD_Q, null_q=NULL_Q)
    g = g0.with_lo(lo)

    def passes_f(f: dict) -> bool:
        return bool(f["n_keys"] >= g.k_min and f["kps"] <= g.r_max and score_f(f) >= lo)

    T, V = 0, 98
    uni_pass = 0
    rng = np.random.default_rng(65)
    for i in S:
        T = real[i].shape[0]
        z = np.full((T, V), -math.log(V)) + 0.05 * rng.standard_normal((T, V))
        uni_pass += g.passes(z - np.log(np.exp(z).sum(1, keepdims=True)))
    out = {"form": "C5 (P14-49): logit over " + ", ".join(LOGIT_INPUTS), "S_n": len(S),
           "S_digest": hashlib.sha256(json.dumps(S).encode()).hexdigest()[:16], "fit_gate_min_rule_lo": g0.lo,
           "lo": lo, "lo_parts": parts, "hd_q": HD_Q, "null_q": NULL_Q, "n_real": len(real_sc), "n_null": len(null_sc),
           "score_copy_check_maxabs": chk, "gate": g.to_dict(),
           "S_descriptive": {"real_gated": sum(not g.passes(x) for x in R_),
                             "timeshuf_d0_pass": sum(g.passes(x) for x in N_),
                             "timeshuf_d1_10_pass": sum(passes_f(r) for r in ext if r["i"] in Sset),
                             "zero_pass": sum(g.passes(np.asarray(zero[i], np.float64)) for i in S),
                             "uniform_pass": int(uni_pass)}}
    save_json(out, OWN / "gate.json")
    save_json(out, RES / "gate.json")
    _MODEL.pop("v2", None)
    log(f"gate: lo {lo:.5f} {parts}; S {out['S_descriptive']}")


# --- guards ---------------------------------------------------------------------------------------------

def guard_path(k: str) -> Path:
    return OWN / GUARD_FILE[k]


def coh_gate(k: str):
    from fidetype.trust.offer_gate import OfferGate

    tau = float(load_json(OWN / f"coh-{k}.json")["tau"])
    return OfferGate("coherence", tau, note="P14-65: P14-54 tier-1 rule (coherence only) on S, v2 guard")


def dir_gate():
    from fidetype.trust.offer_gate import OfferGate

    return OfferGate("lm_beam_direction", 0.0, lm_name=LM_NAME, readout=readout(True),
                     note="P14-65: P5-37 fixed threshold 0 (not fitted), new LM")


def load_guard(k: str, gates: str = "none"):
    import fidetype.trust as ft

    rec = load_json(OWN / f"cal-{k}.json")
    gp = guard_path(k)
    assert sha256(gp) == rec["guard_sha256"], "guard file changed"
    kw = {"decode_fn": readout(True).decode_fn()} if k == "lm" else {}
    g = ft.load(gp, offer_gate=False, **kw)
    if gates == "coh":
        g.set_offer_gate([coh_gate(k)])
    elif gates == "both":
        g.set_offer_gate([coh_gate(k), dir_gate()])
    return g


def stage_cal(k: str) -> None:
    import fidetype.trust as ft
    from fidetype.pretrained import _xbody

    out = OWN / f"cal-{k}.json"
    if out.exists():
        log(f"cal-{k}: done before, skipped")
        return
    t0 = time.time()
    lp_val, nulls = load_lps("lp_val_real"), load_lps("lp_val_timeshuf")
    texts = truths("val")
    assert len(lp_val) == len(texts) == len(nulls) == 106
    name, ver = DEC_NAME[k]
    kw = {"decode_fn": readout(True).decode_fn()} if k == "lm" else {}
    rec: dict = {"guard": k, "alpha": ALPHA, "delta": DELTA, "n_cal": 106, "n_null": 106, "seed": SEED,
                 "decoder_name": name, "decoder_version": ver,
                 "decode": "gated LM readout (C5, new LM), 8-best" if k == "lm" else "builtin:ctc-prefix-beam-16"}
    log(f"cal-{k}: calibrate on 106 val sentences")
    try:
        g = ft.calibrate(lp_val, texts, alpha=ALPHA, delta=DELTA, input_kind="logits", vocab=vocab_obj(), blank=0,
                         input_scale="log_probs", frame_period=_xbody.BIN_S, null_inputs=nulls, decoder_name=name,
                         decoder_version=ver, modality="intracortical", name=f"p14-65-{MODEL}-{k}", seed=SEED,
                         audit_text=False, language="en", **kw)
    except ft.NullControlError as e:
        rec.update(status="refused", reason=str(e)[:2000], controls=[c.to_dict() for c in e.report],
                   seconds=round(time.time() - t0, 1))
        save_json(rec, out)
        log(f"cal-{k}: REFUSED: {e}")
        return
    gp = guard_path(k)
    g.save(gp)
    sh = g.sheet.to_dict()
    rec.update(status="guard", config_id=g.config_id, guard_file=gp.name, guard_sha256=sha256(gp),
               guard_size=gp.stat().st_size, sheet=sh, seconds=round(time.time() - t0, 1))
    save_json(rec, out)
    log(f"cal-{k}: {g.config_id} feasible {sh.get('feasible')} n_ltt {sh.get('n_ltt')} "
        f"controls {[(c['name'], c['n_commit'], c['n'], c['passed']) for c in sh.get('controls', [])]} "
        f"({rec['seconds']} s)")


def stage_coh(k: str) -> None:
    from fidetype.adapters.ctc_logits import to_log_probs

    out = OWN / f"coh-{k}.json"
    if out.exists():
        log(f"coh-{k}: done before, skipped")
        return
    if load_json(OWN / f"cal-{k}.json")["status"] != "guard":
        log(f"coh-{k}: no guard, skipped")
        return
    t0 = time.time()
    g = load_guard(k, "none")
    sh = g.sheet
    lp_val, lp_ts = load_lps("lp_val_real"), load_lps("lp_val_timeshuf")
    S = np.random.default_rng(sh.seed).permutation(sh.n_items)[: sh.n_fit + sh.n_policy]
    real = [P54.decide(g, lp_val[int(i)]) for i in S]
    offers = [r for r in real if r["action"] == "offer"]
    tau = min(r["f"]["coherence"] for r in offers)
    log(f"coh-{k}: S real offers {len(offers)} / {len(S)}; tau {tau:.6g} ({time.time() - t0:.0f} s)")
    rng = np.random.default_rng(SEL_SEED)
    idx = S[rng.integers(0, len(S), size=N_NULL)]
    V, scale = len(g._codec.vocab), g._codec.input_scale
    uni = P54.Uniform(g, "logits")
    could = lambda f: f["coherence"] >= tau  # noqa: E731
    nulls: dict[str, list[dict]] = {"uniform": [], "shuffled": [], "user": []}
    for i in idx:
        T = to_log_probs(lp_val[int(i)], scale).shape[0]
        nulls["uniform"].append(uni(np.full((T, V), -math.log(V)) + 0.05 * rng.standard_normal((T, V)), could))
    log(f"coh-{k}: uniform done ({time.time() - t0:.0f} s)")
    for i in idx:
        lp = to_log_probs(lp_val[int(i)], scale)
        nulls["shuffled"].append(P54.decide(g, lp[rng.permutation(lp.shape[0])], "log_probs"))
    log(f"coh-{k}: frame-shuffled done ({time.time() - t0:.0f} s)")
    nulls["user"] = [P54.decide(g, lp_ts[int(i)]) for i in S]
    oc = P54.control_counts(real, nulls, [("coherence", tau)], float(sh.null_max_commit_rate))
    rec = {"guard": k, "config_id": g.config_id, "S_n": len(S), "S_real_offers": len(offers), "tau": tau,
           "uniform_fast_path": uni.record(),
           "ungated_null_offers": {n: sum(r["action"] == "offer" for r in v if r["decided"]) for n, v in nulls.items()},
           "coherence_min_median_max": {"real_offers": P54.summary(r["f"]["coherence"] for r in offers),
                                        **{n: P54.summary(r["f"]["coherence"] for r in v) for n, v in nulls.items()}},
           "S_rule": oc, "seconds": round(time.time() - t0, 1)}
    save_json(rec, out)
    save_json(rec, RES / f"coh-{k}.json")
    log(f"coh-{k}: R-S passed {oc['passed']} ({rec['seconds']} s)")


def stage_recheck(k: str) -> None:
    import fidetype.trust as ft

    out = OWN / f"recheck-{k}.json"
    if out.exists():
        log(f"recheck-{k}: done before, skipped")
        return
    if not (OWN / f"coh-{k}.json").exists():
        log(f"recheck-{k}: no coherence gate, skipped")
        return
    t0 = time.time()
    g = load_guard(k, "both")
    rc = ft.recheck_offer_control(g, load_lps("lp_val_real"), null_inputs=load_lps("lp_val_timeshuf"))
    rc.update(guard=k, config_id=g.config_id, offer_gate=[x.to_dict() for x in g.offer_gates],
              seconds=round(time.time() - t0, 1))
    save_json(rc, out)
    save_json(rc, RES / f"recheck-{k}-gated.json")
    log(f"recheck-{k}: passed {rc['passed']}: {[(c['name'], c['n_offer'], c['n']) for c in rc['controls']]}, "
        f"real {rc['real']}, commits match sheet {rc['commits_match_sheet']} ({rc['seconds']} s)")


def stage_pool(k: str) -> None:
    from fidetype.trust import offer_gate as og

    out = OWN / f"pool-{k}.jsonl"
    if (OWN / f"pool-{k}.json").exists():
        log(f"pool-{k}: done before, skipped")
        return
    if not (OWN / f"coh-{k}.json").exists():
        log(f"pool-{k}: no coherence gate, skipped")
        return
    t0 = time.time()
    g = load_guard(k, "coh")
    coh, dg, ro = coh_gate(k), dir_gate(), readout(True)
    done = {}
    if out.exists():
        for x in out.read_text(encoding="utf-8").splitlines():
            if x.strip():
                d = json.loads(x)
                done[(d["kind"], d["j"])] = d
    pool = load_lps("lp_pool_real")
    assert len(pool) == N_POOL
    with open(out, "a", encoding="utf-8") as fh:
        for j, lp in enumerate(pool):
            for kind in ("real", "rev_out"):
                if (kind, j) in done:
                    continue
                x = lp if kind == "real" else np.ascontiguousarray(lp[::-1])
                g.set_offer_gate([coh])
                g.collect_offer_features = True
                r = g._decide_quiet(x)
                rec = {"kind": kind, "j": j, "action": act(r), "coh": float(g.last_offer_features["coherence"])}
                g.collect_offer_features = False
                v, d = og.lm_beam_direction(g._last_lp, ro, details=True)
                rec.update(D=float(v), **{a: (float(b) if isinstance(b, float) else b) for a, b in d.items()})
                g.set_offer_gate([coh, dg])
                rec["both_action"] = act(g._decide_quiet(x))
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
                done[(kind, j)] = rec
            if j % 100 == 99:
                log(f"pool-{k}: {j + 1} / {N_POOL} ({time.time() - t0:.0f} s)")
    R_ = [done[("real", j)] for j in range(N_POOL)]
    Q = [done[("rev_out", j)] for j in range(N_POOL)]
    p1 = sum(q["both_action"] == "offer" for q in Q)
    p2 = sum(r["action"] == "offer" and r["both_action"] != "offer" for r in R_)
    c1 = sum(abs(r["D"] + q["D"]) <= 1e-9 and abs(r["coh"] - q["coh"]) <= 1e-9 for r, q in zip(R_, Q))

    def expect(r):
        return ("withhold", "abstain") if (r["action"] == "offer" and r["D"] < 0) else (r["action"],)

    c2 = sum(r["both_action"] in expect(r) for r in R_ + Q)
    res = {"guard": k, "n": N_POOL, "limit": POOL_LIMIT,
           "P1_rev_out_offers_both": p1, "P1_pass": p1 <= POOL_LIMIT,
           "P2_real_offers_removed": p2, "P2_pass": p2 <= POOL_LIMIT,
           "C1_equal": c1, "C1_pass": c1 == N_POOL, "C2_equal": c2, "C2_pass": c2 == 2 * N_POOL,
           "real_offers_coherence_only": sum(r["action"] == "offer" for r in R_),
           "real_offers_both": sum(r["both_action"] == "offer" for r in R_),
           "rev_out_offers_coherence_only": sum(q["action"] == "offer" for q in Q),
           "real_commits": sum(r["action"] == "commit" for r in R_),
           "rev_out_commits": sum(q["action"] == "commit" for q in Q),
           "note": "decoder-seen data (the 781 training sentences): optimistic for P1 and P2 (P5-37)",
           "seconds": round(time.time() - t0, 1)}
    res["pass"] = bool(res["P1_pass"] and res["P2_pass"] and res["C1_pass"] and res["C2_pass"])
    save_json(res, OWN / f"pool-{k}.json")
    save_json(res, RES / f"pool-{k}.json")
    log(f"pool-{k}: {res}")


def test_input(kind: str, i: int, cache: dict) -> np.ndarray:
    lp = cache["real"][i]
    if kind in ("real", "timeshuf", "zero"):
        return cache[kind][i]
    if kind == "rev_out":
        return np.ascontiguousarray(lp[::-1])
    if kind == "frameshuf":
        return lp[item_rng("test", i, "frameshuf").permutation(len(lp))]
    T, V = lp.shape
    z = np.full((T, V), -math.log(V)) + 0.05 * item_rng("test", i, "uniform").standard_normal((T, V))
    return (z - np.log(np.exp(z).sum(1, keepdims=True))).astype(np.float32)


def stage_test(k: str) -> None:
    from fidetype.benchmark.safe_wpm import controls_from_sheet, format_line, guarantee_from_sheet, safe_wpm
    from fidetype.eval.metrics import edit_distance
    from fidetype.utils.binomial import clopper_pearson

    if (OWN / f"test-{k}.json").exists():
        log(f"test-{k}: done before, skipped")
        return
    if not (OWN / f"coh-{k}.json").exists():
        log(f"test-{k}: no coherence gate, skipped")
        return
    t0 = time.time()
    g = load_guard(k, "both")
    coh = coh_gate(k)
    gates_both = list(g.offer_gates)
    cache = {x: load_lps(f"lp_test_{x}") for x in ("real", "timeshuf", "zero")}
    tt = truths("test")
    meta = items_meta()["test"]
    rows, per = {}, []
    rg = readout(True) if k == "lm" else None
    raw = readout(False) if k == "lm" else None
    ro_ed = ro_raw_ed = chars = 0
    readout_rows = {}
    for kind in TEST_KINDS:
        recs = []
        for i in range(len(tt)):
            x = test_input(kind, i, cache)
            g.set_offer_gate([coh])
            a_coh = act(g._decide_quiet(x))
            g.set_offer_gate(gates_both)
            r = g._decide_quiet(x)
            a = act(r)
            top = r.choices[0] if r.choices else ""
            rec = {"kind": kind, "i": i, "action": a, "action_coherence_only": a_coh,
                   "right_commit": bool(a == "commit" and g.is_right(r, tt[i])),
                   "top1_exact": bool(top == tt[i]), "p_top1": float(r.p_top1)}
            if rg is not None and kind in ("real", "timeshuf", "zero", "uniform", "frameshuf"):
                text = rg.text(x)
                rec["readout_gated"] = text == ""
                if kind == "real":
                    ro_ed += edit_distance(tt[i], text)
                    ro_raw_ed += edit_distance(tt[i], raw.text(x))
                    chars += len(tt[i])
            recs.append(rec)
            per.append(rec)
        n = len(recs)
        c = sum(r["action"] == "commit" for r in recs)
        w = sum(r["action"] == "commit" and not r["right_commit"] for r in recs)
        rows[kind] = {"n": n, "commit": c, "wrong_commit": w, "wrong_commit_cp95": clopper_pearson(w, n),
                      "offer": sum(r["action"] == "offer" for r in recs),
                      "withhold": sum(r["action"] in ("withhold", "abstain") for r in recs),
                      "offer_coherence_only": sum(r["action_coherence_only"] == "offer" for r in recs),
                      "removed_by_direction_gate": sum(r["action_coherence_only"] == "offer" and r["action"] != "offer"
                                                       for r in recs),
                      "offer_top1_exact": sum(r["action"] == "offer" and r["top1_exact"] for r in recs)}
        rows[kind]["emit"] = rows[kind]["commit"] + rows[kind]["offer"]
        if rg is not None and kind != "rev_out":
            readout_rows[kind] = {"readout_gated": sum(r["readout_gated"] for r in recs),
                                  "readout_emits": sum(not r["readout_gated"] for r in recs)}
        log(f"test-{k}: {kind}: {rows[kind]} ({time.time() - t0:.0f} s)")
    # offers removed by the full offer-gate list on real input need the ungated action
    g.set_offer_gate([])
    real_ungated = [act(g._decide_quiet(cache["real"][i])) for i in range(len(tt))]
    g.set_offer_gate(gates_both)
    rows["real"]["offer_ungated"] = sum(a == "offer" for a in real_ungated)
    rows["real"]["removed_by_offer_gates"] = sum(a == "offer" and p["action"] != "offer"
                                                 for a, p in zip(real_ungated, [q for q in per if q["kind"] == "real"]))
    with open(OWN / f"test-{k}.jsonl", "w", encoding="utf-8") as f:
        for p in per:
            f.write(json.dumps(p) + "\n")
    # LTT items: right top-1 (descriptive, P14-47)
    sh = g.sheet
    lp_val = load_lps("lp_val_real")
    vt = truths("val")
    order = np.random.default_rng(sh.seed).permutation(sh.n_items)
    ltt = [int(i) for i in order[sh.n_fit + sh.n_policy:]]
    ltt_right = 0
    for i in ltt:
        r = g._decide_quiet(lp_val[i])
        ltt_right += int(bool(r.choices) and r.choices[0] == vt[i])
    real = [p for p in per if p["kind"] == "real"]
    durations = [m_["T"] * 0.01 for m_ in meta]
    blk = safe_wpm([p["action"] == "commit" for p in real], [p["right_commit"] for p in real],
                   [len(t.split()) for t in tt], [len(t) for t in tt], durations,
                   guarantee=guarantee_from_sheet(sh), controls=controls_from_sheet(sh),
                   timing="neural time = 10 ms bins of the sentence window (go cue to sentence end + up to 1 s tail)",
                   B=2000, seed=SEED, metric_version="0.1")
    res = {"guard": k, "config_id": g.config_id, "gates": [x.to_dict() for x in gates_both], "test": rows,
           "ltt": {"n": len(ltt), "right_top1": ltt_right}, "safe_wpm": blk, "safe_wpm_line": format_line(blk),
           "seconds": round(time.time() - t0, 1)}
    if rg is not None:
        res["readout"] = {"per_input": readout_rows, "real_cer_gated": ro_ed / max(1, chars),
                          "real_cer_ungated": ro_raw_ed / max(1, chars), "chars": chars}
    save_json(res, OWN / f"test-{k}.json")
    save_json(res, RES / f"test-{k}.json")
    log(f"test-{k}: done ({res['seconds']} s); safe WPM {format_line(blk)}")


# --- score ----------------------------------------------------------------------------------------------

def stage_score() -> None:
    from fidetype.trust.dropin import ControlResult, _split, offer_control

    res: dict = {"task": "P14-65", "plan": "plan.md (committed before any number)"}
    for f in ("select", "export", "lp", "lm-report", "gate"):
        p = OWN / f"{f}.json"
        res[f.replace("-", "_")] = load_json(p) if p.exists() else None
    if res["export"]:
        res["export"] = {k: v for k, v in res["export"].items() if k != "source"}
    lm_ok = bool(res["lm_report"] and res["lm_report"]["pass"])
    need = next(n for n in range(106, 400) if _split(n)[2] >= 45)
    res["p14_47_val_sentences_needed_for_45_ltt"] = need
    for k in ("builtin", "lm"):
        cal = load_json(OWN / f"cal-{k}.json") if (OWN / f"cal-{k}.json").exists() else None
        if cal is None:
            res[k] = {"ship": False, "why": "not run"}
            continue
        rules: dict = {}
        sh = cal.get("sheet") or {}
        rules["R-cal"] = {"pass": bool(cal["status"] == "guard" and all(c["passed"] for c in sh.get("controls", []))),
                          "value": [(c["name"], c["n_commit"], c["n"], c["passed"]) for c in sh.get("controls", [])]
                          or cal.get("reason")}
        coh = load_json(OWN / f"coh-{k}.json") if (OWN / f"coh-{k}.json").exists() else None
        rc = load_json(OWN / f"recheck-{k}.json") if (OWN / f"recheck-{k}.json").exists() else None
        pool = load_json(OWN / f"pool-{k}.json") if (OWN / f"pool-{k}.json").exists() else None
        te = load_json(OWN / f"test-{k}.json") if (OWN / f"test-{k}.json").exists() else None
        rules["R-S"] = {"pass": bool(coh and coh["S_rule"]["passed"]),
                        "value": coh and [(c["name"], c["n_offer"], c["n"], c["passed"]) for c in coh["S_rule"]["controls"]]}
        rules["R-OC"] = {"pass": bool(rc and rc["passed"] and rc["commits_match_sheet"]),
                         "value": rc and {"controls": [(c["name"], c["n_offer"], c["n"], c["passed"]) for c in rc["controls"]],
                                          "real": rc["real"], "commits_match_sheet": rc["commits_match_sheet"]}}
        rules["R-P1"] = {"pass": bool(pool and pool["P1_pass"]), "value": pool and pool["P1_rev_out_offers_both"]}
        rules["R-P2"] = {"pass": bool(pool and pool["P2_pass"]), "value": pool and pool["P2_real_offers_removed"]}
        rules["R-C"] = {"pass": bool(pool and pool["C1_pass"] and pool["C2_pass"]),
                        "value": pool and {"C1": pool["C1_equal"], "C2": pool["C2_equal"]}}
        if te:
            T = te["test"]
            rules["R-null"] = {"pass": all(T[x]["commit"] <= MAX4 for x in ("timeshuf", "zero", "frameshuf", "uniform")),
                               "value": {x: T[x]["commit"] for x in ("timeshuf", "zero", "frameshuf", "uniform")}}
            fs = T["frameshuf"]
            r6 = offer_control(T["real"]["n"], T["real"]["offer"],
                               [ControlResult("shuffled", "test frame-shuffled", fs["n"], fs["commit"],
                                              int(math.floor(0.05 * fs["n"] + 1e-9)), fs["offer"])], rate=0.05)
            rules["R-off"] = {"pass": bool(all(T[x]["offer"] <= MAX4 for x in ("timeshuf", "zero", "uniform"))
                                           and (T["real"]["removed_by_offer_gates"] <= MAX4 or T["real"]["commit"] > 0)
                                           and r6["passed"]),
                              "value": {**{f"{x}_offers": T[x]["offer"] for x in ("timeshuf", "zero", "uniform")},
                                        "real_removed_by_offer_gates": T["real"]["removed_by_offer_gates"],
                                        "frameshuf_offers": fs["offer"], "frameshuf_p": r6["controls"][0]["p_value"]}}
            if k == "lm":
                ro = te["readout"]["per_input"]
                rules["R-gate"] = {"pass": bool(ro["real"]["readout_gated"] <= MAX4 and
                                                all(ro[x]["readout_emits"] <= MAX4 for x in ("timeshuf", "zero", "uniform"))),
                                   "value": {"real_gated": ro["real"]["readout_gated"],
                                             **{f"{x}_emits": ro[x]["readout_emits"] for x in ("timeshuf", "zero", "uniform")}}}
        else:
            for x in ("R-null", "R-off") + (("R-gate",) if k == "lm" else ()):
                rules[x] = {"pass": False, "value": "not run"}
        ship = all(r["pass"] for r in rules.values()) and lm_ok
        feasible = bool(sh.get("feasible"))
        p1447 = {"feasible": feasible, "n_ltt": sh.get("n_ltt"), "n_ltt_min": sh.get("n_ltt_min"),
                 "ltt_commits": sh.get("ltt_commits"),
                 "test_commits": te and te["test"]["real"]["commit"],
                 "test_wrong_commits": te and te["test"]["real"]["wrong_commit"],
                 "safe_wpm": te and te["safe_wpm"].get("value"), "ltt_right_top1": te and te["ltt"]}
        p1447["met"] = bool(ship and feasible and (p1447["test_commits"] or 0) > 0 and (p1447["safe_wpm"] or 0) > 0)
        res[k] = {"config_id": cal.get("config_id"), "guard_sha256": cal.get("guard_sha256"),
                  "guard_size": cal.get("guard_size"), "tau": coh and coh["tau"], "rules": rules, "ship": bool(ship),
                  "p14_47": p1447, "test": te and te["test"], "readout": te and te.get("readout"),
                  "safe_wpm_line": te and te["safe_wpm_line"], "pool": pool, "recheck_source":
                  f"experiments/2026-11-29-p14-65-willett-hw-v2/results/recheck-{k}-gated.json"}
    save_json(res, RES / "results.json")
    log(f"score: builtin ship {res['builtin'].get('ship')}, lm ship {res['lm'].get('ship')}")


# --- main -----------------------------------------------------------------------------------------------

CHAINS = {"A": ["cal-builtin", "coh-builtin", "recheck-builtin", "pool-builtin", "test-builtin"],
          "B": ["gate", "cal-lm", "coh-lm", "recheck-lm", "pool-lm", "test-lm"]}


def run_stage(s: str) -> None:
    simple = {"select": stage_select, "export": stage_export, "lp": stage_lp, "lm": stage_lm, "gate": stage_gate,
              "score": stage_score}
    if s in simple:
        return simple[s]()
    name, k = s.split("-", 1)
    assert k in ("builtin", "lm"), s
    {"cal": stage_cal, "coh": stage_coh, "recheck": stage_recheck, "pool": stage_pool, "test": stage_test}[name](k)


def main(argv: list[str]) -> int:
    global PROC
    if argv == ["lmc-selfcheck"]:
        lmc_self_check()
        print("lmc self-check: pass")
        return 0
    stages = argv or ["select", "export", "lp"]
    PROC = "-".join(stages)[:40]
    order = [x for s in stages for x in CHAINS.get(s, [s])]
    OWN.mkdir(parents=True, exist_ok=True)
    assert not str(OWN.resolve()).startswith(str(FORBIDDEN.resolve()))
    for p in (OWN / f"DONE-{PROC}", OWN / f"FAILED-{PROC}"):
        p.unlink(missing_ok=True)
    threading.Thread(target=watcher, daemon=True).start()
    from fidetype.utils.power import keep_awake

    try:
        with keep_awake(log):
            log(f"start {order} (pid {os.getpid()})")
            for s in order:
                t0 = time.time()
                run_stage(s)
                gc.collect()
                log(f"stage {s} finished ({time.time() - t0:.0f} s)")
    except SystemExit as e:
        log(f"STOPPED: {e}")
        (OWN / f"FAILED-{PROC}").write_text(str(e), encoding="utf-8")
        return 2
    except Exception:
        log("FAILED\n" + traceback.format_exc())
        (OWN / f"FAILED-{PROC}").write_text(traceback.format_exc(), encoding="utf-8")
        return 1
    (OWN / f"DONE-{PROC}").write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
    log(f"end of {order}; peak {P54.mem_mb()[1]:.0f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
