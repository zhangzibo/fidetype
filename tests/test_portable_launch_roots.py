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


# P8-12 (remainder): module-level roots in older runners and launchers. Each entry maps the
# names assigned from DATA_ROOT to their sub-path and says whether the script forwards the root.
PORTED = {
    "2026-11-08-m1c2-beam-lm/run.py": ({'RUN_DIR': 'runs/m1c-r4-small-aux0.5-pretrained', 'STREAM_DIR': 'streams/m1c-r4-small-aux0.5-pretrained', 'DATA_DIR': 'streams/m1c2-r4b-controls'}, False),
    "2026-11-14-m4-12-decoder-retrain/launch_queue.py": ({'RUNS': 'runs'}, True),
    "2026-11-15-m4-13-long-train/launch.py": ({'RUNS': 'runs'}, True),
    "2026-11-15-m4-latency-quiet-rerun/launch.py": ({'RUNS': 'runs'}, True),
    "2026-11-15-m4-latency-quiet-rerun/rerun.py": ({'GATE': 'runs/latency-rerun.DONE'}, False),
    "2026-11-16-f2-e3-llm-grounding/launch_detached.py": ({'OWN': 'derived/f2-e3-llm-grounding'}, True),
    "2026-11-16-f2-e3-llm-grounding/run.py": ({'DER': 'derived'}, False),
    "2026-11-16-p11-01-emg-decoder/launch_prep.py": ({'DATA': 'raw/emg2qwerty/extracted/emg2qwerty-data-2021-08', 'OUT': 'derived/p11-01-emg-decoder'}, True),
    "2026-11-16-p11-01-emg-decoder/launch_train.py": ({'OUT': 'derived/p11-01-emg-decoder/train'}, True),
    "2026-11-16-p11-01-emg-decoder/train.py": ({'CACHE': 'derived/p11-01-emg-decoder'}, False),
    "2026-11-16-p14-03-replay-validation/run.py": ({'DER': 'derived'}, False),
    "2026-11-16-p14-05-safe-wpm/run.py": ({'DER': 'derived', 'TRUTH_DIR': 'benchmark', 'B2T_PKL': 'brain-to-text-25/t15_copyTask.pkl'}, False),
    "2026-11-17-p14-15-retune/run.py": ({'DER': 'derived/p14-15-retune', 'SPLITS200': 'cache/paper1-r4/splits-b2t-200.json', 'MATCH': 'derived/t15-split-audit/match.json'}, False),
    "2026-11-17-p14-21-edit8-rows/launch.py": ({'DER': 'derived/p14-21'}, True),
    "2026-11-17-p4-10-onset/run.py": ({'KTDIR': 'derived/p14-04-live/kt'}, False),
    "2026-11-17-trust-reruns-m4-13/launch.py": ({'Q': 'derived/trust-reruns-m4-13'}, True),
    "2026-11-17-trust-reruns-m4-13/run_queue.py": ({'DER': 'derived', 'RUNS': 'runs'}, False),
    "2026-11-18-p14-28-reading-cost/run.py": ({'DER': 'derived'}, False),
    "2026-11-19-p14-01-pretrained/run.py": ({'DATA': ''}, False),
    "2026-11-19-p15-08-e1-cross-body/launch.py": ({'OUT': 'derived/p15-08'}, True),
    "2026-11-19-p15-08-e1-cross-body/run.py": ({'OUT': 'derived/p15-08', 'RAW': 'raw/willett-handwriting/extracted/handwritingBCIData/Datasets', 'P11_CACHE': 'derived/p11-01-emg-decoder'}, False),
    "2026-11-19-p15-26-replication/launch.py": ({'OWN': 'derived/p15-26'}, True),
    "2026-11-19-p5-28-hybrid-prefix/refcheck.py": ({}, False),
    "2026-11-20-p15-33-low-data-recipe/launch.py": ({'OUT': 'derived/p15-33'}, True),
    "2026-11-20-p15-33-low-data-recipe/p33.py": ({'OUT': 'derived/p15-33', 'P8_OUT': 'derived/p15-08'}, False),
    "2026-11-21-p14-54-willett-order-gate/run.py": ({'DER': 'derived'}, False),
    "2026-11-21-p15-35b-synthetic-on-top/launch.py": ({'OUT': 'derived/p15-35b'}, True),
    "2026-11-21-p15-35b-synthetic-on-top/p35_lib.py": ({'OUT': 'derived/p15-35'}, False),
    "2026-11-21-p15-35b-synthetic-on-top/p35b.py": ({'OUT': 'derived/p15-35b'}, False),
    "2026-11-21-p15-35-synthetic-augmentation/launch.py": ({'OUT': 'derived/p15-35'}, True),
    "2026-11-21-p15-35-synthetic-augmentation/p35.py": ({'OUT': 'derived/p15-35'}, False),
    "2026-11-22-p15-36-budget-matched/launch.py": ({'OUT': 'derived/p15-36'}, True),
    "2026-11-22-p15-41-more-seeds/launch.py": ({'OUT': 'derived/p15-41'}, True),
    "2026-11-22-p15-41-more-seeds/p41.py": ({'OUT': 'derived/p15-41'}, False),
    "2026-11-23-e2-self-teaching-t15/launch.py": ({'OUT': 'derived/p15-49'}, True),
    "2026-11-23-f3-full-data-controls/f3.py": ({'OUT': 'derived/p15-50', 'DERIVED': 'derived'}, False),
    "2026-11-23-f3-full-data-controls/launch.py": ({'OUT': 'derived/p15-50'}, True),
    "2026-11-23-p15-43-c2-30min/launch.py": ({'OUT': 'derived/p15-43'}, True),
    "2026-11-23-p15-43-c2-30min/p43.py": ({'OUT': 'derived/p15-43'}, False),
    "2026-11-23-p15-45-c2-full-data/launch.py": ({'OUT': 'derived/p15-45'}, True),
    "2026-11-23-p15-45-c2-full-data/p45.py": ({'OUT': 'derived/p15-45', 'DERIVED': 'derived'}, False),
    "2026-11-25-f3-small-data-falcon/f3s.py": ({'OUT': 'derived/p15-54', 'DERIVED': 'derived'}, False),
    "2026-11-25-f3-small-data-falcon/launch.py": ({'OUT': 'derived/p15-54'}, True),
    "2026-11-28-f3-emg-vs-scratch-seeds/emgseeds.py": ({'OUT': 'derived/f3-emg-seeds'}, False),
    "2026-11-28-f3-emg-vs-scratch-seeds/launch.py": ({'OUT': 'derived/f3-emg-seeds'}, True),
    "2026-11-28-f3-same-user-pretraining/f3su.py": ({'OUT': 'derived/f3-same-user', 'DERIVED': 'derived'}, False),
    "2026-11-28-f3-same-user-pretraining/launch.py": ({'OUT': 'derived/f3-same-user'}, True),
    "2026-11-28-training-speed-bench/launch.py": ({'OUT': 'derived/speed-bench'}, True),
    "2026-11-29-commit-guard-safety/cg.py": ({'DERIVED': 'derived'}, False),
    "2026-11-29-commit-guard-safety/launch.py": ({'OUT': 'derived/p15-cg', 'E2_OUT': 'derived/p15-49'}, True),
    "2026-11-29-conv-speed-bench/launch.py": ({'OUT': 'derived/conv-speed-bench'}, True),
    "2026-11-29-p14-31-t12-guard/run.py": ({'DATA': ''}, False),
    "2026-11-29-p14-32-toronto-cnn/run.py": ({'DATA': ''}, False),
    "2026-11-29-p14-65-willett-hw-v2/release_guards.py": ({'DATA': ''}, False),
    "2026-11-29-p14-65-willett-hw-v2/run.py": ({'DATA': ''}, False),
}


@pytest.mark.parametrize("script", PORTED)
def test_ported_roots(script, data):
    env, root = data
    names, forwards = PORTED[script]
    tree, scope = paths(EXP / script, env, " ".join(["DATA_ROOT", *names]))
    assert scope["DATA_ROOT"] == root.absolute()
    for name, sub in names.items():
        assert scope[name] == (root.absolute() / sub if sub else root.absolute())
    if forwards:
        check_forwarded(tree, scope, root)


PORTED_PS1 = [
    "2026-11-08-m1b-decoder/launch.ps1",
    "2026-11-08-m1c-decoder-aux/run_queue.ps1",
    "2026-11-09-m1-15-sentence-context/launch.ps1",
    "2026-11-11-emg-toronto/launch.ps1",
    "2026-11-11-m1-09-async-full/queue.ps1",
    "2026-11-11-m1-09-async-full/queue-r5.ps1",
    "2026-11-12-paper1-r1-analyses/gpu-seeds/queue.ps1",
    "2026-11-13-m4-01-02-lookahead/queue.ps1",
    "2026-11-14-m4-12-decoder-retrain/queue.ps1",
    "2026-11-15-m4-13-long-train/queue.ps1",
]


@pytest.mark.parametrize("script", PORTED_PS1)
def test_ported_powershell_roots(script):
    # Static check only: the data root comes from FIDETYPE_BCI_DATA with the ~/bci-data fallback.
    text = (EXP / script).read_text(encoding="utf-8-sig")
    assert "bci-data" in text and "else { Join-Path $HOME 'bci-data' }" in text
    code = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    assert not [ln for ln in code if "bci-data" in ln and "FIDETYPE_BCI_DATA" not in ln]
