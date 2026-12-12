r"""Exploratory: the ``lengthswap`` condition of the no-brain audit on the ``willett-hw`` decoder (CPU only).

Our own code (Apache-2.0). It reuses the data loader of ``experiments/2026-12-10-no-brain-audit/run.py`` (the same
80 held-out sentences, the same seed) and runs the conditions real, zeroed, noise and lengthswap for the greedy and
the LM-beam pipelines. It writes aggregate reports (no text) to ``results/``. It writes no per-item rows.

Run (repo root, detached)::

    .venv\Scripts\python.exe -I experiments/2026-12-12-no-brain-lengthswap/run.py [--limit N]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

os.environ["HIP_VISIBLE_DEVICES"] = "-1"  # CPU only
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
OUT = HERE / "results"
SEED = 0
CONDITIONS = ("real", "zeroed", "noise", "lengthswap")


def _old_runner():
    p = REPO / "experiments/2026-12-10-no-brain-audit/run.py"
    s = importlib.util.spec_from_file_location("nb_audit_1210", p)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def log(msg: str) -> None:
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(OUT / "run.log", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--n-boot", type=int, default=1000)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "run.log").write_text("", encoding="utf-8")  # one log per run

    import fidetype.pretrained as ftp
    from fidetype.benchmark import no_brain as NB
    from fidetype.pretrained.lmreadout import greedy_tokens

    old = _old_runner()
    t0 = time.time()
    m = ftp.load("willett-hw")
    xs, texts, sessions, _ = old.load_test(m, a.limit)
    log(f"loaded {len(xs)} test sentences from {len(set(sessions))} sessions ({time.time() - t0:.0f} s)")
    inputs = NB.make_conditions(xs, texts, seed=SEED, conditions=CONDITIONS)
    lens = np.array([x.shape[0] for x in xs])
    lens_ref = np.array([len(t) for t in texts])
    corr = float(np.corrcoef(lens, lens_ref)[0, 1])
    log(f"corr(input steps, reference characters) = {corr:.3f}")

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

    summary = {"exploratory": True, "n_items": len(xs), "seed": SEED, "model": m.name,
               "weights_sha256": m.weights_sha256, "conditions": list(CONDITIONS),
               "corr_input_steps_ref_chars": round(corr, 4), "pipelines": {}}
    for name, fn in (("greedy", greedy), ("lm", lm)):
        t1 = time.time()
        rep = NB.run_audit(fn, xs, texts, contexts=sessions, inputs=inputs, seed=SEED, n_boot=a.n_boot,
                           pipeline=f"willett-hw/{name}")
        rep["seconds"] = round(time.time() - t1, 1)
        rep["exploratory"] = True
        (OUT / f"report-{name}.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
        table = NB.format_table(rep)
        (OUT / f"table-{name}.txt").write_text(table + "\n", encoding="utf-8")
        log(f"{name}: {rep['verdict']} ({rep['seconds']} s)\n{table}")
        summary["pipelines"][name] = {"verdict": rep["verdict"], "lm_share": rep["lm_share"],
                                      "length_split": rep["length_split"], "seconds": rep["seconds"]}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    log(f"done ({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
