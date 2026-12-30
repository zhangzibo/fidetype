"""Opt-in generated CPU checks. One writer process exits 3, a fresh reader resumes."""

import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


STUDY = "b" * 64
HERE = Path(__file__).resolve().parent


def fixtures(name):
    # Reuse the opt-in scripts' frozen helper injection and tiny generated inputs.
    with patch.object(unittest, "main"):
        return SimpleNamespace(**runpy.run_path(str(HERE / name), run_name="__main__"))


def source_args(now):
    return dict(new_model=s.new_model, sampler=SimpleNamespace(batch_at=s.draw), lr_at=s.lr_at, now_ns=now)


def context():
    history = ()
    for failed in (False, False, False, True):
        job = t.start(history, open_slot=lambda p, src: t.resumed(p, src, failed=failed))
        history += (job.finish(**t.held),)
    pins = r.Pins(STUDY, t.SOURCE, t.report.evidence_digest(t.roster, history))
    return dict(history=history, pool=t.pool, pins=pins, roster=t.roster, f3=t.f3, controls=t.controls)


def model():
    return t.f3.Net(t.e1.TrunkCfg(), {"h2": (192, 5)})


def start(ctx, now):
    clock = t.Clock(now, state=dict(source_ns=1, total_ns=5, phase="target"))
    job = r.Target(**ctx, open_slot=lambda p, src: t.resumed(p, src, k=797), clock=clock)
    assert job.progress["pending"] == dict(arm="R", budget=12, seed=60, j=0, attempt=1)
    job.step()
    with patch.object(torch.nn.functional, "ctc_loss", return_value=torch.tensor(float("nan"))):
        assert job.step().skipped == 2  # one synthetic prior skip plus this real skip
    return job, clock


def trace(root=None, receipts=None):
    now = 0
    ctx = context()
    args = source_args(lambda: now)
    if receipts is None:
        fit = s.SourceFit(**args)
        fit.step()
        job, clock = start(ctx, lambda: now)
        now = 17
        if root is not None:
            for active in (fit.clock, clock):
                active.request("pause")
                assert active.exit_code == 3
            a = r.save_source(root / "source", fit, study_sha256=STUDY, replace_retry=replace)
            b = r.save_target(root / "target", job, replace_retry=replace)
            return a, b
    else:
        now = 50 * s.HOUR
        a, b = (r.Receipt(*fields) for fields in receipts)
        torch.rand(19)
        fit = r.restore_source(root / "source", study_sha256=STUDY, expected=a, **args)
        job, clock = r.restore_target(root / "target", expected=b, now_ns=lambda: now, new_model=model, **ctx)
        assert fit.clock.snapshot() == a.clock and clock.snapshot() == b.clock
        assert job.progress["step"] == 799 and job.progress["losses"].count(None) == 2
    now += 5
    first, second = fit.step(), job.step()
    assert second.step == 800 and second.skipped == 2 and second.loss is not None
    _, pin = t.target_state.capture(job.model, job.opt, job.progress, controls=t.controls, f3=t.f3)
    attempt = job.finish(**t.held)
    return [list(first), fit.snapshot()[1], list(second), pin, clock.snapshot(),
            t.report.evidence_digest(t.roster, (attempt,)), job.replay[1]]


class Checks(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="p1567-check-"))).resolve()
        self.assertNotIn(HERE.parents[1], self.root.parents)
        self.path = self.root / "checkpoint"

    def test_exit_three_and_restart_both(self):
        boot = ("import sys, runpy; sys.path.insert(0, sys.argv.pop(1)); "
                "import torch; torch.set_num_threads(1); torch.set_num_interop_threads(1); "
                "runpy.run_path(sys.argv.pop(1), run_name='__main__')")
        cmd = [sys.executable, "-I", "-B", "-c", boot, str(Path(torch.__file__).resolve().parents[1]),
               str(Path(__file__).resolve()), "--child"]

        def child(receipts, code):
            request = json.dumps([self.root.name, receipts])
            result = subprocess.run(cmd, input=request, capture_output=True, text=True, timeout=90)
            self.assertEqual(result.returncode, code)
            return json.loads(result.stdout)

        pins = child(None, 3)
        self.assertEqual(child(pins, 0), trace())

    def test_source_periodic_save_and_failed_replace(self):
        now = 0
        args = source_args(lambda: now)
        fit = s.SourceFit(**args)
        fit.step()
        now = s.SAVE_NS
        first = r.save_source(self.path, fit, study_sha256=STUDY, replace_retry=replace)
        self.assertEqual(fit.clock.signal, "save")
        fit.clock.saved(first.clock)
        fit.step()
        now *= 2
        with self.assertRaises(OSError):
            r.save_source(self.path, fit, study_sha256=STUDY, replace_retry=Mock(side_effect=OSError),
                          previous=first)
        self.assertEqual(fit.clock.signal, "save")
        old = r.restore_source(self.path, expected=first, study_sha256=STUDY, **args)
        self.assertEqual(old.losses, fit.losses[:1])
        latest = r.save_source(self.path, fit, study_sha256=STUDY, previous=first, replace_retry=replace)
        with self.assertRaises(ValueError):
            r.restore_source(self.path, expected=first, study_sha256=STUDY, **args)
        with self.assertRaises(ValueError):
            r.save_source(self.path, old, study_sha256=STUDY, previous=latest, replace_retry=replace)
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_final_source_file_feeds_handoff_gate(self):
        from tools.f3_outcomes.stage_zero import _CONFIG

        now = 0
        snap, pin = s.boundary(30_000)  # artificial counters and history
        fit = s.restore(snap, expected_sha256=pin, **source_args(lambda: now))
        first = r.save_source(self.path, fit, study_sha256=STUDY, replace_retry=replace)
        with self.assertRaises(ValueError):
            r.load_source(self.path, study_sha256="c"*64, expected=first)
        state = r.load_source(self.path, study_sha256=STUDY, expected=first)
        counts = dict(users=108, excluded_users=8, train_users=100, train_sessions=1036,
                      train_frames=1036*420, train_keys=3108)
        receipt, gate = r.source_gate.complete(
            state, expected_sha256=first.snapshot_sha256, source=counts, config_sha256=_CONFIG,
            admission_sha256=s.digest([counts, _CONFIG]), new_model=s.new_model, lr_at=s.lr_at, now_ns=lambda: now)
        self.assertEqual(receipt["source_sha256"], pin)
        now = s.SAVE_NS
        saved = r.save_source(self.path, gate, study_sha256=STUDY, previous=first, replace_retry=replace)
        self.assertNotEqual(saved.snapshot_sha256, pin)
        updated = gate.saved(expected_sha256=saved.snapshot_sha256, published=True)
        self.assertEqual(updated["source_sha256"], saved.snapshot_sha256)

    def test_target_identity_clock_and_evidence(self):
        ctx = context()
        job, _ = start(ctx, lambda: 0)
        receipt = r.save_target(self.path, job, replace_retry=replace)
        factory = Mock(side_effect=model)
        args = dict(ctx, expected=receipt, new_model=factory, now_ns=lambda: 0)
        for key in r.Pins._fields:
            bad = ctx["pins"]._replace(**{key: "d" * 64})
            with self.assertRaises(ValueError):
                r.restore_target(self.path, **dict(args, pins=bad))
        for change in (dict(history=ctx["history"][:-1]),
                       dict(expected=receipt._replace(snapshot_sha256="0"*64)),
                       dict(expected=receipt._replace(clock=dict(receipt.clock, total_ns=4)))):
            with self.assertRaises(ValueError):
                r.restore_target(self.path, **(args | change))
        factory.assert_not_called()
        receipt = r.save_target(self.path, job, previous=receipt, replace_retry=replace)
        with torch.no_grad():
            job.model.head.bias.add_(1)
        with self.assertRaises(ValueError):
            r.save_target(self.path, job, previous=receipt, replace_retry=replace)
        with self.assertRaisesRegex(RuntimeError, "cap"):
            r.restore_target(self.path, **dict(args, expected=receipt, now_ns=iter([0, 24 * s.HOUR]).__next__))
        factory.assert_not_called()

    def test_invalid_progress_even_with_replaced_file_digest(self):
        ctx = context()
        job, _ = start(ctx, lambda: 0)
        pin = r.save_target(self.path, job, replace_retry=replace)
        for i, key in enumerate(("pending", "draw", "step", "losses")):
            record = r.session_store.load(self.path, expected_sha256=pin.file_sha256)
            p = record["snapshot"]["state"]["progress"]
            p[key] = dict(pending=dict(p["pending"], attempt=0), draw=list(range(60)),
                          step=798, losses=p["losses"][:-1] + [0.3])[key]
            path = self.root / str(i)
            changed = r.session_store.save(path, record, replace_retry=replace)
            with self.assertRaises(ValueError):
                r.restore_target(path, **ctx, expected=pin._replace(file_sha256=changed),
                                 new_model=model, now_ns=lambda: 0)

    def test_failure_cannot_publish(self):
        ctx = context()
        job, clock = start(ctx, lambda: 0)
        with job.opt.register_step_post_hook(Mock(side_effect=ArithmeticError)), self.assertRaises(ArithmeticError):
            job.step()
        self.assertEqual(clock.signal, "error")
        with self.assertRaises(ValueError):
            r.save_target(self.path, job, replace_retry=replace)
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import torch

    if (not __debug__ or torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(HERE.parents[1]))
    from tools.f3_outcomes import session_restart as r

    s = fixtures("check_source_fit.py")
    t = fixtures("check_target_attempt.py")
    replace = runpy.run_path(str(HERE.parents[1] / "src/fidetype/utils/atomic.py"))["replace_retry"]
    with patch.multiple(s.sampling, BATCH=2, WINDOW=16):
        if sys.argv[1:] == ["--child"]:
            folder, pins = json.load(sys.stdin)
            temp = Path(gettempdir()).resolve()
            root = (temp / folder).resolve()
            assert root.parent == temp and root.name.startswith("p1567-check-") and HERE.parents[1] not in root.parents
            print(json.dumps(trace(root, pins)))
            raise SystemExit(3 if pins is None else 0)
        unittest.main(argv=["check_session_restart"])
