"""Generated Git responses only. No checkout, private evidence or runner import."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch


spec = spec_from_file_location("recover_runner", Path(__file__).with_name("recover_runner.py"))
r = module_from_spec(spec)
spec.loader.exec_module(r)

SOURCE = b"raise AssertionError('must not execute')\n"
ENTRY = f"100644 blob {r.BLOB}\t{r.RUNNER}\0".encode("ascii")


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(r, "SHA256", sha256(SOURCE).hexdigest()))
        self.git = self.enterContext(patch.object(r.subprocess, "check_output"))
        self.git.side_effect = [ENTRY, ENTRY, SOURCE]

    def cli(self, *args):
        out, err = StringIO(), StringIO()
        with (patch.object(r.sys, "argv", ["recover_runner.py", *args]),
              redirect_stdout(out), redirect_stderr(err)):
            code = r.main()
        return code, out.getvalue(), err.getvalue()

    def test_raw_bytes_from_fixed_local_objects_only(self):
        with (patch.dict(r.os.environ, {"GIT_DIR": "elsewhere", "GIT_TRACE": "trace"}),
              patch.object(Path, "open", side_effect=AssertionError("checkout access"))):
            self.assertEqual(r.recover(), SOURCE)
        expected = [
            ["ls-tree", "-z", r.REGISTRATION, "--", r.RUNNER],
            ["ls-tree", "-z", r.LAUNCH, "--", r.RUNNER],
            ["cat-file", "blob", r.BLOB],
        ]
        self.assertNotEqual(r.REGISTRATION, r.LAUNCH)
        for call, args in zip(self.git.call_args_list, expected, strict=True):
            self.assertEqual(call.args[0], [
                "git", "--no-replace-objects", "--no-lazy-fetch", "--no-optional-locks", *args])
            self.assertEqual(call.kwargs["cwd"], r.ROOT)
            self.assertFalse(any(k.upper().startswith("GIT_") for k in call.kwargs["env"]))
            self.assertFalse(call.kwargs.get("text"))

    def test_reject_missing_wrong_or_ambiguous_entry_in_either_tree(self):
        for bad in (b"", ENTRY * 2, ENTRY.replace(b"100644", b"120000"),
                    ENTRY.replace(b"run.py", b"test.py"), ENTRY.replace(r.BLOB.encode(), b"0" * 40)):
            for index in (0, 1):
                with self.subTest(bad=bad, index=index):
                    self.git.side_effect = [ENTRY] * index + [bad]
                    with self.assertRaises(ValueError):
                        r.recover()

    def test_never_normalize_or_repair_mismatches(self):
        for raw in (SOURCE.replace(b"\n", b"\r\n"), SOURCE[:-1], SOURCE + b" ", b""):
            with self.subTest(raw=raw):
                self.git.side_effect = [ENTRY, ENTRY, raw]
                self.assertEqual(self.cli()[:2], (1, ""))

    def test_git_failure_has_no_fallback_or_path_disclosure(self):
        for error in (OSError("private"), subprocess.CalledProcessError(1, "private")):
            self.git.side_effect = [ENTRY, ENTRY, error]
            code, out, err = self.cli()
            self.assertEqual((code, out), (2, ""))
            self.assertNotIn("private", err)

    def test_no_path_or_revision_overrides(self):
        for arg in ("HEAD", "--output", r.RUNNER):
            self.assertEqual(self.cli(arg)[:2], (2, ""))
        self.git.assert_not_called()

    def test_success_reports_only_git_evidence(self):
        code, out, err = self.cli()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out), dict(git_match=True, blob=r.BLOB, bytes=len(SOURCE),
                                              sha256=r.SHA256, inventory_checked=False))


if __name__ == "__main__":
    unittest.main()
