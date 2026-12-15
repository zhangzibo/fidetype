r"""Pilot E3 (plan.md section 4): select the L3 LLM weight for D-E2Q and D-SB on dev items only. CPU only.

Rule (fixed before the run; README choice 7, pilot.md section 2): for each decoder, take the L1 n-best of every
dev item on its **real** input, rescore it with Qwen2.5-1.5B (``common.llm_rescore``) at each weight of the
P15-05 grid {0.1, 0.25, 0.5, 1, 2}, and pick the weight with the lowest corpus CER of the top text
(``common.select_llm_weight``; ties: the smaller weight). No null condition, no test item.

Dev items: D-E2Q = every prompt of the 16 ``generic_val`` sessions of the P11-01 split; D-SB = every sentence of
the cache split ``val`` (437 sentences, 19 participants). Both sets selected earlier settings of the same
decoders (P11-01 model selection; the full-r1 L1 weight 1.25), and no test item enters.

Stages (each resumes from its own checkpoint file; one JSON line per item, flushed at once):

1. ``nbest <e2q|sb>``: model pass + L1 n-best per item -> ``<out>/<ds>-nbest.jsonl`` (private: texts).
   ``sb`` needs the torch environment.
2. ``llm <e2q|sb>``: Qwen log-prob of every n-best text -> ``<out>/<ds>-llm.jsonl`` (private: texts).
3. ``select <e2q|sb>``: grid CER and the chosen weight -> ``<out>/<ds>-select.json`` (aggregates only, no text).

Run (repo root, CPU masks set; see ``run_pilot.ps1``)::

    .venv\Scripts\python.exe -I experiments/2026-12-13-preprint1-lm-share-audit/pilot/pilot_llm_weight.py nbest e2q
"""

from __future__ import annotations

import argparse
import ctypes
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "adapters"))

import common as C  # noqa: E402

C.cpu_only()

OUT = C.data_root() / "derived/preprint1-pilot"
LANG = {"e2q": "en", "sb": "es"}


def peak_rss_mb() -> float | None:
    """Peak working set of this process (Windows), in MB."""
    try:
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

        c = PMC()
        c.cb = ctypes.sizeof(PMC)
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = wintypes.HANDLE
        f = k.K32GetProcessMemoryInfo
        f.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        if f(k.GetCurrentProcess(), ctypes.byref(c), c.cb):
            return round(c.PeakWorkingSetSize / 2**20, 1)
    except Exception:  # noqa: BLE001 - not Windows
        pass
    return None


def read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:  # a torn last line after a kill: drop it, redo the item
                    break
    return rows


def log(msg: str) -> None:
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}", flush=True)


# ---------------------------------------------------------------------------
# stage 1: n-best
# ---------------------------------------------------------------------------


def items_e2q():
    import e2q as E

    splits = json.loads((C.data_root() / "derived/p11-01-emg-decoder/splits.json").read_text(encoding="utf-8"))
    root = C.data_root() / "raw/emg2qwerty/extracted/emg2qwerty-data-2021-08"
    ad = E.Emg2QwertyAdapter.load(C.data_root() / "pretrained")
    for stem in splits["generic_val"]:
        xs, refs, keys = E.load_items(root, [stem])
        for x, r, k in zip(xs, refs, keys):
            yield ad, f"{stem}|{k}", x, r, None


def items_sb():
    import sb_meg as S

    ad = S.SpanishSyncAdapter.load()
    xs, refs, ctx, keys = S.load_items("val", subject_map=ad.subject_map)
    for x, r, c, k in zip(xs, refs, ctx, keys):
        yield ad, k, x, r, c


LIMIT: int | None = None  # --limit: a dry check on the first N items only (use with --out)


def stage_nbest(ds: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{ds}-nbest.jsonl"
    done = {r["key"] for r in read_jsonl(path)}
    n_new = 0
    ad = None
    t_start = time.perf_counter()
    gen = items_e2q() if ds == "e2q" else items_sb()
    with open(path, "a", encoding="utf-8") as f:
        for ad, key, x, ref, ctx in gen:
            if key in done:
                continue
            if LIMIT is not None and len(done) + n_new >= LIMIT:
                break
            t0 = time.perf_counter()
            lp = ad.log_probs(x, ctx)
            t1 = time.perf_counter()
            nb = ad.nbest(lp, "L1")
            t2 = time.perf_counter()
            ad.cache.clear()  # one item at a time: no memory growth
            f.write(json.dumps({"key": key, "ref": ref, "ctx": ctx, "len": int(x.shape[0]),
                                "nbest": [{"text": d["text"], "score": float(d["score"])} for d in nb],
                                "t_model": round(t1 - t0, 4), "t_l1": round(t2 - t1, 4)}) + "\n")
            f.flush()
            n_new += 1
            if n_new % 50 == 0:
                log(f"nbest {ds}: {len(done) + n_new} items ({time.perf_counter() - t_start:.0f} s)")
    prov = ad.provenance() if ad is not None else {}
    (OUT / f"{ds}-nbest-provenance.json").write_text(json.dumps({"adapter": prov, "peak_rss_mb": peak_rss_mb()},
                                                                indent=1, default=str) + "\n", encoding="utf-8")
    log(f"nbest {ds}: done, {len(done) + n_new} items, peak RSS {peak_rss_mb()} MB")


# ---------------------------------------------------------------------------
# stage 2: LLM scores
# ---------------------------------------------------------------------------


def stage_llm(ds: str) -> None:
    rows = read_jsonl(OUT / f"{ds}-nbest.jsonl")
    path = OUT / f"{ds}-llm.jsonl"
    done = {r["key"] for r in read_jsonl(path)}
    scorer = C.load_qwen(LANG[ds])
    n_new = 0
    t_start = time.perf_counter()
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            if r["key"] in done:
                continue
            texts = [d["text"] for d in r["nbest"]]
            t0 = time.perf_counter()
            lps = scorer.score(texts) if texts else []
            f.write(json.dumps({"key": r["key"], "logp": {t: float(v) for t, v in zip(texts, lps)},
                                "t_llm": round(time.perf_counter() - t0, 4)}) + "\n")
            f.flush()
            n_new += 1
            if n_new % 25 == 0:
                el = time.perf_counter() - t_start
                left = (len(rows) - len(done) - n_new) * el / n_new
                log(f"llm {ds}: {len(done) + n_new}/{len(rows)} items ({el:.0f} s; about {left / 60:.0f} min left)")
    log(f"llm {ds}: done, {len(done) + n_new} items, peak RSS {peak_rss_mb()} MB")


# ---------------------------------------------------------------------------
# stage 3: selection
# ---------------------------------------------------------------------------


class StoredScorer:
    """A SentenceScorer that returns the stored Qwen log-probs (raises on an unseen text)."""

    def __init__(self, table: dict[str, float]) -> None:
        self.table = table

    def score(self, texts):
        return [self.table[t] for t in texts]


def stage_select(ds: str) -> None:
    from fidetype.eval.metrics import cer

    nb = read_jsonl(OUT / f"{ds}-nbest.jsonl")
    llm = {r["key"]: r for r in read_jsonl(OUT / f"{ds}-llm.jsonl")}
    missing = [r["key"] for r in nb if r["key"] not in llm]
    if missing:
        raise SystemExit(f"{len(missing)} items have no LLM scores yet; run the llm stage first")
    table: dict[str, float] = {}
    for r in llm.values():
        table.update(r["logp"])
    nbests = [r["nbest"] for r in nb]
    refs = [r["ref"] for r in nb]
    w, grid = C.select_llm_weight(nbests, refs, StoredScorer(table))
    errs = chars = 0
    for n, ref in zip(nbests, refs):
        hyp = n[0]["text"] if n else ""
        errs += cer(ref, hyp) * max(1, len(ref))
        chars += max(1, len(ref))
    l1 = errs / chars
    t_model = sum(r["t_model"] for r in nb)
    t_l1 = sum(r["t_l1"] for r in nb)
    t_llm = sum(r["t_llm"] for r in llm.values())
    n = len(nb)
    prov = {}
    pp = OUT / f"{ds}-nbest-provenance.json"
    if pp.is_file():
        prov = json.loads(pp.read_text(encoding="utf-8"))
    doc = {
        "dataset": ds, "items": n, "item_source": ("P11-01 generic_val sessions (16), every prompt" if ds == "e2q"
                                                   else "SpanishBCBL cache split val, every sentence"),
        "participants_or_sessions": len({r["ctx"] for r in nb}) if ds == "sb" else 16,
        "rule": "lowest corpus CER of the top text after rescoring the L1 n-best of real dev inputs; "
                "grid = P15-05 {0.1, 0.25, 0.5, 1, 2}; ties: the smaller weight",
        "selected_llm_weight": w, "grid_corpus_cer": grid, "l1_corpus_cer_reference": l1,
        "nbest_len_mean": sum(len(r["nbest"]) for r in nb) / max(1, n),
        "texts_scored": len(table),
        "seconds_per_item": {"model": t_model / n, "l1": t_l1 / n, "llm_real": t_llm / n},
        "cpu_hours_total": (t_model + t_l1 + t_llm) / 3600,
        "nbest_stage": prov,
        "qwen_sha256": C.QWEN_SHA256,
    }
    (OUT / f"{ds}-select.json").write_text(json.dumps(doc, indent=1, default=str) + "\n", encoding="utf-8")
    print(json.dumps(doc, indent=1, default=str))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("stage", choices=["nbest", "llm", "select"])
    p.add_argument("ds", choices=["e2q", "sb"])
    p.add_argument("--out", help="output folder (default <bci-data>/derived/preprint1-pilot)")
    p.add_argument("--limit", type=int, help="dry check: first N items only")
    a = p.parse_args(argv)
    global OUT, LIMIT
    if a.out:
        OUT = Path(a.out)
    LIMIT = a.limit
    {"nbest": stage_nbest, "llm": stage_llm, "select": stage_select}[a.stage](a.ds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
