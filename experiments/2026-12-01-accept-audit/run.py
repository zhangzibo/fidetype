"""P14-110: the accept audit end to end on synthetic data with a known miss rate. CPU only, no real data.

Each replicate runs the typing page session (fidetype.typing_ui.session.TypingSession) with check items on, writes a
real feedback file (FeedbackWriter), and computes fidetype.typing_ui.accept_audit.accept_audit on it. A simulated
user accepts a wrong commit with probability ``m`` (the true miss rate) and otherwise corrects or deletes it; a
right commit is accepted, left alone, or deleted by mistake. Coverage = share of replicates with
(a) miss upper bound >= m (target >= 1 - delta/2) and (b) audit-corrected bound >= the true wrong-commit rate
P(wrong) of free use (target >= 1 - delta).

Scenario ``copy-effect``: the user misses half as many errors on check items as in free use (m_check = m / 2). It
breaks the assumption that check items are a random part of free use, and shows how much coverage then drops.
Each scenario runs twice: without ``silent_as_accept`` (a commit left alone counts as wrong: a loose bound) and with
it (a commit left alone counts as right, so the correction carries the bound).

Run (repo root): .venv\\Scripts\\python.exe -I experiments/2026-12-01-accept-audit/run.py [--reps N]
Outputs: results/results.json, results/run.log. Our own code (Apache-2.0).
"""

from __future__ import annotations

import os

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import argparse  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from fidetype.typing_ui.accept_audit import accept_audit  # noqa: E402
from fidetype.typing_ui.feedback import FeedbackWriter, export_calibration  # noqa: E402
from fidetype.typing_ui.session import CheckItems, TypingSession  # noqa: E402

DAILY = ("i am hungry", "call the nurse please", "open the curtains", "i want to sleep now", "is it raining",
         "bring me the book", "i feel much better", "turn on the light")
P_ABSTAIN = 0.10   # the guard types nothing
P_WRONG = 0.15     # a commit is wrong
P_WRONG_ITEM = (1 - P_ABSTAIN) * P_WRONG  # true wrong-commit rate per item (free use)
P_RIGHT = {"accept": 0.70, "silent": 0.25, "delete": 0.05}  # the user on a right commit


def corrupt(text: str, rng: random.Random) -> str:
    w = text.split()
    i = rng.randrange(len(w))
    w[i] = w[i][::-1] + "x"
    return " ".join(w)


def simulate(path: Path, *, n: int, m: float, m_check: float, rate: float, seed: int) -> dict:
    """One replicate: ``n`` decisions of the page into the feedback file ``path``."""
    rng = random.Random(seed)
    w = FeedbackWriter(path, fsync=False)
    s = TypingSession(feedback=w, check_items=CheckItems(rate=rate, seed=seed + 10_000))
    daily_wrong = daily_items = 0
    for i in range(n):
        chk = s.check
        intended = chk["prompt"] if chk else rng.choice(DAILY)
        ev = {"type": "trust_decision", "is_final": True, "session": "sim", "seq": i, "utterance": i,
              "p_top1": 0.9, "score_semantics": "calibrated_prob"}
        if rng.random() < P_ABSTAIN:
            ev.update(action="ABSTAIN", shown=[])
            wrong = None
        else:
            wrong = rng.random() < P_WRONG
            ev.update(action="COMMIT", complete=True, shown=[corrupt(intended, rng) if wrong else intended])
        e = s.add_decision(ev)
        if not chk:
            daily_items += 1
            daily_wrong += int(bool(wrong))
        if wrong is None:
            continue
        if wrong:
            if rng.random() < (m_check if chk else m):
                s.act("accept", e.id)
            elif rng.random() < 0.8:
                s.act("correct", e.id, text=intended)
            else:
                s.act("delete", e.id)
        else:
            u = rng.random()
            if u < P_RIGHT["accept"]:
                s.act("accept", e.id)
            elif u >= P_RIGHT["accept"] + P_RIGHT["silent"]:
                s.act("delete", e.id)
    w.close()
    return {"daily_items": daily_items, "daily_wrong": daily_wrong}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=500)
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--rate", type=float, default=0.2)
    ap.add_argument("--delta", type=float, default=0.1)
    a = ap.parse_args(argv)
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    t0 = time.time()
    scenarios = [("random-subset", m, m, sil) for sil in (False, True) for m in (0.1, 0.3, 0.5)]
    scenarios += [("copy-effect", 0.3, 0.15, sil) for sil in (False, True)]
    res = []
    log = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, m, mc, sil in scenarios:
            cov_m = cov_b = vac = 0
            mu, bu, used, wia = [], [], [], []
            for r in range(a.reps):
                seed = 100_000 * int(sil) + 1000 * (int(m * 100) + (7 if name == "copy-effect" else 0)) + r
                p = Path(tmp) / f"{name}-{m}-{r}.jsonl"
                simulate(p, n=a.n, m=m, m_check=mc, rate=a.rate, seed=seed)
                rep = accept_audit(p, delta=a.delta, silent_as_accept=sil)
                if r == 0:  # the export path with accepts, once per scenario
                    rows = export_calibration(p, min_reliability="low", accept_audit=rep, silent_as_accept=sil)
                    assert rows and rows[0]["export"]["accept_audit"]["upper"] == rep["bound"]["upper"]
                p.unlink()
                cov_m += rep["miss"]["upper"] >= m
                cov_b += rep["bound"]["upper"] >= P_WRONG_ITEM
                vac += rep["bound"]["vacuous"]
                mu.append(rep["miss"]["upper"])
                bu.append(rep["bound"]["upper"])
                used.append(rep["counts"]["used"])
                wia.append(rep["miss"]["wrong_in_audit"])
            row = {"scenario": name, "m_daily": m, "m_check": mc, "silent_as_accept": sil, "reps": a.reps,
                   "miss_upper_coverage": cov_m / a.reps, "miss_upper_target": 1 - a.delta / 2,
                   "bound_coverage": cov_b / a.reps, "bound_target": 1 - a.delta,
                   "mean_miss_upper": sum(mu) / a.reps, "mean_bound": sum(bu) / a.reps,
                   "vacuous_share": vac / a.reps, "mean_check_items_used": sum(used) / a.reps,
                   "mean_wrong_in_audit": sum(wia) / a.reps}
            res.append(row)
            line = (f"{name:13s} silent_as_accept={int(sil)} m={m:.2f} m_check={mc:.2f}: "
                    f"miss-upper cov {row['miss_upper_coverage']:.3f} "
                    f"(target {row['miss_upper_target']:.2f}), bound cov {row['bound_coverage']:.3f} "
                    f"(target {row['bound_target']:.2f}), mean m_up {row['mean_miss_upper']:.3f}, "
                    f"mean bound {row['mean_bound']:.3f}, vacuous {row['vacuous_share']:.3f}")
            print(line, flush=True)
            log.append(line)
    meta = {"task": "P14-110", "n_decisions": a.n, "check_rate": a.rate, "delta": a.delta,
            "p_abstain": P_ABSTAIN, "p_wrong_commit": P_WRONG, "true_wrong_rate": P_WRONG_ITEM,
            "user_on_right_commit": P_RIGHT, "user_on_wrong_commit": "accept with p = m, else correct 0.8 / delete 0.2",
            "seconds": round(time.time() - t0, 1), "results": res}
    (out / "results.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    (out / "run.log").write_text("\n".join(log) + f"\n{meta['seconds']} s\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
