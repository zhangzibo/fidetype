"""P14-110: the accept audit end to end on synthetic data with a known miss rate. CPU only, no real data.

Each replicate runs the typing page session (fidetype.typing_ui.session.TypingSession) with check items on, writes a
real feedback file (FeedbackWriter), and computes fidetype.typing_ui.accept_audit.accept_audit on it. Every decision
carries input times (t_start, t_end) on a fake clock, so the session's link rule runs as with a live source. A
simulated user accepts a wrong commit with probability ``m`` (the true miss rate) and otherwise corrects or deletes
it; a right commit is accepted, left alone, or (in most settings) deleted by mistake. Coverage = share of replicates
with (a) miss upper bound >= m, the daily miss rate that the bound needs (target >= 1 - delta/2; also reported
against m_check, the rate on check items) and (b) audit-corrected bound >= the true wrong-commit
rate P(wrong) of free use (target >= 1 - delta). "informative" = share of replicates that pass the export gate.

Settings:

* ``random-subset``: check items behave like free use (m_check = m).
* ``copy-effect``: the user misses half as many errors on check items (m_check = m / 2). It breaks the assumption
  that check items are a random part of free use.
* ``tight``: no false deletes of right commits, with silent_as_accept: the feedback bound is then close to the true
  rate, so the corrected bound is tight. Run with and without the copy effect, with 3x more decisions
  (--tight-factor), so that the miss bound is close to m_check.
* ``wrong-link``: in 30 % of check items the prompt appears while the user is in the middle of a free-use sentence.
  The user takes that result as the answer to the prompt and rejects it (corrects it to the prompt or deletes it),
  then types the prompt. In 10 % of the real attempts the segment starts less than 0.4 s after the prompt.
  ``new`` = the session's link rule; ``naive`` = the earlier rule (the next final decision gets the check item),
  emulated by a subclass, for comparison.

Each setting runs without ``silent_as_accept`` (a commit left alone counts as wrong: a loose bound) and with it,
except ``tight`` (with it only). Seeds do not overlap for any --reps value below 5e7: setting i, replicate r uses
user seed (i + 1) * 1e8 + 2r and check seed (i + 1) * 1e8 + 2r + 1.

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
from runpy import run_path as _run_path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from fidetype.typing_ui.accept_audit import accept_audit  # noqa: E402
from fidetype.typing_ui.feedback import FeedbackWriter  # noqa: E402
from fidetype.typing_ui.session import CheckItems, TypingSession  # noqa: E402

_staged = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]

DAILY = ("i am hungry", "call the nurse please", "open the curtains", "i want to sleep now", "is it raining",
         "bring me the book", "i feel much better", "turn on the light")
P_ABSTAIN = 0.10   # the guard types nothing
P_WRONG = 0.15     # a commit is wrong
P_WRONG_ITEM = (1 - P_ABSTAIN) * P_WRONG  # true wrong-commit rate per item (free use)
P_RIGHT = {"accept": 0.70, "silent": 0.25, "delete": 0.05}  # the user on a right commit
P_RIGHT_TIGHT = {"accept": 0.75, "silent": 0.25, "delete": 0.0}
P_MID = 0.30       # wrong-link: the prompt appears in the middle of a free-use sentence
P_NEAR = 0.10      # wrong-link: a real attempt starts less than 0.4 s after the prompt
SEED_STRIDE = 10 ** 8


class Clock:
    def __init__(self) -> None:
        self.t = 1_000.0

    def __call__(self) -> float:
        return self.t


class NaiveSession(TypingSession):
    """The earlier link rule: the next final decision gets the waiting check item (for comparison only)."""

    def _link_check(self, e, event):
        _, lead = super()._link_check(e, event)  # keeps the clock offset up to date
        return ("sure", lead) if self.check is not None else (None, None)


def corrupt(text: str, rng: random.Random) -> str:
    w = text.split()
    i = rng.randrange(len(w))
    w[i] = w[i][::-1] + "x"
    return " ".join(w)


def simulate(path: Path, *, n: int, m: float, m_check: float, rate: float, seed: int, check_seed: int,
             p_right: dict, wrong_link: bool = False, naive: bool = False) -> None:
    """One replicate: ``n`` decisions of the page into the feedback file ``path``."""
    rng = random.Random(seed)
    clock = Clock()
    w = FeedbackWriter(path, fsync=False)
    cls = NaiveSession if naive else TypingSession
    s = cls(feedback=w, check_items=CheckItems(rate=rate, seed=check_seed), clock=clock)
    seen: set[str] = set()
    carry: str | None = None  # naive rule: the check item went to the wrong decision; the user still types it
    for i in range(n):
        vis = s.check
        mid = False
        if carry is not None:
            role, intended = "attempt", carry
            carry = None
            if vis is not None:
                seen.add(vis["id"])
        elif vis is not None and vis["id"] not in seen:
            seen.add(vis["id"])
            mid = wrong_link and rng.random() < P_MID
            role, intended = ("mid", rng.choice(DAILY)) if mid else ("attempt", vis["prompt"])
        elif vis is not None:
            role, intended = "attempt", vis["prompt"]
        else:
            role, intended = "daily", rng.choice(DAILY)
        if role == "mid":
            t0 = float(vis["t"]) - rng.uniform(0.0, 1.5)  # the segment started before the prompt
        elif role == "attempt":
            near = wrong_link and rng.random() < P_NEAR
            t0 = clock.t + (rng.uniform(0.0, 0.4) if near else rng.uniform(0.6, 2.0))
        else:
            t0 = clock.t + rng.uniform(0.3, 2.0)
        t1 = t0 + rng.uniform(1.5, 3.0)
        clock.t = max(clock.t, t1 + rng.uniform(0.05, 0.3))
        ev = {"type": "trust_decision", "is_final": True, "session": "sim", "seq": i, "utterance": i,
              "p_top1": 0.9, "score_semantics": "calibrated_prob", "input": {"t_start": t0, "t_end": t1}}
        if rng.random() < P_ABSTAIN:
            ev.update(action="ABSTAIN", shown=[])
            wrong = None
        else:
            wrong = rng.random() < P_WRONG
            ev.update(action="COMMIT", complete=True, shown=[corrupt(intended, rng) if wrong else intended])
        e = s.add_decision(ev)
        if role == "mid" and (s.check is None or s.check["id"] != vis["id"]):
            carry = vis["prompt"]  # the naive rule linked the check item here
        if wrong is None:
            continue
        if role == "mid":  # the user takes it as the answer to the prompt and rejects it
            if rng.random() < 0.8:
                s.act("correct", e.id, text=vis["prompt"])
            else:
                s.act("delete", e.id)
        elif wrong:
            if rng.random() < (m_check if role == "attempt" else m):
                s.act("accept", e.id)
            elif rng.random() < 0.8:
                s.act("correct", e.id, text=intended)
            else:
                s.act("delete", e.id)
        else:
            u = rng.random()
            if u < p_right["accept"]:
                s.act("accept", e.id)
            elif u >= p_right["accept"] + p_right["silent"]:
                s.act("delete", e.id)
    w.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=500)
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--rate", type=float, default=0.2)
    ap.add_argument("--delta", type=float, default=0.1)
    ap.add_argument("--tight-factor", type=int, default=3, help="tight settings use n * this many decisions")
    ap.add_argument("--only", help="run only the settings whose name starts with this text (trials)")
    a = ap.parse_args(argv)
    if not 0 < a.reps < SEED_STRIDE // 2:
        raise SystemExit("--reps must be in 1 .. 5e7 (seeds must not overlap)")
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    t0 = time.time()
    # (name, m, m_check, silent_as_accept, p_right, wrong_link, naive, n)
    n, nt = a.n, a.n * a.tight_factor
    sc = [("random-subset", m, m, sil, P_RIGHT, False, False, n) for sil in (False, True) for m in (0.1, 0.3, 0.5)]
    sc += [("copy-effect", 0.3, 0.15, sil, P_RIGHT, False, False, n) for sil in (False, True)]
    sc += [("tight", 0.3, 0.3, True, P_RIGHT_TIGHT, False, False, nt),
           ("tight+copy", 0.3, 0.15, True, P_RIGHT_TIGHT, False, False, nt)]
    sc += [(f"wrong-link {'naive' if nv else 'new'}", 0.3, 0.3, sil, P_RIGHT, True, nv, n)
           for nv in (True, False) for sil in (False, True)]
    if a.only:
        sc = [x for x in sc if x[0].startswith(a.only)]
    res, log = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for idx, (name, m, mc, sil, pr, wl, nv, nd) in enumerate(sc):
            cov_m = cov_mc = cov_b = vac = inf = 0
            mu, bu, used, wia, unc = [], [], [], [], []
            for r in range(a.reps):
                seed = (idx + 1) * SEED_STRIDE + 2 * r
                p = Path(tmp) / f"{idx}-{r}.jsonl"
                simulate(p, n=nd, m=m, m_check=mc, rate=a.rate, seed=seed, check_seed=seed + 1, p_right=pr,
                         wrong_link=wl, naive=nv)
                rep = accept_audit(p, delta=a.delta, silent_as_accept=sil)
                # (2026-12-03, D-19: the export path with accepts after an audit was removed; accepts never go to
                # a calibration. The audit numbers of this script do not depend on it.)
                p.unlink()
                cov_m += rep["miss"]["upper"] >= m
                cov_mc += rep["miss"]["upper"] >= mc
                cov_b += rep["bound"]["upper"] >= P_WRONG_ITEM
                vac += rep["bound"]["vacuous"]
                inf += rep["informative"]
                mu.append(rep["miss"]["upper"])
                bu.append(rep["bound"]["upper"])
                used.append(rep["counts"]["used"])
                wia.append(rep["counts"]["answered_wrong"])
                unc.append(rep["counts"]["uncertain_link"])
            k = a.reps
            row = {"setting": name, "n_decisions": nd, "m_daily": m, "m_check": mc, "silent_as_accept": sil,
                   "p_right": pr,
                   "wrong_link": wl, "naive_link_rule": nv, "reps": k,
                   "seeds": [(idx + 1) * SEED_STRIDE, (idx + 1) * SEED_STRIDE + 2 * k - 1],
                   "miss_upper_coverage": cov_m / k, "miss_upper_coverage_of_m_check": cov_mc / k,
                   "miss_upper_target": 1 - a.delta / 2,
                   "bound_coverage": cov_b / k, "bound_target": 1 - a.delta,
                   "mean_miss_upper": sum(mu) / k, "mean_bound": sum(bu) / k, "vacuous_share": vac / k,
                   "informative_share": inf / k, "mean_check_items_used": sum(used) / k,
                   "mean_answered_wrong": sum(wia) / k, "mean_uncertain_link": sum(unc) / k}
            res.append(row)
            line = (f"{name:20s} sil={int(sil)} m={m:.2f} m_check={mc:.2f}: miss cov {row['miss_upper_coverage']:.3f}"
                    f" bound cov {row['bound_coverage']:.3f} mean m_up {row['mean_miss_upper']:.3f} mean bound "
                    f"{row['mean_bound']:.3f} vacuous {row['vacuous_share']:.3f} informative "
                    f"{row['informative_share']:.3f} uncertain {row['mean_uncertain_link']:.1f}")
            print(line, flush=True)
            log.append(line)
    meta = {"task": "P14-110", "n_decisions": a.n, "check_rate": a.rate, "delta": a.delta,
            "p_abstain": P_ABSTAIN, "p_wrong_commit": P_WRONG, "true_wrong_rate": P_WRONG_ITEM,
            "user_on_right_commit": P_RIGHT, "user_on_right_commit_tight": P_RIGHT_TIGHT,
            "user_on_wrong_commit": "accept with p = m (m_check on check attempts), else correct 0.8 / delete 0.2",
            "wrong_link": {"p_mid": P_MID, "p_near": P_NEAR, "min_lead_s": CheckItems().min_lead_s},
            "seconds": round(time.time() - t0, 1), "results": res}
    with _staged(out / "results.json") as _tmp:
        _tmp.write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    (out / "run.log").write_text("\n".join(log) + f"\n{meta['seconds']} s\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
