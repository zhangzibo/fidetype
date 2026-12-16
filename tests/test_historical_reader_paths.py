"""Historical reader defaults and replay entry with generated local inputs."""
import ast
import hashlib
import importlib.util
import json
import os
import pickle
import runpy
import shutil
from pathlib import Path, PureWindowsPath
import sys
from types import SimpleNamespace

import pytest

from fidetype.decoders._paths import data_directory


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"
ROUNDED_SUFFIX = "benchmark/submissions/b2t25-published-commit/streams"


def declarations(script, names, **inputs):
    path = EXPERIMENTS / script
    body = []
    for node in ast.parse(path.read_bytes()).body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            body.append(node)
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in node.targets):
            body.append(node)
    scope = dict(Path=Path, hashlib=hashlib, os=os, sys=sys,
                 data_directory=data_directory, **inputs)
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), scope)
    return scope


@pytest.mark.parametrize("setting", [None, "", "override"])
def test_historical_reader_defaults(tmp_path, monkeypatch, setting):
    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    root = home / "bci-data"
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    elif setting == "":
        monkeypatch.setenv("FIDETYPE_BCI_DATA", "")
    else:
        root = tmp_path / "configured root"
        monkeypatch.setenv("FIDETYPE_BCI_DATA", str(root))
    monkeypatch.setattr(sys, "argv", ["summary"])

    drift = declarations("2026-11-16-p5-09-drift-spread/synth.py", {"PILOT", "GATED"})
    assert drift["PILOT"] == root / "derived/f1-e2-pilot/replay/frozen"
    assert drift["GATED"] == root / "derived/f1-e2-pilot-gated/replay/frozen"

    archived = json.loads((EXPERIMENTS / "2026-11-13-m4-06-real-replay/config.json").read_text(encoding="utf-8"))
    explicit_peer = PureWindowsPath("X:/", "Users", "fixture", "bci-data", ROUNDED_SUFFIX)
    replay = declarations("2026-11-13-m4-06-real-replay/run.py", {"rounded_streams_path", "ROUNDED", "DER",
                          "DER_OUT", "STREAMS"}, CONFIG=archived)
    assert replay["DER"] == replay["DER_OUT"] == root / "derived/m4-06-real-replay"
    assert replay["STREAMS"] == replay["DER"] / "streams"
    assert replay["ROUNDED"] == root / ROUNDED_SUFFIX
    for explicit in ("relative/streams", str(tmp_path / "custom"), str(explicit_peer), explicit_peer.as_posix()):
        assert replay["rounded_streams_path"](explicit) == Path(explicit)

    qc = declarations("2026-11-08-m1a-data/summarize_cache.py", {"cache_path", "CACHE"})
    assert qc["CACHE"] == root / "cache/spanishbcbl/v1"
    assert qc["cache_path"](["relative/cache"]) == Path("relative/cache")


@pytest.mark.parametrize("setting", [None, "", "configured root", "~/custom root"])
def test_m1c_summary_paths(tmp_path, monkeypatch, setting):
    import argparse

    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
    root = home / "bci-data"
    if setting:
        root = home / "custom root" if setting.startswith("~") else Path(setting)
    parse = declarations("2026-11-08-m1c-decoder-aux/summarize.py", {"summary_args"},
                         argparse=argparse)["summary_args"]
    names = ["generated-a", "generated-b"]
    assert parse(names) == (root / "runs", root / "streams", names)
    for explicit in (tmp_path / "custom root", Path("relative root")):
        args = [names[0], "--data-root", str(explicit), names[1]]
        assert parse(args) == (explicit / "runs", explicit / "streams", names)


def test_replay_entry_cache_isolation(tmp_path, monkeypatch):
    replay = tmp_path / "experiments/2026-11-13-m4-06-real-replay"
    common = replay.parent / "2026-11-12-paper1-r1-analyses"
    for directory, name in ((replay, "run.py"), (common, "common.py")):
        directory.mkdir(parents=True)
        shutil.copyfile(EXPERIMENTS / directory.name / name, directory / name)
    explicit = PureWindowsPath("D:/", "Users", "fixture", "bci-data", ROUNDED_SUFFIX).as_posix()
    (replay / "config.json").write_text(json.dumps({"rounded_streams": explicit}), encoding="utf-8")
    root = tmp_path / "data"
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(root))
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setitem(sys.modules, "common", None)
    del sys.modules["common"]  # Import the scratch copy and restore prior state at teardown.
    # Protect the host even if import-time mkdir or stale cache reads return.
    mkdir = Path.mkdir
    read_bytes = Path.read_bytes

    def local_mkdir(path, *args, **kwargs):
        assert path == tmp_path or tmp_path in path.parents
        return mkdir(path, *args, **kwargs)

    def local_bytes(path):
        assert tmp_path in path.parents
        return read_bytes(path)

    monkeypatch.setattr(Path, "mkdir", local_mkdir)
    monkeypatch.setattr(Path, "read_bytes", local_bytes)
    out = tmp_path / "generated-output"
    script = replay / "run.py"
    monkeypatch.setattr(sys, "argv", [str(script), "tables", "--out", str(out)])
    # The real tables entry reaches its first generated input without constructing a decoder.
    with pytest.raises(FileNotFoundError) as error:
        runpy.run_path(str(script), run_name="__main__")
    assert Path(error.value.filename) == out / "fit.json"
    shared = root / "cache/paper1-r1"
    assert not shared.exists()

    spec = importlib.util.spec_from_file_location("generated_replay", script)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    assert reader.ROUNDED == Path(explicit)
    filename = "decode-b2t-words-main.pkl"
    private = root / "derived/m4-06-real-replay/cache"
    for directory, marker in ((shared, "foreign"), (private, "expected")):
        directory.mkdir(parents=True)
        (directory / filename).write_bytes(pickle.dumps({marker: 1}))

    # Replace only the data/decoder backend. Keep b2t_ctx and DiskCachedDecoder real.
    fake = SimpleNamespace(
        load_json=lambda name: {"speech_rate_125k": {"chars_per_min": 20}} if name == "prep.json"
        else {"best": dict(lm_weight=1, edit_penalty=1, word_bonus=1)},
        load_trials=lambda: [], split=lambda trials: ([], []),
        Decoders=lambda *_: SimpleNamespace(words_fn=lambda stream: None),
        CONFIG={"gaze_chars_per_min": 20},
    )
    monkeypatch.setattr(reader.C, "load_module", lambda *_: fake)
    observed = []
    monkeypatch.setattr(reader, "stage_fit", lambda ctx: observed.append(ctx.cd))
    reader.main(["fit", "--out", str(out)])
    reader.init_replay_worker()
    for cache in [*observed, reader._W["ctx"].cached[0]]:
        assert cache.path == private / filename
        assert cache.d == {"expected": 1}
    assert len(observed) == 1

    # An entry computed before another writer damaged the cache must stay pending.
    cache = observed[0]
    cache(SimpleNamespace(log_probs=[[0.0]], meta={}))
    damaged = b"!"
    path = private / filename
    path.write_bytes(damaged)
    with pytest.raises(pickle.UnpicklingError):
        cache.save()
    assert path.read_bytes() == damaged
    assert cache.new == 1

    monkeypatch.setattr(reader, "stage_fit", lambda ctx: pytest.fail("fit started with a damaged cache"))
    with pytest.raises(pickle.UnpicklingError):
        reader.main(["fit", "--out", str(out)])
    with pytest.raises(pickle.UnpicklingError):
        reader.init_replay_worker()
    assert path.read_bytes() == damaged

    # Historical callers using the shared cache can still recover from a bad entry file.
    (shared / filename).write_bytes(damaged)
    assert reader.C.b2t_ctx().cached[0].d == {}
