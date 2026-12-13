"""Exercise both reference renderers against a generated SDK in an isolated preview."""
from importlib.util import find_spec
from pathlib import Path
import runpy

import pytest


HERE = Path(__file__).resolve().parent
GENERATE = runpy.run_path(str(HERE / "sphinx_reference.py"))["generate"]
RULES = runpy.run_path(str(HERE / "python_reference.py"))["RULES"]


@pytest.mark.parametrize("renderer", ["inspect", "sphinx"])
def test_reference(renderer, tmp_path, monkeypatch):
    if renderer == "sphinx" and not find_spec("sphinx"):
        pytest.skip("optional Sphinx installation required")
    if renderer == "inspect":
        monkeypatch.setitem(GENERATE.__globals__, "find_spec", lambda _: None)
    source = tmp_path / "checkout/src/fidetype"
    source.mkdir(parents=True)
    (source / "__init__.py").touch()
    # The marker proves autodoc imported the snapshot, even in an editable SDK environment.
    api = '''__all__ = ["validate"]
def validate(item):
    """Check a generated item.

    Args:
        item (str): Synthetic Napoleon parameter marker.
    """
'''
    (source / "api.py").write_text(api, encoding="utf-8")
    for module, cls, methods in [("writer", "StreamWriter", ["frame", "segment_end"]),
                                 ("streams", "NeuralTextStream", ["validate"]),
                                 ("trust", "StreamingTrustLayer", ["push"])]:
        lines = [f'__all__ = ["{cls}"]', f"class {cls}:"]
        lines.extend(f"    def {name}(self): pass" for name in methods)
        (source / f"{module}.py").write_text("\n".join(lines), encoding="utf-8")
    monkeypatch.setitem(GENERATE.__globals__, "ROOT", tmp_path / "checkout")
    site = tmp_path / "preview"
    (site / "docs").mkdir(parents=True)
    (site / "docs/sdks.html").write_text('<h2 id="python-sdk-guide">Guide</h2>', encoding="utf-8")
    (site / "spec").mkdir()
    spec = site / "spec/nts-1.0-rc4.html"
    rules = sorted({rule for ids in RULES.values() for rule in ids})
    spec.write_text("".join(f"<li><strong>[{rule}]</strong> Rule.</li>" for rule in rules),
                    encoding="utf-8")
    GENERATE(site)
    out = site / "sdk/python/api"
    assert sorted(p.name for p in out.iterdir()) == ["api.html", "index.html", "streams.html",
                                                      "trust.html", "writer.html"]
    assert "../sdk/python/api/index.html" in (site / "docs/sdks.html").read_text()
    api_html = (out / "api.html").read_text(encoding="utf-8")
    assert "Synthetic Napoleon parameter marker" in api_html
    if renderer == "sphinx":
        assert 'id="fidetype.api.validate"' in api_html
        assert "Parameters" in api_html and "Args:" not in api_html
    else:
        assert "<pre><code>validate(item)" in api_html
    for symbol, ids in RULES.items():
        module, name = symbol.split(".", 1)
        html = (out / f"{module}.html").read_text(encoding="utf-8")
        assert f'id="{name}"' in html
        for rule in ids:
            assert f'href="../../../spec/{spec.name}#{rule}"' in html
            assert spec.read_text().count(f'id="{rule}"') == 1
    assert "No source docstring available." in (out / "trust.html").read_text(encoding="utf-8")
