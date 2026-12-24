"""Generated operational records only. No experiment import or private metadata."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

spec = spec_from_file_location("es_diagnosis", Path(__file__).with_name("diagnose.py"))
d = module_from_spec(spec)
spec.loader.exec_module(d)

TRACE = """00 admission free/required (8, 4)
00 stage S free/required (8, 4)
01 owned launcher 50
01 verified worker 52 (3, (50, 51, 52))
02 active 8 required 4 peak 100 members (3, (50, 51, 52))
03 cleanup members (3, (50, 51, 52))
03 owned job termination confirmed
03 INCOMPLETE SystemExit None
"""


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bundle = Path(tmp.name)
        self.stage = self.bundle / "002" / "S"
        self.stage.mkdir(parents=True)
        for name in ("worker.pid", "GO"):
            (self.stage / name).write_bytes(b"52")
        self.runner = self.bundle / "runner"
        self.runner.write_bytes(b"version\n")
        self.log = self.bundle / "monitor-002-example.log"
        self.log.write_text(TRACE, encoding="utf-8")
        self.log.with_suffix(".err").touch()
        wrapper = {}
        for name in ("monitor.py", "verify.py", "worker.py"):
            (self.bundle / name).write_bytes(name.encode())
            wrapper[name] = sha256(name.encode()).hexdigest()
        self.enterContext(patch.object(d, "MONITOR", wrapper["monitor.py"]))
        pins = json.dumps(dict(wrapper=wrapper, source={d.RUNNER: sha256(b"version\n").hexdigest()})).encode()
        (self.bundle / "pins.json").write_bytes(pins)
        claim = dict(attempt="002", pins=sha256(pins).hexdigest())
        (self.stage.parent / "claim.json").write_text(json.dumps(claim))

    def inspect(self):
        return d.inspect_attempt(self.bundle, self.runner)

    def test_crlf_is_a_separate_blocker(self):
        self.runner.write_bytes(b"version\r\n")
        result = self.inspect()
        self.assertEqual(result["cause"], "unresolved SystemExit")
        self.assertEqual(result["runner_bytes"], "crlf-drift")
        self.assertEqual(self.runner.read_bytes(), b"version\r\n")
        self.assertNotIn("52", json.dumps(result))

    def test_exact_and_other_drift(self):
        self.assertEqual(self.inspect()["runner_bytes"], "exact")
        self.runner.write_bytes(b"changed\r\n")
        self.assertEqual(self.inspect()["runner_bytes"], "other-drift")

    def test_startup_helpers_are_transient(self):
        log = TRACE.replace("01 verified", "01 members (1, (50,))\n"
                          "01 members (3, (50, 51, 52))\n01 verified")
        log = log.replace("02 active", "01 members (5, (50, 51, 52, 53, 54))\n"
                          "01 members (3, (50, 51, 52))\n02 active")
        self.log.write_text(log, encoding="utf-8")
        self.assertEqual(self.inspect()["termination"], "confirmed")
        for launcher in ("52", "99"):
            with self.subTest(launcher=launcher), self.assertRaises(ValueError):
                d.check_stop(log.replace("launcher 50", "launcher " + launcher), 52)

    def test_no_inference_with_conflicting_log(self):
        for event in ("resource stop", "STOP requested", "STOPPED", "worker exit", "launcher exit",
                      "stage SL free/required (8, 4)", "stage S free/required (8, 4)",
                      "verified worker 53 (3, (50, 51, 53))", "INCOMPLETE SystemExit None",
                      "owned job termination confirmed", "EXTENSION COMPLETE"):
            with self.subTest(event=event), self.assertRaises(ValueError):
                d.check_stop(TRACE.replace("02 active", "01 " + event + "\n02 active"), 52)

    def test_contradictory_admission(self):
        for log in (TRACE.replace("admission free", "admission STOP free"),
                    TRACE.replace("(8, 4)", "(3, 4)", 1),
                    TRACE.replace("01 verified", "01 members (1, (51,))\n01 verified"),
                    TRACE.replace("51, 52", "4294967296, 52")):
            with self.subTest(log=log), self.assertRaises(ValueError):
                d.check_stop(log, 52)

    def test_no_later_stage(self):
        for name in ("SL", "summary"):
            stage = self.stage.parent / name
            stage.mkdir()
            with self.assertRaises(ValueError):
                self.inspect()
            stage.rmdir()

    def test_worker_pid_range(self):
        for name in ("worker.pid", "GO"):
            (self.stage / name).write_bytes(b"4294967296")
        self.log.write_text(TRACE.replace("52", "4294967296"))
        with self.assertRaises(ValueError):
            self.inspect()

    def test_rosters_must_agree(self):
        for log in (TRACE.replace("50, 51, 52", "50, 50, 52"),
                    TRACE.replace("51, 52", "51, 53", 1),
                    TRACE.replace("50, 51", "50, 53", 1),
                    TRACE.replace("verified worker 52", "verified worker 51"),
                    TRACE.replace("02 active", "01 active 8 required 4 peak 100 members (3, (49, 51, 52))\n02 active")):
            with self.subTest(log=log), self.assertRaises(ValueError):
                d.check_stop(log, 52)

    def test_worker_handshake_requires_integer(self):
        (self.stage / "GO").write_bytes(b"52.0")
        with self.assertRaises(ValueError):
            self.inspect()

    def test_wrong_worker_or_incomplete_shutdown(self):
        for log in (TRACE.replace("51, 52", "51, 53"), TRACE.replace("termination confirmed", "unknown"),
                    TRACE.replace("SystemExit", "RuntimeError")):
            with self.assertRaises(ValueError):
                d.check_stop(log, 52)

    def test_new_worker_evidence_rejects_old_interpretation(self):
        for name in ("returned", "failure.json", "receipt.json"):
            marker = self.stage / name
            marker.touch()
            with self.assertRaises(ValueError):
                self.inspect()
            marker.unlink()

    def test_edited_wrapper_or_pins(self):
        for name in ("monitor.py", "pins.json"):
            path = self.bundle / name
            raw = path.read_bytes()
            path.write_bytes(raw + b" ")
            with self.assertRaises(ValueError):
                self.inspect()
            path.write_bytes(raw)

    def test_private_error_suppressed(self):
        stream = StringIO()
        with (patch.object(d, "HANDOFF") as handoff, patch.object(d.sys, "argv", ["diagnose"]),
              redirect_stdout(stream), redirect_stderr(stream)):
            handoff.read_text.side_effect = OSError("private marker")
            self.assertEqual(d.main(), 2)
        self.assertNotIn("private marker", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
