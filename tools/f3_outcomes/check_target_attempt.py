"""Opt-in P15-67 CPU integration. Generated histories and tiny resumed networks."""
from dataclasses import field
import math
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock


SOURCE = "a" * 64


def fixture():
    sessions, train, test = [], {}, {}
    for i, (date, n) in enumerate(zip(h._DATES, h._COUNTS)):
        ts = np.arange(n * 4 + 1) * 0.02
        trials = tuple(h.Trial(h.Key(date, k, i * 100 + k), ts[k*4], ts[k*4+4]) for k in range(n))
        sessions.append(h.Session(date, ts, trials))
        train.update((t.key, "az"[t.key.row % 2]) for t in trials[:12])
        for t in trials[-10:]:
            test[t.key] = "z" if len(test) < 37 else "a"
    sessions = tuple(sessions)
    metadata = h.metadata_digest(sessions)

    def bins(k, lo, hi):
        return k, np.full((hi - lo, 192), k.row, np.uint8)

    pool = prepare(sessions, 12, lambda k: (k, train[k]), bins, metadata_sha256=metadata,
                   prefix_sha256=h.reference_digest(tuple(train.items())), f3=f3)
    held = dict(sessions=sessions, read_test=lambda k: (k, test[k]), read_bins=bins,
                metadata_sha256=metadata, test_sha256=h.reference_digest(tuple(test.items())))
    return pool, tuple((k.uid, 1) for k in test), held


def resumed(p, source, *, k=800, failed=False):
    # Synthetic boundary state only. Constant heads exercise both C1 and the
    # conditional C2 schedule independently of the artificial training history.
    assert source == (None if p["arm"] == "R" else SOURCE)
    torch.manual_seed(p["seed"] + 1000 * p["attempt"])
    model = f3.Net(e1.TrunkCfg(), {"h2": (192, 5)})
    with torch.no_grad():
        model.head.weight.zero_()
        model.head.bias.zero_()
        model.head.bias[h._TOKENS["z" if p["j"] is None else "a"]] = 9.6
    opt = f3.R8.make_optim(model, 0.01, 0.001)
    losses = [None] + [99.0 if failed else 0.1] * (k - 1)
    for g in opt.param_groups:
        g["lr"] = e1.lr_at(k - 1, 800, 0.001, 1e-6, 100)
        for v in g["params"]:
            opt.state[v] = dict(step=torch.tensor(float(k - 1)), exp_avg=torch.zeros_like(v),
                                exp_avg_sq=torch.full_like(v, 1e-4))
    draw = list(range(60)) if p["j"] is None else controls.assignment(12, p["seed"], p["j"])
    return model, opt, dict(pending=p, draw=draw, losses=losses, step=k)


def start(history=(), **kwargs):
    args = dict(roster=roster, evidence_sha256=report.evidence_digest(roster, history),
                source_sha256=SOURCE, open_slot=resumed, controls=controls, f3=f3,
                clock=Clock(lambda: 0, state=dict(source_ns=1, total_ns=1, phase="target")))
    return TargetAttempt(history, pool, **(args | kwargs))


class Checks(unittest.TestCase):
    def test_two_steps_with_pause_and_boundary_resume(self):
        clock = Clock(lambda: 0, state=dict(source_ns=1, total_ns=1, phase="target"))
        job = start(open_slot=lambda p, s: resumed(p, s, k=798), clock=clock)
        with self.assertRaises(ValueError):
            job.finish(**held)
        self.assertEqual(job.step().step, 799)
        clock.request("pause")
        state = job.progress
        with self.assertRaisesRegex(RuntimeError, "pause"):
            job.step()
        self.assertEqual(job.progress, state)
        boundary = job.model, job.opt, state
        other = start(open_slot=lambda p, s: boundary, clock=Clock(lambda: 100, state=clock.snapshot()))
        update = other.step()
        self.assertEqual((update.step, update.skipped), (800, 1))
        self.assertEqual(other.progress["losses"], state["losses"] + [update.loss])
        self.assertEqual(other.opt.state[other.model.head.bias]["step"].item(), 799)
        with self.assertRaises(ValueError):
            other.step()
        a = other.finish(**held)
        self.assertTrue(a.result["trained"])
        self.assertEqual((len(a.trials), len(a.c1)), (50, 50))
        self.assertEqual(other.replay[1]["arm"], "E0")
        with self.assertRaises(ValueError):
            other.finish(**held)

    def test_checkpointed_derangement_retry_matches_uninterrupted(self):
        history = ()
        for failed in (False, False, False, True):
            job = start(history, open_slot=lambda p, s: resumed(p, s, failed=failed))
            history += (job.finish(**held),)

        def near_end(p, source):
            return resumed(p, source, k=798)

        def capture(job):
            return target_state.capture(job.model, job.opt, job.progress, f3=f3, controls=controls)

        baseline = start(history, open_slot=near_end)
        now = 0
        clock = Clock(lambda: now, state=dict(source_ns=1, total_ns=5, phase="target"))
        paused = start(history, open_slot=near_end, clock=clock)
        self.assertEqual(paused.progress["pending"], dict(arm="R", budget=12, seed=60, j=0, attempt=1))
        self.assertEqual(paused.step(), baseline.step())
        now = 17
        clock.request("pause")
        checkpoint, pin = capture(paused)
        self.assertEqual(checkpoint["progress"]["step"], 799)
        fresh = Clock(lambda: 10000, state=clock.snapshot())

        def restore(p, source):
            self.assertIsNone(source)
            return target_state.restore(checkpoint, expected_sha256=pin, pending=p,
                                        new_model=lambda: f3.Net(e1.TrunkCfg(), {"h2": (192, 5)}),
                                        f3=f3, controls=controls)

        other = start(history, open_slot=restore, clock=fresh)
        self.assertEqual(fresh.snapshot()["total_ns"], 22)
        self.assertIsNot(other.model, paused.model)
        self.assertIsNot(other.opt, paused.opt)
        self.assertEqual(other.step(), baseline.step())
        self.assertEqual(capture(other)[1], capture(baseline)[1])
        self.assertEqual(capture(paused)[1], pin)
        result = other.finish(**held)
        self.assertIsInstance(result, report.Attempt)
        self.assertEqual(result, baseline.finish(**held))
        self.assertEqual(other.replay, baseline.replay)
        self.assertEqual(other.replay[1], dict(arm="R", budget=12, seed=60, j=1, attempt=0))

    def test_retry_transfers_and_conditional_draw(self):
        history = ()
        for arm, j, retry, fail in (("R", None, 0, True), ("R", None, 1, False),
                                    ("E0", None, 0, False), ("E", None, 0, False), ("R", 0, 0, False)):
            job = start(history, open_slot=lambda p, s: resumed(p, s, failed=fail))
            a = job.finish(**held)
            r = a.result
            self.assertEqual((r["arm"], r["j"], r["attempt"], r["trained"]), (arm, j, retry, not fail))
            self.assertEqual(r["init_seed"], 60 + 1000 * retry)
            self.assertEqual(r["source_sha256"], None if arm == "R" else SOURCE)
            self.assertEqual(r["copy_head"], arm == "E")
            history += (a,)
            if fail:
                self.assertFalse(job.replay[0])
            else:
                self.assertIs(job.replay[0][r["run"].removesuffix("-a1")], r)
        self.assertEqual(job.replay[1], dict(arm="R", budget=12, seed=60, j=1, attempt=0))
        self.assertEqual((r["test_cer_final"], a.c1), (0.74, ()))
        with self.assertRaises(ValueError):
            start(history, source_sha256="b" * 64)

    def test_three_failures_retain_zero_only_after_exhaustion(self):
        history = ()
        for a in range(3):
            job = start(history, open_slot=lambda p, s: resumed(p, s, failed=True))
            history += (job.finish(**held),)
            retained, pending = job.replay
            self.assertEqual(history[-1].result["attempt"], a)
            if a < 2:
                self.assertEqual((retained, pending["attempt"]), ({}, a + 1))
        self.assertEqual(list(retained.values()), [history[0].result])
        self.assertEqual(pending["arm"], "E0")

    def test_final_update_crosses_cap(self):
        now = 0
        clock = Clock(lambda: now, state=dict(source_ns=1, total_ns=24 * HOUR - 1, phase="target"))
        job = start(clock=clock, open_slot=lambda p, s: resumed(p, s, k=799))

        def cross(*args):
            nonlocal now
            now += 2

        with job.opt.register_step_post_hook(cross):
            job.step()
        self.assertEqual(job.progress["step"], 800)
        with self.assertRaisesRegex(RuntimeError, "cap"):
            job.finish(**held)
        self.assertIsNone(job.replay)

    def test_cap_each_boundary_and_credit_only_complete(self):
        for remaining in range(5):
            now = 0

            def tick():
                nonlocal now
                now += 1
                return now

            # Two ticks per operation, admission and completion.
            clock = Clock(tick, state=dict(source_ns=1, total_ns=24 * HOUR - 2 * remaining, phase="target"))
            acquire = Mock(side_effect=resumed)
            if remaining == 0:
                with self.assertRaisesRegex(RuntimeError, "cap"):
                    start(clock=clock, open_slot=acquire)
                acquire.assert_not_called()
                continue
            job = start(clock=clock)
            if remaining < 4:
                with self.assertRaisesRegex(RuntimeError, "cap"):
                    job.finish(**held)
                self.assertIsNone(job.replay)
                self.assertTrue(job.model.training)
            else:
                self.assertIsInstance(job.finish(**held), report.Attempt)
            self.assertTrue(clock.capped)

    def test_refuse_wrong_progress_before_training(self):
        for key, value in (("pending", {}), ("step", 798), ("losses", [math.nan] * 799),
                           ("draw", list(reversed(range(60))))):
            def wrong(p, source):
                m, opt, state = resumed(p, source, k=799)
                return m, opt, state | {key: value}

            with self.assertRaises(ValueError):
                start(open_slot=wrong)
        acquire = Mock()
        with self.assertRaises(ValueError):
            start(open_slot=acquire, evidence_sha256="0" * 64)
        acquire.assert_not_called()

    def test_nonfinite_scoring_never_advances(self):
        job = start()
        with job.model.register_forward_hook(lambda mod, args, lp: lp * math.nan):
            self.assertIsNone(job.finish(**held))
        self.assertIsNone(job.replay)


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import numpy as np
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.version.cuda or torch.version.hip
            or torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1 or not __debug__):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.f3_outcomes import h2_admission as h, session_report as report, target_state
    from tools.f3_outcomes.check_session_target import _isolated, EXP, F3
    from tools.f3_outcomes.session_clock import Clock, HOUR
    from tools.f3_outcomes.target_attempt import TargetAttempt
    from tools.f3_outcomes.target_batch import prepare

    deps = dict(np=np, torch=torch, F=torch.nn.functional, nn=torch.nn, math=math)
    ed = _isolated(EXP / "2026-11-16-p11-01-emg-decoder/emgdec.py",
                   ("CausalBlock", "greedy", "levenshtein"), BLANK=0, **deps)
    path = EXP / "2026-11-19-p15-08-e1-cross-body"
    e1 = _isolated(path / "e1.py", ("augment_w", "pack_batch", "collate", "TrunkCfg", "FTCfg",
                                    "lr_at", "decode", "pooled_cer"), VOCAB=h.VOCAB, field=field, **deps)
    tiny = e1.TrunkCfg(d=8, dilations=(1,))
    e1.TrunkCfg = lambda: tiny
    f3 = _isolated(F3 / "f3s.py", ("SessionLayers", "Net", "normalise", "norm_stats", "attempt_dir",
                                   "prior_loss", "trained_rule", "evaluate"), e1=e1, ED=ed, **deps)
    f3.e1 = e1
    f3.R8 = _isolated(path / "run.py", ("make_optim",), torch=torch)
    steps, arms = {3: 500, 12: 800, 24: 1100}, ("R", "E0", "E")
    controls = _isolated(EXP / "2026-12-17-training-controls/controls.py",
                         ("require", "finite", "assignment", "schedule", "required_slots"),
                         inputs=lambda mode: (list(h._DATES), None), STEPS=steps, ARMS=arms, np=np, math=math)
    controls.STEPS, controls.ARMS = steps, arms
    pool, roster, held = fixture()
    unittest.main(argv=["check_target_attempt"])
