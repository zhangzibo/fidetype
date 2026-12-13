"""Check public navigation and evidence in an already generated SDK preview."""

import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re


VECTORS = Path(__file__).resolve().parents[2] / "spec/conformance"


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links = set()
        self.ids = set()
        self.sections = {}
        self.section = None
        self.rows = []
        self.cell = None
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "a" and "href" in attrs:
            self.links.add(attrs["href"])
        if tag == "section":
            self.section = attrs.get("id")
            self.sections[self.section] = []
        if tag == "tr":
            self.rows.append([])
        if tag == "td":
            self.cell = []

    def handle_data(self, data):
        if self.section is not None:
            self.sections[self.section].append(data)
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == "section":
            self.section = None
        if tag == "td" and self.cell is not None:
            self.rows[-1].append("".join(self.cell).strip())
            self.cell = None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def vector_ids(rows, name):
    ids = set()
    for row in rows:
        vector_id = row.get("id")
        require(isinstance(vector_id, str) and vector_id.strip(), f"{name}: missing vector ID")
        require(vector_id not in ids, f"{name}: duplicate vector ID")
        ids.add(vector_id)
    return ids


def verify(site, report, *, vectors=VECTORS):
    def follow(source, href):
        page = Page(site / source)
        require(href in page.links, f"{source} lacks link to {href}")
        return (site / source).parent / href

    def anchor(path, name):
        require(name in Page(path).ids, f"{path.name} lacks #{name}")

    python = follow("docs/sdks.html", "../sdk/python/api/index.html")
    api = follow(python, "api.html")
    anchor(api, "fidetype.api.open_stream")  # Sphinx autodoc output
    ts = follow("sdk/typescript/index.html", "api/index.html")
    module = follow(ts, "modules/index.html")
    anchor(follow(module, "../functions/index.parseNtsText.html"), "parsentstext")
    rust = follow("sdk/rust/index.html", "api/index.html")
    crate = follow(rust, "fidetype/index.html")
    reader = follow(crate, "reader/index.html")
    anchor(follow(reader, "struct.EventReader.html"), "method.new")

    cli = Page(follow("docs/sdks.html", "../sdk/cli/index.html"))
    for section, option in (("fidetype-collector", "--rank-local-offers"),
                            ("fidetype-aac-bridge", "--token-env"),
                            ("fidetype-benchmark-verify", "--data")):
        help_text = "".join(cli.sections.get(section, []))
        token = rf"(?:^|[\s\[,|]){re.escape(option)}(?=$|[\s=,\]|])"
        require("#" + section in cli.links and re.search(token, help_text),
                f"CLI index or {section} help lacks {option}")

    matrix = follow("conformance/index.html", "compliance-matrix/index.html")
    evidence = json.loads(follow(matrix, "agreement.json").read_bytes())
    raw = report.read_bytes()
    require(evidence["input_sha256"] == hashlib.sha256(raw).hexdigest(), "Cross-check digest mismatch")
    measured = json.loads(raw)
    require(measured["schema"] == "fidetype.sdk-ts.cross-check/1" and measured["ok"] is True,
            "Expected a passing SDK cross-check")
    profiles = {p["profile"]: p for p in measured["profiles"]}
    required = {manifest.parent.name: manifest for manifest in vectors.glob("*/manifest.json")}
    require(required and len(profiles) == len(measured["profiles"])
            and required.keys() == profiles.keys() == evidence["profiles"].keys(), "Profile coverage mismatch")
    rendered = Page(matrix).rows
    for name, profile in profiles.items():
        manifest = json.loads(required[name].read_bytes())
        require(vector_ids(profile["rows"], name) == vector_ids(manifest["vectors"], name),
                f"{name}: vector roster mismatch")
        total = len(profile["rows"])
        require(total > 0 and profile["vectors"] == total == evidence["profiles"][name]["rows"],
                f"{name}: missing vector outcomes")
        expected = [name, str(total)]
        for language in ("typescript", "rust"):
            # This CI job supplies all three SDKs. A skipped SDK must fail the job.
            matched = sum(row.get(language) == row["python"] and row["python"] != "missing"
                          for row in profile["rows"])
            pair = evidence["profiles"][name]["pairs"].get(language)
            require(matched == total and pair == {"matched": matched, "compared": total},
                    f"{name}: incomplete {language} agreement")
            expected.append(f"{matched}/{total}")
        require(expected in rendered, f"{name}: matrix cells disagree with measured results")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("--cross-check", type=Path, required=True)
    args = parser.parse_args()
    verify(args.site.resolve(), args.cross_check)
