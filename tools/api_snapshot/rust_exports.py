"""Read public paths from stable rustdoc's crate pages (including re-exports)."""

from html.parser import HTMLParser
from pathlib import Path
import subprocess
import tempfile


class Page(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.items = []
        self.members = set()
        self.section = ""
        self.item_table = False
        self.in_term = False
        self.alias = ""
        self.feed(file.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        ident = a.get("id", "")
        if tag == "h2":
            self.section = ident
        elif tag == "dl":
            self.item_table = "item-table" in a.get("class", "").split()
        elif tag == "dt" and self.item_table:
            self.in_term = True
            self.alias = ident.removeprefix("reexport.")
        elif tag == "a" and self.in_term and "title" in a:
            kind, sep, qualified = a["title"].partition(" ")
            if sep and "::" in qualified:
                self.items.append((self.alias or qualified.split("::")[-1], kind, a["href"]))
                self.in_term = False
        if ident.startswith(("structfield.", "variant.", "associatedtype.", "associatedconstant.",
                             "method.", "tymethod.")) and self.section in {
            "fields", "variants", "implementations", "associated-types", "associated-const",
            "required-associated-types", "provided-associated-types", "required-associated-consts",
            "provided-associated-consts", "required-methods", "provided-methods",
        }:
            self.members.add(ident)

    def handle_endtag(self, tag):
        if tag == "dt":
            self.in_term = False
        elif tag == "dl":
            self.item_table = False


def paths(crate):
    result = set()
    cache = {}

    def visit(file, prefix, ancestors):
        if file not in cache:
            cache[file] = Page(file)
        page = cache[file]
        for member in page.members:
            result.add(prefix + "::" + member)
        for name, kind, href in page.items:
            key = prefix + "::" + name
            result.add(kind + " " + key)
            if "://" in href:
                continue
            child = (file.parent / href.split("#")[0]).resolve()
            if child.is_relative_to(crate) and child not in ancestors:
                visit(child, key, ancestors | {child})

    start = crate / "index.html"
    visit(start, crate.name, {start})
    if not result:
        raise ValueError("rustdoc produced no public items")
    return result


def snapshot(manifest):
    surfaces = []
    for feature_flag in ("--no-default-features", "--all-features"):
        # A fresh output tree prevents old pages from hiding a deleted item.
        with tempfile.TemporaryDirectory() as out:
            subprocess.run(["cargo", "doc", "--lib", "--locked", "--no-deps", feature_flag,
                            "--manifest-path", str(manifest), "--target-dir", out], check=True)
            surfaces.append(paths(Path(out).resolve() / "doc" / "fidetype"))
    core, full = surfaces
    return {"both": sorted(core & full), "core_only": sorted(core - full), "all_features_only": sorted(full - core)}
