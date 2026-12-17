r"""Tier harness of the preprint 1 audit: every condition, K null seeds, tiers L0 to L3 (L2 for T12 and T15). CPU only.

This is the dev-item version (pilot E3b: run times, RAM, the spread over seeds). It reads ``generic_val`` (D-E2Q)
and ``val`` (D-SB, D-HW) ``dev`` (D-GE), ``pool`` (D-T12) and ``val_select`` (D-T15) only; the loaders refuse test items. Conditions come from the public tool
(``fidetype.benchmark.no_brain.iter_conditions``), so the signals equal those of ``fidetype audit no-brain``.

Stages (each resumes from its JSON-lines file):

1. ``decode <ds>``: model + L0 text + base n-best (L1, or L2 for T12 and T15) -> ``<ds>-decode.jsonl`` (private: texts). ``sb``: torch environment.
2. ``llm <ds>``: Qwen log-probs of the n-best -> ``<ds>-llm.jsonl`` (private: texts).
3. ``score <ds>``: edit counts ``<ds>-counts.npz`` and the report ``<ds>-report.json`` (aggregates, no text).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for p in ("adapters", "pilot", "harness"):
    sys.path.insert(0, str(HERE.parent / p))

import common as C  # noqa: E402

C.cpu_only()

import stats as S  # noqa: E402
from pilot_llm_weight import log, peak_rss_mb, read_jsonl  # noqa: E402

K = 5  # null seeds of noise and lengthswap
SEEDED = ("noise", "lengthswap")
ONCE = ("real", "zeroed")
LANG = {"e2q": "en", "sb": "es", "hw": "en", "ge": "en", "t12": "en", "t15": "en"}
#: pilot.md section 1. ``None``: not selected yet; the score stage then selects it on the real dev rows.
WEIGHT = {"e2q": 0.1, "sb": 0.25, "hw": 0.1, "ge": 1.0, "t12": 0.5, "t15": None}
PER_CLUSTER = {"e2q": 10, "sb": 3, "ge": 15, "t12": 8, "t15": 3}
#: The tier whose n-best L3 rescores (Lb of prereg.md S11 and S12).
BASE = {"t12": "L2", "t15": "L2"}


def base_of(ds: str) -> str:
    return BASE.get(ds, "L1")


def tiers_of(ds: str) -> tuple[str, ...]:
    return ("L0", "L1", "L2", "L3") if base_of(ds) == "L2" else ("L0", "L1", "L3")


def dev_items(ds: str):
    """``(adapter, xs, refs, contexts or None, clusters)``: the first items of every dev cluster."""
    if ds == "e2q":
        import e2q as E

        splits = json.loads((C.data_root() / E.SPLITS_FILE).read_text(encoding="utf-8"))
        root = C.data_root() / "raw/emg2qwerty/extracted/emg2qwerty-data-2021-08"
        xs, refs, cl = [], [], []
        for stem in splits["generic_val"]:
            x, r, _ = E.load_items(root, [stem], limit_per_session=PER_CLUSTER[ds], splits=splits)
            xs += x
            refs += r
            cl += [stem] * len(x)
        return E.Emg2QwertyAdapter.load(C.data_root() / "pretrained"), xs, refs, None, cl
    if ds == "hw":
        import hw as W

        ad = W.WillettAdapter.load()
        xs, refs, ctx, _ = W.load_items(ad.sessions, "val")
        return ad, xs, refs, ctx, ctx
    if ds == "ge":
        import ge as GE

        ad = GE.GaddyAdapter.load()
        xs, refs, ctx, _ = GE.load_items("dev", PER_CLUSTER[ds])
        return ad, xs, refs, ctx, ctx
    if ds == "t12":
        import t12 as T12

        ad = T12.T12Adapter.load(C.data_root() / "pretrained")
        root = C.data_root() / "raw/b2t24/extracted/competitionData"
        xs, refs, ctx, _ = T12.load_items(root, "pool", limit_per_session=PER_CLUSTER[ds])
        return ad, xs, refs, ctx, ctx
    if ds == "t15":
        import t15 as T15

        ad = T15.T15Adapter.load()
        xs, refs, ctx, _ = T15.load_items(ad.model.manifest.architecture["sessions"], ad.text_files["lexicon"],
                                          "val_select", limit_per_session=PER_CLUSTER[ds])
        return ad, xs, refs, ctx, ctx
    import sb_meg as M

    ad = M.SpanishSyncAdapter.load()
    xs, refs, ctx, _ = M.load_items("val", subject_map=ad.subject_map)
    seen: dict[str, int] = {}
    keep = []
    for i, c in enumerate(ctx):
        if seen.get(c, 0) < PER_CLUSTER[ds]:
            seen[c] = seen.get(c, 0) + 1
            keep.append(i)
    ctx = [ctx[i] for i in keep]
    return ad, [xs[i] for i in keep], [refs[i] for i in keep], ctx, ctx


def jobs(xs, refs, k: int = K):
    """Every ``(condition, seed, item, input)``; single-run conditions use seed 0."""
    from fidetype.benchmark.no_brain import iter_conditions

    for seed in range(k):
        want = (*ONCE, *SEEDED) if seed == 0 else ("real", *SEEDED)
        streams, _ = iter_conditions(xs, refs, seed=seed, conditions=want)
        for c, stream in streams.items():
            if seed and c == "real":
                continue
            for j, x in enumerate(stream):
                yield c, seed, j, x


def stage_decode(ds: str, out: Path) -> None:
    ad, xs, refs, ctx, cl = dev_items(ds)
    meta = {"refs": refs, "clusters": cl, "k": K, "adapter": ad.provenance()}
    mp = out / f"{ds}-items.json"
    text = json.dumps(meta, default=str)
    if mp.is_file() and json.loads(mp.read_text(encoding="utf-8")) != json.loads(text):
        raise SystemExit(f"{mp.name} differs from this run; use a new output folder")
    mp.write_text(text, encoding="utf-8")
    path = out / f"{ds}-decode.jsonl"
    done = {(r["c"], r["seed"], r["item"]) for r in read_jsonl(path)}
    total = len(xs) * (len(ONCE) + K * len(SEEDED))
    with open(path, "a", encoding="utf-8") as f:
        for c, seed, j, x in jobs(xs, refs):
            if (c, seed, j) in done:
                continue
            t0 = time.perf_counter()
            lp = ad.log_probs(x, ctx[j] if ctx is not None else None)
            t1 = time.perf_counter()
            l0 = ad.nbest(lp, "L0")
            t2 = time.perf_counter()
            l1 = ad.nbest(lp, "L1")
            t3 = time.perf_counter()
            row = {"c": c, "seed": seed, "item": j, "L0": C.collapse(l0[0]["text"]) if l0 else "",
                   "t": [round(t1 - t0, 4), round(t2 - t1, 4), round(t3 - t2, 4)]}
            base = l1
            if base_of(ds) == "L2":
                base = ad.nbest(lp, "L2")
                row["L1"] = C.collapse(l1[0]["text"]) if l1 else ""
                row["t"].append(round(time.perf_counter() - t3, 4))
            row["nbest"] = [{"text": d["text"], "score": float(d["score"])} for d in base]
            ad.cache.clear()
            f.write(json.dumps(row) + "\n")
            f.flush()
            done.add((c, seed, j))
            if len(done) % 100 == 0:
                log(f"decode {ds}: {len(done)}/{total}")
    (out / f"{ds}-decode-rss.json").write_text(json.dumps({"peak_rss_mb": peak_rss_mb()}), encoding="utf-8")
    log(f"decode {ds}: done, {len(done)}/{total}, peak RSS {peak_rss_mb()} MB")


def stage_llm(ds: str, out: Path) -> None:
    rows = read_jsonl(out / f"{ds}-decode.jsonl")
    path = out / f"{ds}-llm.jsonl"
    done = {(r["c"], r["seed"], r["item"]) for r in read_jsonl(path)}
    scorer = C.load_qwen(LANG[ds])
    t_start, n_new = time.perf_counter(), 0
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            key = (r["c"], r["seed"], r["item"])
            if key in done:
                continue
            texts = [d["text"] for d in r["nbest"]]
            t0 = time.perf_counter()
            lps = scorer.score(texts) if texts else []
            f.write(json.dumps({"c": key[0], "seed": key[1], "item": key[2], "logp": [float(v) for v in lps],
                                "t": round(time.perf_counter() - t0, 4)}) + "\n")
            f.flush()
            n_new += 1
            if n_new % 50 == 0:
                el = time.perf_counter() - t_start
                log(f"llm {ds}: {len(done) + n_new}/{len(rows)} "
                    f"(about {(len(rows) - len(done) - n_new) * el / n_new / 60:.0f} min left)")
    log(f"llm {ds}: done, peak RSS {peak_rss_mb()} MB")


def l3_text(nbest: list[dict], logp: list[float], weight: float) -> str:
    """The top text of ``common.llm_rescore`` from stored log-probs."""
    class Stored:
        def score(self, texts):
            table = {d["text"]: v for d, v in zip(nbest, logp, strict=True)}
            return [table[t] for t in texts]

    r = C.llm_rescore(nbest, Stored(), weight)
    return C.collapse(r[0]["text"]) if r else ""


def edit_counts(rows: list[dict], llm: list[dict], refs: list[str], weight: float, k: int,
                tiers: tuple[str, ...] = ("L0", "L1", "L3")):
    """``tier -> condition -> (seeds, items)`` edits. Every cell must exist."""
    from fidetype.benchmark.no_brain import _norm
    from fidetype.eval.metrics import edit_distance

    logp = {(r["c"], r["seed"], r["item"]): r["logp"] for r in llm}
    data = {t: {c: np.full((k if c in SEEDED else 1, len(refs)), np.nan) for c in (*ONCE, *SEEDED)} for t in tiers}
    for r in rows:
        key = (r["c"], r["seed"], r["item"])
        nb = r["nbest"]
        top = C.collapse(nb[0]["text"]) if nb else ""
        hyp = {"L0": r["L0"], "L1": r.get("L1", top), "L2": top, "L3": l3_text(nb, logp[key], weight)}
        for t in tiers:
            data[t][r["c"]][r["seed"], r["item"]] = edit_distance(_norm(refs[r["item"]]), _norm(hyp[t]))
    if any(np.isnan(a).any() for d in data.values() for a in d.values()):
        raise SystemExit("missing cells: run the decode and llm stages to the end first")
    return data


def weight_curve(rows: list[dict], llm: list[dict], refs: list[str]) -> dict[float, float]:
    """Corpus CER of L3 on the ``real`` dev rows for every weight of the grid (and 0 = the base tier, for information)."""
    from fidetype.benchmark.no_brain import _norm
    from fidetype.eval.metrics import edit_distance

    logp = {r["item"]: r["logp"] for r in llm if r["c"] == "real"}
    real = [r for r in rows if r["c"] == "real"]
    chars = sum(len(_norm(refs[r["item"]])) for r in real)
    return {w: sum(edit_distance(_norm(refs[r["item"]]), _norm(l3_text(r["nbest"], logp[r["item"]], w)))
                   for r in real) / chars for w in (0.0, *C.LLM_WEIGHT_GRID)}


def stage_score(ds: str, out: Path) -> None:
    from fidetype.benchmark.no_brain import _norm, derangement
    from fidetype.eval.metrics import edit_distance

    meta = json.loads((out / f"{ds}-items.json").read_text(encoding="utf-8"))
    refs, cl, k = [_norm(r) for r in meta["refs"]], meta["clusters"], meta["k"]
    rows, llm = read_jsonl(out / f"{ds}-decode.jsonl"), read_jsonl(out / f"{ds}-llm.jsonl")
    curve = weight_curve(rows, llm, refs)
    weight = WEIGHT[ds]
    if weight is None:  # lowest dev CER; ties: the smaller weight. Weight 0 is not a candidate.
        weight = min(C.LLM_WEIGHT_GRID, key=lambda w: (curve[w], w))
    data = edit_counts(rows, llm, refs, weight, k, tiers_of(ds))
    lb = base_of(ds)
    pairs = (("L3", "L0"), (lb, "L0"), ("L3", lb))
    ref_len = np.array([len(r) for r in refs], dtype=float)
    perm = derangement(refs, 0)
    floor = np.array([edit_distance(refs[j], refs[perm[j]]) for j in range(len(refs))], dtype=float)[None]
    ids = {c: i for i, c in enumerate(dict.fromkeys(cl))}
    np.savez(out / f"{ds}-counts.npz", ref_len=ref_len, floor=floor, cluster=np.array([ids[c] for c in cl]),
             **{f"{t}|{c}": a for t, d in data.items() for c, a in d.items()})
    one = np.ones((1, len(refs)))
    tiers = {}
    for t in tiers_of(ds):
        sh = S.lm_share(data[t], floor, ref_len, one)
        per_seed = [float(S.lm_share({c: a[[s]] if c in SEEDED else a for c, a in data[t].items()}, floor, ref_len,
                                     one)["lm_share"][0]) for s in range(k)]
        tiers[t] = {"real_char_accuracy": float(S.scores(data[t]["real"], ref_len, one)[0]),
                    **{n: float(v[0]) for n, v in sh.items()}, "lm_share_per_seed": per_seed}
    sec = {n: [] for n in ("model", "L0", "L1", *(("L2",) if lb == "L2" else ()))}
    for r in rows:
        for n, v in zip(sec, r["t"]):
            sec[n].append(v)
    by = {}
    for c in (*ONCE, *SEEDED):
        d = [r for r in rows if r["c"] == c]
        by[c] = {"decode": float(np.mean([sum(r["t"]) for r in d])),
                 "llm": float(np.mean([r["t"] for r in llm if r["c"] == c])),
                 "nbest_len": float(np.mean([len(r["nbest"]) for r in d]))}
    doc = {"dataset": ds, "items": len(refs), "clusters": len(ids), "k": k, "item_source": "dev items only", "l3_base": lb,
           "llm_weight": weight, "llm_weight_selected_here": WEIGHT[ds] is None,
           "dev_cer_by_llm_weight": {str(w): v for w, v in curve.items()}, "floor": float(S.scores(floor, ref_len, one)[0]), "tiers": tiers,
           "contrasts": [S.contrast(data, floor, ref_len, cl, a, b, clip=True) for a, b in pairs],
           "contrasts_unclipped": [S.contrast(data, floor, ref_len, cl, a, b, clip=False) for a, b in pairs],
           "seconds_per_decode": {n: float(np.mean(v)) for n, v in sec.items()}, "seconds_by_condition": by,
           "cpu_hours": (sum(map(sum, (r["t"] for r in rows))) + sum(r["t"] for r in llm)) / 3600}
    (out / f"{ds}-report.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(doc, indent=1))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("stage", choices=["decode", "llm", "score"])
    p.add_argument("ds", choices=sorted(LANG))
    p.add_argument("--out", type=Path, default=C.data_root() / "derived/preprint1-e3b")
    a = p.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    {"decode": stage_decode, "llm": stage_llm, "score": stage_score}[a.stage](a.ds, a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
