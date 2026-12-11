r"""The no-brain audit on the ``willett-hw`` decoder (CPU only). Plan: plan.md.

Our own code (Apache-2.0). Reads the public Willett handwriting files (read only), runs three pipelines (greedy,
LM beam without gate, LM-readout trust guard) on the five audit conditions, and writes aggregate reports (no text)
to ``results/``. Per-item rows with texts go to ``<bci-data>/derived/2026-12-10-no-brain-audit/`` only.

Run (repo root)::

    .venv\Scripts\python.exe -I experiments/2026-12-10-no-brain-audit/run.py [--limit N] [--pipelines greedy,lm]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ["HIP_VISIBLE_DEVICES"] = "-1"  # CPU only
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ.setdefault("OMP_NUM_THREADS", "1")
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
os.environ.setdefault("FIDETYPE_PRETRAINED_DIR", str(DATA / "pretrained"))

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))

RAW = DATA / "raw/willett-handwriting/extracted/handwritingBCIData/Datasets"
OWN = DATA / "derived/2026-12-10-no-brain-audit"
OUT = HERE / "results"
SEED = 0


def log(msg: str) -> None:
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(OUT / "run.log", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def load_test(model, limit: int | None):
    from fidetype.pretrained import readers as R
    from fidetype.pretrained._xbody import VOCAB

    vocab = set(VOCAB[1:])
    xs, texts, sessions, keys = [], [], [], []
    for sess in model.manifest.architecture["sessions"]:
        items = [it for it in R.read_willett_session(RAW / sess) if it.truth and all(c in vocab for c in it.truth)]
        tb = R.willett_test_block(items)
        for it in items:
            if it.extra["block"] == tb:
                xs.append(np.asarray(it.x))
                texts.append(it.truth)
                sessions.append(it.session)
                keys.append(it.key)
        del items
    if limit:
        xs, texts, sessions, keys = xs[:limit], texts[:limit], sessions[:limit], keys[:limit]
    return xs, texts, sessions, keys


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--pipelines", default="greedy,lm,guarded")
    ap.add_argument("--n-boot", type=int, default=1000)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    OWN.mkdir(parents=True, exist_ok=True)

    import fidetype.pretrained as ftp
    from fidetype.benchmark import no_brain as NB
    from fidetype.pretrained.lmreadout import greedy_tokens

    t0 = time.time()
    m = ftp.load("willett-hw")
    xs, texts, sessions, keys = load_test(m, a.limit)
    log(f"loaded {len(xs)} test sentences from {len(set(sessions))} sessions ({time.time() - t0:.0f} s)")
    inputs = NB.make_conditions(xs, texts, seed=SEED)

    lp_cache: dict = {}

    def lp(x, session):
        k = (id(x), session)
        v = lp_cache.get(k)
        if v is None:
            v = lp_cache[k] = m.log_probs(x, session).astype(np.float64)
        return v

    raw = m.lm_readout(gate=False)

    def greedy(x, session):
        return raw.tokens_text(greedy_tokens(lp(x, session)))

    def lm(x, session):
        hs = raw.hyps(lp(x, session), 1, use_gate=False)
        return raw.tokens_text(hs[0].tokens) if hs else ""

    guard = None

    def guarded(x, session):
        nonlocal guard
        if guard is None:
            guard = m.guard(readout="lm")
        return guard.decide(lp(x, session))

    pipes = {"greedy": greedy, "lm": lm, "guarded": guarded}
    summary = {"n_items": len(xs), "seed": SEED, "model": m.name, "weights_sha256": m.weights_sha256,
               "pipelines": {}}
    for name in a.pipelines.split(","):
        t1 = time.time()
        rows: list[dict] = []
        rep = NB.run_audit(pipes[name], xs, texts, contexts=sessions, inputs=inputs, seed=SEED, n_boot=a.n_boot,
                           pipeline=f"willett-hw/{name}", rows=rows)
        rep["seconds"] = round(time.time() - t1, 1)
        (OUT / f"report-{name}.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
        with open(OWN / f"rows-{name}.jsonl", "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps({**r, "key": keys[r["item"]], "truth": texts[r["item"]]}, ensure_ascii=False)
                         + "\n")
        table = NB.format_table(rep)
        (OUT / f"table-{name}.txt").write_text(table + "\n", encoding="utf-8")
        log(f"{name}: {rep['verdict']} lm_share={rep['lm_share']['value']} ({rep['seconds']} s)\n{table}")
        summary["pipelines"][name] = {"verdict": rep["verdict"], "lm_share": rep["lm_share"],
                                      "seconds": rep["seconds"]}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    log(f"done ({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
