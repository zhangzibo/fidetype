"""Exercise only the save helpers with generated files, without importing the runner."""

import ast
import json
import os
from contextlib import contextmanager, suppress
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from types import SimpleNamespace

import numpy as np
import pytest


@pytest.fixture
def helpers(tmp_path):
    source = Path(__file__).with_name("run.py")
    tree = ast.parse(source.read_text(encoding="utf-8"))
    names = {"_publish", "_staged_save", "_default", "save_json", "save_lps", "_save_lm"}
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in tree.body} == names
    ns = dict(OWN=tmp_path, RES=tmp_path, CACHE=tmp_path, Path=Path, json=json, np=np,
              NamedTemporaryFile=NamedTemporaryFile, contextmanager=contextmanager, suppress=suppress,
              os=SimpleNamespace(replace=os.replace), time=SimpleNamespace(sleep=pytest.fail), sys=sys)
    exec(compile(tree, str(source), "exec"), ns)
    return SimpleNamespace(**ns)


@pytest.mark.skipif(os.name != "nt", reason="requires Windows file sharing")
@pytest.mark.parametrize("kind", ["json", "lps", "lm"])
@pytest.mark.parametrize("persistent", [False, True])
def test_open_reader(helpers, tmp_path, capsys, kind, persistent):
    dst = tmp_path / ("sample.json" if kind == "json" else "sample.npz")
    dst.write_bytes(b"previous")
    values = np.arange(4)
    delays = []
    writes = []

    def save_model(path):
        writes.append(path)
        np.savez(path, values)

    def save():
        if kind == "json":
            helpers.save_json({"array": values.tolist()}, dst)
        elif kind == "lps":
            helpers.save_lps("sample", [values])
        else:
            helpers._save_lm(SimpleNamespace(save=save_model), dst)

    with dst.open("rb") as reader:
        def backoff(delay):
            assert dst.read_bytes() == b"previous"
            delays.append(delay)
            if not persistent:
                reader.close()

        helpers.time.sleep = backoff
        if persistent:
            with pytest.raises(OSError) as failure:
                save()
            assert failure.value.winerror in (5, 32, 33)
            assert dst.read_bytes() == b"previous"
            assert len(delays) == 8 and sum(delays) == pytest.approx(7.15)
        else:
            save()
            assert delays == [0.05]
            if kind == "json":
                assert json.loads(dst.read_text(encoding="utf-8")) == {"array": values.tolist()}
            else:
                with np.load(dst) as archive:
                    np.testing.assert_array_equal(archive["arr_0"], values)
    assert list(tmp_path.iterdir()) == [dst]
    if kind == "lm":
        assert len(writes) == 1 and writes[0].parent == tmp_path and writes[0].name.endswith(".tmp.npz")
    assert capsys.readouterr().err.count("retry ") == len(delays)


@pytest.mark.parametrize("kind", ["json", "lps", "lm"])
@pytest.mark.parametrize("second_fails", [False, True])
def test_competing_writer_during_retry(helpers, tmp_path, kind, second_fails):
    dst = tmp_path / ("sample.json" if kind == "json" else "sample.npz")
    dst.write_bytes(b"previous")

    def save(value):
        if kind == "json":
            helpers.save_json(value, dst)
        elif kind == "lps":
            helpers.save_lps("sample", [np.array([value])])
        else:
            helpers._save_lm(SimpleNamespace(save=lambda p: np.savez(p, [value])), dst)

    def read():
        if kind == "json":
            return json.loads(dst.read_text(encoding="utf-8"))
        with np.load(dst) as archive:
            return archive["arr_0"].item()

    with dst.open("rb") as reader:
        if os.name != "nt":
            def held(src, target):
                if not reader.closed:
                    error = PermissionError("held")
                    error.winerror = 32
                    raise error
                os.replace(src, target)

            helpers.os.replace = held

        def publish_second(delay):
            assert not reader.closed and dst.read_bytes() == b"previous"
            reader.close()
            first, = set(tmp_path.iterdir()) - {dst}
            assert first.name.endswith(".tmp" if kind == "json" else ".tmp.npz")
            original = first.read_bytes()
            if second_fails:
                error = OSError("disk full")

                def fail(src, target):
                    assert src != first and src.parent == dst.parent
                    raise error

                helpers.os.replace = fail
                with pytest.raises(OSError) as failure:
                    save(2)
                assert failure.value is error
                helpers.os.replace = os.replace
                assert dst.read_bytes() == b"previous"
            else:
                save(2)
                assert read() == 2
            assert set(tmp_path.iterdir()) == {first, dst}
            assert first.read_bytes() == original

        helpers.time.sleep = publish_second
        save(1)
        assert reader.closed
    assert read() == 1
    assert list(tmp_path.iterdir()) == [dst]


def test_transient_codes_then_unrelated_error(helpers, tmp_path):
    errors = [OSError("held") for _ in range(3)]
    for error, code in zip(errors, (5, 32, 33)):
        error.winerror = code
    final = OSError("disk full")
    final.winerror = 112
    errors.append(final)
    delays = []

    def replace(src, dst):
        raise errors.pop(0)

    helpers.os.replace = replace
    helpers.time.sleep = delays.append
    with pytest.raises(OSError) as failure:
        helpers.save_json({}, tmp_path / "sample.json")
    assert failure.value is final
    assert delays == [0.05, 0.1, 0.2]


@pytest.mark.parametrize("error", [PermissionError("denied"), FileNotFoundError("missing")])
def test_unrelated_failure_is_immediate(helpers, tmp_path, error):
    def replace(src, dst):
        raise error

    helpers.os.replace = replace
    with pytest.raises(OSError) as failure:
        helpers.save_lps("sample", [np.arange(2)])
    assert failure.value is error


def test_writer_failure_is_never_retried_or_published(helpers, tmp_path):
    dst = tmp_path / "sample.npz"
    dst.write_bytes(b"previous")
    error = PermissionError("writer failed")
    error.winerror = 5

    def fail(path):
        path.write_bytes(b"incomplete")
        raise error

    with pytest.raises(PermissionError) as failure:
        helpers._save_lm(SimpleNamespace(save=fail), dst)
    assert failure.value is error
    assert dst.read_bytes() == b"previous"
    assert list(tmp_path.iterdir()) == [dst]
