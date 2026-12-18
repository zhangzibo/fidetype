"""Exercise only the save functions. Runner startup can open study inputs."""

import ast
import json
import math
import os
import pickle
import shutil
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.utils import atomic


EXP = Path(__file__).resolve().parents[1] / "experiments"
WRITERS = {
    "merge": "2026-11-12-paper1-r1-analyses/common.py",
    "lookahead": "2026-11-13-m4-01-02-lookahead/run.py",
    "retrain": "2026-11-14-m4-12-decoder-retrain/run.py",
    "retune": "2026-11-15-m2-19-trust-retune/run.py",
    "extra": "2026-11-16-p15-06-halluc-bound/run.py",
    "followups": "2026-11-17-p14-18-19-followups/run.py",
    "edit8": "2026-11-17-p14-21-edit8-rows/run.py",
    "logprobs": "2026-11-17-trust-reruns-m4-13/decode_cpu.py",
    "handwriting": "2026-11-19-p14-33-willett-hw/run.py",
    "sqlite": "2026-11-19-p15-22-llm-learned/run.py",
}


def functions(kind, folder):
    path = EXP / WRITERS[kind]
    tree = ast.parse(path.read_bytes())
    assert not any(isinstance(n, ast.ImportFrom) and n.module == "fidetype.utils.atomic"
                   for n in tree.body)
    names = {"save", "save_extra", "dump", "clean", "save_json", "save_logprobs",
             "_publish_cache", "prepare_caches"}
    nodes = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in names]
    ns = dict(Path=Path, math=math, os=os, pickle=pickle, json=json, np=np, sqlite3=sqlite3, sys=sys,
              shutil=shutil, SRC5=folder / "first", SRC6=folder / "second", OWN=folder / "output")
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), ns)
    return SimpleNamespace(**ns)


def test_both_logprob_publications_use_writer():
    tree = ast.parse((EXP / WRITERS["logprobs"]).read_bytes())
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    calls = {ast.unparse(n) for n in ast.walk(main)
             if isinstance(n, ast.Call) and ast.unparse(n.func) == "save_logprobs"}
    assert calls == {"save_logprobs(pf, out)", "save_logprobs(dst, merged)"}


@pytest.mark.parametrize("kind", WRITERS)
def test_archive_without_atomic_can_load_writers_and_reuse_clean_cache(kind, tmp_path, monkeypatch):
    # Historical SDK snapshots can lack the retry helper. A read must never need it.
    monkeypatch.setitem(sys.modules, "fidetype.utils.atomic", None)
    writer = functions(kind, tmp_path)
    if kind in ("merge", "lookahead", "retrain", "retune"):
        writer.save(SimpleNamespace(new=0))
    elif kind == "extra":
        writer.save_extra(SimpleNamespace(base_miss=False))
    elif kind == "sqlite":
        seed_caches(writer)
        shutil.copytree(writer.SRC5, writer.OWN)
        assert writer.prepare_caches()["llm_scores_cached"] == 1
    assert sys.modules["fidetype.utils.atomic"] is None


def seed_caches(writer):
    for i, src in enumerate((writer.SRC5, writer.SRC6)):
        src.mkdir()
        con = sqlite3.connect(src / "llm-cache.sqlite")
        try:
            con.execute("CREATE TABLE scores (k TEXT PRIMARY KEY, v TEXT)")
            con.execute("INSERT INTO scores VALUES (?, 'value')", (str(i),))
            con.commit()
        finally:
            con.close()
    (writer.SRC5 / "base-nbest-t15.pkl").write_bytes(pickle.dumps({"stub": 1}))


@pytest.mark.parametrize("kind", [*WRITERS, "base"])
@pytest.mark.parametrize("failure,stderr", [
    ("release", "normal"), ("timeout", "normal"), ("other", "normal"),
    ("release", "broken"), ("release", "after_publish"), ("timeout", "broken"),
])
def test_runner_save(kind, failure, stderr, tmp_path, monkeypatch, capsys):
    tmp_path = tmp_path / "generated-path-marker"
    tmp_path.mkdir()
    writer = functions("sqlite" if kind == "base" else kind, tmp_path)
    state = None
    old = b"previous"
    obj = {"item": 7}
    if kind in ("sqlite", "base"):
        seed_caches(writer)
        target = writer.OWN / ("llm-cache.sqlite" if kind == "sqlite" else "base-nbest-t15.pkl")
        old = None
        save = writer.prepare_caches
    elif kind == "logprobs":
        target = tmp_path / "output.npz"
        array = np.arange(6, dtype=np.float32).reshape(2, 3)

        def save():
            writer.save_logprobs(target, {"a": array})
    elif kind in ("followups", "edit8", "handwriting"):
        target = tmp_path / "output.json"

        def save():
            if kind == "handwriting":
                writer.save_json(obj, target)
            else:
                writer.dump({"item": np.int64(7)}, target)
    else:
        target = tmp_path / "cache.pkl"
        state = SimpleNamespace(new=1, cache=obj, cache_path=target, path=target, d=obj,
                                _read_cache=lambda: {"prior": 1}, base_miss=True,
                                extra_path=target, extra=obj)

        def save():
            (writer.save_extra if kind == "extra" else writer.save)(state)

    if old is not None:
        target.write_bytes(old)
    attempts = []
    readers = []
    elapsed = [0.0]
    published = False
    writes = []

    def write(message):
        writes.append((published, message))
        if stderr == "broken" or published:
            raise BrokenPipeError("generated stderr failure")
        return len(message)

    def replace(src, dst):
        nonlocal published
        if dst != target:
            sibling = {"base": "llm-cache.sqlite", "sqlite": "base-nbest-t15.pkl"}
            assert dst == writer.OWN / sibling[kind]
            return os.replace(src, dst)
        attempts.append(src.read_bytes())
        if failure == "other":
            raise FileNotFoundError("missing source")
        if stderr != "normal":
            if failure == "timeout" or len(attempts) <= 2:
                raise PermissionError("generated-error-marker")
            os.replace(src, dst)
            published = True
            return
        if not readers:
            # For a first publication a scanner can hold the staged file.
            readers.append((src if old is None else dst).open("rb"))
        if os.name != "nt" and not readers[0].closed:
            raise PermissionError("simulated Windows file lock")
        os.replace(src, dst)

    def backoff(delay):
        assert 0 < delay <= atomic.MAX_DELAY_S
        assert len(attempts) <= 2
        if old is None:
            assert not target.exists()
        else:
            assert target.read_bytes() == old
        if failure == "release":
            if readers:
                readers[0].close()
        else:
            elapsed[0] += atomic.DEFAULT_TIMEOUT_S

    monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=replace))
    monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: elapsed[0], sleep=backoff))
    try:
        with monkeypatch.context() as streams:
            if stderr != "normal":
                streams.setattr(sys, "stderr", SimpleNamespace(write=write))
            if failure == "release":
                save()
            else:
                error = PermissionError if failure == "timeout" else FileNotFoundError
                with pytest.raises(error, match="generated-error-marker" if stderr == "broken" else None):
                    save()
    finally:
        for reader in readers:
            reader.close()
    retries = (0 if failure == "other" else 2 if stderr != "normal" and failure == "release" else 1)
    assert len(attempts) == retries + 1
    label = {"followups": "JSON", "edit8": "JSON", "handwriting": "JSON", "logprobs": "logprobs"}
    expected = [f"[atomic] {label.get(kind, 'cache')} save: retry {i}\n" for i in range(1, retries + 1)]
    captured = capsys.readouterr()
    assert not captured.out
    if stderr == "normal":
        assert captured.err == "".join(expected)
    else:
        assert not captured.err
        assert writes == [(False, line) for line in expected]
    if state and kind != "extra":
        assert state.new == int(failure != "release")
    if failure != "release":
        assert (target.read_bytes() if target.exists() else None) == old
        return
    assert all(data == target.read_bytes() for data in attempts)
    if kind == "sqlite":
        assert writer.prepare_caches()["llm_scores_cached"] == 2
    elif kind == "base":
        assert target.read_bytes() == (writer.SRC5 / target.name).read_bytes()
    elif kind == "logprobs":
        with np.load(target, allow_pickle=False) as data:
            np.testing.assert_array_equal(data["a"], array)
    elif target.suffix == ".json":
        assert json.loads(target.read_bytes()) == obj
    else:
        assert pickle.loads(target.read_bytes()) == ({"prior": 1, **obj} if kind == "merge" else obj)
