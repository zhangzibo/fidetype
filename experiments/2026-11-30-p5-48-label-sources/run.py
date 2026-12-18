"""P5-48 stage 1: the wrong-commit bound under two label sources, synthetic replay with noisy feedback. CPU only.

Plan: plan.md. Items: 661 demo phrases x 4 signal levels (stream seed 30000 + 4 i + level). Systems: demo-guard
(shipped demo config + decoder) and always-commit (top-1). Feedback: fidetype.trust.adaptive.FeedbackUser
(the E2 simulated user, read only) plus a false-rejection coin. 2000 replicates of n = 400 with an audit of 100.
Outputs (flags and counts only, synthetic): results/.

Run (repo root): .venv\\Scripts\\python.exe -I experiments/2026-11-30-p5-48-label-sources/run.py
Our own code (Apache-2.0).
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"
os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import functools  # noqa: E402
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
from fidetype.trust import label_sources as LS  # noqa: E402
from fidetype.trust.adaptive import FeedbackUser  # noqa: E402
import fidetype.utils.binomial as BIN  # noqa: E402

_staged = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]

OUT = HERE / "results"
LOGF = OUT / "run.log"
LEVELS = ("strong", "good", "medium", "weak")
SEED0 = 30000
P_NOTICE = (1.0, 0.9, 0.7, 0.5)
EPS = (0.0, 0.02)
R, N, A, DELTA = 2000, 400, 100, 0.1
NAMES = ("demo-guard", "always-commit")

# the bounds repeat the same (k, n, delta) many times: cache the exact CP bound (same function, same value)
LS.cp_upper = functools.lru_cache(maxsize=None)(BIN.cp_upper)
LS.clopper_pearson = functools.lru_cache(maxsize=None)(BIN.clopper_pearson)


def log(*a) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(line, flush=True)
    LOGF.parent.mkdir(parents=True, exist_ok=True)
    with open(LOGF, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def decide_all() -> tuple[list[str], dict]:
    ph = D.demo_phrases()
    layer = D.new_layer(None, None)
    truths, dec = [], {n: {"committed": [], "text": []} for n in NAMES}
    k = 0
    for i, t in enumerate(ph):
        for li, lv in enumerate(LEVELS):
            st = D.make_stream(t, lv, seed=SEED0 + 4 * i + li)
            sid = f"p5-48-{k}"
            k += 1
            for ev in D.stream_events(st):
                layer.push(ev, sid)
            final = layer.push({"type": "end"}, sid)[-1]
            layer.close(sid)
            top1 = final.inputs.texts[0] if final.inputs.texts else ""
            g = final.action.value == "COMMIT"
            dec["demo-guard"]["committed"].append(g)
            dec["demo-guard"]["text"].append((final.shown[0] if final.shown else "") if g else None)
            dec["always-commit"]["committed"].append(bool(top1.strip()))
            dec["always-commit"]["text"].append(top1 if top1.strip() else None)
            truths.append(t)
    return truths, dec


def feedback_labels(idx, committed, texts, truths, wrong, p_notice, eps, rng) -> list[int]:
    """Feedback wrong flags of the sample, in sample order (plan: notice coin, then false-rejection coin)."""
    user = FeedbackUser(p_notice=p_notice)
    out = []
    for i in idx:
        if not committed[i]:
            out.append(0)
            continue
        fb = user.respond_commit(texts[i], truths[i], rng)  # draws the notice coin only for a wrong commit
        false_reject = rng.random() < eps
        out.append(int(fb.observed_commit_loss > 0 or (not wrong[i] and false_reject)))
    return out


def main() -> int:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    truths, dec = decide_all()
    Nall = len(truths)
    log(f"{Nall} items decided ({time.time() - t0:.0f} s), fidetype {FT_VERSION}")
    res = {"plan": "experiments/2026-11-30-p5-48-label-sources/plan.md", "stage": 1, "fidetype_version": FT_VERSION,
           "demo_config_id": D.load_config().config_id, "items": Nall, "replicates": R, "n": N, "audit": A,
           "delta": DELTA, "grid": {"p_notice": list(P_NOTICE), "false_reject": list(EPS)}, "systems": {}}
    for name in NAMES:
        com, txt = dec[name]["committed"], dec[name]["text"]
        wrong = LS.labels_from_truth(com, txt, truths)
        p_true = sum(wrong) / Nall
        with _staged(OUT / f"items-{name}.json") as _tmp:
            _tmp.write_text(json.dumps(
                {"committed": "".join("1" if c else "0" for c in com), "wrong": "".join(map(str, wrong))}) + "\n",
                encoding="utf-8")
        log(f"{name}: commits {sum(com)}, wrong {sum(wrong)}, p_true {p_true:.4f}")
        cells = {}
        for ci, (pn, eps) in enumerate((a, b) for a in P_NOTICE for b in EPS):
            acc = {"truth": [], "feedback": [], "corrected": [], "vacuous": 0, "diff": [], "rate_truth": [],
                   "rate_feedback": []}
            for r in range(R):
                idx = np.random.default_rng([0, 41, r]).choice(Nall, N, replace=False)
                w_s = [wrong[i] for i in idx]
                fb_s = feedback_labels(idx, com, txt, truths, wrong, pn, eps, np.random.default_rng([0, 43, r, ci]))
                aud = np.random.default_rng([0, 47, r]).choice(N, A, replace=False)
                cmp_ = LS.compare_label_sources(w_s, fb_s, delta=DELTA)
                cor = LS.audit_corrected_bound(fb_s, [w_s[j] for j in aud], [fb_s[j] for j in aud], delta=DELTA)
                acc["truth"].append(cmp_["a"]["upper"])
                acc["feedback"].append(cmp_["b"]["upper"])
                acc["corrected"].append(cor["upper"])
                acc["vacuous"] += cor["vacuous"]
                acc["diff"].append(cmp_["difference"]["upper"])
                acc["rate_truth"].append(cmp_["a"]["rate"])
                acc["rate_feedback"].append(cmp_["b"]["rate"])
            cov = {k: float(np.mean(np.asarray(acc[k]) >= p_true)) for k in ("truth", "feedback", "corrected")}
            cells[f"p_notice={pn},false_reject={eps}"] = {
                "p_notice": pn, "false_reject": eps,
                "mean_upper": {k: float(np.mean(acc[k])) for k in ("truth", "feedback", "corrected")},
                "mean_rate": {"truth": float(np.mean(acc["rate_truth"])), "feedback": float(np.mean(acc["rate_feedback"]))},
                "mean_difference_upper": float(np.mean(acc["diff"])),
                "coverage": cov, "corrected_vacuous_share": acc["vacuous"] / R}
            c = cells[f"p_notice={pn},false_reject={eps}"]
            log(f"  {name} p_notice {pn} eps {eps}: upper truth {c['mean_upper']['truth']:.4f} feedback "
                f"{c['mean_upper']['feedback']:.4f} corrected {c['mean_upper']['corrected']:.4f}; coverage "
                f"{cov['truth']:.3f} / {cov['feedback']:.3f} / {cov['corrected']:.3f}; vacuous {c['corrected_vacuous_share']:.3f}"
                f" ({time.time() - t0:.0f} s)")
        res["systems"][name] = {"commits": int(sum(com)), "wrong_commits": int(sum(wrong)), "p_true": p_true,
                                "cells": cells}
    res["seconds"] = round(time.time() - t0, 1)
    with _staged(OUT / "results.json") as _tmp:
        _tmp.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    log(f"done in {res['seconds']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
