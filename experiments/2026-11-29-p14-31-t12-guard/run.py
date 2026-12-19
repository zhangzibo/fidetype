r"""P14-31: package the committed T12 guard for ``load("t12-v2").guard()`` and check its decisions (CPU only).

The committed T12 guard is the P14-03 guard at alpha 0.05 (``tcfg-ca5af419ca3738f1``; packaged
unchanged as ``src/fidetype/pretrained/guards/t12-v2.guard.json``). It was calibrated with the
word decoder of the B2T '25 route plus a Tatoeba word trigram LM (``char6 + 2.0 * word3``). This
script makes the pickle-free LM file, writes the manifest trust block, and compares the guard
decisions with the stored P14-03 decisions on the 400 held-out test trials.

Stages (run in this order; each one is safe to rerun):

- ``export``: ``tools/pretrained/export_word3.py`` -> ``<cache>/text/eng_tatoeba_word3_kn.npz``
  (exact score equality with the pickle is checked there).
- ``patch``: write the manifest trust block (``--apply`` writes
  ``src/fidetype/pretrained/manifests/t12-v2.json``; without it, the patched manifest goes to
  ``results/t12-v2.manifest-patched.json`` only).
- ``decide-a``: guard of the patched manifest on the stored P14-03 input (the PyTorch log-probs of
  ``logprobs.npz``): decisions must equal P14-03 400 / 400.
- ``decide-b``: end to end: ``decode_file`` of the 10 test ``.mat`` files with the NumPy runtime,
  then ``m.decide(stream)``. This is the done-when check.

Reads (read only): the T12 pickle LM ``<bci-data>/lm``, ``<bci-data>/derived/2026-11-13-confirmatory-t12-v2``
(log-probs, texts), ``<bci-data>/derived/p14-03-replay-validation/decisions-t12-a0.05.json``,
``<bci-data>/raw/b2t24/extracted/competitionData`` and the local weights cache. Writes: the LM file
in the cache, per-trial records in ``<bci-data>/derived/p14-31-t12-guard`` only, aggregates in
``results/``. Memory: about 3 GB at the export stage (the pickle), about 1.5 GB later.

Run (repo root, CPU; a GPU job may run in parallel)::

    set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=1
    .venv\Scripts\python.exe -I experiments/2026-11-29-p14-31-t12-guard/run.py export patch decide-a decide-b [--apply]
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

import fidetype.pretrained as ftp  # noqa: E402
from fidetype.adapters import b2t25 as B  # noqa: E402

_staged = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]

DATA = DATA_ROOT
CACHE = Path(os.environ["FIDETYPE_PRETRAINED_DIR"])
T12 = REPO / "experiments/2026-11-13-confirmatory-t12-v2"
P1403 = DATA / "derived/p14-03-replay-validation/decisions-t12-a0.05.json"
B2T24 = DATA / "raw/b2t24/extracted/competitionData"
OWN = DATA / "derived/p14-31-t12-guard"
OUT = HERE / "results"
MANIFEST = REPO / "src/fidetype/pretrained/manifests/t12-v2.json"
PATCHED = OUT / "t12-v2.manifest-patched.json"
WORD3 = "eng_tatoeba_word3_kn.npz"
CONFIG_ID = "tcfg-ca5af419ca3738f1"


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
    r = subprocess.run([sys.executable, "-I", str(REPO / "tools/pretrained/export_word3.py"), "--out", str(CACHE)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"export failed:\n{r.stdout}\n{r.stderr}")
    res = json.loads(r.stdout)
    for k in ("source", "out"):  # no machine paths in the committed record
        p = Path(res[k])
        for root, tag in ((CACHE, "<pretrained-cache>"), (DATA, "<bci-data>")):
            if p.is_relative_to(root):
                res[k] = f"{tag}/{p.relative_to(root).as_posix()}"
                break
    log(f"export: {res['name']} {res['size']} bytes sha256 {res['sha256']}; {res['n_checked']} sentences, "
        f"{res['n_score_mismatch']} score mismatches")
    return res


def t15_text_entries() -> tuple[list[dict], dict]:
    t15 = json.loads((REPO / "src/fidetype/pretrained/manifests/t15-m4-13.json").read_text(encoding="utf-8"))
    return [f for f in t15["files"] if f["role"] == "text"], t15


def stage_patch(apply: bool) -> dict:
    exp = json.loads((OUT / "results.json").read_text(encoding="utf-8"))["export"]
    doc = json.loads(MANIFEST.read_text(encoding="utf-8"))
    new = copy.deepcopy(doc)
    texts, t15 = t15_text_entries()
    new["files"] = [f for f in doc["files"] if f["role"] != "text"] + texts + [
        {"role": "text", "name": WORD3, "sha256": exp["sha256"], "size": exp["size"], "url": None}]
    lic = new["licence"]
    lic["text_files"] = {**t15["licence"]["text_files"], WORD3: (
        "CC-BY-2.0-FR (word trigram Kneser-Ney LM of Tatoeba English sentences; attribution: Sentences from "
        "Tatoeba (https://tatoeba.org), by the Tatoeba contributors, CC BY 2.0 FR)")}
    ds = copy.deepcopy(t15["trust"]["decoder_settings"])
    ds["word_lm"] = {"beta": 2.0}
    new["trust"] = {
        "config": "guards/t12-v2.guard.json",
        "config_source": "experiments/2026-11-16-p14-03-replay-validation/results/guard-t12-a0.05.json",
        "config_id": CONFIG_ID,
        "alpha": 0.05,
        "delta": 0.1,
        "input": "the log_probs (T, 41) of a decode() stream: guard.decide(stream.log_probs)",
        "decode": "phoneme-words-v1+word3",
        "text_files": {**t15["trust"]["text_files"], "word_lm": WORD3},
        "decoder_settings": ds,
        "calibration": ("Calibration run (config tcfg-ca5af419ca3738f1): trust pool of the 14 fit_a + calibration sessions (480 trials); held out: the 10 "
                        "later test sessions (400 trials): 25 commits, 15 wrong, wrong-commit rate 0.0375 (CP95 "
                        "[0.0211, 0.0611]: the upper bound is above alpha; by-session drift)"),
        "check": "experiments/2026-11-29-p14-31-t12-guard (decisions equal to the calibration run on the 400 test trials)",
    }
    new.pop("trust_note", None)
    lim = [x for x in new.get("limits", []) if "trust" not in x.lower()]
    lim.append("The guard was calibrated on earlier sessions and tested on 10 later ones: wrong-commit rate 0.0375 "
               "(25 commits, 15 wrong, of 400); its 95 % upper bound 0.061 is above alpha 0.05, because the data drift "
               "between days. Recalibrate per session for a stronger bound.")
    new["limits"] = lim
    ftp.manifest.parse_manifest(new, "t12-v2 (patched)")
    OUT.mkdir(exist_ok=True)
    with _staged(PATCHED) as _tmp:
        _tmp.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if apply:
        with _staged(MANIFEST) as _tmp:
            _tmp.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"patch: trust block written to {PATCHED.name}{' and the packaged manifest' if apply else ''}")
    return {"applied": apply, "word3_sha256": exp["sha256"]}


def load_patched():
    p = MANIFEST if json.loads(MANIFEST.read_text(encoding="utf-8")).get("trust") else PATCHED
    return ftp.load(str(p))


def test_items() -> list[tuple[str, int]]:
    prep = json.loads((T12 / "results/prep.json").read_text(encoding="utf-8"))
    cfg = json.loads((T12 / "config.json").read_text(encoding="utf-8"))
    texts = json.loads((Path(cfg["derived_dir"]) / "texts.json").read_text(encoding="utf-8"))
    return [(r["session"], i) for r in prep["sessions"] if r["role"] == "test"
            for i in range(len(texts[r["session"]]["pool"]))]


def compare(name: str, results: list, items: list[tuple[str, int]]) -> dict:
    ref = json.loads(P1403.read_text(encoding="utf-8"))
    assert len(ref) == len(items) == len(results), (len(ref), len(items), len(results))
    same_action = sum(r.action == d["action"] for r, d in zip(results, ref))
    same_raw = sum(r.raw_action == d["raw"] for r, d in zip(results, ref))
    same_text = sum((r.text or "") == (d["text"] or "") for r, d in zip(results, ref))
    commits = sum(r.action == "commit" for r in results)
    wrong = sum(r.action == "commit" and (r.text or "") != d["truth"] for r, d in zip(results, ref))
    maxdp = max(abs(float(r.p_top1) - float(d["p_top1"])) for r, d in zip(results, ref))
    OWN.mkdir(parents=True, exist_ok=True)
    with _staged(OWN / f"decisions-{name}.json") as _tmp:
        _tmp.write_text(json.dumps(
            [{"session": s, "i": i, "action": r.action, "raw": r.raw_action, "text": r.text, "p_top1": r.p_top1,
              "p14_03_action": d["action"], "p14_03_text": d["text"]} for (s, i), r, d in zip(items, results, ref)],
            indent=0), encoding="utf-8")
    out = {"n": len(results), "actions_equal": same_action, "raw_actions_equal": same_raw, "texts_equal": same_text,
           "commits": commits, "wrong_commits": wrong, "p14_03_commits": sum(d["action"] == "commit" for d in ref),
           "max_abs_p_top1_diff": maxdp, "pass": same_action == same_raw == same_text == len(ref)}
    log(f"{name}: {out}")
    return out


def stage_decide_a() -> dict:
    cfg = json.loads((T12 / "config.json").read_text(encoding="utf-8"))
    z = np.load(Path(cfg["derived_dir"]) / "logprobs.npz")
    m = load_patched()
    g = m.guard()
    assert g.config_id == CONFIG_ID, g.config_id
    items = test_items()
    t0 = time.time()
    res = [g.decide(z[f"{s}|pool|{i}"].astype(np.float32), utterance_id=f"t12-{k}") for k, (s, i) in enumerate(items)]
    out = compare("decide-a", res, items)
    out.update(config_id=g.config_id, input="stored PyTorch log-probs (logprobs.npz)", seconds=round(time.time() - t0, 1))
    return out


def stage_decide_b() -> dict:
    m = load_patched()
    g = m.guard()
    assert g.config_id == CONFIG_ID, g.config_id
    items = test_items()
    t0 = time.time()
    res = []
    for s in dict.fromkeys(s for s, _ in items):
        idx = [i for ss, i in items if ss == s]
        streams = m.decode_file(B2T24 / "test" / f"{s}.mat")
        for i in idx:
            res.append(m.decide(streams[i], guard=g, utterance_id=f"{s}-{i}"))
        log(f"decide-b: {s} done ({len(res)} trials, {time.time() - t0:.0f} s)")
    out = compare("decide-b", res, items)
    out.update(config_id=g.config_id, input="load('t12-v2').decode_file(test .mat), NumPy runtime",
               seconds=round(time.time() - t0, 1))
    return out


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    apply = "--apply" in sys.argv
    stages = {"export": stage_export, "patch": lambda: stage_patch(apply), "decide-a": stage_decide_a,
              "decide-b": stage_decide_b}
    for st in args or list(stages):
        save(st, stages[st]())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
