"""Offline navigation and evidence fixtures for the SDK preview CI check."""

import hashlib
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest


VERIFY = runpy.run_path(str(Path(__file__).with_name("verify_sdk_preview.py")))["verify"]


class PreviewTests(unittest.TestCase):
    def write(self, route, body):
        page = self.site / route
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(body, encoding="utf-8")
        return page

    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.site = Path(work.name)
        links = {
            "docs/sdks.html": ["../sdk/python/api/index.html", "../sdk/cli/index.html"],
            "sdk/python/api/index.html": ["api.html"],
            "sdk/typescript/index.html": ["api/index.html"],
            "sdk/typescript/api/index.html": ["modules/index.html"],
            "sdk/typescript/api/modules/index.html": ["../functions/index.parseNtsText.html"],
            "sdk/rust/index.html": ["api/index.html"],
            "sdk/rust/api/index.html": ["fidetype/index.html"],
            "sdk/rust/api/fidetype/index.html": ["reader/index.html"],
            "sdk/rust/api/fidetype/reader/index.html": ["struct.EventReader.html"],
            "conformance/index.html": ["compliance-matrix/index.html"],
        }
        for route, targets in links.items():
            self.write(route, "".join(f'<a href="{target}">Reference</a>' for target in targets))
        self.write("sdk/python/api/api.html", '<dt id="fidetype.api.open_stream"></dt>')
        self.write("sdk/typescript/api/functions/index.parseNtsText.html", '<a id="parsentstext"></a>')
        self.write("sdk/rust/api/fidetype/reader/struct.EventReader.html", '<h4 id="method.new"></h4>')
        self.cli = self.write("sdk/cli/index.html", "".join(
            f'<a href="#fidetype-{cmd}">help</a><section id="fidetype-{cmd}"><pre>usage: [{flag}=VALUE]</pre></section>'
            for cmd, flag in [("collector", "--rank-local-offers"), ("aac-bridge", "--token-env"),
                              ("benchmark-verify", "--data")]))

        profiles = ["v0.1", "fep-0001"]
        self.vectors = self.site / "vectors"
        measured = []
        for name in profiles:
            ids = [f"{name}-first", f"{name}-second"]
            self.write(f"vectors/{name}/manifest.json", json.dumps({"vectors": [{"id": i} for i in ids]}))
            rows = [dict(id=i, python="reject", typescript="reject", rust="reject") for i in reversed(ids)]
            measured.append(dict(profile=name, vectors=len(rows), rows=rows))
        self.report = self.write("input.json", json.dumps(dict(schema="fidetype.sdk-ts.cross-check/1",
                                                              ok=True, profiles=measured)))
        pair = {"matched": 2, "compared": 2}
        summary = {name: dict(rows=2, pairs=dict(typescript=pair, rust=pair)) for name in profiles}
        self.evidence = self.write("conformance/compliance-matrix/agreement.json", json.dumps(dict(
            input_sha256=hashlib.sha256(self.report.read_bytes()).hexdigest(), profiles=summary)))
        self.matrix = self.write("conformance/compliance-matrix/index.html", '<a href="agreement.json">Counts</a>'
                                 + "<table>" + "".join(f"<tr><td>{name}</td><td>2</td><td>2/2</td>"
                                                        "<td>2/2</td></tr>" for name in profiles) + "</table>")

    def verify(self):
        VERIFY(self.site, self.report, vectors=self.vectors)

    def test_complete_preview(self):
        self.verify()

    def test_missing_vector(self):
        path = self.vectors / "v0.1/manifest.json"
        manifest = json.loads(path.read_bytes())
        manifest["vectors"].append({"id": "third"})
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "vector roster mismatch"):
            self.verify()

    def test_duplicate_manifest_id(self):
        path = self.vectors / "v0.1/manifest.json"
        manifest = json.loads(path.read_bytes())
        manifest["vectors"].append(manifest["vectors"][0])
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "duplicate vector ID"):
            self.verify()

    def test_invalid_report_ids_with_consistent_counts_and_digest(self):
        original = self.report.read_bytes()
        for change, message in [("missing", "missing vector ID"), ("duplicate", "duplicate vector ID"),
                                ("substitute", "vector roster mismatch")]:
            with self.subTest(change=change):
                measured = json.loads(original)
                rows = measured["profiles"][0]["rows"]
                if change == "missing":
                    del rows[1]["id"]
                elif change == "duplicate":
                    rows[1]["id"] = rows[0]["id"]
                else:
                    rows[1]["id"] = measured["profiles"][1]["rows"][1]["id"]
                self.report.write_text(json.dumps(measured))
                evidence = json.loads(self.evidence.read_bytes())
                evidence["input_sha256"] = hashlib.sha256(self.report.read_bytes()).hexdigest()
                self.evidence.write_text(json.dumps(evidence))
                with self.assertRaisesRegex(ValueError, message):
                    self.verify()

    def test_orphaned_reference(self):
        self.write("conformance/index.html", "<h1>Registry</h1>")
        with self.assertRaisesRegex(ValueError, "lacks link"):
            self.verify()

    def test_missing_symbol(self):
        self.write("sdk/rust/api/fidetype/reader/struct.EventReader.html", "<h1>EventReader</h1>")
        with self.assertRaisesRegex(ValueError, "#method.new"):
            self.verify()

    def test_cli_option_outside_its_command(self):
        self.cli.write_text(self.cli.read_text().replace("--rank-local-offers", "") + "--rank-local-offers")
        with self.assertRaisesRegex(ValueError, "rank-local-offers"):
            self.verify()

    def test_cli_option_near_matches(self):
        original = self.cli.read_text()
        for option, longer in [("--rank-local-offers", "--rank-local-offers-removed"),
                               ("--token-env", "--token-environment"), ("--data", "--database")]:
            with self.subTest(option=option):
                self.cli.write_text(original.replace(option, longer))
                with self.assertRaisesRegex(ValueError, option):
                    self.verify()

    def test_changed_input_digest(self):
        with self.report.open("a") as out:
            out.write(" ")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.verify()

    def test_skipped_rust(self):
        evidence = json.loads(self.evidence.read_bytes())
        del evidence["profiles"]["v0.1"]["pairs"]["rust"]
        self.evidence.write_text(json.dumps(evidence))
        with self.assertRaisesRegex(ValueError, "incomplete rust"):
            self.verify()

    def test_wrong_rendered_counts(self):
        self.matrix.write_text(self.matrix.read_text().replace("2/2", "1/2", 1))
        with self.assertRaisesRegex(ValueError, "matrix cells"):
            self.verify()


if __name__ == "__main__":
    unittest.main()
