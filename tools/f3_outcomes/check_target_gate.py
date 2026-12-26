"""Opt-in generated CPU checks. Use a masked single-thread Torch process."""

from itertools import product
import math
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock


def pool_for(b):
    sessions, cues = [], {}
    for date, n in zip(h._DATES, h._COUNTS):
        ts = np.arange(n * 7 + 1) * 0.02
        trials = []
        for i in range(n):
            key = h.Key(date, i, len(sessions) * 100 + i)
            trials.append(h.Trial(key, ts[7*i], ts[7*i + 4 + i % 4]))
            if i < b:
                cues[key] = "A" * (1 + i % 3) + ">~"
        sessions.append(h.Session(date, ts, tuple(trials)))
    sessions = tuple(sessions)

    def bins(key, lo, hi):
        assert key in cues
        return key, np.zeros((hi-lo, 192), dtype=np.uint8)

    return prepare(sessions, b, lambda k: (k, cues[k]), bins, f3=f3,
                   metadata_sha256=h.metadata_digest(sessions),
                   prefix_sha256=h.reference_digest(tuple(cues.items())))


def slot(b=3, j=None, attempt=0, arm="R"):
    return dict(arm=arm, budget=b, seed=64, j=j, attempt=attempt)


def history(p):
    b, j = p["budget"], p["j"]
    step = {3: 500, 12: 800, 24: 1100}[b]
    order = list(range(5*b)) if j is None else e1.derangement(
        5*b, np.random.default_rng([p["seed"], 77+j])).tolist()
    return dict(pending=p.copy(), step=step, losses=[2.] * step, draw=order)


def gate(pool, p, state):
    return target_gate(pool, p, state=state, controls=controls, f3=f3)


class GateChecks(unittest.TestCase):
    def test_assigned_prior_across_budgets_arms_and_retries(self):
        for b in (3, 12, 24):
            pool = pool_for(b)
            lengths = [2 * (4 + i % 4) for i in range(b)] * 5
            priors = set()
            for j in (None, 0, 1, 2):
                order = history(slot(b, j))["draw"]
                expected = f3.prior_loss([pool.labels[k] for k in order], lengths)
                priors.add(expected)
                for a, arm in product(range(3), ("R", "E0", "E")):
                    p = slot(b, j, a, arm)
                    state = history(p)
                    result = gate(pool, p, state)
                    self.assertLessEqual(result.keys(), FIELDS)
                    self.assertEqual(result["prior_loss"], expected)
                    self.assertEqual(result["final_train_loss"], 2.)
                    self.assertIs(result["trained"], f3.trained_rule(2., expected, {"trained_margin": 1.}))
                    self.assertEqual(result["n_train"], 5*b)
                    self.assertEqual(result["steps"], state["step"])
                    self.assertEqual(result["attempt"], a)
                    self.assertIs(result["label_deranged"], j is not None)
            self.assertGreater(len(priors), 1)

    def test_scheduled_window_and_boundary(self):
        p, pool = slot(), pool_for(3)
        state = history(p)
        limit = gate(pool, p, state)["prior_loss"] + 1.
        for loss, trained in ((limit, True), (math.nextafter(limit, math.inf), False), (None, False)):
            state["losses"] = [99.] * 400 + [loss] + [None] * 99
            result = gate(pool, p, state)
            self.assertEqual(result["final_train_loss"], loss)
            self.assertIs(result["trained"], trained)
        state["losses"][-1] = 3.
        state["losses"][-99] = 1.
        self.assertEqual(gate(pool, p, state)["final_train_loss"], 2.)

    def test_reject_wrong_progress_or_history(self):
        p, pool = slot(), pool_for(3)
        state = history(p)
        for step in (499, 501, 500.):
            with self.assertRaises(ValueError):
                gate(pool, p, dict(state, step=step, losses=[1.] * int(step)))
        for losses in ([1.] * 499, [1.] * 501, [math.nan] + [1.] * 499, [1.] * 499 + [math.inf],
                       [True] * 500, [-1.] * 500, [sys.float_info.max] * 500):
            with self.assertRaises(ValueError):
                gate(pool, p, dict(state, losses=losses))

    def test_reject_slot_and_draw_drift(self):
        pool, p = pool_for(3), slot(3, 0, 1)
        state = history(p)
        for change in (dict(arm="E"), dict(seed=60), dict(attempt=0), dict(attempt=True),
                       dict(j=False), dict(j=2), dict(budget=12), dict(control="C1")):
            with self.assertRaises(ValueError):
                gate(pool, p | change, state)
        for draw in (list(range(15)), history(slot(3, 2))["draw"], state["draw"][:-1], [0]*15):
            with self.assertRaises(ValueError):
                gate(pool, p, dict(state, draw=draw))
        for change in (dict(seed=65), dict(attempt=3), dict(j=3), dict(arm="X")):
            with self.assertRaises(ValueError):
                gate(pool, p | change, dict(state, pending=p | change))

    def test_reject_subset_and_infeasible_derangement_before_prior(self):
        pool, p = pool_for(3), slot(3, 1)
        state = history(p)
        stub = Mock()
        k = state["draw"][0]
        labels, minimum = list(pool.labels), list(pool.minimum)
        labels[k], minimum[k] = (1,) * 5, 9  # destination has eight frames
        for broken in (pool._replace(bins=pool.bins[:-1]), pool._replace(labels=pool.labels[:-1]),
                       pool._replace(labels=tuple(labels), minimum=tuple(minimum)), pool_for(12)):
            with self.assertRaises(ValueError):
                target_gate(broken, p, state=state, controls=controls, f3=stub)
        stub.prior_loss.assert_not_called()

    def test_reject_bad_prior(self):
        pool, p = pool_for(3), slot()
        for value in (None, False, -1., math.nan, math.inf):
            stub = Mock()
            stub.prior_loss.return_value = value
            with self.assertRaises(ValueError):
                target_gate(pool, p, state=history(p), controls=controls, f3=stub)
            stub.trained_rule.assert_not_called()


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import numpy as np
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.version.cuda or torch.version.hip
            or torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.f3_outcomes import h2_admission as h
    from tools.f3_outcomes.check_session_target import _isolated, EXP, F3
    from tools.f3_outcomes.session_report import FIELDS
    from tools.f3_outcomes.target_batch import prepare
    from tools.f3_outcomes.target_gate import target_gate

    f3 = _isolated(F3 / "f3s.py", ("norm_stats", "prior_loss", "trained_rule"),
                   torch=torch, F=torch.nn.functional, math=math, np=np)
    controls = _isolated(EXP / "2026-12-17-training-controls/controls.py", ("assignment",), np=np)
    e1 = _isolated(EXP / "2026-11-19-p15-08-e1-cross-body/e1.py", ("derangement",), np=np)
    unittest.main(argv=["check_target_gate"])
