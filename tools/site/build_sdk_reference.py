"""Build the local site with the SDK references available on this machine."""
import argparse
from importlib.util import find_spec
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "tools/site"
generate_matrix = runpy.run_path(str(SITE / "compliance_matrix.py"))["generate"]


def typedoc_command(node):
    for base in (ROOT / "sdk/typescript", ROOT):
        package = base / "node_modules/typedoc/package.json"
        if package.is_file():
            binary = json.loads(package.read_text(encoding="utf-8"))["bin"]
            entry = binary if isinstance(binary, str) else binary["typedoc"]
            return [node, str(package.parent / entry)]
    executable = shutil.which("typedoc")
    return [executable] if executable else None


class ReferenceLinks(HTMLParser):
    """Check native HTML attributes, leaving generator-managed fragments to the browser."""

    def __init__(self, root, page):
        super().__init__()
        self.root = root
        self.page = page

    def handle_starttag(self, tag, attrs):
        for attr, value in attrs:
            if attr not in ("src", "href") or not value:
                continue
            url = urlsplit(value)
            if url.scheme or url.netloc:
                if (url.scheme in ("http", "https") or url.netloc) and tag not in ("a", "area"):
                    raise ValueError(f"{self.page.name}: external resource {value}")
                continue
            if url.path:
                target = (self.page.parent / unquote(url.path)).resolve()
                if target.is_dir() or url.path.endswith("/"):
                    target = (target / "index.html").resolve()
                if not target.is_relative_to(self.root) or not target.is_file():
                    raise ValueError(f"{self.page.name}: missing local reference {value}")


def publish_reference(source, out, language, entry="index.html"):
    if not (source / entry).is_file():
        raise ValueError(f"{language} generator did not produce {entry}")
    if entry != "index.html":
        # Keep rustdoc's crate, source and shared asset directories at their native depths.
        (source / "index.html").write_text(
            f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Rust SDK API</title>'
            f'<meta http-equiv="refresh" content="0;url={entry}"><a href="{entry}">Rust SDK API</a></html>\n',
            encoding="utf-8",
        )
    for page in source.rglob("*.html"):
        checker = ReferenceLinks(source.resolve(), page)
        checker.feed(page.read_text(encoding="utf-8"))
        checker.close()
    guide = out / "sdk" / language / "index.html"
    shutil.copytree(source, guide.parent / "api", ignore=shutil.ignore_patterns(".lock"))
    if guide.is_file():
        html = guide.read_text(encoding="utf-8")
        heading = html.index("</h1>") + len("</h1>")
        label = "TypeScript" if language == "typescript" else "Rust"
        link = f'<p><a href="api/index.html">{label} API reference</a></p>'
        guide.write_text(html[:heading] + link + html[heading:], encoding="utf-8")


def check_output(out):
    if ".." in out.parts or out.absolute() != out.resolve():
        raise ValueError("choose a direct output path without aliases, junctions or symlinks")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError("choose a new or empty output directory")


def build(out, cross_check=None):
    check_output(out)
    node = shutil.which("node")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        preview = work / "site"
        if node:
            # build.js cleans its output recursively. Give it only a private scratch path.
            subprocess.run([node, SITE / "build.js", "--out", preview], check=True)
            generate_matrix(preview, cross_check)
            registry = preview / "conformance/index.html"
            html = registry.read_text(encoding="utf-8")
            heading = html.index("</h1>") + len("</h1>")
            link = '<p><a href="compliance-matrix/index.html">SDK compliance matrix</a></p>'
            registry.write_text(html[:heading] + link + html[heading:], encoding="utf-8")
            if sys.version_info >= (3, 12) and find_spec("fidetype") and find_spec("numpy"):
                runpy.run_path(str(SITE / "sphinx_reference.py"))["generate"](preview)
                runpy.run_path(str(SITE / "cli_reference.py"))["generate"](preview)
            else:
                print("warning: Python SDK environment unavailable; skipping Python API and CLI references",
                      file=sys.stderr)
        else:
            print("warning: Node unavailable; skipping site pages and TypeDoc", file=sys.stderr)
        command = typedoc_command(node) if node else None
        if command:
            dest = work / "typedoc"
            subprocess.run([*command, "--tsconfig", SITE / "typedoc.tsconfig.json", "--out", dest,
                            "--readme", "none", "--disableSources", "--disableGit",
                            "src/index.ts", "src/node.ts"], cwd=ROOT / "sdk/typescript", check=True)
            publish_reference(dest, preview, "typescript")
        elif node:
            print("warning: TypeDoc unavailable; skipping TypeScript API reference", file=sys.stderr)

        cargo = shutil.which("cargo")
        if cargo and shutil.which("rustdoc"):
            target = work / "cargo"
            subprocess.run([cargo, "doc", "--locked", "--offline", "--lib", "--no-deps",
                            "--target-dir", target], cwd=ROOT / "sdk/rust", check=True,
                           env={**os.environ, "RUSTUP_AUTO_INSTALL": "0"})
            publish_reference(target / "doc", preview, "rust", "fidetype/index.html")
        else:
            print("warning: Cargo or rustdoc unavailable; skipping Rust API reference", file=sys.stderr)
        if preview.is_dir():
            if node:
                benchmark = preview / "benchmark/index.html"
                html = benchmark.read_text(encoding="utf-8")
                marker = "<!-- SDK references -->"
                if html.count(marker) != 1:
                    raise ValueError("missing benchmark SDK navigation slot")
                links = [f'<a href="../sdk/{lang}/api/index.html">{label} API reference</a>'
                         for lang, label in (("python", "Python"), ("typescript", "TypeScript"), ("rust", "Rust"))
                         if (preview / "sdk" / lang / "api/index.html").is_file()]
                benchmark.write_text(html.replace(marker, "\n".join(links)), encoding="utf-8")
                subprocess.run([node, SITE / "build.js", "--out", preview, "--check-only"], check=True)
            check_output(out)
            out.mkdir(parents=True, exist_ok=True)
            for item in preview.iterdir():
                if item.is_dir():
                    shutil.copytree(item, out / item.name)
                else:
                    with item.open("rb") as src, (out / item.name).open("xb") as dst:
                        shutil.copyfileobj(src, dst)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "_site")
    parser.add_argument("--cross-check", type=Path, help="Include measured cross-check.mjs JSON in the SDK matrix")
    try:
        args = parser.parse_args()
        build(args.out, args.cross_check)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"SDK site build failed: {exc}")
