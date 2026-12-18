"""Evaluate only path declarations, without importing historical runners."""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"
RAW = "raw/willett-handwriting/extracted/handwritingBCIData/Datasets"
LP = "derived/p14-41"
TRACKS = "2026-11-25-p15-56-signal-check-tracks"
PATHS = {
    "2026-11-20-p14-49-willett-gate-blocked-lm": dict(
        OWN="derived/p14-49", P15="derived/p15-08", P1448="derived/p14-48",
        P1538="derived/p15-38", P1525="derived/p15-25"),
    "2026-11-21-p14-55-willett-gate-robustness": dict(OWN="derived/p14-55", RAW=RAW, P1441=LP),
    "2026-11-21-p14-57-direction-aware-offer": dict(
        OWN="derived/p14-57", RAW=RAW, P1441=LP, P1455="derived/p14-55"),
    "2026-11-22-p14-59-ship-lo": dict(OWN="derived/p14-59", P1441=LP),
    "2026-11-22-p5-36-frame-order": dict(OWN="derived/p5-36", P1441=LP),
    "2026-11-22-p5-36b-two-direction-lm": dict(
        OWN="derived/p5-36b", RAW=RAW, P1441=LP, P1455="derived/p14-55", P1457="derived/p14-57"),
    "2026-11-22-p5-37-fixed-threshold": dict(OWN="derived/p5-37", RAW=RAW, P1441=LP),
    "2026-11-23-p14-60-ship-direction-gate": dict(OWN="derived/p14-60", LP=LP),
    "2026-11-23-p5-38-fast-direction-gate": dict(OWN="derived/p5-38", LP=LP),
    "2026-11-24-p5-41-fast-builtin-direction-gate": dict(OWN="derived/p5-41", LP=LP),
    TRACKS: dict(OWN_ROOT="derived/p15-56",
                 LLM_PATH="models/qwen2.5-1.5b-instruct-gguf/qwen2.5-1.5b-instruct-q4_k_m.gguf"),
}


def declarations(folder, names):
    path = EXPERIMENTS / folder / "run.py"
    body = []
    for node in ast.parse(path.read_bytes()).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in node.targets):
            body.append(node)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            call = node.value
            if (ast.unparse(call.func) == "os.environ.setdefault" and call.args
                    and isinstance(call.args[0], ast.Constant) and call.args[0].value == "FIDETYPE_PRETRAINED_DIR"):
                body.append(node)
    return compile(ast.Module(body=body, type_ignores=[]), str(path), "exec")


@pytest.mark.parametrize("folder", PATHS)
@pytest.mark.parametrize("setting", [None, "", "~/alternate", "absolute"])
def test_replay_paths(folder, setting, monkeypatch):
    home = EXPERIMENTS.parent / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting == "absolute":
        setting = str(home.parent / "custom root")
    root = Path(setting).expanduser() if setting else home / "bci-data"
    code = declarations(folder, {"DATA_ROOT", "DATA", "DER", *PATHS[folder]})
    for override in (None, str(home / "custom weights")):
        env = {} if setting is None else {"FIDETYPE_BCI_DATA": setting}
        if override is not None:
            env["FIDETYPE_PRETRAINED_DIR"] = override
        scope = {"os": SimpleNamespace(environ=env), "Path": Path}
        exec(code, scope)
        assert scope["DATA_ROOT"] == root
        for name, suffix in PATHS[folder].items():
            assert scope[name] == root / suffix
        expected = override if folder == TRACKS else override or str(root / "pretrained")
        assert env.get("FIDETYPE_PRETRAINED_DIR") == expected


def test_margin_guard_keeps_shared_derived_root():
    # Only the docstring contained local paths. The shared loader owns DER.
    derived = Path("generated shared root") / "derived"
    scope = {"K": SimpleNamespace(DER=derived)}
    code = declarations("2026-11-20-p15-34-margin-guard", {"DER", "OWN_ROOT", "STOP", "P1522", "P1526"})
    exec(code, scope)
    assert scope["OWN_ROOT"] == derived / "p15-34"
    assert scope["STOP"] == derived / "p15-34/STOP"
    assert scope["P1522"] == derived / "p15-22"
    assert scope["P1526"] == derived / "p15-26"
