"""Verify an offline SDK preview and write a root-relative, reproducible Pages tar."""

import argparse
from hashlib import file_digest
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import stat
import subprocess
import tarfile
from tempfile import TemporaryDirectory


TOOLS = Path(__file__).resolve().parent
verify = runpy.run_path(str(TOOLS / "verify_sdk_preview.py"))["verify"]
PUBLIC_ROUTES = (
    ".nojekyll", "index.html", "assets/home.css", "how-it-works.html", "assets/how.css",
    "search.html", "404.html", "spec/latest/index.html", "docs/how-to.html",
    "docs/how-to-stream-over-websocket.html", "docs/tutorial-decoder-adapter.html",
)


class PublicPage(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = {}
        self.json_scripts = {}
        self.active_json = None
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.setdefault(tag, []).append(attrs)
        if tag == "script":
            self.active_json = attrs.get("id") if attrs.get("type") == "application/json" else None
            if self.active_json:
                self.json_scripts.setdefault(self.active_json, [])

    def handle_endtag(self, tag):
        if tag == "script":
            self.active_json = None

    def handle_data(self, data):
        if self.active_json:
            self.json_scripts[self.active_json].append(data)

    def json_data(self, name):
        return json.loads("".join(self.json_scripts.get(name, [])))

    def values(self, tag, attribute):
        return {attrs.get(attribute) for attrs in self.tags.get(tag, [])}


def verify_public(tree):
    for route in PUBLIC_ROUTES:
        path = tree / route
        if not path.is_file() or (route != ".nojekyll" and not path.read_bytes().strip()):
            raise ValueError(f"missing or empty combined preview route {route}")

    def navigation(route, links, scripts, css):
        page = PublicPage(tree / route)
        if not links <= page.values("a", "href") or not scripts <= page.values("script", "src"):
            raise ValueError(f"incomplete navigation or scripts in {route}")
        if not any(link.get("href") == css and "stylesheet" in link.get("rel", "").split()
                   for link in page.tags.get("link", [])):
            raise ValueError(f"missing stylesheet in {route}")
        return page

    common = "assets/common.js"
    home = navigation("index.html", {"#try", "#install", "how-it-works.html", "search.html"},
                      {common, "assets/home.js"}, "assets/home.css")
    how = navigation("how-it-works.html", {"#picture", "#guard", "spec/index.html", "index.html"},
                     {common, "assets/how.js"}, "assets/how.css")
    for page, name in ((home, "home.html"), (how, "how-it-works.html")):
        template = PublicPage(TOOLS / "templates" / name)
        for tag in template.tags:
            if not (template.values(tag, "id") - {None}) <= page.values(tag, "id"):
                raise ValueError(f"missing interactive elements from {name}")
    chart = home.json_data("numbers-data")
    if not isinstance(chart, list) or not chart or not all(
            isinstance(row, dict) and all(isinstance(row.get(k), (int, float)) for k in ("v", "lo", "hi", "b"))
            for row in chart):
        raise ValueError("missing home chart data")
    search = navigation("search.html", {"index.html"}, {common}, "assets/site.css")
    for name in ("common.js", "home.js", "how.js"):
        if (tree / "assets" / name).read_text(encoding="utf-8") != (TOOLS / "templates" / name).read_text(encoding="utf-8"):
            raise ValueError(f"incorrect preview script {name}")
    if (not any(a.get("id") == "site-query" and a.get("type") == "search" for a in search.tags.get("input", []))
            or "site-results" not in search.values("ul", "id") or "site-status" not in search.values("p", "id")):
        raise ValueError("missing search controls")

    rule_map = json.loads((TOOLS.parents[1] / "spec/conformance/kit/rule-map.json").read_bytes())
    source, suffix = rule_map["source"].split(" ", 1)
    if suffix != "Appendix C.1" or not re.fullmatch(r"spec/nts-1\.0-rc[1-9][0-9]*\.md", source):
        raise ValueError("unexpected canonical rule map source")
    spec = source[:-3] + ".html"
    ids = set(rule_map["rules"])
    shortcuts = tree / "spec/rule"
    if {p.parent.name for p in shortcuts.glob("*/index.html")} != ids:
        raise ValueError("rule recovery roster differs from the canonical rule map")
    if not ids <= PublicPage(tree / spec).values("strong", "id"):
        raise ValueError("versioned specification lacks rule definitions")

    def redirect(route, target):
        page = PublicPage(tree / route)
        refresh = [a.get("content") for a in page.tags.get("meta", []) if a.get("http-equiv", "").lower() == "refresh"]
        if refresh != [f"0; url={target}"] or page.values("a", "href") != {target}:
            raise ValueError(f"incorrect redirect in {route}")

    for rule in ids:
        redirect(f"spec/rule/{rule}/index.html", f"../../{Path(spec).name}#{rule}")
    redirect("spec/latest/index.html", "../0.1/")
    release = PublicPage(tree / "spec/0.1/index.html")
    if ("neuraltextstream-specification-v01" not in release.values("h1", "id")
            or "3-data-model" not in release.values("h2", "id")):
        raise ValueError("latest specification lacks the release data model")
    if not {"/fidetype/index.html", "/fidetype/spec/latest/"} <= PublicPage(tree / "404.html").values("a", "href"):
        raise ValueError("missing subpath recovery links")

    rows = search.json_data("site-index")
    urls = set()
    anchors = {}
    indexed_rules = set()
    if not isinstance(rows, list):
        raise ValueError("invalid search index")
    for row in rows:
        if not isinstance(row, list) or len(row) != 4 or not all(isinstance(s, str) for s in row) or not row[0]:
            raise ValueError("invalid search row")
        url = row[2]
        if row[0] in ids:
            if row[0] in indexed_rules or url != spec + "#" + row[0]:
                raise ValueError("incorrect rule in search index")
            indexed_rules.add(row[0])
        route, _, fragment = url.partition("#")
        if (not re.fullmatch(r"[\w./-]+\.html", route) or route.startswith("/") or ".." in route.split("/")
                or not (tree / route).is_file()):
            raise ValueError("invalid search destination")
        if fragment:
            if route not in anchors:
                page = PublicPage(tree / route)
                anchors[route] = {a["id"] for group in page.tags.values() for a in group if "id" in a}
            if fragment not in anchors[route]:
                raise ValueError(f"missing search destination {url}")
        urls.add(url)
    if indexed_rules != ids or not {"index.html", "how-it-works.html", spec} <= urls:
        raise ValueError("search lacks landing pages or specification rules")


def direct(path):
    path = Path(path)
    if ".." in path.parts or path.absolute() != path.resolve():
        raise ValueError("use direct paths without traversal or links")
    return path.absolute()


def snapshot(source, destination):
    destination.mkdir()
    for entry in source.iterdir():
        info = entry.lstat()
        if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or entry.name.startswith(".") and entry.name != ".nojekyll"
                or any(c in entry.name for c in "\\:")):
            raise ValueError("unexpected hidden, linked or nonportable preview entry")
        target = destination / entry.name
        if stat.S_ISDIR(info.st_mode):
            snapshot(entry, target)
        elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            shutil.copyfile(entry, target)
        else:
            raise ValueError("preview must contain ordinary directories and regular files")


def package(site, report, output):
    site, report, output = map(direct, (site, report, output))
    if (not site.is_dir() or not report.is_file() or report.is_relative_to(site)
            or output.is_relative_to(site) or output.exists() or output == report
            or output.suffix != ".tar" or not output.parent.is_dir()):
        raise ValueError("use a separate report and a new .tar outside the preview")
    with TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        tree = work / "site"
        snapshot(site, tree)
        verify_public(tree)
        verify(tree, report)
        subprocess.run(["node", TOOLS / "build.js", "--out", tree, "--check-only"], check=True)
        archive = work / "preview.tar"
        with tarfile.open(archive, "w", format=tarfile.PAX_FORMAT) as tar:
            for path in sorted(tree.rglob("*"), key=lambda p: p.relative_to(tree).as_posix()):
                if path.is_file():
                    member = tarfile.TarInfo(path.relative_to(tree).as_posix())
                    member.size = path.stat().st_size
                    with path.open("rb") as src:
                        tar.addfile(member, src)
        with archive.open("rb") as src:
            digest = file_digest(src, "sha256").hexdigest()
        os.link(archive, output)  # Atomic no-clobber publication on the same filesystem.
    return digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("--cross-check", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(package(args.site, args.cross_check, args.out))
