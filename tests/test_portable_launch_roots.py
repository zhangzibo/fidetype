"""Evaluate isolated path expressions only. Never start a runner or read its data."""

import argparse
import ast
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
LAUNCH = {
    "2026-11-16-f1-e2-selfimprove-pilot": "f1-e2-pilot",
    "2026-11-16-p15-06-halluc-bound": "p15-06-halluc-bound",
    "2026-11-17-p14-18-19-followups": "p14-18-19",
    "2026-11-18-p15-13-gate-fix": "p15-13-gate-fix",
    "2026-11-18-p15-24-recal-rule": "p15-24",
    "2026-11-19-p15-22-llm-learned": "p15-22",
    "2026-11-20-p11-07-emg-beam-lm": "p11-07",
    "2026-11-20-p11-14-emg-lm-confidence": "p11-14",
    "2026-11-20-p14-41-willett-guard": "p14-41",
    "2026-11-20-p14-48-willett-lm-readout": "p14-48",
    "2026-11-20-p14-49-willett-gate-blocked-lm": "p14-49",
    "2026-11-20-p15-29-calibration-ci": "p15-29",
    "2026-11-20-p15-34-margin-guard": "p15-34",
    "2026-11-20-p3-12-emg-latency-budget": "p3-12",
    "2026-11-21-p14-55-willett-gate-robustness": "p14-55",
    "2026-11-21-p14-57-direction-aware-offer": "p14-57",
    "2026-11-21-p3-13-streaming-crt-loop": "p3-13",
    "2026-11-22-p5-36b-two-direction-lm": "p5-36b",
    "2026-11-22-p5-37-fixed-threshold": "p5-37",
    "2026-11-23-p14-60-ship-direction-gate": "p14-60",
    "2026-11-23-p5-38-fast-direction-gate": "p5-38",
    "2026-11-24-p5-41-fast-builtin-direction-gate": "p5-41",
    "2026-11-19-p11-09-emg-trust": "p11-09",
    "2026-11-19-p11-11-emg-nonvacuous": "p11-11",
    "2026-11-20-p11-12-emg-nosignal-gate": "p11-12",
    "2026-11-20-p15-25-e1-same-lm": "p15-25",
    "2026-11-20-p15-38-e1-lm-willett-blocked": "p15-38",
    "2026-11-21-p11-16-emg-prefix-confidence": "p11-16",
    "2026-11-21-p11-17-emg-calibration-ci": "p11-17",
    "2026-11-21-p11-18-emg-above-alpha": "p11-18",
    "2026-11-21-p11-19-multi-split": "p11-19",
    "2026-11-21-p11-20-emg-shift-robust": "p11-20",
    "2026-11-21-p11-21-lx-margin": "p11-21",
    "2026-11-21-p11-23-shift-margin-steps": "p11-23",
    "2026-11-21-p15-37-multi-split": "p15-37",
    "2026-11-21-p15-40-sqrt-n-check": "p15-40",
    "2026-11-22-p11-28-bx3-headroom": "p11-28",
}


@pytest.fixture(params=[None, "", "~/other data", "relative data", "absolute"])
def data(request, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    home = tmp_path / "home"
    for key in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(key, str(home))
    setting = str(tmp_path / "external data") if request.param == "absolute" else request.param
    env = {} if setting is None else {"FIDETYPE_BCI_DATA": setting}
    return env, Path(setting).expanduser() if setting else home / "bci-data"


def paths(path, env, names):
    tree = ast.parse(path.read_bytes(), filename=str(path))
    scope = dict(os=SimpleNamespace(environ=env), Path=Path, __file__=str(path))
    body = [n for n in tree.body if isinstance(n, ast.Assign)
            and isinstance(n.targets[0], ast.Name) and n.targets[0].id in names.split()]
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), scope)
    return tree, scope


def check_forwarded(tree, scope, expected):
    # Exercise the value actually assigned to each child environment, including
    # filtered dictionaries and the detached launch before a driver changes cwd.
    values = [n.value for n in ast.walk(tree) if isinstance(n, ast.keyword) and n.arg == "FIDETYPE_BCI_DATA"]
    values += [n.value for n in ast.walk(tree) if isinstance(n, ast.Assign)
               and isinstance(n.targets[0], ast.Subscript) and isinstance(n.targets[0].slice, ast.Constant)
               and n.targets[0].slice.value == "FIDETYPE_BCI_DATA"]
    assert values
    for value in values:
        assert eval(compile(ast.Expression(value), "<child root>", "eval"), scope) == str(expected.absolute())


@pytest.mark.parametrize("folder", LAUNCH)
def test_launcher(folder, data):
    env, root = data
    script = "launch_detached.py" if folder.startswith("2026-11-16") else "launch.py"
    path = EXP / folder / script
    tree, scope = paths(path, env, "DATA_ROOT OWN DER P3_12_DONE")
    assert scope.get("OWN", scope.get("DER")) == root.absolute() / "derived" / LAUNCH[folder]
    check_forwarded(tree, scope, root)
    if "P3_12_DONE" in scope:
        assert scope["P3_12_DONE"] == root.absolute() / "derived/p3-12/DONE"
    if "pilot" in folder:
        _, override = paths(path, dict(env, F1E2_LAUNCH_OWN="custom"), "DATA_ROOT OWN")
        assert override["OWN"] == Path("custom")


def test_runner_roots(data):
    env, root = data
    _, audit = paths(EXP / "2026-11-22-p5-37-fixed-threshold/data_audit.py", env, "DATA_ROOT RAW P1441")
    assert audit["RAW"] == root / "raw/willett-handwriting/extracted/handwritingBCIData/Datasets"
    assert audit["P1441"] == root / "derived/p14-41"
    soak = EXP / "2026-11-13-m6-13-soak/soak.py"
    _, run = paths(soak, env, "DATA_ROOT RUN_DIR")
    assert run["RUN_DIR"] == root.absolute() / "soak/m6-13"
    _, run = paths(soak, dict(env, SOAK_RUN_DIR="scratch"), "DATA_ROOT RUN_DIR")
    assert run["RUN_DIR"] == Path("scratch").absolute()


def test_viewer_paths(data):
    env, root = data
    viewer = ROOT / "tools/live_view"
    _, jobs = paths(viewer / "jobs.py", env, "HOME BCI DERIVED RUNS LIVE")
    assert jobs["LIVE"] == root.absolute() / "derived/live-view"
    assert jobs["RUNS"] == root.absolute() / "runs"
    for script in ("start.py", "worker.py"):
        check_forwarded(ast.parse((viewer / script).read_bytes()), {"J": SimpleNamespace(**jobs)}, root)


@pytest.mark.parametrize("folder,script,raw,derived", [
    ("2026-11-24-a1-things-eeg2-image-gate", "a1run.py", "things-eeg2", "a1-things-eeg2"),
    ("2026-11-24-b1-memory-state-gate", "b1run.py", "penn-ram-fr1", "b1-penn-ram-fr1"),
])
def test_gate_launcher_and_runner(data, folder, script, raw, derived):
    env, root = data
    tree, launch = paths(EXP / folder / "launch.py", env, "DATA_ROOT RAW OUT")
    check_forwarded(tree, launch, root)
    _, runner = paths(EXP / folder / script, env, "DATA_ROOT RAW OUT")
    assert launch["OUT"] == runner["OUT"] == root.absolute() / "derived" / derived
    assert runner["RAW"] == root.absolute() / "raw" / raw
    if script == "b1run.py":
        assert launch["RAW"] == runner["RAW"]


def test_soak_launcher_resolves_before_changing_directory(data):
    tree = ast.parse((EXP / "2026-11-13-m6-13-soak/launch_detached.py").read_bytes())
    assignment, = [node for node in ast.walk(tree) if isinstance(node, ast.Assign)
                   and ast.unparse(node.targets[0]) == "(run, res)"]
    args = SimpleNamespace(run_dir="run folder", results_dir="~/reports")
    run, res = eval(compile(ast.Expression(assignment.value), "<soak options>", "eval"), dict(a=args, Path=Path))
    assert run == Path.cwd() / "run folder"
    assert res == Path.home() / "reports"


def test_paired_guard_root(data):
    env, root = data
    tree, scope = paths(ROOT / "tools/benchmark/paired_guard_replay.py", env, "")
    parser = scope["p"] = argparse.ArgumentParser()
    option, = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and n.args
               and isinstance(n.args[0], ast.Constant) and n.args[0].value == "--data-root"]
    eval(compile(ast.Expression(option), "<option>", "eval"), scope)
    call, = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "t15_inputs"]
    for args, expected in [([], root), (["--data-root", "manual root"], Path("manual root"))]:
        scope["args"] = parser.parse_args(args)
        assert eval(compile(ast.Expression(call.args[1]), "<root>", "eval"), scope) == expected


@pytest.mark.parametrize("folder,own", [
    ("2026-11-20-p15-25-e1-same-lm", "p15-25"),
    ("2026-11-20-p15-38-e1-lm-willett-blocked", "p15-38"),
])
def test_e1_common_roots(data, folder, own):
    env, root = data
    _, scope = paths(EXP / folder / "common.py", env, "DATA_ROOT DER OWN")
    assert scope["DER"] == root / "derived"
    assert scope["OWN"] == root / "derived" / own


def test_e1_overlap_corpora_follow_lm_builder():
    tree = ast.parse((EXP / "2026-11-20-p15-25-e1-same-lm/run.py").read_bytes())
    stage, = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "stage_overlap"]
    corpora, = [n for n in ast.walk(stage) if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "corpora"]
    assert ast.unparse(corpora.value) == "Path(B.DATA)"
