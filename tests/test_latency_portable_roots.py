"""Check latency path declarations without importing experiment code."""

import ast
import glob
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


REPO = Path(__file__).resolve().parents[1]
BUDGET = REPO / "experiments/2026-11-20-p3-12-emg-latency-budget"
LOOP = REPO / "experiments/2026-11-21-p3-13-streaming-crt-loop"


def paths(script, **bindings):
    names = {
        "HERE", "REPO", "DATA_ROOT", "DER", "P1101", "P1107", "P1109", "P312",
        "OWN", "OUT", "STOP", "EXP1107", "EXP312", "D", "MODEL_CONFIG", "MODEL_PARAMS",
        "SESSIONS", "files",
    }
    body = [
        node for node in ast.parse(script.read_bytes()).body
        if isinstance(node, ast.Assign) and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name) and node.targets[0].id in names
    ]
    scope = {"Path": Path, "os": os, "__file__": str(script), **bindings}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(script), "exec"), scope)
    return SimpleNamespace(**scope)


@pytest.mark.parametrize("setting", [None, "", "~/custom root", "absolute"])
def test_latency_roots(monkeypatch, setting):
    home = REPO / "generated home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting == "absolute":
        setting = str(REPO / "generated [1]")
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)

    def fallback(cls):
        assert not setting, "an override must skip the home fallback"
        return home

    monkeypatch.setattr(Path, "home", classmethod(fallback))
    root = Path(setting).expanduser() if setting else home / "bci-data"
    derived = root / "derived"
    decoder = derived / "p11-01-emg-decoder"
    budget = paths(BUDGET / "run.py")
    loop = paths(LOOP / "run.py")
    export = paths(LOOP / "export_params.py")
    for runner, folder, task in [(budget, BUDGET, "p3-12"), (loop, LOOP, "p3-13")]:
        assert runner.P1101 == decoder
        assert runner.P1107 == derived / "p11-07"
        assert runner.OWN == derived / task
        assert runner.STOP == runner.OWN / "STOP"
        assert runner.OUT == folder / "results"
    assert budget.EXP1107 == REPO / "experiments/2026-11-20-p11-07-emg-beam-lm"
    assert loop.EXP312 == BUDGET
    assert loop.P312 == budget.OWN
    assert loop.P1109 == derived / "p11-09"
    assert export.P1101 == decoder
    assert export.OWN == loop.OWN

    def generated_glob(pattern):
        assert pattern == os.path.join(glob.escape(str(decoder / "sessions")), "*.feat.npy")
        return [f"{i}.feat.npy" for i in reversed(range(8))]

    check = paths(BUDGET / "f64_check.py", glob=SimpleNamespace(glob=generated_glob, escape=glob.escape))
    assert check.REPO == REPO
    assert check.MODEL_CONFIG == budget.P1107 / "modellat-gpu.json"
    assert check.MODEL_PARAMS == budget.P1107 / "modellat-params-u0.npz"
    assert check.files == [f"{i}.feat.npy" for i in range(6)]
