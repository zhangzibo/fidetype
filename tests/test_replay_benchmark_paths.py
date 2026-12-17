"""Exercise path assignments without running imports, mkdir calls or replays."""

import ast
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"


def declarations(script, *names, **bindings):
    path = EXPERIMENTS / ("2026-11-16-" + script)
    body = [
        node for node in ast.parse(path.read_bytes()).body
        if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) in names
    ]
    scope = dict(Path=Path, os=os, **bindings)
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), scope)
    return SimpleNamespace(**scope)


@pytest.mark.parametrize("setting", [None, "", "~/custom data", "absolute"])
def test_replay_benchmark_paths(monkeypatch, setting):
    home = EXPERIMENTS / "generated home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting == "absolute":
        setting = str(EXPERIMENTS / "configured root")
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)

    def fallback(cls):
        assert not setting, "configured paths must skip home lookup"
        return home

    monkeypatch.setattr(Path, "home", classmethod(fallback))
    root = Path(setting).expanduser() if setting else home / "bci-data"
    derived = root / "derived"
    personal = declarations("p5-01-personal/replay.py", "DATA_ROOT", "PILOT", "GATED", "OWN")
    assert personal.PILOT == derived / "f1-e2-pilot/replay/frozen"
    assert personal.GATED == derived / "f1-e2-pilot-gated/replay/frozen"
    assert personal.OWN == derived / "p5-01-personal"
    declarations("p5-01-personal/replay_p5_10.py", "R.OWN", R=personal)
    assert personal.OWN == derived / "p5-10-personal-guard-risk"

    precision = declarations("p5-02-precision/run.py", "DATA_ROOT", "DER", "OWN")
    online = declarations("p5-11-online-replay/replay.py", "DATA_ROOT", "DER", "SRC", "OWN")
    assert online.SRC == precision.OWN == derived / "p5-02-precision"
    assert online.OWN == derived / "p5-11-online-replay"

    tracks = declarations("p6-01-tracks/run.py", "DATA_ROOT", "DER", "TRUTH_DIR")
    assert tracks.DER == derived / "p6-01-tracks"
    assert tracks.TRUTH_DIR == root / "benchmark"
    scorer = declarations("p6-02-scorer/run.py", "DATA_ROOT", "DER", "OWN", "DATA")
    assert scorer.OWN == derived / "p6-02-scorer"
    assert scorer.DATA == {
        "b2t24-t12": root / "raw/b2t24/extracted/competitionData",
        "willett-hw": root / "raw/willett-handwriting/extracted/handwritingBCIData",
        "kt-semg": root / "raw/kt-semg",
        "emg2qwerty": root / "raw/emg2qwerty/extracted/emg2qwerty-data-2021-08",
    }
