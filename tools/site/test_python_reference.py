"""Check the Python API against the checkout and follow its links in a disposable site."""
from html.parser import HTMLParser
import importlib
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest


SITE = Path(__file__).resolve().parent
GENERATOR = runpy.run_path(str(SITE / "python_reference.py"))


class Links(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.ids = []
        self.hrefs = []
        self.feed(page.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "a" and "href" in attrs:
            self.hrefs.append(attrs["href"])


@pytest.fixture(scope="module")
def preview(tmp_path_factory):
    node = shutil.which("node")
    if not node:
        pytest.skip("site rendering requires Node")
    out = tmp_path_factory.mktemp("python-reference") / "site"
    # Exercise the SDK build entry point with only Python generation enabled.
    # Block training and hardware imports even if those packages are installed.
    script = """
import runpy, sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve().parents[2] / 'src'))
class Guard:
    def find_spec(self, fullname, *args):
        # The decoders help parser lives in fidetype.pretrained.__main__.
        if fullname.split('.')[0] in ('torch', 'pylsl', 'brainflow', 'mne') or any(
            'train' in part and part != 'pretrained' for part in fullname.split('.')
        ):
            raise AssertionError(fullname)
sys.meta_path.insert(0, Guard())
build = runpy.run_path(sys.argv[1])['build']
build.__globals__['typedoc_command'] = lambda node: None
import shutil
which = shutil.which
shutil.which = lambda name: None if name == 'cargo' else which(name)
build(Path(sys.argv[2]))
"""
    subprocess.run([sys.executable, "-I", "-B", "-c", script, SITE / "build_sdk_reference.py", out], check=True)
    return out


def test_all_declared_exports_and_representative_docstring(preview):
    api = preview / "sdk/python/api"
    assert "../sdk/python/api/index.html" in Links(preview / "docs/sdks.html").hrefs
    for name in ("api", "writer", "streams", "trust"):
        module = importlib.import_module(f"fidetype.{name}")
        assert f"{name}.html" in Links(api / "index.html").hrefs
        ids = Links(api / f"{name}.html").ids
        assert set(module.__all__) == {key for key in ids if "." not in key}
        assert len(ids) == len(set(ids))
    assert "Write one frame at time" in (api / "writer.html").read_text(encoding="utf-8")
    assert "open_stream" in (api / "api.html").read_text(encoding="utf-8")
    assert {"TrustGuard.decide", "Action.COMMIT", "StreamingTrustLayer.push"} <= set(Links(api / "trust.html").ids)


def test_methods_without_source_docstrings_keep_signature_and_label(preview):
    html = (preview / "sdk/python/api/trust.html").read_text(encoding="utf-8")
    for name in ("FeedbackUser.respond_offer", "FeedbackUser.respond_commit", "GuardedUpdateLoop.report"):
        section = re.split(r"<h[23] ", html.split(f'id="{name}"', 1)[1], maxsplit=1)[0]
        assert f"<pre><code>{name}(" in section
        cls, method = name.split(".")
        member = getattr(getattr(importlib.import_module("fidetype.trust"), cls), method)
        assert ("<p>No source docstring available.</p>" in section) == (not member.__doc__)


@pytest.mark.parametrize("href", ["missing.html", "index.html#missing-symbol"])
def test_broken_generated_link_blocks_publication(tmp_path, monkeypatch, href):
    if not shutil.which("node"):
        pytest.skip("site link checking requires Node")
    build = runpy.run_path(str(SITE / "build_sdk_reference.py"))["build"]

    def generate(site):
        api = site / "sdk/python/api"
        api.mkdir(parents=True)
        (api / "index.html").write_text(f'<a href="{href}">symbol</a>', encoding="utf-8")

    def load_generator(path):
        if Path(path).name == "sphinx_reference.py":
            return {"generate": generate}
        return runpy.run_path(path)

    monkeypatch.setitem(build.__globals__, "runpy", SimpleNamespace(run_path=load_generator))
    out = tmp_path / "preview"
    with pytest.raises(subprocess.CalledProcessError) as failure:
        build(out)
    assert "--check-only" in failure.value.cmd
    assert not out.exists()


def test_rule_links_reach_definitions(preview):
    spec, = (preview / "spec").glob("nts-1.0-rc*.html")
    text = spec.read_text(encoding="utf-8")
    for symbol, rules in GENERATOR["RULES"].items():
        module, name = symbol.split(".", 1)
        doc = (preview / f"sdk/python/api/{module}.html").read_text(encoding="utf-8")
        section = re.split(r"<h[23] ", doc.split(f'id="{name}"', 1)[1], maxsplit=1)[0]
        for rule in rules:
            assert f'href="../../../spec/{spec.name}#{rule}"' in section
            assert text.count(f'id="{rule}"') == 1
    assert 'id="FRM-4">[FRM-4]</strong> Log-probabilities MUST' in text
    assert 'id="SEG-5">[SEG-5]</strong> <code>unit</code>' in text
