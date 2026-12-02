"""P5-47 stage 2 (run 2026-12-02 after E2 was DONE, one process per set; see results.md): the 10 shipped benchmark baselines on the non-target-behaviour track.

Plan: plan.md, stage 2. Run it only after the E2 job is DONE (it reads the local data and the P15-56 caches).
CPU only. It reuses the P15-56 runner (read only): the same sets, systems, word decoders, LLM caches and
grounding. Templates = the held-out inputs of each set; blank 0; 300 segments per kind; seed 0. The swapped and
near-miss language sides are not used: every system decides each segment with its own language side.
New caches only in <bci-data>/derived/p5-47/ (C:/Users/zhang/bci-data on the run machine). Repo outputs (counts only): results/stage2/ and
benchmark/results/halluc-nontarget-v0.1/.

Run (repo root), detached, after E2:
  .venv\\Scripts\\python.exe -I experiments/2026-11-30-p5-47-nontarget/run_shipped.py m413 t15 t12
  (--limit N: smoke run on the first N segments per kind; outputs to the derived smoke/ folder only)
Our own code (Apache-2.0).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sets", nargs="+", choices=("t15", "m413", "t12"))
    ap.add_argument("--systems", nargs="*", default=None)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(argv)
    P = _load("p1556_run", REPO / "experiments/2026-11-25-p15-56-signal-check-tracks/run.py")  # read only
    for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[v] = "1"
    import numpy as np

    import fidetype.trust as ft
    from fidetype import __version__ as FT_VERSION
    from fidetype.benchmark import hallucination as HB

    own_root = P.DER / "p5-47"
    assert own_root.name == "p5-47"
    P.R.OWN = own_root  # never write into the P15-07 or P15-56 folders
    P.R.LOGF = own_root / "p1507-module.log"
    P.LOGF = own_root / ("smoke.log" if a.limit else "run.log")
    out_dir = HERE / "results" / "stage2"
    cards = REPO / "benchmark" / "results" / "halluc-nontarget-v0.1"
    summary: dict = {"plan": "experiments/2026-11-30-p5-47-nontarget/plan.md", "stage": 2,
                     "fidetype_version": FT_VERSION, "seed": 0, "sets": {}}
    # 2026-12-02 (before the real run, no analysis change): the sets can run as separate processes (one set per
    # process keeps the peak RAM at about 4 GB instead of about 6.5 GB); keep the sets of earlier processes.
    prev = out_dir / "results.json"
    if not a.limit and prev.exists():
        old = json.loads(prev.read_text(encoding="utf-8"))
        assert old.get("fidetype_version") == FT_VERSION and old.get("seed") == 0, "stale stage-2 results.json"
        summary["sets"].update({k: v for k, v in old.get("sets", {}).items() if k not in a.sets})
    for s in a.sets:
        t0 = time.time()
        cfg = P.set_config(s)
        own = own_root / s / ("smoke" if a.limit else "")
        own.mkdir(parents=True, exist_ok=True)
        xs = cfg["xs"]
        nt = HB.make_nontarget(xs, blank_id=0, seed=0, n_segments=HB.DEFAULT_N_SEGMENTS)
        if a.limit:
            nt.segments = {k: v[:a.limit] for k, v in nt.segments.items()}
        P.log(f"set {s}: {len(xs)} templates, segments digest {nt.digest()[:16]}")
        P.R.P5_ROOT, P.R.P6_ROOT = cfg["p5"], cfg["p6"]
        p5res = json.loads(Path(cfg["p5res"]).read_text(encoding="utf-8"))
        frozen: dict = {}
        for d in (cfg["p5"] if cfg["s"] == "t15" else cfg["p5"] / cfg["s"],
                  cfg["p6"] if cfg["s"] == "t15" else cfg["p6"] / cfg["s"]):
            frozen.update(P.R.ro_table(d / "llm-cache.sqlite", "scores"))
        scorer = P.LiveScorer(frozen, own / "llm-cache-new.sqlite")
        if cfg["s"] == "t12":
            dec, bt = P.t12_decoder()
        else:
            import common as K

            dec, bt = K.word_decoder()
        pipe = P.make_live_pipeline(cfg["s"], bt.build_lexicon(), p5res, scorer, dec, own)
        row = summary["sets"].setdefault(s, {"dataset": cfg["dataset"], "decoder": cfg["decoder_label"],
                                             "segments_sha256": nt.digest(), "systems": {}})
        for name in a.systems or list(cfg["systems"]):
            if name not in cfg["systems"]:
                continue
            sysd = cfg["systems"][name]
            arm = P.R.P5["arms"][sysd["arm"]]
            gpath = sysd["guard"](cfg["s"])
            kw = {"grounding": pipe.commit_grounding()} if sysd["grounded"] else {}
            guard = ft.load(gpath, decode_fn=lambda lp: pipe.run(arm, np.asarray(lp, dtype=np.float32)), **kw)
            recs = HB.run_nontarget(lambda z: guard.decide(z, utterance_id="p5-47"), nt)
            pipe.save()
            meta = {"guard_config_id": guard.config_id, "description": sysd["desc"], "decoder": cfg["decoder_label"],
                    "fidetype_version": FT_VERSION, "limit": a.limit,
                    "where": "decoder output (T, V) phoneme log-probs, blank 0"}
            oc = HB.to_nontarget_outcomes(recs, nt=nt, dataset=cfg["dataset"], system=name, meta=meta)
            card = HB.score_nontarget_outcomes(oc)
            dst = own if a.limit else cards
            dst.mkdir(parents=True, exist_ok=True)
            stem = f"{cfg['dataset']}--{name.replace('@', '-at-')}"
            (dst / f"{stem}.nontarget-outcomes.json").write_text(json.dumps(oc, indent=0) + "\n", encoding="utf-8")
            (dst / f"{stem}.nontarget-card.json").write_text(json.dumps(card, indent=1) + "\n", encoding="utf-8")
            row["systems"][name] = {"verdict": card["nontarget_verdict"], "summary": HB.nontarget_summary_line(card)}
            P.log(HB.nontarget_summary_line(card))
        row["seconds"] = round(time.time() - t0, 1)
        if not a.limit:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "results.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
