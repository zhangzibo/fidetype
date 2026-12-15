"""Exercise the offline archive handoff on a synthetic, fully linked preview."""

import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
module = runpy.run_path(str(HERE / "package_sdk_preview.py"))
package = module["package"]


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        work = Path(temp.name).resolve()
        self.out = work / "pages.tar"
        fixture = runpy.run_path(str(HERE / "test_verify_sdk_preview.py"))["PreviewTests"]()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.site = fixture.site.resolve()
        self.report = fixture.report.replace(work / "measured.json")
        vectors = fixture.vectors.replace(work / "vectors")
        fixture.write(".nojekyll", "")
        for route in module["PUBLIC_ROUTES"]:
            if route.startswith("docs/"):
                fixture.write(route, "<h1>Preview guide</h1>")
        for name in ("home", "how", "site"):
            fixture.write(f"assets/{name}.css", "main { display: block; }")
        for name in ("home", "how", "common"):
            fixture.write(f"assets/{name}.js", (HERE / f"templates/{name}.js").read_text(encoding="utf-8"))

        def page(title, css, links, body, script=None):
            scripts = ["common"] + ([script] if script else [])
            return (f'<title>{title}</title><link rel="stylesheet" href="assets/{css}.css">'
                    + "".join(f'<script src="assets/{s}.js" defer></script>' for s in scripts)
                    + "".join(f'<a href="{link}">{link}</a>' for link in links)
                    + f'<main>{body}</main>')

        chart = json.dumps([dict(l="Example", s="Generated", ci="example", verdict="Example", v=1, lo=0, hi=2, b=1)])
        for route, name, title in (("index.html", "home", "Home"), ("how-it-works.html", "how", "How")):
            template = "home.html" if name == "home" else route
            body = (HERE / "templates" / template).read_text(encoding="utf-8")
            body = body.replace("{{repo}}", "https://example.org/").replace("{{install_tabs}}", "<code>pip install fidetype</code>")
            body = re.sub(r"\{\{[^{}]+\}\}", "Example", body)
            if name == "home":
                body += f'<div id="tip"></div><script type="application/json" id="numbers-data">{chart}</script>'
            fixture.write(route, page(title, name, ["index.html", "search.html"], body, name))
            for target in re.findall(r'href="([\w./-]+\.html)"', body):
                if not (self.site / target).exists():
                    fixture.write(target, "<h1>Guide</h1>")
        rule_map = json.loads((HERE.parents[1] / "spec/conformance/kit/rule-map.json").read_bytes())
        source = rule_map["source"].split()[0]
        self.spec = source[:-3] + ".html"
        fixture.write("spec/index.html", f'<a href="{Path(self.spec).name}">Specification</a>')
        fixture.write("spec/0.1/index.html", '<h1 id="neuraltextstream-specification-v01">NTS v0.1</h1>'
                      '<h2 id="3-data-model">3. Data model</h2>')
        fixture.write(self.spec, '<title>Specification</title><main>' + "".join(
            f'<p><strong>[{rule}]</strong> Definition.</p>' for rule in rule_map["rules"]) + '</main>')
        # Use the normal recovery renderer and search indexer on the small fixture.
        js = r"""
const [out, specSource] = process.argv.slice(1);
const ruleMap = require('../../spec/conformance/kit/rule-map.json');
require('./recovery').writeRecovery(out, {specSource, ruleMap, projectPath: '/fidetype/'});
process.stdout.write(require('./search').entries(out, ['index.html', 'how-it-works.html',
  specSource.replace(/\.md$/, '.html')]));
"""
        index = subprocess.check_output(["node", "-e", js, str(self.site), source], cwd=HERE, encoding="utf-8")
        fixture.write("search.html", page("Search", "site", ["index.html"],
                      '<input type="search" id="site-query"><ul id="site-results"></ul><p id="site-status"></p>'
                      f'<script type="application/json" id="site-index">{index}</script>'))
        verify = module["verify"]
        replacement = patch.dict(package.__globals__, verify=lambda site, report: verify(site, report, vectors=vectors))
        replacement.start()
        self.addCleanup(replacement.stop)

    def test_root_relative_reproducible_contents(self):
        digest = package(self.site, self.report, self.out)
        second = self.out.with_name("second.tar")
        os.utime(self.site / "index.html", (1000, 1000))
        self.assertEqual(package(self.site, self.report, second), digest)
        self.assertEqual(digest, hashlib.sha256(self.out.read_bytes()).hexdigest())
        self.assertEqual(self.out.read_bytes(), second.read_bytes())
        with tarfile.open(self.out) as archive:
            expected = {p.relative_to(self.site).as_posix() for p in self.site.rglob("*") if p.is_file()}
            self.assertEqual(archive.getnames(), sorted(expected))
            for member in archive:
                self.assertTrue(member.isfile())
                self.assertEqual(archive.extractfile(member).read(), (self.site / member.name).read_bytes())

    def test_broken_final_overlay_and_wrong_evidence(self):
        page = self.site / "sdk/rust/api/extra.html"
        page.write_text('<a href="index.html#absent">Broken</a>', encoding="utf-8")
        with self.assertRaises(subprocess.CalledProcessError):
            package(self.site, self.report, self.out)
        page.unlink()
        self.report.write_bytes(self.report.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            package(self.site, self.report, self.out)
        self.assertFalse(self.out.exists())

    def test_incomplete_public_preview(self):
        rule = "spec/rule/FRM-4/index.html"
        cases = [
            ("index.html", "", "empty"),
            ("how-it-works.html", "<h1>Guide</h1>", "navigation"),
            ("search.html", (self.site / "search.html").read_text(encoding="utf-8").replace("site-query", "unused"), "controls"),
            ("search.html", (self.site / "search.html").read_text(encoding="utf-8").replace("#FRM-4", "#VER-1"), "rule"),
            ("404.html", '<a href="index.html">Home</a>', "recovery"),
            (rule, None, "roster"),
            (rule, (self.site / rule).read_text().replace("#FRM-4", "#VER-1"), "redirect"),
            ("spec/latest/index.html", '<a href="../0.1/">Release</a>', "redirect"),
            ("spec/0.1/index.html", "<h1>Empty release</h1>", "release"),
        ]
        for route, replacement, error in cases:
            with self.subTest(route=route, error=error):
                path = self.site / route
                original = path.read_bytes()
                if replacement is None:
                    path.unlink()
                else:
                    path.write_text(replacement, encoding="utf-8")
                try:
                    with self.assertRaisesRegex(ValueError, error):
                        package(self.site, self.report, self.out)
                    self.assertFalse(self.out.exists())
                finally:
                    path.write_bytes(original)

    def test_no_clobber_or_recursive_output(self):
        self.out.write_bytes(b"keep")
        for dest in (self.out, self.site / "nested.tar", self.site / ".." / "aliased.tar"):
            with self.assertRaises(ValueError):
                package(self.site, self.report, dest)
        self.assertEqual(self.out.read_bytes(), b"keep")

    def test_linked_input_is_rejected(self):
        os.link(self.report, self.site / "unexpected.json")
        with self.assertRaisesRegex(ValueError, "regular files"):
            package(self.site, self.report, self.out)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
