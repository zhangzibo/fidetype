"""Small fixture tests for the static SDK matrix."""

import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("compliance_matrix.py")
MODULE = runpy.run_path(str(SCRIPT))


class MatrixTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.site = Path(temp.name)
        assets = self.site / "conformance/certified"
        assets.mkdir(parents=True)
        self.report = assets / "fidetype-python.kit-report.json"
        self.page = assets.parent / "compliance-matrix/index.html"
        self.kit = {
            "schema": "fidetype.nts-conform.kit-report/1", "kit_version": "0.2.0",
            "spec": "draft", "level": {"class": "consumer", "level": "core", "note": "partial"},
            "total": 3, "passed": 2,
            "entries": [
                {"id": "a", "profile": "v0.1", "stream_level": "core", "ok": False, "level_actual": None},
                {"id": "b", "profile": "v0.1", "stream_level": "core", "ok": True},
                {"id": "c", "profile": "v0.1", "expect": "reject", "ok": True},
            ],
        }
        self.report.write_text(json.dumps(self.kit), encoding="utf-8")

    def test_cli_reports_scope_counts_and_missing_evidence(self):
        subprocess.run([sys.executable, "-I", "-B", SCRIPT, "--site", self.site], check=True)
        html = self.page.read_text(encoding="utf-8")
        self.assertIn("core (partial run)", html)
        self.assertIn("<td>1/2 (1 without level check)</td><td>Unmeasured</td><td>Unmeasured</td><td>1/1</td>", html)
        self.assertIn("Report unavailable", html)
        self.assertIn("No cross-check output supplied", html)
        self.assertNotIn('href="../index.html"', html)
        self.assertIn(f'href="../certified/{self.report.name}"', html)

    def test_pair_denominators_and_privacy(self):
        registry = self.site / "conformance/index.html"
        registry.write_text("<h1>Conformance</h1>", encoding="utf-8")
        cross = {"schema": "fidetype.sdk-ts.cross-check/1", "python": "private-executable",
                 "profiles": [
                     {"profile": "v0.1", "vectors": 2, "agree": 1, "typescript_agree": 1, "rust_agree": 1,
                      "rows": [{"id": "private-vector", "python": "reject (not ok)", "typescript": "reject (not ok)",
                                "rust": "reject (not ok)", "agree": True, "typescript_agrees": True, "rust_agrees": True},
                               {"id": "b", "python": "accept", "typescript": "missing", "agree": False,
                                "typescript_agrees": False}]},
                     {"profile": "fep-0001", "vectors": 1, "agree": 0, "typescript_agree": 0,
                      "rows": [{"id": "a", "python": "missing", "typescript": "accept", "agree": False,
                                "typescript_agrees": False}]},
                 ]}
        source = self.site / "input.json"
        source.write_text(json.dumps(cross), encoding="utf-8")
        MODULE["generate"](self.site, source)
        html = self.page.read_text(encoding="utf-8")
        self.assertIn('href="../index.html"', html)
        self.assertIn("<td>v0.1</td><td>2</td><td>1/2</td><td>1/1</td>", html)
        self.assertIn("<td>fep-0001</td><td>1</td><td>0/1</td><td>Unmeasured</td>", html)
        evidence = self.page.with_name("agreement.json").read_text()
        self.assertIn(hashlib.sha256(source.read_bytes()).hexdigest(), evidence)
        self.assertNotIn("private-", html + evidence)
        cross["profiles"][0]["rust_agree"] = 0
        with self.assertRaisesRegex(ValueError, "pair outcomes"):
            MODULE["agreement"](cross)

    def test_contradictory_or_absent_verdict_blocks_generation(self):
        for python, ts in [("reject", "accept"), ("accept (not ok)", "accept"), ("accept", None)]:
            with self.subTest(python=python, ts=ts):
                row = dict(id="a", python=python, agree=True, typescript_agrees=True)
                if ts is not None:
                    row["typescript"] = ts
                report = {"schema": "fidetype.sdk-ts.cross-check/1", "profiles": [
                    dict(profile="v0.1", agree=1, vectors=1, typescript_agree=1, rows=[row])]}
                source = self.site / "cross.json"
                source.write_text(json.dumps(report))
                with self.assertRaises(ValueError):
                    MODULE["generate"](self.site, source)
                self.assertFalse(self.page.exists())

    def test_invalid_evidence_does_not_create_page(self):
        for key, value in [("passed", 3), ("entries", [self.kit["entries"][0]] * 3)]:
            with self.subTest(key=key):
                self.report.write_text(json.dumps({**self.kit, key: value}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    MODULE["generate"](self.site)
                self.assertFalse(self.page.exists())

    @unittest.skipUnless(shutil.which("node"), "site preview requires Node")
    def test_site_preview_links_registry_and_measured_matrix(self):
        build = runpy.run_path(str(SCRIPT.with_name("build_sdk_reference.py")))["build"]
        node = shutil.which("node")
        source = self.site / "cross.json"
        row = dict(id="a", python="reject", typescript="accept", agree=False, typescript_agrees=False)
        profile = dict(profile="v0.1", vectors=1, agree=0, typescript_agree=0, rows=[row])
        source.write_text(json.dumps({"schema": "fidetype.sdk-ts.cross-check/1", "profiles": [profile]}))
        out = self.site / "preview"
        with patch.object(shutil, "which", {"node": node}.get), patch.dict(
            build.__globals__, typedoc_command=lambda _: None, find_spec=lambda _: None
        ):
            build(out, source)
        registry = out / "conformance/index.html"
        self.assertIn('href="compliance-matrix/index.html"', registry.read_text(encoding="utf-8"))
        matrix = registry.parent / "compliance-matrix/index.html"
        self.assertIn("<td>0/1</td><td>Unmeasured</td>", matrix.read_text(encoding="utf-8"))
        self.assertTrue(matrix.with_name("agreement.json").is_file())


if __name__ == "__main__":
    unittest.main()
