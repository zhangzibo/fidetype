"""Synthetic checker tests. No compiler installation required."""

from contextlib import redirect_stderr, redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

spec = spec_from_file_location("typecheck", Path(__file__).with_name("check.py"))
checker = module_from_spec(spec)
spec.loader.exec_module(checker)

ITEM = dict(file="src/fidetype/example.py", line=2, column=4, code="assignment",
            severity="error", message="original")
SOURCE = "def first():\n    x = 1\n"


class TestCheck(unittest.TestCase):
    def setUp(self):
        checker.source.cache_clear()
        self.addCleanup(checker.source.cache_clear)

    def key(self, text=SOURCE, **changes):
        checker.source.cache_clear()
        with patch.object(Path, "read_text", return_value=text):
            return checker.identity(ITEM | changes)

    def run_check(self, output, errors="", status=1, known=""):
        checker.source.cache_clear()

        def read(path, **kwargs):
            return known if path.name == "known.txt" else SOURCE

        def scan():
            print("untrusted", file=sys.stderr)
            print("untrusted")
            return checker.diagnostics(output, errors, status)

        stream = StringIO()
        with (patch.object(checker, "scan", scan),
              patch.object(Path, "read_text", read),
              redirect_stdout(stream), redirect_stderr(stream)):
            result = checker.check()
        self.assertNotIn("untrusted", stream.getvalue())
        return result, stream.getvalue()

    def test_line_shift_and_path_separator(self):
        self.assertEqual(self.key(), self.key("# unrelated\n" + SOURCE, line=3,
                                              file=r"src\fidetype\example.py"))

    def test_redefinition_tracks_both_definitions_across_insertions(self):
        text = "def first() -> None:\n    row: int = 1\n    row: str = 'a'\n"
        for noun in ("Name", "Attribute"):
            def key(src, line, previous, name="row"):
                return self.key(src, line=line, code="no-redef",
                                message=f'{noun} "{name}" already defined on line {previous}')

            original = key(text, 3, 2)
            self.assertEqual(original, key("# unrelated\n" + text, 4, 3))
            self.assertEqual(original, key(text.replace("    row: str", "\n    row: str"), 4, 2))
            self.assertNotEqual(original, key(text, 3, 2, name="other"))
            self.assertNotEqual(original, key(text.replace("int", "float"), 3, 2))
            self.assertNotEqual(original, key(text, 3, 1))

    def test_other_numeric_messages_stay_distinct(self):
        self.assertNotEqual(self.key(message="expected 2 arguments"), self.key(message="expected 3 arguments"))

    def test_changed_context_or_diagnostic(self):
        old = self.key()
        self.assertNotEqual(old, self.key(SOURCE.replace("first", "second")))
        self.assertNotEqual(old, self.key(SOURCE.replace("1", "2")))
        self.assertNotEqual(old, self.key(message="changed"))
        self.assertNotEqual(old, self.key(code="arg-type"))

    def test_multiplicity_and_changed_message(self):
        key = self.key()
        one = json.dumps(ITEM)
        two = one + "\n" + one
        self.assertEqual(self.run_check(two, known=key + "\n" + key)[0], 0)
        self.assertEqual(self.run_check(two, known=key)[0], 1)
        self.assertEqual(self.run_check(one, known=key + "\n" + key)[0], 1)
        self.assertEqual(self.run_check(json.dumps(ITEM | {"message": "changed"}), known=key)[0], 1)

    def test_multiline_and_stale_payloads_are_never_printed(self):
        payload = "untrusted\n::error::injected\r" + "x" * 10000
        rows = [json.dumps(ITEM | {"message": payload + str(i)}) for i in range(30)]
        status, text = self.run_check("\n".join(rows), known=payload)
        self.assertEqual(status, 1)
        self.assertNotIn("::", text)
        self.assertEqual(text.count("New id="), 20)
        self.assertLess(len(text), 1500)

    def test_malformed_and_fatal_results_fail_closed(self):
        for result in [("untrusted", "", 1), ("{}", "", 1), ("", "untrusted", 0),
                       ("untrusted", "untrusted", 2), ("", "", 1),
                       (json.dumps(ITEM | {"line": 0}), "", 1)]:
            self.assertEqual(self.run_check(*result)[0], 2)


if __name__ == "__main__":
    unittest.main()
