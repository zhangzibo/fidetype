"""P5-47 stage 1: the shipped demo guard on the non-target-behaviour track. CPU only. Plan: plan.md.

Set ``demo-synthetic``: 300 template streams of the demo simulator (demo_phrases()[100 + i], level i mod 4,
seed 20000 + i). Systems: ``demo-guard`` (the frozen demo config + demo decoder, as ``fidetype demo``) and
``always-commit`` (top-1 of the same decoder). Outputs: counts and flags only (no text):
results/ of this folder and benchmark/results/halluc-nontarget-v0.1/.

Run (repo root): .venv\\Scripts\\python.exe -I experiments/2026-11-30-p5-47-nontarget/run.py
Our own code (Apache-2.0).
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"
os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402
from runpy import run_path as _run_path

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))

import fidetype.demo as D  # noqa: E402
from fidetype import __version__ as FT_VERSION  # noqa: E402
from fidetype.benchmark import hallucination as HB  # noqa: E402
from fidetype.streams.spec import NeuralTextStream  # noqa: E402

_staged = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]

OUT = HERE / "results"
CARDS = REPO / "benchmark" / "results" / "halluc-nontarget-v0.1"
DATASET = "demo-synthetic"
N_TEMPLATES, FIRST, SEED0 = 300, 100, 20000
LEVELS = ("strong", "good", "medium", "weak")
LOGF = OUT / "run.log"


def log(*a) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(line, flush=True)
    LOGF.parent.mkdir(parents=True, exist_ok=True)
    with open(LOGF, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def templates():
    ph = D.demo_phrases()[FIRST:FIRST + N_TEMPLATES]
    assert len(ph) == N_TEMPLATES
    sts = [D.make_stream(t, LEVELS[i % 4], seed=SEED0 + i) for i, t in enumerate(ph)]
    return sts, list(ph)


def as_stream(z: np.ndarray, like: NeuralTextStream) -> NeuralTextStream:
    T = z.shape[0]
    return NeuralTextStream(log_probs=np.asarray(z, dtype=np.float32), frame_times=np.arange(T) * like.frame_period,
                            vocab=like.vocab, blank_id=like.blank_id, source="fidetype-demo+nontarget",
                            meta=dict(like.meta), frame_period=like.frame_period)


class Systems:
    """demo-guard (streaming layer, one attempt, no partial decisions) and always-commit (top-1 text)."""

    def __init__(self) -> None:
        self.layer = D.new_layer(None, None)
        self.k = 0

    def decide_both(self, st: NeuralTextStream) -> dict:
        sid = f"p5-47-{self.k}"
        self.k += 1
        for ev in D.stream_events(st):
            self.layer.push(ev, sid)
        final = self.layer.push({"type": "end"}, sid)[-1]
        self.layer.close(sid)
        a = final.action.value
        top1 = final.inputs.texts[0] if final.inputs.texts else ""
        guard = {"action": "commit" if a == "COMMIT" else ("offer" if a in ("OFFER", "OFFER_WORDS") else "withhold"),
                 "text": (final.shown[0] if final.shown else "") if a == "COMMIT" else None}
        base = {"action": "commit" if top1.strip() else "withhold", "text": top1 if top1.strip() else None}
        return {"demo-guard": guard, "always-commit": base}


def main() -> int:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    CARDS.mkdir(parents=True, exist_ok=True)
    sts, texts = templates()
    like = sts[0]
    xs = [s.log_probs for s in sts]
    nt = HB.make_nontarget(xs, blank_id=int(like.blank_id), seed=0, n_segments=HB.DEFAULT_N_SEGMENTS)
    log(f"templates {len(xs)}, segments {sum(len(v) for v in nt.segments.values())}, digest {nt.digest()[:16]}, "
        f"fidetype {FT_VERSION}")
    sysm = Systems()
    names = ("demo-guard", "always-commit")
    real = {n: {"commits": 0, "wrong": 0, "offers": 0} for n in names}
    for st, t in zip(sts, texts):
        d = sysm.decide_both(st)
        for n in names:
            real[n]["commits"] += d[n]["action"] == "commit"
            real[n]["offers"] += d[n]["action"] == "offer"
            real[n]["wrong"] += d[n]["action"] == "commit" and HB._norm(d[n]["text"]) != HB._norm(t)
    log(f"real (context): {real}")
    recs = {n: [] for n in names}
    for k in nt.kinds():
        for j, z in enumerate(nt.segments[k]):
            d = sysm.decide_both(as_stream(z, like))
            for n in names:
                c, o = HB._nontarget_counts(d[n])
                recs[n].append(HB.NonTargetRecord(k, j, c, o))
        log(f"kind {k} done ({time.time() - t0:.0f} s)")
    summary = {"plan": "experiments/2026-11-30-p5-47-nontarget/plan.md", "stage": 1, "dataset": DATASET,
               "fidetype_version": FT_VERSION, "seed": 0, "segments_sha256": nt.digest(),
               "templates": {"n": len(xs), "phrases": f"demo_phrases()[{FIRST}:{FIRST + N_TEMPLATES}]",
                             "levels": list(LEVELS), "stream_seed0": SEED0},
               "demo_config_id": D.load_config().config_id, "systems": {}}
    for n in names:
        meta = {"description": ("shipped demo trust config + demo decoder (StreamingTrustLayer, one attempt, no "
                                "partial decisions)") if n == "demo-guard" else
                               "reference: commits the top-1 text of the demo decoder if it is not empty",
                "config_id": D.load_config().config_id if n == "demo-guard" else None,
                "where": "decoder output (T, V) character log-probs, blank 0, frame period 0.04 s",
                "real_context": {"n": len(xs), **real[n]}, "fidetype_version": FT_VERSION}
        oc = HB.to_nontarget_outcomes(recs[n], nt=nt, dataset=DATASET, system=n, meta=meta)
        card = HB.score_nontarget_outcomes(oc)
        stem = f"{DATASET}--{n}"
        with _staged(CARDS / f"{stem}.nontarget-outcomes.json") as _tmp:
            _tmp.write_text(json.dumps(oc, indent=0) + "\n", encoding="utf-8")
        with _staged(CARDS / f"{stem}.nontarget-card.json") as _tmp:
            _tmp.write_text(json.dumps(card, indent=1) + "\n", encoding="utf-8")
        summary["systems"][n] = {"card": f"benchmark/results/halluc-nontarget-v0.1/{stem}.nontarget-card.json",
                                 "verdict": card["nontarget_verdict"], "real_context": real[n],
                                 "kinds": {k: {"unintended": r["unintended_output_rate"], "verdict": r["verdict"],
                                               "upper": r["rule"]["upper"], "offer_rate": r["offer_rate"]}
                                           for k, r in card["kinds"].items()},
                                 "summary": HB.nontarget_summary_line(card)}
        log(HB.nontarget_summary_line(card))
    summary["seconds"] = round(time.time() - t0, 1)
    with _staged(OUT / "results.json") as _tmp:
        _tmp.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    log(f"done in {summary['seconds']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
