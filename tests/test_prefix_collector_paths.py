"""Evaluate only path declarations, without loading decoders or replay data."""

import ast
import os
from pathlib import Path

import pytest


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"


def paths(folder):
    script = EXPERIMENTS / folder / "run.py"
    names = {"DATA_ROOT", "DER", "OWN_ROOT", "D_IN", "SOURCES", "OWN", "VIEWS", "P524_DEC"}
    body = [
        node for node in ast.parse(script.read_bytes()).body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id in names for t in node.targets)
    ]
    scope = {"Path": Path, "os": os}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(script), "exec"), scope)
    return scope


@pytest.mark.parametrize("setting", [None, "", "~/alternate", "absolute"])
def test_prefix_collector_paths(monkeypatch, setting):
    home = EXPERIMENTS / "generated home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting == "absolute":
        setting = str(EXPERIMENTS / "generated root")
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)

    def fallback(cls):
        assert not setting, "configured roots must skip home lookup"
        return home

    monkeypatch.setattr(Path, "home", classmethod(fallback))
    root = Path(setting).expanduser() if setting else home / "bci-data"
    derived = root / "derived"
    collector = paths("2026-11-17-p3-08-b2t25-collector-replay")
    assert collector["OWN_ROOT"] == derived / "p3-08-collector-replay"
    sources = collector["SOURCES"]
    assert sources["m4-12"]["held"] == derived / "m4-01-02-lookahead/logprobs-m4-12-fixed0.npz"
    assert sources["m4-13"]["held"] == derived / "m4-13/logprobs-m4-13-long0-val_eval.npz"
    assert sources["m4-13"]["held_fallback"] == (
        derived / "trust-reruns-m4-13/logprobs-m4-13-long0-val_eval.npz"
    )
    assert all(derived in path.parents for source in sources.values() for path in source.values())

    learned = paths("2026-11-18-p5-23-learned-confidence")
    prefix = paths("2026-11-18-p5-24-prefix-commits")
    streaming = paths("2026-11-18-p5-27-streaming-prefix")
    assert learned["OWN"] == derived / "p5-23"
    assert prefix["OWN"] == derived / "p5-24"
    assert streaming["OWN"] == derived / "p5-27"
    assert streaming["VIEWS"] == derived / "p5-27/views"
    assert streaming["P524_DEC"] == prefix["OWN"] / "decisions-p5-24-t15-m4-13-prefix.json"
