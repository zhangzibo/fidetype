"""Generated CPU cases only. No ROCm interpreter, live queue, Torch or training inputs."""

from contextlib import contextmanager
import hashlib
import importlib.util
import json
import math
from pathlib import Path
from types import SimpleNamespace as NS
import tempfile
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("amd_worker", Path(__file__).with_name("worker.py"))
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
PIN = "a" * 64


def report(phase):
    def row(n):
        return dict(status="done", steps=n, losses=[1.] * n, nonfinite=0, peak_mem_gb=2., s_per_step_median=1.)

    check = dict(ok=True, finite=True)
    if phase == "graph":
        return dict(phase=phase, pid=2, manifest=PIN, status="measured", stage="complete",
                    curve=check, grad_checks=[check, check], graph=dict(timed_graph_chunks=3), speedup_vs_A=1.1)
    setup = dict(manifest=PIN, probe="P2-22-v1", torch="2.9.1+rocm7.2.1")
    if phase == "controls":
        return dict(phase=phase, pid=3, setup=setup, status="controls_ready", floor=0., grad=check,
                    base=row(300), repeat=row(60))
    digest = hashlib.sha256(w._encode(report("controls"))).hexdigest()
    return dict(phase=phase, pid=4, setup=setup, controls_sha256=digest, status="pass",
                curve_check=check, candidate=row(100), speedup_vs_A=1.2)


class RunTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.folder = self.out / "worker"
        self.start = self.enterContext(patch.object(w, "_job", return_value=object()))
        self.exchange = self.enterContext(patch.object(w, "_exchange"))
        self.exchange.side_effect = lambda job, req, remaining: w._encode(report(req["phase"]))

    def attempt(self, kind="bf16", remaining=lambda: 3000.):
        return w.run(kind, self.out, PIN, remaining)

    def read(self, name="result"):
        return json.loads((self.folder / (name + ".json")).read_bytes())

    def test_pin_before_candidate_and_do_not_reuse(self):
        def exchange(job, req, remaining):
            if req["phase"] == "candidate":
                original = w._encode(report("controls"))
                self.assertEqual((self.folder / "controls.json").read_bytes(), original)
                self.assertEqual(req["controls"].encode(), original)
                self.assertEqual(req["digest"], hashlib.sha256(original).hexdigest())
                self.assertEqual((self.folder / "controls.sha256").read_text(), req["digest"])
            return w._encode(report(req["phase"]))

        self.exchange.side_effect = exchange
        self.assertTrue(self.attempt())
        self.assertFalse(self.attempt("graph"))
        self.assertEqual([c.args[1]["phase"] for c in self.exchange.call_args_list], ["controls", "candidate"])
        self.assertEqual(self.read()["controls_sha256"], self.read("candidate")["controls_sha256"])
        self.assertFalse((self.out / "DONE").exists())

    def test_graph_only(self):
        self.assertTrue(self.attempt("graph"))
        self.assertEqual(self.read("graph"), report("graph"))
        self.exchange.assert_called_once()

    def test_malformed_request(self):
        for kind, pin in (("all", PIN), ("graph", PIN.upper()), ("bf16", "1")):
            self.assertFalse(w.run(kind, self.out, pin, lambda: 50))
        self.start.assert_not_called()
        self.assertFalse(self.folder.exists())

    def test_refuse_unmasked_parent(self):
        with patch.dict(w.os.environ, {"OMP_NUM_THREADS": "2"}):
            self.assertFalse(self.attempt())
        self.start.assert_not_called()

    def test_pause_between_phases(self):
        self.assertFalse(self.attempt(remaining=lambda: 0 if self.exchange.called else 1000))
        self.assertEqual(self.read()["status"], "stopped")
        self.exchange.assert_called_once()
        self.assertEqual(self.read("controls"), report("controls"))

    def test_reject_missing_budget(self):
        self.assertFalse(self.attempt(remaining=lambda: math.nan))
        self.start.assert_not_called()
        self.exchange.assert_not_called()

    def test_control_tamper_blocks_dispatch(self):
        def remaining():
            pin = self.folder / "controls.sha256"
            if pin.exists():
                pin.write_bytes(b"0" * 64)
            return 1000.
        self.assertFalse(self.attempt(remaining=remaining))
        self.exchange.assert_called_once()

    def test_changed_controls_during_candidate_prevent_success(self):
        def exchange(job, req, remaining):
            if req["phase"] == "candidate":
                (self.folder / "controls.json").write_bytes(b"{}")
            return w._encode(report(req["phase"]))
        self.exchange.side_effect = exchange
        self.assertFalse(self.attempt())
        self.assertEqual(self.read()["status"], "error")

    def test_failed_controls_keep_receipt(self):
        oom = dict(phase="controls", pid=3, setup=report("controls")["setup"], status="oom", step=8)
        self.exchange.side_effect = [w._encode(oom)]
        self.assertFalse(self.attempt())
        self.exchange.assert_called_once()
        self.assertEqual(self.read("controls"), oom)

    def test_negative_graph_kept(self):
        failure = dict(phase="graph", pid=2, manifest=PIN, status="error", stage="training capture",
                       error="hipErrorNotSupported")
        self.exchange.side_effect = [w._encode(failure)]
        self.assertFalse(self.attempt("graph"))
        self.assertEqual(self.read("graph"), failure)
        self.assertEqual(self.read()["status"], "failed")

    def test_mismatched_candidate_digest(self):
        candidate = dict(report("candidate"), controls_sha256="b" * 64)
        self.exchange.side_effect = [w._encode(report("controls")), w._encode(candidate)]
        self.assertFalse(self.attempt())

    def test_wrong_manifest_or_phase_or_curve(self):
        for change in (dict(manifest="0" * 64), dict(phase="candidate"), dict(curve={"ok": False}),
                       dict(stage="training replay"), dict(speedup_vs_A=0)):
            with self.subTest(change=change), tempfile.TemporaryDirectory(dir=self.out) as tmp:
                self.exchange.side_effect = [w._encode(dict(report("graph"), **change))]
                self.assertFalse(w.run("graph", Path(tmp), PIN, lambda: 30))

    def test_opaque_exception(self):
        self.exchange.side_effect = RuntimeError("synthetic_marker")
        self.assertFalse(self.attempt())
        self.assertNotIn("synthetic_marker", str(self.read()))

    def test_prior_process_cannot_double_as_candidate(self):
        candidate = dict(report("candidate"), pid=3)
        self.exchange.side_effect = [w._encode(report("controls")), w._encode(candidate)]
        self.assertFalse(self.attempt())

    def test_corrupt_trajectory_gets_no_candidate(self):
        controls = report("controls")
        controls["repeat"]["losses"][-1] = None
        self.exchange.side_effect = [w._encode(controls)]
        self.assertFalse(self.attempt())
        self.exchange.assert_called_once()

    def test_one_deadline_cannot_be_extended(self):
        now = [0.]

        def exchange(job, req, remaining):
            now[0] += 10.
            return w._encode(report(req["phase"]))

        self.exchange.side_effect = exchange
        with patch.object(w.time, "monotonic", lambda: now[0]):
            self.assertFalse(self.attempt(remaining=lambda: 9 if not now[0] else 50))
        self.assertEqual(self.read()["status"], "stopped")
        self.exchange.assert_called_once()

    def test_write_once(self):
        path = self.out / "fixture"
        w._save(path, b"first")
        with self.assertRaises(FileExistsError):
            w._save(path, b"second")
        self.assertEqual(path.read_bytes(), b"first")


class DeviceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use the real run_phase freshness check and the existing CPU-only doubles.
        folder = w.ROOT / "tools/bf16_probe"
        cls.probe = w._load(folder / "probe.py")
        cls.doubles = w._load(folder / "test_probe.py")

    def phase(self, controls=None, *, build="2.9.1+rocm7.2.1", arch="gfx1101:xnack-", index=0):
        bench = self.doubles.fake_bench()
        bench.torch.__version__ = build
        cuda = bench.torch.cuda
        cuda.current_device = Mock(return_value=index)
        cuda.get_device_properties = Mock(return_value=NS(gcnArchName=arch))
        cuda.is_initialized = lambda: cuda.current_device.called
        request = dict(phase="controls" if controls is None else "candidate", manifest=PIN)
        if controls is not None:
            request.update(controls=controls.decode(), digest=hashlib.sha256(controls).hexdigest())
        with (patch.object(w, "_load", side_effect=[self.probe, bench]), patch.object(w.sys, "platform", "win32"),
              patch.object(w.os, "getpid", return_value=1 if controls is None else 2)):
            raw = w._perform(request, lambda: 3200.)
        return raw, bench

    def test_both_phases_use_active_registered_device_after_freshness_check(self):
        controls, native = self.phase()
        result, hybrid = self.phase(controls, arch="gfx1101")
        self.assertEqual(w._decode(controls)["status"], "controls_ready")
        self.assertEqual(w._decode(result)["status"], "pass")
        for bench in (native, hybrid):
            bench.torch.cuda.get_device_properties.assert_called_once_with(0)
            self.assertTrue(bench.calls)

    def test_wrong_build_or_device_before_loading_either_phase(self):
        controls, _ = self.phase()
        for prior in (None, controls):
            for change in (dict(build="2.9.1+rocm7.2.2"), dict(arch="gfx11010"), dict(arch="gfx1100:xnack-"),
                           dict(arch=""), dict(arch=None), dict(index=1)):
                with self.subTest(candidate=prior is not None, change=change):
                    raw, bench = self.phase(prior, **change)
                    self.assertEqual(w._decode(raw)["status"], "error")
                    self.assertFalse(bench.loads)
                    self.assertFalse(bench.calls)
                    if "build" in change:
                        bench.torch.cuda.current_device.assert_not_called()
                    else:
                        bench.torch.cuda.get_device_properties.assert_called_once_with(change.get("index", 0))

    def test_parent_rejects_other_build_in_either_success_receipt(self):
        for phase in ("controls", "candidate"):
            data = report(phase)
            data["setup"]["torch"] = "other"
            with self.assertRaises(ValueError):
                w._accepted(data, phase, PIN, data.get("controls_sha256"))


class IsolationTests(unittest.TestCase):
    def test_interpreter_isolation_and_channel_lifetime(self):
        events = []

        @contextmanager
        def launch(command, cwd, sink):
            self.assertEqual(command[:4], [str(w.ROCM), "-I", "-B", "-c"])
            self.assertNotIn("synthetic_tag", str(command))
            self.assertEqual(w.os.environ[w.CHANNEL], "synthetic_tag")
            self.assertEqual(cwd, str(w.ROOT))
            events.append("created")
            try:
                yield object()
            finally:
                events.append("drained")

        with self.assertRaises(w.Stopped), w._launch(NS(launch=launch), "synthetic_tag"):
            self.assertNotIn(w.CHANNEL, w.os.environ)
            raise w.Stopped
        self.assertEqual(events, ["created", "drained"])

    def test_child_masks_change_only_after_parent_reply(self):
        # Patch the module's os binding so the actual CPU masks never change.
        env = dict(w.os.environ)
        env[w.CHANNEL] = "test"
        env["ROCR_VISIBLE_DEVICES"] = "test"
        channel = bytearray(w.SIZE)
        w._post(channel, b"I", w._encode({"phase": "graph", "manifest": PIN}))

        def reply(_):
            limit.assert_called_once_with(job.return_value)
            self.assertEqual(channel[:1], b"?")
            self.assertTrue(all(env[k] == "-1" for k in w.MASKS))
            channel[8:16] = w.struct.pack("<d", 1.)
            channel[:1] = b"A"

        with (patch.object(w, "os", NS(environ=env)), patch.object(w, "_job") as job,
              patch.object(w.mmap, "mmap") as mapped, patch.object(w.time, "sleep", reply),
              patch.object(w, "_limit_commit") as limit,
              patch.object(w, "_perform", return_value=b"receipt")):
            mapped.return_value.__enter__.return_value = channel
            w._child()
        job.assert_called_once_with(w.ROCM)
        self.assertTrue(all(env[k] == "0" for k in w.MASKS))
        self.assertTrue(all(env[k] == "4" for k in w.THREADS))
        self.assertNotIn("ROCR_VISIBLE_DEVICES", env)
        self.assertEqual(w._read(channel, b"R"), b"receipt")

    def test_failed_limit_never_requests_device_access(self):
        env = {**dict.fromkeys(w.MASKS, "-1"), w.CHANNEL: "test"}
        channel = bytearray(w.SIZE)
        w._post(channel, b"I", w._encode({"phase": "graph", "manifest": PIN}))
        with (patch.object(w, "os", NS(environ=env)), patch.object(w, "_job"),
              patch.object(w.mmap, "mmap") as mapped, patch.object(w, "_perform") as perform,
              patch.object(w, "_limit_commit", side_effect=OSError), self.assertRaises(OSError)):
            mapped.return_value.__enter__.return_value = channel
            w._child()
        self.assertEqual(channel[:1], b"I")
        self.assertTrue(all(env[k] == "-1" for k in w.MASKS))
        perform.assert_not_called()


class CommitLimitTests(unittest.TestCase):
    def test_fixed_ceiling(self):
        self.assertLessEqual(w.COMMIT_LIMIT, 4_000_000_000)
        self.assertGreater(w.COMMIT_LIMIT, 4_000_000_000 - w.mmap.PAGESIZE)
        self.assertEqual(w.COMMIT_LIMIT % w.mmap.PAGESIZE, 0)

    def test_require_membership_and_exact_limit(self):
        for fault in ("assign", "membership", "flags", "bytes", None):
            with self.subTest(fault=fault):
                job = Mock()
                job.c.byref = lambda x: x
                job.checked = lambda value: value
                job.create_job.return_value = 5
                job.ExtendedLimits.side_effect = lambda: NS(basic=NS(flags=0), memory_limits=[0]*4)

                def assign(handle, current):
                    if fault == "assign":
                        raise OSError

                def member(current, handle, flag):
                    flag.value = fault != "membership"

                def read(handle, info, limits, size, count):
                    limits.basic.flags = 0 if fault == "flags" else 0x200
                    limits.memory_limits[1] = w.COMMIT_LIMIT + (fault == "bytes")

                job.api.side_effect = [lambda: 7, assign, member]
                job.query_info.side_effect = read
                if fault:
                    with self.assertRaises(OSError if fault == "assign" else ValueError):
                        w._limit_commit(job)
                else:
                    w._limit_commit(job)
                job.close.assert_called_once_with(5)

    @unittest.skipUnless(w.os.name == "nt", "Windows Job objects")
    def test_windows_rejects_excess_commit_under_queue_launcher(self):
        # Exercise the actual nested job, with a much smaller ceiling in a
        # disposable CPU interpreter. Never touch the requested pages.
        code = """
import importlib.util
from pathlib import Path
import sys
spec = importlib.util.spec_from_file_location("worker", "tools/amd_measure/worker.py")
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)
job = worker._job(Path(sys.executable))
worker.COMMIT_LIMIT = 64 << 20
alloc = job.api("VirtualAlloc", job.ptr, job.ptr, job.size, job.w.DWORD, job.w.DWORD)
free = job.api("VirtualFree", job.w.BOOL, job.ptr, job.size, job.w.DWORD)
def allocate(size):
    addr = alloc(None, size, 0x3000, 4)
    if addr:
        job.checked(free(addr, 0, 0x8000))
    return bool(addr)
if not allocate(80 << 20):
    sys.exit(2)
worker._limit_commit(job)
if not allocate(4096) or allocate(80 << 20):
    sys.exit(3)
"""
        job = w._load(w.ROOT / "tools/gpu_queue/windows_job.py")
        command = [w.sys.executable, "-I", "-B", "-c", code]
        with tempfile.TemporaryFile() as log, job.launch(command, str(w.ROOT), log) as proc:
            self.assertEqual(job.wait(proc.process, 10000), 0)
            result = proc.poll()
            log.seek(0)
            self.assertEqual(result, 0, log.read())


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.channel = bytearray(w.SIZE)
        mapped = self.enterContext(patch.object(w.mmap, "mmap"))
        mapped.return_value.__enter__.return_value = self.channel
        self.enterContext(patch.object(w.time, "sleep"))
        self.closed = False
        self.proc = Mock()

        @contextmanager
        def launch(job, tag):
            try:
                yield self.proc
            finally:
                self.closed = True
        self.enterContext(patch.object(w, "_launch", launch))

    def exchange(self, remaining=lambda: 3.):
        return w._exchange(None, {"phase": "graph"}, remaining)

    def test_live_callback_before_receipt(self):
        def poll():
            if self.channel[:1] == b"I":
                self.assertEqual(w._read(self.channel, b"I"), b'{"phase":"graph"}')
                self.channel[:1] = b"?"
                return None
            self.assertEqual(self.channel[:1], b"A")
            self.assertEqual(w.struct.unpack("<d", self.channel[8:16])[0], 2.)
            w._post(self.channel, b"R", b"receipt")
            return 0
        self.proc.poll.side_effect = poll
        self.assertEqual(self.exchange(iter([3., 2.]).__next__), b"receipt")
        self.assertTrue(self.closed)

    def test_stop_drains_job_while_waiting(self):
        self.proc.poll.return_value = None
        with self.assertRaises(w.Stopped):
            self.exchange(Mock(side_effect=[5., w.Stopped()]))
        self.assertTrue(self.closed)

    def test_nonzero_exit_even_with_receipt(self):
        def poll():
            if self.channel[:1] == b"I":
                self.channel[:1] = b"?"
                return None
            w._post(self.channel, b"R", w._encode(report("graph")))
            return 1
        self.proc.poll.side_effect = poll
        with self.assertRaises(ValueError):
            self.exchange()
        self.assertTrue(self.closed)

    def test_exit_without_handshake(self):
        self.proc.poll.return_value = 0
        with self.assertRaises(ValueError):
            self.exchange()
        self.assertTrue(self.closed)

    def test_child_calls_expected_probe_only(self):
        probe, bench = Mock(), Mock()
        bench.torch.__version__ = "2.9.1+rocm7.2.1"
        bench.torch.cuda.current_device.return_value = 0
        bench.torch.cuda.get_device_properties.return_value.gcnArchName = "gfx1101"
        probe.run_queued.return_value = {"status": "error"}
        probe.run_phase.side_effect = lambda *a, **kw: kw["seconds_left"]() and probe.run_phase.return_value
        expected = w._encode(report("controls"))
        req = dict(phase="candidate", manifest=PIN, controls=expected.decode(),
                   digest=hashlib.sha256(expected).hexdigest())
        with patch.object(w.sys, "platform", "win32"), patch.object(w, "_load", side_effect=[probe, probe, bench]) as loader:
            result = w._perform(dict(phase="graph", manifest=PIN), lambda: 10.)
            self.assertEqual(w._decode(result)["manifest"], PIN)
            self.assertTrue(probe.run_queued.call_args.args[0]())
            self.assertIs(w._perform(req, lambda: 10.), probe.run_phase.return_value)
            self.assertEqual(loader.call_args_list[-1].args[0], w.BENCH)
        self.assertEqual(probe.run_phase.call_args.args, (bench, "candidate"))
        self.assertEqual(probe.run_phase.call_args.kwargs["controls"], expected)
        self.assertEqual(probe.run_phase.call_args.kwargs["controls_sha256"], req["digest"])


if __name__ == "__main__":
    unittest.main()
