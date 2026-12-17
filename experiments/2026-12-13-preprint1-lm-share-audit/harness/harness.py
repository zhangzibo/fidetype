r"""Tier harness of the preprint 1 audit: every condition, K null seeds, tiers L0 to L3 (L2 for T12 and T15). CPU only.

``--part dev`` (default; pilot E3b: run times, RAM, the spread over seeds) reads ``generic_val`` (D-E2Q)
and ``val`` (D-SB, D-HW) ``dev`` (D-GE), ``pool`` (D-T12) and ``val_select`` (D-T15) only; the loaders refuse test items.
``--part audit`` reads the audit items. It starts only when ``freeze.json`` matches prereg.md and the code
(:func:`check_freeze`), and it adds the conditions ``phase``, ``shuffled`` and ``contextswap``. Conditions come from the public tool
(``fidetype.benchmark.no_brain.iter_conditions``), so the signals equal those of ``fidetype audit no-brain``.

Stages (each resumes from its JSON-lines file):

1. ``decode <ds>``: model + L0 text + base n-best (L1, or L2 for T12 and T15) -> ``<ds>-decode.jsonl`` (private: texts). ``sb``: torch environment.
2. ``llm <ds>``: Qwen log-probs of the n-best -> ``<ds>-llm.jsonl`` (private: texts).
3. ``score <ds>``: edit counts ``<ds>-counts.npz`` and the report ``<ds>-report.json`` (aggregates, no text). The
   audit needs ``<ds>-overlap.npz`` first (``overlap.py``): it names the primary items.
4. ``family all``: H1, H2 and the sensitivities over the reports -> ``family.json``.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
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
EXTRA = ("phase", "shuffled", "contextswap")  # audit only, seed 0
FLOOR_SEEDS = 50  # the floor is the mean over this many derangements
FAMILY = ("t15", "t12", "hw", "ge", "e2q", "sb")
#: CPU hours estimated from the dev runs; the cap of a dataset is twice this (prereg.md section 10).
EST_H = {"hw": 1.0, "e2q": 3.2, "ge": 3.6, "t12": 6.2, "t15": 8.1, "sb": 17.0}
TOTAL_CAP_H = 50.0
MIN_FREE_GIB = 2.0
PAUSE_EXIT = 75  # exit code of the memory stop: the run script pauses and does not write DONE
LANG = {"e2q": "en", "sb": "es", "hw": "en", "ge": "en", "t12": "en", "t15": "en"}
#: pilot.md section 1. ``None``: not selected yet; the score stage then selects it on the real dev rows.
WEIGHT = {"e2q": 0.1, "sb": 0.25, "hw": 0.1, "ge": 1.0, "t12": 0.5, "t15": 2.0}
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


def audit_items(ds: str):
    """As :func:`dev_items`, for the audit set of prereg.md section 3a. Call :func:`check_freeze` first."""
    if ds == "e2q":
        import e2q as E

        splits = json.loads((C.data_root() / E.SPLITS_FILE).read_text(encoding="utf-8"))
        root = C.data_root() / "raw/emg2qwerty/extracted/emg2qwerty-data-2021-08"

        def prompts():
            for stem in splits["generic_test"]:
                x, r, _ = E.load_items(root, [stem], splits=splits, allow_test=True)
                yield from ((a, b, stem) for a, b in zip(x, r))

        keep = draw_prompts(sum(1 for _ in prompts()))  # two passes: the whole set does not fit in memory
        rows = [p for i, p in enumerate(prompts()) if i in keep]
        return (E.Emg2QwertyAdapter.load(C.data_root() / "pretrained"), [p[0] for p in rows], [p[1] for p in rows],
                None, [p[2] for p in rows])
    if ds == "hw":
        import hw as W

        ad = W.WillettAdapter.load()
        xs, refs, ctx, _ = W.load_items(ad.sessions, "test", allow_test=True)
    elif ds == "ge":
        import ge as GE

        ad = GE.GaddyAdapter.load()
        xs, refs, ctx, _ = GE.load_items("test", allow_test=True)
    elif ds == "t12":
        import t12 as T12

        ad = T12.T12Adapter.load(C.data_root() / "pretrained")
        xs, refs, ctx, _ = T12.load_items(C.data_root() / "raw/b2t24/extracted/competitionData", "test", role="test",
                                          allow_p19_05_hold=True)
    elif ds == "t15":
        import t15 as T15

        ad = T15.T15Adapter.load()
        xs, refs, ctx, _ = T15.load_items(ad.model.manifest.architecture["sessions"], ad.text_files["lexicon"],
                                          "val_eval", allow_test=True)
    else:
        import sb_meg as M

        ad = M.SpanishSyncAdapter.load()
        xs, refs, ctx, _ = M.load_items("test", subject_map=ad.subject_map, allow_test=True)
    return ad, xs, refs, ctx, ctx


def draw_prompts(n: int, most: int = 1000) -> set[int]:
    """The registered D-E2Q draw: all prompts, or 1,000 without replacement."""
    if n <= most:
        return set(range(n))
    return set(np.random.default_rng([0, 1010]).choice(n, most, replace=False).tolist())


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def code_hashes() -> dict[str, str]:
    """SHA-256 (LF line ends) of prereg.md and of every code file of the study, and of the public tool."""
    root = HERE.parent
    files = [root / "prereg.md", *sorted((root / "adapters").glob("*.py")), *sorted((root / "harness").glob("*.p[ys]*")),
             *sorted((root / "pilot").glob("*.py"))]
    out = {p.relative_to(root).as_posix(): _sha(p) for p in files}
    src = root.parents[1] / "src/fidetype"
    for p in sorted([*src.rglob("*.py"), *src.rglob("*.json")]):
        rel = p.relative_to(src).as_posix()
        if rel.split("/")[0] in ("pretrained", "lm", "decoders", "data", "streams") or rel in (
                "benchmark/no_brain.py", "benchmark/hallucination.py", "eval/metrics.py", "trust/types.py",
                "adapters/b2t25.py", "adapters/emg2qwerty.py"):
            out[f"src/fidetype/{rel}"] = _sha(p)
    exp = root.parent  # inputs from other experiments (read only): T12 session roles, GE step-3 model and settings
    for rel in ("2026-11-13-confirmatory-t12-v2/results/prep.json", "2026-12-11-gaddy-emg-path/run_step3.py",
                "2026-12-11-gaddy-emg-path/results/step3/frozen.json"):
        out[f"experiments/{rel}"] = _sha(exp / rel) if (exp / rel).is_file() else "missing"
    return out


def check_freeze() -> None:
    """Refuse the audit unless ``freeze.json`` exists and equals :func:`code_hashes`."""
    p = HERE.parent / "freeze.json"
    if not p.is_file():
        raise SystemExit("not frozen: freeze.json is missing; no audit item may be read")
    want, got = json.loads(p.read_text(encoding="utf-8"))["sha256"], code_hashes()
    bad = sorted(k for k in want.keys() | got.keys() if want.get(k) != got.get(k))
    if bad:
        raise SystemExit(f"the files differ from the freeze: {bad[:5]}")


def jobs(xs, refs, k: int = K, extra: tuple[str, ...] = ()):
    """Every ``(condition, seed, item, input)``; single-run conditions use seed 0."""
    from fidetype.benchmark.no_brain import iter_conditions

    for seed in range(k):
        want = (*ONCE, *SEEDED, *extra) if seed == 0 else ("real", *SEEDED)
        streams, _ = iter_conditions(xs, refs, seed=seed, conditions=want)
        for c, stream in streams.items():
            if seed and c == "real":
                continue
            for j, x in enumerate(stream):
                yield c, seed, j, x


def extra_of(ds: str, part: str) -> tuple[str, ...]:
    if part != "audit":
        return ()
    return EXTRA[:2] if ds == "e2q" else EXTRA  # D-E2Q has no context


def nbest_hash(nbest: list[dict]) -> str:
    return hashlib.sha256("\n".join(d["text"] for d in nbest).encode("utf-8")).hexdigest()[:16]


def open_append(path: Path):
    """Open a JSON-lines file for appending. A torn last line (a kill during a write) is cut off first."""
    if path.is_file():
        data = path.read_bytes()
        end = data.rfind(b"\n") + 1
        if end != len(data):
            with open(path, "r+b") as f:
                f.truncate(end)
    return open(path, "a", encoding="utf-8", newline="\n")


def free_gib() -> float:
    if sys.platform != "win32":
        return float("inf")

    class Mem(ctypes.Structure):
        _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong),
                    *((k, ctypes.c_ulonglong) for k in ("total", "avail", "tp", "ap", "tv", "av", "ae"))]

    m = Mem()
    m.n = ctypes.sizeof(Mem)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.avail / 2**30


class Budget:
    """CPU caps of the audit: 2 x the estimate per dataset, 50 h in total; a memory stop (resume later)."""

    def __init__(self, ds: str, out: Path, part: str) -> None:
        self.on, self.ds, self.out, self.n = part == "audit", ds, out, 0
        self.used = {d: sum(np.sum(r["t"]) for s in ("decode", "llm") for r in read_jsonl(out / f"{d}-{s}.jsonl"))
                     for d in (FAMILY if self.on else ())}

    def add(self, seconds: float) -> None:
        if not self.on:
            return
        self.used[self.ds] += seconds
        self.n += 1
        if self.used[self.ds] > 2 * EST_H[self.ds] * 3600 or sum(self.used.values()) > TOTAL_CAP_H * 3600:
            (self.out / f"{self.ds}-CAP").write_text("CPU cap reached: not completed\n", encoding="utf-8")
            raise SystemExit(f"{self.ds}: CPU cap reached; the dataset is not completed")
        if self.n % 20 == 0 and free_gib() < MIN_FREE_GIB:
            print("free memory below 2 GiB: paused; launch again to resume", file=sys.stderr)
            raise SystemExit(PAUSE_EXIT)


def stage_decode(ds: str, out: Path, part: str = "dev") -> None:
    if part == "audit":
        check_freeze()
    ad, xs, refs, ctx, cl = audit_items(ds) if part == "audit" else dev_items(ds)
    from fidetype.benchmark.no_brain import derangement

    perm, extra, budget = derangement(refs, 0), extra_of(ds, part), Budget(ds, out, part)
    meta = {"part": part, "refs": refs, "clusters": cl, "k": K, "extra": extra, "lengths": [len(x) for x in xs],
            "adapter": ad.provenance(), "tier_settings": getattr(ad, "settings", None), "code": code_hashes()}
    mp = out / f"{ds}-items.json"
    text = json.dumps(meta, default=str)
    if mp.is_file() and json.loads(mp.read_text(encoding="utf-8")) != json.loads(text):
        raise SystemExit(f"{mp.name} differs from this run; use a new output folder")
    mp.write_text(text, encoding="utf-8")
    path = out / f"{ds}-decode.jsonl"
    done = {(r["c"], r["seed"], r["item"]) for r in read_jsonl(path)}
    total = len(xs) * (len(ONCE) + len(extra) + K * len(SEEDED))
    with open_append(path) as f:
        for c, seed, j, x in jobs(xs, refs, K, extra):
            if (c, seed, j) in done:
                continue
            t0 = time.perf_counter()
            lp = ad.log_probs(x, None if ctx is None else ctx[perm[j] if c in ("shuffled", "contextswap") else j])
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
            budget.add(sum(row["t"]))
            if len(done) % 100 == 0:
                log(f"decode {ds}: {len(done)}/{total}")
    (out / f"{ds}-decode-rss.json").write_text(json.dumps({"peak_rss_mb": peak_rss_mb()}), encoding="utf-8")
    log(f"decode {ds}: done, {len(done)}/{total}, peak RSS {peak_rss_mb()} MB")


def stage_llm(ds: str, out: Path, part: str = "dev") -> None:
    if part == "audit":
        check_freeze()
    budget = Budget(ds, out, part)
    rows = read_jsonl(out / f"{ds}-decode.jsonl")
    path = out / f"{ds}-llm.jsonl"
    done = {(r["c"], r["seed"], r["item"]) for r in read_jsonl(path)}
    scorer = C.load_qwen(LANG[ds])
    t_start, n_new = time.perf_counter(), 0
    with open_append(path) as f:
        for r in rows:
            key = (r["c"], r["seed"], r["item"])
            if key in done:
                continue
            texts = [d["text"] for d in r["nbest"]]
            t0 = time.perf_counter()
            lps = scorer.score(texts) if texts else []
            sec = round(time.perf_counter() - t0, 4)
            f.write(json.dumps({"c": key[0], "seed": key[1], "item": key[2], "h": nbest_hash(r["nbest"]),
                                "logp": [float(v) for v in lps], "t": sec}) + "\n")
            f.flush()
            budget.add(sec)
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
        if r["c"] not in data["L0"]:  # phase, shuffled, contextswap: only in the tool report (secondary.py)
            continue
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


def check_llm_rows(rows: list[dict], llm: list[dict], strict: bool) -> None:
    """Every LLM row must belong to the n-best of its decode row. ``strict``: a row without a hash is refused."""
    h = {(r["c"], r["seed"], r["item"]): r.get("h") for r in llm}
    for r in rows:
        got = h.get((r["c"], r["seed"], r["item"]))
        if (got is None and strict) or (got is not None and got != nbest_hash(r["nbest"])):
            raise SystemExit("an LLM row does not match its n-best: delete the LLM file and run the stage again")


def item_sets(ds: str, out: Path, n: int, need: bool) -> dict[str, np.ndarray]:
    """``primary``: the sentence is not in the decoder's training text. ``clean``: nor in the n-gram LM corpus."""
    p = out / f"{ds}-overlap.npz"
    if not p.is_file():
        if need:
            raise SystemExit(f"{p.name} is missing: run overlap.py first")
        return {"primary": np.ones(n, bool), "all": np.ones(n, bool)}
    with np.load(p) as z:
        tr, co = z["train_exact"] | z["train_run"], z["corpus_exact"] | z["corpus_run"]
    if len(tr) != n:
        raise SystemExit(f"{p.name} belongs to another item set")
    return {"primary": ~tr, "all": np.ones(n, bool), "clean": ~tr & ~co}


def stage_score(ds: str, out: Path, part: str = "dev") -> None:
    if part == "audit":
        check_freeze()
    from fidetype.benchmark.no_brain import _norm, derangement
    from fidetype.eval.metrics import edit_distance

    meta = json.loads((out / f"{ds}-items.json").read_text(encoding="utf-8"))
    refs, cl, k = [_norm(r) for r in meta["refs"]], meta["clusters"], meta["k"]
    rows, llm = read_jsonl(out / f"{ds}-decode.jsonl"), read_jsonl(out / f"{ds}-llm.jsonl")
    check_llm_rows(rows, llm, part == "audit")
    curve = weight_curve(rows, llm, refs)
    weight = WEIGHT[ds]
    if weight is None:  # lowest dev CER; ties: the smaller weight. Weight 0 is not a candidate.
        weight = min(C.LLM_WEIGHT_GRID, key=lambda w: (curve[w], w))
    data = edit_counts(rows, llm, refs, weight, k, tiers_of(ds))
    lb = base_of(ds)
    pairs = (("L3", "L0"), (lb, "L0"), ("L3", lb))
    ref_len = np.array([len(r) for r in refs], dtype=float)
    floor = np.array([[edit_distance(refs[j], refs[q]) for j, q in enumerate(derangement(refs, s))]
                      for s in range(FLOOR_SEEDS)], dtype=float)
    sets = item_sets(ds, out, len(refs), part == "audit")
    keep = sets["primary"]
    ids = {c: i for i, c in enumerate(dict.fromkeys(cl))}
    np.savez(out / f"{ds}-counts.npz", ref_len=ref_len, floor=floor, cluster=np.array([ids[c] for c in cl]),
             **{f"{t}|{c}": a for t, d in data.items() for c, a in d.items()})
    sentence = refs if ds == "sb" else None  # D-SB: participants typed the same sentences

    def on(mask, fn, **kw):
        """``fn`` on the items of ``mask``."""
        d = {t: {c: a[:, mask] for c, a in v.items()} for t, v in data.items()}
        second = None if sentence is None else [s for s, m in zip(sentence, mask) if m]
        return fn(d, floor[:, mask], ref_len[mask], [c for c, m in zip(cl, mask) if m], second=second, **kw)

    def contrasts(mask, **kw):
        return [on(mask, S.contrast, hi=a, lo=b, **kw) for a, b in pairs]

    one = keep[None].astype(float)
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
    doc = {"dataset": ds, "items": len(refs), "clusters": len(ids), "k": k, "item_source": "audit items" if part == "audit" else "dev items only", "l3_base": lb,
           "llm_weight": weight, "llm_weight_selected_here": WEIGHT[ds] is None,
           "dev_cer_by_llm_weight": {str(w): v for w, v in curve.items()}, "floor": float(S.scores(floor, ref_len, one)[0]), "tiers": tiers,
           "primary_items": int(keep.sum()), "item_sets": {n: int(m.sum()) for n, m in sets.items()},
           "two_way_bootstrap": sentence is not None, "distinct_sentences": len(set(refs)),
           "intervals": {t: on(keep, lambda d, *a, t=t, **kw: S.share_intervals(d[t], *a, **kw)) for t in tiers_of(ds)},
           "contrasts": contrasts(keep), "contrasts_unclipped": contrasts(keep, clip=False),
           "contrasts_blank_floor": contrasts(keep, blank_floor=True),
           **{f"contrasts_{n}_items": contrasts(m) for n, m in sets.items() if n != "primary" and m.sum() > 1},
           "null_outputs_blank": all(not h for r in rows if r["c"] in ("zeroed", *SEEDED)
                                     for h in (r["L0"], *(d["text"] for d in r["nbest"][:1]))),
           "seconds_per_decode": {n: float(np.mean(v)) for n, v in sec.items()}, "seconds_by_condition": by,
           "cpu_hours": (sum(map(sum, (r["t"] for r in rows))) + sum(r["t"] for r in llm)) / 3600}
    (out / f"{ds}-report.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(doc, indent=1))


def stage_family(out: Path, part: str) -> None:
    """H1 and H2 on the primary rule, and the registered sensitivities."""
    if part == "audit":
        check_freeze()
    reports = {}
    for ds in FAMILY:
        p = out / f"{ds}-report.json"
        if p.is_file() and not (out / f"{ds}-CAP").is_file():
            reports[ds] = json.loads(p.read_text(encoding="utf-8"))
    res = {"item_source": part, "primary": S.family(reports, FAMILY)}
    for name, items in (("contrasts_unclipped", "primary"), ("contrasts_blank_floor", "primary"),
                        ("contrasts_all_items", "all"), ("contrasts_clean_items", "clean")):
        if all(name in r for r in reports.values()):
            res[name] = S.family(reports, FAMILY, key=name, item_set=items)
    d = res["primary"]["datasets"]
    zero = [ds for ds in d if d[ds]["delta"] == 0 and d[ds]["se"] == 0]
    res["without_structural_zeros"] = {"left_out": zero, **S.family({k: v for k, v in reports.items() if k not in zero},
                                                                  [k for k in FAMILY if k not in zero])}
    (out / "family.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    for k, v in res.items():
        if isinstance(v, dict):
            print(k, json.dumps({n: v.get(n) for n in ("h1", "reading", "excluded")}))


def default_out(part: str) -> Path:
    return C.data_root() / "derived" / ("preprint1-audit" if part == "audit" else "preprint1-e3b")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("stage", choices=["decode", "llm", "score", "family"])
    p.add_argument("ds", choices=[*sorted(LANG), "all"])
    p.add_argument("--part", choices=["dev", "audit"], default="dev")
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    if (a.stage == "family") != (a.ds == "all"):
        p.error("use 'family all', and a data set for the other stages")
    a.out = a.out or default_out(a.part)
    a.out.mkdir(parents=True, exist_ok=True)
    if a.stage == "family":
        stage_family(a.out, a.part)
    else:
        {"decode": stage_decode, "llm": stage_llm, "score": stage_score}[a.stage](a.ds, a.out, a.part)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
