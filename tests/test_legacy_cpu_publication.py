"""Exercise isolated save helpers without importing historical runners or using data."""

import ast
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import time
from types import SimpleNamespace

import numpy as np
import pytest


EXP = Path(__file__).resolve().parents[1] / "experiments"
EXPORT = "2026-11-21-p3-13-streaming-crt-loop/export_params.py"
HOOKS = "2026-11-16-p15-02-hooks/smoke.py"
BANDIT = "2026-11-16-p15-04-bandit/replay.py"
REPORT = "2026-11-16-p15-06-halluc-bound/report.py"
BENCH = "2026-11-16-p15-07-halluc-bench/run.py"
ADD = "2026-11-17-p15-15-halluc-0.2/add_m4_13.py"
ROOTS = {
    EXPORT: {"P1101": "derived/p11-01-emg-decoder", "OWN": "derived/p3-13"},
    HOOKS: {"SRC": "derived/f1-e2-pilot/replay", "OUT": "derived/p15-02-hooks"},
    BANDIT: {"SRC": "derived/p5-02-precision", "OWN": "derived/p15-04-bandit"},
    REPORT: {"SRC": "derived/f2-e3-llm-grounding", "OWN": "derived/p15-06-halluc-bound"},
    BENCH: {"P5_ROOT": "derived/f2-e3-llm-grounding", "P6_ROOT": "derived/p15-06-halluc-bound",
            "OWN": "derived/p15-07-halluc-bench"},
    ADD: {"OWN": "derived/p15-15-halluc-0.2", "RERUN": "derived/f2-reruns-m4-13"},
}


def helpers(script):
    path = EXP / script
    tree = ast.parse(path.read_bytes())
    names = {"DATA_ROOT", "DER", *ROOTS[script]}
    body = []
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == "contextlib":
            body.append(node)
        if isinstance(node, ast.Assign):
            targets = {n.id for n in ast.walk(node.targets[0]) if isinstance(n, ast.Name)}
            if targets and targets <= names:
                body.append(node)
        if isinstance(node, ast.FunctionDef) and node.name in {"_save_log", "save_text", "save_records", "save_orders"}:
            body.append(node)
    env = dict(__file__=str(path), os=os, sys=sys, Path=Path, json=json, np=np)
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), env)
    return env


@pytest.mark.parametrize("script", ROOTS)
@pytest.mark.parametrize("setting", [None, "", "~/alternate", "absolute"])
def test_paths(script, setting, monkeypatch, tmp_path):
    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    for name in ("USERPROFILE", "HOME"):
        monkeypatch.setenv(name, str(home))
    if setting == "absolute":
        setting = str(tmp_path / "other root")
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
    root = Path(setting).expanduser() if setting else home / "bci-data"
    ns = helpers(script)
    for key, suffix in ROOTS[script].items():
        assert ns[key] == root / suffix


def held_save(targets, write, monkeypatch, capsys):
    # On Windows an open reader blocks replacement. Emulate this only on POSIX.
    readers = {}
    for path in targets:
        path.write_bytes(b"previous")
        readers[path] = path.open("rb")
    original = os.replace
    blocked = []

    def replace(src, dst):
        if dst in readers and not readers[dst].closed:
            blocked.append(dst)
            assert dst.read_bytes() == b"previous"
            if os.name != "nt":
                raise PermissionError("generated lock")
        original(src, dst)

    def release(_):
        reader = readers[blocked[-1]]
        assert not reader.closed
        reader.close()

    try:
        with monkeypatch.context() as m:
            m.setattr(os, "replace", replace)
            m.setattr(time, "sleep", release)
            write()
        assert blocked == targets
        assert all(reader.closed for reader in readers.values())
        err = capsys.readouterr().err
        assert err.splitlines() == ["Retrying output save", "Output save recovered"] * len(targets)
    finally:
        for reader in readers.values():
            reader.close()


@pytest.mark.parametrize("script", [HOOKS, BANDIT, REPORT, BENCH])
def test_json(script, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    save = helpers(script)["save_text"]
    target = tmp_path / "private.json"
    text = '{"generated":"caf\u00e9"}\n'
    held_save([target], lambda: save(target, text), monkeypatch, capsys)
    assert target.read_bytes() == text.replace("\n", os.linesep).encode()


def test_random_orders(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    ns = helpers(BANDIT)
    ns["OWN"].mkdir(parents=True)
    target = ns["OWN"] / "random-orders-generated.npz"
    held_save([target], lambda: ns["save_orders"]("generated", {"A": [1, .5]}), monkeypatch, capsys)
    with np.load(target, allow_pickle=False) as archive:
        np.testing.assert_array_equal(archive["A"], [1., .5])


def test_both_record_writers(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    ns = helpers(BENCH)
    row = SimpleNamespace(track=1, item=2, signal_trial=3, language_trial=4, action=5, text=6, truth=7)
    target = tmp_path / "records.jsonl"
    held_save([target], lambda: ns["save_records"](target, [row]), monkeypatch, capsys)
    assert json.loads(target.read_bytes()) == dict(track=1, item=2, signal=3, language=4, action=5, text=6, truth=7)
    for script in (ADD, BENCH):
        calls = [ast.unparse(n.func) for n in ast.walk(ast.parse((EXP / script).read_bytes()))
                 if isinstance(n, ast.Call)]
        prefix = "R." if script == ADD else ""
        assert calls.count(prefix + "save_records") == 1
        assert calls.count(prefix + "save_text") == (3 if script == ADD else 4)


def test_partial_records_preserve_previous_file(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    target = tmp_path / "records.jsonl"
    target.write_bytes(b"previous")

    def interrupted():
        yield SimpleNamespace(track=1, item=2, signal_trial=3, language_trial=4, action=5, text=6, truth=7)
        raise RuntimeError("interrupted")

    with pytest.raises(RuntimeError, match="interrupted"):
        helpers(BENCH)["save_records"](target, interrupted())
    assert list(tmp_path.iterdir()) == [target]
    assert target.read_bytes() == b"previous"


def test_export_archives_then_metadata(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    for key in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(key, "-1")

    def load(path, *, map_location, weights_only):
        assert map_location == "cpu" and weights_only is True
        value = int(path.read_bytes())
        tensor = SimpleNamespace(numpy=lambda: np.array([value]), detach=lambda: tensor, cpu=lambda: tensor)
        return {"model": {"generated": tensor}}

    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(load=load))
    ns = runpy.run_path(str(EXP / EXPORT))
    ns["OWN"].mkdir(parents=True)
    expected = {}
    targets = []
    for i in range(8):
        path = ns["P1101"] / "train" / f"personal-u{i}" / "best.pt"
        path.parent.mkdir(parents=True)
        raw = str(i).encode()
        path.write_bytes(raw)
        expected[f"u{i}"] = dict(weights_sha256=hashlib.sha256(raw).hexdigest(), n_arrays=1)
        targets.append(ns["OWN"] / f"params-u{i}.npz")
    targets.append(ns["OWN"] / "params.json")
    held_save(targets, ns["main"], monkeypatch, capsys)
    for i, target in enumerate(targets[:-1]):
        with np.load(target, allow_pickle=False) as archive:
            assert archive["generated"].dtype == np.float32
            np.testing.assert_array_equal(archive["generated"], [i])
    assert json.loads(targets[-1].read_bytes()) == {"users": expected}

    def reject(src, dst):
        raise OSError("permanent failure")

    with monkeypatch.context() as m:
        m.setattr(os, "replace", reject)
        with pytest.raises(OSError, match="permanent failure"):
            ns["main"]()
    assert set(ns["OWN"].iterdir()) == set(targets)
    assert json.loads(targets[-1].read_bytes()) == {"users": expected}
