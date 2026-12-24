"""Generated inputs only. Never import the trainer or torch."""
import importlib.util
import json
import math
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("hip_probe", Path(__file__).with_name("probe.py"))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class Scalar(float):
    def norm(self):
        return Scalar(abs(self))

    def clamp_min(self, floor):
        return max(self, floor)

    def __sub__(self, other):
        return Scalar(float(self) - other)


def result(value=1, grad=1):
    return Scalar(value), 2, {"a": Scalar(1), "b": Scalar(grad)}


def signal(batch, value):
    return NS(shape=(batch, 12, 3), requires_grad=True, dtype="fp32", device="cuda", value=value)


def layers():
    weight = NS(new_zeros=Mock(), dtype="fp32", device="cuda")
    return [NS(weight_ih_l0=weight, training=True, train=Mock(), input_size=3, register_forward_pre_hook=Mock(),
               forward=lambda x: ("eager", x.value)) for _ in range(5)]


def capture(grus, samples, num_warmup_iters):
    for g in grus:
        g.forward = lambda x: ("graph", x.value)


class GradientTests(unittest.TestCase):
    def test_static_samples_live_inputs_and_shape_fallback(self):
        model = NS(grus=layers())
        cuda = Mock()
        cuda.make_graphed_callables.side_effect = capture
        hits = p._capture(cuda, model, (8, 12))
        cuda.synchronize.assert_called_once()
        self.assertEqual(cuda.make_graphed_callables.call_args.args[0], tuple(model.grus))
        for g in model.grus:
            g.weight_ih_l0.new_zeros.assert_called_with((8, 12, 3), requires_grad=True)
            self.assertEqual(g.forward(signal(8, 1)), ("graph", 1))
            self.assertEqual(g.forward(signal(8, 7)), ("graph", 7))
            self.assertEqual(g.forward(signal(7, 2)), ("eager", 2))
        self.assertEqual(hits, [2] * 5)
        model.grus[0].training = False
        with self.assertRaises(p.Reject):
            model.grus[0].forward(signal(8, 1))

    def test_fixed_batch_forward_backward_twice(self):
        bench, model, x, loss = Mock(), Mock(), Mock(), Mock()
        x.shape, x.__neg__ = (8, 50), Mock(return_value=-1)
        model.grus = layers()
        bench.build.return_value = model, None
        bench.CFG = dict(seed=0, lookahead_bins=0)
        bench.M.collate.return_value = x, None, None, None, Mock()
        bench.torch.cuda.make_graphed_callables.side_effect = capture
        bench.F.ctc_loss.return_value = loss
        loss.detach.return_value = 2.
        weight = Mock(requires_grad=True)
        model.named_parameters.return_value = [("weight", weight)]
        model.parameters.return_value = [weight]

        def forward(signal_in, *args):
            item = signal(8, 1 if signal_in is x else signal_in)
            for g in model.grus:
                self.assertEqual(g.forward(item), ("graph", item.value))
            output = Mock()
            output.log_softmax.return_value.detach.return_value.float.return_value.cpu.return_value = item.value
            return output

        model.side_effect = forward
        results = p._pair(bench, NS(n_steps=lambda n: 12), range(8), {}, True)
        self.assertEqual([row[0] for row in results], [1, -1])
        self.assertEqual(loss.backward.call_count, 2)
        self.assertEqual(model.zero_grad.call_count, 2)

    def test_noop_graph_api_fails(self):
        with self.assertRaises(p.Reject):
            p._capture(Mock(), NS(grus=layers()), (8, 12))

    def test_output_and_all_gradient_limits(self):
        tol = dict(out_rel_tol=1e-4, grad_rel_tol=1e-3)
        self.assertTrue(p._compare(result(), result(1.00009, 1.0009), tol)["ok"])
        for got in (result(1.00011), result(1, 1.0011)):
            self.assertFalse(p._compare(result(), got, tol)["ok"])
        for got in (result(1, math.nan), result(math.inf), (Scalar(1), 2, {"a": Scalar(1)})):
            with self.assertRaises(p.Reject):
                p._compare(result(), got, tol)

    def test_window_boundaries_and_partial_repeat(self):
        events = []
        cuda = NS(synchronize=lambda: events.append("sync"))
        ticks = iter([0, 50, 51, 76, 77, 87])
        with patch.object(p.time, "perf_counter", lambda: events.append("clock") or next(ticks)):
            losses, times = p._windows(cuda, lambda i: events.append(i) or i, 60, lambda: None)
        self.assertEqual(times, [2, 1])
        self.assertEqual(losses, list(range(60)))
        expected = []
        for start, end in ((0, 25), (25, 50), (50, 60)):
            expected.extend(["sync", "clock", *range(start, end), "sync", "clock"])
        self.assertEqual(events, expected)

    def test_nonfinite_loss_and_bad_time(self):
        for loss, end in ((math.nan, 2), (1, 0), (1, math.inf)):
            with patch.object(p.time, "perf_counter", side_effect=[0, end]), self.assertRaises(p.Reject):
                p._windows(Mock(), lambda i: loss, 25, lambda: None)


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.cuda = Mock()
        self.cuda.make_graphed_callables.side_effect = capture
        self.cuda.get_device_properties.return_value.gcnArchName = "gfx1101:test"
        self.cuda.max_memory_allocated.return_value = 1
        self.b = Mock(DRY=False, TC={"batch": 64, "total_steps": 115000},
                      CFG=dict(seed=0, window=25, lookahead_bins=0, data=dict(item_stride=4),
                               grad_check=dict(items=8, out_rel_tol=1e-4, grad_rel_tol=1e-3),
                               curve_check=dict(floor_factor=3)))
        self.b.torch = NS(cuda=self.cuda, __version__="2.9.1+rocm7.2.1", version=NS(hip="7.2"),
                          backends=NS(cudnn=NS(enabled=False)))
        self.b.T.sessions.return_value = range(45)
        self.b.model_cfg.return_value = NS(layers=5, hidden=768, n_sessions=45)
        self.b.load_items.return_value = [(0, NS(shape=(i,))) for i in range(16)]
        self.b.build.side_effect = lambda *args: (NS(grus=layers(), train=Mock()), None)
        self.b.M.bucket_batch.side_effect = lambda tr, i: (i, None)
        self.b.step_base.side_effect = self.step
        self.b.curve_check.side_effect = [self.curve(60), self.curve(75)]
        self.batch = lambda i: 64 if i % 3 else 32
        self.pairs = [[result(), result(2)], [result(), result(2)]]
        self.steps = []

    def step(self, model, opt, i, *args):
        x = signal(self.batch(i), i)
        hook = model.grus[0].register_forward_pre_hook.call_args.args[0]
        hook(None, (x,))
        for g in model.grus:
            mode, value = g.forward(x)
            self.assertEqual(value, i)
        self.steps.append((mode, i))
        return 1.

    @staticmethod
    def curve(n, value=.02, ok=True):
        return dict(steps_compared=n, finite=True, tol=.06, window_rel=[value] * (n // 25),
                    window_rel_max=value, ok=ok)

    def worker(self, allowed=lambda: True):
        ticks = [0, 100, 100, 150, 150, 250] * 2 + [0, 5, 5, 105, 105, 130, 130, 180]
        with (patch.object(p, "sys", NS(platform="win32")), patch.object(p, "gc"),
              patch.object(p, "importlib", Mock()), patch.object(p, "_pair", side_effect=self.pairs),
              patch.object(p.time, "perf_counter", side_effect=ticks)):
            p.importlib.util.module_from_spec.return_value = self.b
            report = p.run_queued(allowed)
        json.dumps(report, allow_nan=False)
        return report

    def test_controls_coverage_and_warmup_exclusion(self):
        report = self.worker()
        self.assertEqual(report["status"], "measured", report)
        self.assertEqual(report["speedup_vs_A"], 2)
        self.assertEqual(report["graph"]["timed_graph_chunks"], 34)
        self.assertEqual(report["graph"]["replays_per_layer"], [50] * 5)
        self.assertEqual(report["batch_frames"], (64, 12))
        self.assertEqual(self.b.curve_check.call_args.args[2:], (25, self.b.CFG["curve_check"], .02, False))
        self.assertEqual([i for _, i in self.steps], list(range(75)) + list(range(60)) + list(range(75)))

    def test_admission_denied_before_import(self):
        with patch.object(p, "importlib", None):
            self.assertEqual(p.run_queued(lambda: False)["status"], "stopped")

    def test_admission_revoked_after_import(self):
        report = self.worker(iter([True, False]).__next__)
        self.assertEqual(report["status"], "stopped")
        self.assertEqual(self.cuda.mock_calls, [])
        self.b.load_items.assert_not_called()
        self.assertNotIn("speedup_vs_A", report)

    def test_revocation_after_gradient_gate_precedes_cache_cleanup(self):
        report = self.worker(lambda: p._pair.call_count < 2)
        self.assertEqual(report["status"], "stopped")
        self.cuda.empty_cache.assert_not_called()
        self.b.build.assert_not_called()

    def test_no_repeated_shape_outside_warmup(self):
        self.batch = lambda i: 64 if i < 25 else i
        report = self.worker()
        self.assertEqual(report["error"], "no repeated timed shape")
        self.assertNotIn("speedup_vs_A", report)

    def test_queue_stop_during_control(self):
        report = self.worker(lambda: len(self.steps) < 25)
        self.assertEqual(report["status"], "stopped")
        self.assertEqual(len(self.steps), 25)
        self.assertNotIn("speedup_vs_A", report)

    def test_wrong_hardware(self):
        self.cuda.get_device_properties.return_value.gcnArchName = "other"
        self.assertNotIn("speedup_vs_A", self.worker())
        self.b.load_items.assert_not_called()

    def test_missing_graph_api(self):
        self.cuda.make_graphed_callables = None
        self.assertEqual(self.worker()["stage"], "graph API")
        self.b.load_items.assert_not_called()

    def test_capture_exception_stops_without_fallback(self):
        self.cuda.make_graphed_callables.side_effect = RuntimeError("hipErrorNotSupported private details")
        report = self.worker()
        self.assertEqual(report["stage"], "training capture")
        self.assertEqual(report["error"], "hipErrorNotSupported")
        self.assertNotIn("private", str(report))
        self.assertNotIn("speedup_vs_A", report)
        self.assertEqual(len(self.steps), 135)

    def test_unsupported_operand_is_not_a_backend_diagnostic(self):
        self.cuda.make_graphed_callables.side_effect = TypeError("unsupported operand type: private")
        report = self.worker()
        self.assertEqual(report["exception"], "TypeError")
        self.assertEqual(report["error"], "unclassified exception")
        self.assertNotIn("private", str(report))
        self.assertNotIn("speedup_vs_A", report)

    def test_generic_runtime_error_is_not_a_backend_diagnostic(self):
        self.cuda.make_graphed_callables.side_effect = RuntimeError("unsupported operation not supported")
        self.assertEqual(self.worker()["error"], "unclassified exception")

    def test_recognized_hip_capture_diagnostic(self):
        self.cuda.make_graphed_callables.side_effect = RuntimeError(
            "HIP error: operation not permitted when stream is capturing\nprivate")
        report = self.worker()
        self.assertEqual(report["error"], "operation not permitted when stream is capturing")
        self.assertNotIn("private", str(report))

    def test_stale_second_replay_blocks_timing(self):
        self.pairs[1][1] = result()
        report = self.worker()
        self.assertEqual(report["error"], "output or gradient mismatch")
        self.assertNotIn("speedup_vs_A", report)
        self.assertFalse(self.steps)

    def test_bad_floor_blocks_training_capture(self):
        self.b.curve_check.side_effect = [self.curve(60, math.nan)]
        report = self.worker()
        self.assertEqual(report["error"], "invalid curve or noise floor")
        self.assertNotIn("speedup_vs_A", report)
        self.cuda.make_graphed_callables.assert_not_called()

    def test_failed_curve_withholds_speed(self):
        self.b.curve_check.side_effect = [self.curve(60), self.curve(75, ok=False)]
        report = self.worker()
        self.assertFalse(report["curve"]["ok"])
        self.assertNotIn("speedup_vs_A", report)

    def test_truncated_curve(self):
        with self.assertRaises(p.Reject):
            p._curve(self.b, [1] * 75, [1] * 74, 0)
        self.b.curve_check.assert_not_called()


if __name__ == "__main__":
    unittest.main()
