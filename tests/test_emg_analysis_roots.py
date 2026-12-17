"""Check only EMG root declarations, without importing experiment modules."""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"
SCRIPTS = (
    "2026-11-20-p11-07-emg-beam-lm/run.py",
    "2026-11-20-p11-12-emg-nosignal-gate/run.py",
    "2026-11-20-p11-13-intended-text-cards/cards.py",
    "2026-11-20-p11-14-emg-lm-confidence/cards.py",
    "2026-11-20-p11-14-emg-lm-confidence/run.py",
    "2026-11-21-p11-16-emg-prefix-confidence/run.py",
    "2026-11-21-p11-17-emg-calibration-ci/run.py",
    "2026-11-21-p11-18-emg-above-alpha/run.py",
    "2026-11-21-p11-19-multi-split/run.py",
    "2026-11-21-p11-20-emg-shift-robust/run.py",
)


@pytest.mark.parametrize("script", SCRIPTS)
@pytest.mark.parametrize("setting", [None, "", "~/alternate", "absolute"])
def test_emg_analysis_root(monkeypatch, script, setting):
    home = Path(EXPERIMENTS.anchor) / "generated home"
    override = home.parent / "custom data root"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))

    def fallback(cls):
        assert not setting, "configured roots must skip the home fallback"
        return home

    monkeypatch.setattr(Path, "home", classmethod(fallback))
    env = {}
    if setting is not None:
        env["FIDETYPE_BCI_DATA"] = str(override) if setting == "absolute" else setting
    expected = override if setting == "absolute" else home / ("alternate" if setting else "bci-data")

    source = EXPERIMENTS / script
    body = [
        node for node in ast.parse(source.read_bytes()).body
        if isinstance(node, ast.Assign) and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name) and node.targets[0].id in {"DATA_ROOT", "DER", "E2Q_DATA"}
    ]
    scope = {"Path": Path, "os": SimpleNamespace(environ=env)}
    exec(compile(ast.Module(body=body, type_ignores=[]), script, "exec"), scope)
    assert scope["DER"] == expected / "derived"
    if script == "2026-11-21-p11-20-emg-shift-robust/run.py":
        assert scope["E2Q_DATA"] == expected / "raw/emg2qwerty/extracted/emg2qwerty-data-2021-08"
