"""Follow the dashboard link in an offline build and compare it with the checkout queue."""

import html
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_site_queue_shows_current_work_and_links_to_full_criteria(tmp_path):
    def node(*args):
        return subprocess.check_output(["node", *args], cwd=ROOT, encoding="utf-8")

    out = tmp_path / "site"
    assert "local links: all OK" in node("tools/site/build.js", "--out", str(out))
    dashboard = out / "progress/index.html"
    path = "engineering-queue.html"
    assert f'href="{path}"' in dashboard.read_text(encoding="utf-8")
    page = (dashboard.parent / path).read_text(encoding="utf-8")
    main = page.split('<main ', 1)[1].split('</main>', 1)[0]
    assert 'href="index.html">Progress dashboard' in main

    cli = "tools/progress/engineering-queue.js"
    counts = Counter(item["state"] for item in json.loads(node(cli)))
    assert [int(x) for x in re.findall(r"<td>(\d+)</td>", main)] == [
        counts[key] for key in ("ready", "active", "waiting", "outside")
    ]
    roadmap = "https://github.com/zhangzibo/fidetype/blob/main/wiki/questions/roadmap-standard.md"
    next_steps = json.loads(node(cli, "--next", "4"))
    selected = re.findall(r'<li><a href="([^"]+)">', main)
    assert selected == [roadmap + step["roadmap"].partition(".md")[2] for step in next_steps]
    assert f'href="{roadmap}">Full project roadmap' in main
    visible = html.unescape(re.sub("<[^>]+>", " ", main))
    assert not re.search(r"\b(?:[A-Z]{1,2}\d+-\d+[a-z]?|[DGR]-\d+|gap \d+|tcfg-[0-9a-f]+)\b", visible, re.I)
