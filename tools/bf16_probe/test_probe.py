"""Generated CPU checks. Exercise the real timing loop and curve check without importing the trainer."""

from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import runpy
import statistics
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import ModuleType, SimpleNamespace as NS
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1] / "experiments" / "2026-11-28-training-speed-bench"
run_phase = runpy.run_path(str(HERE / "probe.py"))["run_phase"]
tree = ast.parse((BENCH / "bench.py").read_text(encoding="utf-8"))
tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)
             and node.name in ("curve_check", "run_variant", "grad_check")]
LOOP = compile(tree, "bench.py", "exec")


def nothing(*args, **kwargs):
    pass


class Scalar(float):
    """One-element tensor for the benchmark's actual gradient comparison."""

    def __sub__(self, other):
        return Scalar(float(self) - other)

    def norm(self):
        return Scalar(abs(self))

    def clamp_min(self, floor):
        return max(self, floor)

    def identity(self, *args):
        return self

    detach = float = cpu = transpose = log_softmax = identity
    backward = nothing


def fake_bench():
    b = ModuleType("double")
    b.math = math
    exec(LOOP, vars(b))
    b.CFG = json.loads((BENCH / "config.json").read_text(encoding="utf-8"))
    b.DRY = False
    b.TC = dict(seed=0, batch=64, total_steps=115000)
    b.calls, b.loads, b.syncs = [], [], []
    b.Paused = type("Paused", (Exception,), {})
    b.DataStop = type("DataStop", (Exception,), {})
    cuda = NS(is_initialized=lambda: False, is_available=lambda: True, get_device_name=lambda _: "generated",
              reset_peak_memory_stats=nothing, empty_cache=nothing, synchronize=lambda: b.syncs.append(1),
              max_memory_allocated=lambda: 3000000000, memory_allocated=lambda: 100, memory_reserved=lambda: 200,
              mem_get_info=lambda: (12, 1000), OutOfMemoryError=type("OutOfMemoryError", (RuntimeError,), {}))
    b.torch = NS(cuda=cuda, version=NS(hip="fake"), __version__="double", bfloat16="bf16",
                 backends=NS(cudnn=NS(enabled=False)), set_num_threads=nothing,
                 is_autocast_enabled=lambda _: True, get_autocast_dtype=lambda _: "bf16",
                 autocast=lambda device, **kw: nullcontext((device, kw)))
    b.np = NS(mean=statistics.mean, median=statistics.median, max=max, all=all,
              isfinite=lambda xs: map(math.isfinite, xs))
    b.T = NS(sessions=lambda: [1])
    b.M = NS(bucket_batch=lambda items, s: (items, s), _EPOCHS=[])
    b.load_items = lambda *args: b.loads.append(args) or [(i, NS(shape=(i,))) for i in range(64)]
    b.model_cfg = b.lr_at = b.set_priority = b.system_times = b.cpu_load_pct = nothing
    b.torch.manual_seed, b.torch.no_grad = nothing, nullcontext
    b.np.random = NS(default_rng=nothing)
    b.F = NS(ctc_loss=lambda *a, **kw: Scalar(1))
    b.M.collate = lambda *a: (None, None, None, None, Scalar(1))
    b.last_grad = 1.

    class Model:
        grus = [NS(train=nothing)]
        eval = train = nothing

        def __call__(self, *args):
            return Scalar(1)

        n_frames = __call__

        def named_parameters(self):
            last = b.last_grad if self.mode == "hybrid" else 1.
            return [("first", NS(grad=Scalar(1))), ("last", NS(grad=Scalar(last)))]

    def build(cfg, dev, seed, mode):
        model = Model()
        model.mode = mode
        return model, None

    b.build = build
    b.time = NS(perf_counter=iter(range(10000)).__next__)
    tensor = NS(is_cuda=True, to=lambda dtype: NS(dtype=dtype))
    layer = NS(weight_ih_l0=1, weight_hh_l0=2, bias_ih_l0=tensor, bias_hh_l0=tensor)

    def hybrid(g, x, h0):
        if x.dtype == g.bias_ih_l0.dtype == g.bias_hh_l0.dtype == "bf16":
            return x, x
        raise ValueError

    def step(model, opt, batch, index, dev, la, lr, amp):
        with amp() as context:
            b.calls.append((model.mode, context, index))
            if model.mode == "hybrid":
                b.hybrid_gru_forward(layer, tensor)
        return b.loss(index)

    b.hybrid_gru_forward, b.step_base, b.loss = hybrid, step, lambda _: 1.
    return b


def run(b, raw=None, *, left=3300, digest=None, manifest="a" * 64):
    kwargs = {} if raw is None else dict(controls=raw, controls_sha256=digest or hashlib.sha256(raw).hexdigest())
    return run_phase(b, "controls" if raw is None else "candidate", manifest_sha256=manifest,
                     seconds_left=lambda: left, **kwargs)


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = fake_bench()
        with patch.object(os, "getpid", return_value=os.getpid() + 1):
            cls.raw = run(cls.native)

    def setUp(self):
        self.b = fake_bench()

    def candidate(self, **kwargs):
        return json.loads(run(self.b, self.raw, **kwargs))

    def test_matched_synchronous_measurements(self):
        self.assertEqual(self.native.calls, [("native", ("cpu", {"enabled": False}), i)
                                             for n in (300, 60) for i in range(n)])
        result = self.candidate()
        self.assertEqual(result["status"], "pass")
        self.assertEqual(self.b.calls, [("hybrid", ("cuda", {"dtype": "bf16"}), i) for i in range(100)])
        self.assertEqual(len(self.b.syncs), 8)
        self.assertEqual(self.b.loads, [(4, None)])
        self.assertEqual(result["candidate"]["peak_mem_gb"], 3.)
        self.assertEqual(result["candidate"]["s_per_step_median"], 51 / 25)
        self.assertEqual(result["curve_check"]["window_rel"], [0.] * 4)
        self.assertEqual(result["speedup_vs_A"], 1.)

    def test_same_pid_or_initialized_device_refused(self):
        with patch.object(os, "getpid", return_value=json.loads(self.raw)["pid"]):
            with self.assertRaises(ValueError):
                self.candidate()
        self.b.torch.cuda.is_initialized = lambda: True
        with self.assertRaises(ValueError):
            self.candidate()
        self.assertFalse(self.b.loads)

    def test_digest_or_manifest_mismatch(self):
        for kwargs in (dict(digest="b" * 64), dict(manifest="c" * 64)):
            with self.assertRaises(ValueError):
                self.candidate(**kwargs)
        self.assertFalse(self.b.loads)

    def test_bad_controls_before_data_load(self):
        for part, key, value in (("base", "losses", [1.] * 299), ("repeat", "losses", [1.] * 59 + [math.nan]),
                                 ("base", "feed", "nosync"), ("repeat", "nonfinite", 1), ("grad", "ok", False),
                                 ("base", "s_per_step_median", 1.), ("setup", "seed", 1),
                                 (None, "floor", 1.), (None, "status", "stopped")):
            data = json.loads(self.raw)
            (data[part] if part else data)[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                run(self.b, json.dumps(data, sort_keys=True, separators=(",", ":")).encode())
        self.assertFalse(self.b.loads)

    def test_loose_waives_first_step(self):
        self.b.loss = lambda i: 2. if i == 0 else 1.
        result = self.candidate()
        self.assertEqual(result["status"], "pass")
        self.assertAlmostEqual(result["curve_check"]["tol"], .09)

    def test_nonzero_repeat_floor(self):
        b = fake_bench()
        b.loss = lambda i: 1.02 if len(b.calls) > 300 else 1.
        with patch.object(os, "getpid", return_value=os.getpid() + 1):
            raw = run(b)
        self.b.loss = lambda i: 1.15
        result = json.loads(run(self.b, raw))
        self.assertAlmostEqual(result["curve_check"]["tol"], .18)
        self.assertEqual(result["status"], "pass")

    def test_late_divergence(self):
        self.b.loss = lambda i: 1.10 if i >= 75 else 1.
        self.assertEqual(self.candidate()["status"], "curve_failed")

    def test_nonfinite_last_step(self):
        self.b.loss = lambda i: math.nan if i == 99 else 1.
        result = self.candidate()
        self.assertEqual(result["status"], "curve_failed")
        self.assertEqual(result["candidate"]["nonfinite"], 1)
        self.assertIsNone(result["candidate"]["losses"][-1])

    def test_no_silent_fp32(self):
        self.b.torch.is_autocast_enabled = lambda _: False
        self.assertEqual(self.candidate()["status"], "error")

    def test_oom_in_step_preserves_counters_only(self):
        def loss(i):
            if i == 27:
                raise RuntimeError("HIP out of memory. Tried to allocate 1.25 GiB. omit-me")
            return 1.
        self.b.loss = loss
        original = self.b.step_base
        result = self.candidate()
        self.assertEqual((result["operation"], result["step"], result["status"]), ("step_base", 28, "oom"))
        self.assertEqual(result["requested"], "1.25 GiB")
        self.assertEqual([result[k + "_bytes"] for k in ("allocated", "reserved", "free")], [100, 200, 12])
        self.assertNotIn("omit-me", str(result))
        self.assertIs(self.b.step_base, original)

    def test_no_budget_no_steps(self):
        self.assertEqual(self.candidate(left=1)["status"], "stopped")
        self.assertFalse(self.b.calls)
        self.assertFalse(self.b.loads)

    def test_stop_after_first_window(self):
        raw = run_phase(self.b, "candidate", manifest_sha256="a" * 64,
                        seconds_left=lambda: 0 if self.b.calls else 3300,
                        controls=self.raw, controls_sha256=hashlib.sha256(self.raw).hexdigest())
        result = json.loads(raw)
        self.assertEqual((result["status"], result["step"]), ("stopped", 25))
        self.assertNotIn("candidate", result)

    def test_slow_warmup_excluded(self):
        # Count the start, two reads per step and end of each real window.
        ticks = [0.]
        for rate in (12., 1., 3., 2.):
            ticks.extend([ticks[-1]] * 51)
            ticks.append(ticks[-1] + 25 * rate)
        self.b.time.perf_counter = iter(ticks + [ticks[-1]]).__next__
        record = self.candidate()["candidate"]
        self.assertEqual(record["window_s_per_step"], [12., 1., 3., 2.])
        self.assertEqual(record["s_per_step_median"], 2.)

    def test_typed_oom_with_unavailable_counter(self):
        def build(*args):
            raise self.b.torch.cuda.OutOfMemoryError()
        self.b.build = build
        self.b.torch.cuda.mem_get_info = nothing
        result = self.candidate()
        self.assertEqual((result["status"], result["step"], result["operation"]), ("oom", 0, "build"))
        self.assertIsNone(result["free_bytes"])
        self.assertIsNone(result["requested"])
        self.assertGreater(result["bench_line"], 0)

    def test_bench_caught_oom_stays_distinct(self):
        self.b.grad_check = lambda *args: {"error": "OutOfMemoryError: Tried to allocate 8 MiB"}
        result = json.loads(run(self.b))
        self.assertEqual((result["status"], result["requested"], result["step"]), ("oom", "8 MiB", 0))
        self.assertFalse(self.b.calls)

    def test_nonfinite_last_gradient_blocks_controls(self):
        self.b.last_grad = math.nan
        # A finite first entry hides the trailing NaN in max(rel, key=rel.get).
        result = json.loads(run(self.b))
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["operation"], "grad_check")
        self.assertFalse(self.b.calls)
        self.assertNotIn("max", vars(self.b))

    def test_saved_gradient_evidence(self):
        for errors in (None, [0.], [0., 0.0005], [0., 1.]):
            data = json.loads(self.raw)
            if errors is None:
                del data["grad"]["grad_rel"]
            else:
                data["grad"]["grad_rel"] = errors
            with self.subTest(errors=errors), self.assertRaises(ValueError):
                run(self.b, json.dumps(data, sort_keys=True, separators=(",", ":")).encode())
        self.assertFalse(self.b.loads)

    def test_failed_grad_gate(self):
        self.b.grad_check = lambda *a: {"ok": False, "mode": "hybrid"}
        self.assertEqual(json.loads(run(self.b))["status"], "error")
        self.assertFalse(self.b.calls)


if __name__ == "__main__":
    unittest.main()
