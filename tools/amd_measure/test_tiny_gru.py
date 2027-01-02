"""CPU-only doubles for the generated GRU diagnostic. No real torch or device."""

from contextlib import contextmanager
import importlib.util
import math
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("tiny_gru", Path(__file__).with_name("tiny_gru.py"))
tiny = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tiny)

STAGES = ["import", "device", "eager", "capture", "replay", "comparison"]


class Scalar(float):
    def norm(self):
        return Scalar(abs(self))

    def clamp_min(self, floor):
        return max(self, floor)

    def __sub__(self, other):
        return Scalar(float(self) - other)


class Tensor:
    dtype = "float32"

    def __init__(self, value, shape=(2, 8, 32)):
        self.value = value
        self.shape = shape

    def __neg__(self):
        return Tensor(-self.value)

    def detach(self):
        return self

    def requires_grad_(self):
        self.requires_grad = True
        return self

    def new_zeros(self, shape, *, requires_grad):
        return NS(value=0, shape=shape, requires_grad=requires_grad)

    def cpu(self):
        return Scalar(self.value)


class GraphedBackward:
    pass


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.entered, self.completed, self.synced, self.calls = [], [], [], []
        self.params = {str(i): NS(shape=(i,), requires_grad=True) for i in range(1, 5)}
        self.replay_nodes = [GraphedBackward(), GraphedBackward()]
        self.last_grad = 8
        self.layer = Mock(training=True)
        self.layer.named_parameters.side_effect = self.params.items
        self.layer.zero_grad.side_effect = self.clear
        self.layer.forward = lambda x: self.forward(x, None)
        self.layer.side_effect = lambda x: self.layer.forward(x)
        self.cuda = Mock()
        self.cuda.is_available.return_value = True
        self.cuda.current_device.return_value = 0
        self.props = NS(gcnArchName="gfx1101:xnack-")
        self.cuda.get_device_properties.return_value = self.props
        self.cuda.synchronize.side_effect = lambda: self.synced.append(self.entered[-1])
        self.cuda.make_graphed_callables.side_effect = self.capture
        self.torch = NS(__version__="2.9.1+rocm7.2.1", version=NS(hip="7.2"), cuda=self.cuda,
                        backends=NS(cudnn=NS(enabled=True)), manual_seed=Mock(), float32="float32",
                        nn=NS(GRU=Mock(return_value=self.layer)), randn=Mock(return_value=Tensor(2)))
        self.enterContext(patch.object(tiny, "sys", NS(platform="win32")))
        self.enterContext(patch.dict(sys.modules, torch=self.torch))

    @contextmanager
    def stage(self, name):
        self.entered.append(name)
        yield
        if name != "import":
            self.assertEqual(self.synced, self.entered[1:])
        self.completed.append(name)

    def clear(self, *, set_to_none):
        self.assertIs(set_to_none, True)
        for p in self.params.values():
            p.grad = None

    def capture(self, layer, samples, *, num_warmup_iters):
        self.assertIs(layer, self.layer)
        sample, = samples
        self.assertEqual((sample.shape, sample.value, sample.requires_grad), ((2, 8, 32), 0, True))
        self.assertEqual(num_warmup_iters, 3)
        self.assertTrue(all(p.grad is None for p in self.params.values()))
        layer.forward = lambda x: self.forward(x, self.replay_nodes.pop(0))

    def forward(self, x, node):
        self.assertTrue(x.requires_grad)
        self.assertTrue(all(p.grad is None for p in self.params.values()))
        self.calls.append((self.entered[-1], x.value))
        output = Tensor(x.value)
        output.grad_fn = node

        def backward():
            for name, p in self.params.items():
                p.grad = Tensor(x.value * int(name), p.shape)
            if node is not None and x.value < 0:
                p = self.params["4"]
                p.grad = None if self.last_grad is None else Tensor(-self.last_grad, p.shape)

        loss = NS(detach=lambda: output.value ** 2, backward=backward)
        output.square = lambda: NS(mean=lambda: loss)
        return output, None

    def test_one_capture_two_verified_replays(self):
        self.assertIs(tiny.run(self.stage), True)
        self.assertEqual(self.completed, STAGES)
        self.assertIs(self.torch.backends.cudnn.enabled, False)
        self.torch.manual_seed.assert_called_once_with(0)
        self.torch.nn.GRU.assert_called_once_with(32, 32, batch_first=True, dtype="float32", device="cuda")
        self.torch.randn.assert_called_once_with((2, 8, 32), dtype="float32", device="cuda")
        self.cuda.make_graphed_callables.assert_called_once()
        self.assertEqual(self.calls, [("eager", 2), ("eager", -2), ("replay", 2), ("replay", -2)])

    def test_wrong_build_stops_before_discovery(self):
        for obj, key, value in [(tiny.sys, "platform", "linux"), (self.torch, "__version__", "2.9.1"),
                                (self.torch.version, "hip", None)]:
            with self.subTest(key=key), patch.object(obj, key, value), self.assertRaises(RuntimeError):
                tiny.run(self.stage)
        self.cuda.is_available.assert_not_called()

    def test_device_checks(self):
        for obj, key, value in [(self.cuda.is_available, "return_value", False),
                                (self.cuda.current_device, "return_value", 1),
                                (self.props, "gcnArchName", "gfx11010"),
                                (self.cuda, "make_graphed_callables", None)]:
            with self.subTest(value=value), patch.object(obj, key, value), self.assertRaises(RuntimeError):
                tiny.run(self.stage)
        self.torch.nn.GRU.assert_not_called()

    def test_sync_failure_stops_before_capture(self):
        def sync():
            if self.entered[-1] == "eager":
                raise RuntimeError("sync failed")
            self.synced.append(self.entered[-1])

        self.cuda.synchronize.side_effect = sync
        with self.assertRaisesRegex(RuntimeError, "sync failed"):
            tiny.run(self.stage)
        self.assertEqual(self.completed, STAGES[:2])
        self.cuda.make_graphed_callables.assert_not_called()

    def test_noop_capture(self):
        self.cuda.make_graphed_callables.side_effect = None
        with self.assertRaisesRegex(RuntimeError, "eager forward"):
            tiny.run(self.stage)
        self.assertEqual(self.completed, STAGES[:3])

    def test_budget_stop_propagates(self):
        @contextmanager
        def limited(name):
            if name == "capture":
                raise TimeoutError
            with self.stage(name):
                yield

        with self.assertRaises(TimeoutError):
            tiny.run(limited)
        self.cuda.make_graphed_callables.assert_not_called()
        self.assertEqual(self.completed, STAGES[:3])

    def test_wrapped_eager_is_not_replay(self):
        self.replay_nodes[0] = object()
        with self.assertRaisesRegex(RuntimeError, "same captured"):
            tiny.run(self.stage)

    def test_second_graph_is_not_same_capture(self):
        self.replay_nodes[1] = type("GraphedBackward", (), {})()
        with self.assertRaisesRegex(RuntimeError, "same captured"):
            tiny.run(self.stage)

    def test_missing_trainable_gradient(self):
        self.last_grad = None
        with self.assertRaisesRegex(RuntimeError, "invalid tensor"):
            tiny.run(self.stage)
        self.assertEqual(self.completed, STAGES[:4])

    def test_nonfinite_replay_gradient(self):
        self.last_grad = math.nan
        with self.assertRaisesRegex(RuntimeError, "nonfinite tensor"):
            tiny.run(self.stage)
        self.assertEqual(self.completed, STAGES[:4])

    def test_bad_last_gradient_fails_comparison(self):
        self.last_grad = 8.01
        with self.assertRaisesRegex(RuntimeError, "gradient mismatch"):
            tiny.run(self.stage)
        self.assertEqual(self.completed, STAGES[:5])

    def test_nonfinite_eager_loss(self):
        self.torch.randn.return_value = Tensor(math.inf)
        with self.assertRaisesRegex(RuntimeError, "nonfinite loss"):
            tiny.run(self.stage)
        self.assertEqual(self.completed, STAGES[:2])

    def test_tolerances_and_reference_norm(self):
        self.assertEqual(tiny._tolerances(), (1e-4, 1e-3))
        with patch.object(tiny, "CONFIG") as config:
            config.read_text.return_value = '{"grad_check":{"out_rel_tol":0.01,"grad_rel_tol":0.001}}'
            with self.assertRaises(RuntimeError):
                tiny.run(self.stage)
        self.cuda.is_available.assert_not_called()
        self.assertEqual(tiny._relative(Scalar(2), Scalar(3)), 0.5)
        self.assertAlmostEqual(tiny._relative(Scalar(0), Scalar(2e-12)), 2)

    def test_both_inputs_and_last_gradient(self):
        def row(out, grad=1):
            return Scalar(out), {"first": Scalar(1), "last": Scalar(grad)}

        ref = [row(1), row(-1)]
        tiny._compare(ref, [row(1.00009, 1.0009), row(-1)], 1e-4, 1e-3)
        for bad in ([row(1.00011), row(-1)], [row(1), row(-1, 1.0011)],
                    [row(1), row(-1, math.nan)], [row(math.inf), row(-1)], [row(1)]):
            with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                tiny._compare(ref, bad, 1e-4, 1e-3)
        changed = [row(1), row(1.00012)]
        stale = [row(1), row(1.00009)]
        for a, b in ((changed, stale), (stale, changed)):
            with self.assertRaisesRegex(RuntimeError, "did not change"):
                tiny._compare(a, b, 1e-4, 1e-3)
