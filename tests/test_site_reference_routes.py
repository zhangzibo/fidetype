"""Check the public reference routes from a fresh, offline Pages build."""

import html
from pathlib import Path
import re
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_reference_routes_from_home(tmp_path):
    out = tmp_path / "site"
    log = subprocess.check_output(["node", "tools/site/build.js", "--out", str(out)],
                                  cwd=ROOT, encoding="utf-8")
    assert "local links: all OK" in log and "external loads: none" in log

    def follow(page, href):
        assert f'href="{href}"' in page.read_text(encoding="utf-8")
        dest = (page.parent / href).resolve()
        assert dest.is_file() and dest.is_relative_to(out)
        return dest

    home = out / "index.html"
    sdk = follow(home, "docs/sdks.html")
    assert 'id="python-sdk-guide"' in sdk.read_text(encoding="utf-8")
    for language in ("typescript", "rust"):
        guide = follow(sdk, f"../sdk/{language}/index.html").read_text(encoding="utf-8")
        assert f"sdk/{language}/README.md" in guide and "<pre>" in guide
    follow(follow(home, "benchmark/index.html"), "leaderboard.html")
    spec = follow(home, "spec/index.html")
    versions = (ROOT / "spec").glob("nts-1.0-rc*.md")
    latest = max(versions, key=lambda p: int(p.stem.split("-rc")[-1]))
    follow(spec, latest.with_suffix(".html").name)

    proposals = follow(spec, "feps/index.html").read_text(encoding="utf-8")
    rows = re.findall(r'<tr><td>(\d{4})</td><td><a href="([^"]+)">[^<]+</a></td><td>(.*?)</td></tr>', proposals)
    files = sorted((ROOT / "spec/feps").glob("[0-9][0-9][0-9][0-9]-*.md"))
    files = [p for p in files if not p.name.startswith("0000-")]
    assert len(rows) == len(files) > 0
    for (number, url, status), source in zip(rows, files, strict=True):
        assert number == source.name[:4] and url.endswith("/blob/main/spec/feps/" + source.name)
        status_line = next(s for s in source.read_text(encoding="utf-8").splitlines() if s.startswith("| **Status**"))
        expected = status_line.split("|")[2].strip()
        for label, target in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", expected):
            linked = re.search(rf'<a href="([^"]+)">{re.escape(label)}</a>', status)
            assert linked
            local = Path(target).with_suffix(".html").as_posix()
            if (out / "spec/feps" / local).is_file():
                assert linked[1] == local
            else:
                assert linked[1].endswith("/blob/main/spec/" + Path(target).name)
            expected = expected.replace(f"[{label}]({target})", label)
        expected = re.sub(r", roadmap P\d+-\d+\b", "", expected).replace("`", "")
        assert html.unescape(re.sub(r"<[^>]+>", "", status)) == expected
