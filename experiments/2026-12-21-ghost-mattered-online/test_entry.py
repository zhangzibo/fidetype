"""Synthetic checks for the pinned entry point. No dataset reads."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import pytest


def entry():
    return runpy.run_path(str(Path(__file__).with_name("run.py")))["main"].__globals__


def test_pins_fail_closed(monkeypatch):
    app = entry()
    assert len(app["verify"]()) == 7
    digest = app["digest"]
    monkeypatch.setitem(app, "digest", lambda p: "changed" if p.name == "_baseline.py" else digest(p))
    with pytest.raises(SystemExit, match="Frozen protocol"):
        app["verify"]()


def test_public_output_excludes_bins_of_every_size():
    bins = [{"n": 1}, {"n": 10}]
    raw = {"gate": {"pass": False}, "models": {
        name: {"ece": 0.09, "reliability": bins} for name in ("primary", "control")
    }}
    assert entry()["public_metrics"](raw) == {
        "gate": {"pass": False},
        "models": {"primary": {"ece": 0.09}, "control": {"ece": 0.09}},
    }
    assert raw["models"]["primary"]["reliability"] == bins


@pytest.mark.parametrize("failure", [SystemExit, ValueError, OSError])
def test_loader_error_keeps_names_private(tmp_path, monkeypatch, capsys, failure):
    app = entry()
    original = tmp_path / "prior"
    old = SimpleNamespace(DATA=tmp_path, OUT=original, check_hashes=lambda: None,
                          load_sha_list=dict)

    def fail(_):
        old.log("private-file")
        raise failure("private-file")

    old.load_all = fail
    monkeypatch.setitem(app, "load_module", lambda *_: old)
    monkeypatch.setattr(sys, "path", list(sys.path))
    with pytest.raises(SystemExit) as exc:
        app["main"]()
    assert exc.value.code == "Private input or feature verification failed"
    assert exc.value.__suppress_context__
    assert not original.exists()
    assert old.OUT.parent == tmp_path.resolve() / "derived" / app["HERE"].name
    assert not (old.OUT / "aggregate.json").exists()
    assert "private-file" not in str(capsys.readouterr())
