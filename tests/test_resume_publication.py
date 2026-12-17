"""Generated Windows reader conflicts at shared checkpoint and cache boundaries."""
import json
import os
import pickle
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.data import preprocess as prep
from fidetype.utils import atomic, parallel


@pytest.fixture
def conflict(monkeypatch):
    """Hold a real Windows file through the first retry, with a simulated clock."""
    handles = []
    original = os.replace

    def install(name, *, source=False, timeout=False):
        elapsed = [0.0]
        attempts = []

        def replace(src, dst):
            held = src if source else dst
            if held.name == name:
                if not attempts:
                    handles.append(held.open("rb"))
                attempts.append(src.read_bytes())
                if os.name != "nt" and not handles[-1].closed:
                    raise PermissionError("simulated sharing violation")
            original(src, dst)

        def sleep(delay):
            assert delay > 0
            elapsed[0] += atomic.DEFAULT_TIMEOUT_S if timeout else delay
            if not timeout:
                handles[-1].close()

        monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=replace))
        monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: elapsed[0], sleep=sleep))
        return attempts

    yield install
    for handle in handles:
        handle.close()


def check_retry(attempts, capsys):
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    logs = capsys.readouterr()
    assert not logs.out and logs.err.count(": retry 1 ") == 1


@pytest.mark.parametrize("name", ["manifest.json.tmp", "chunk-000000.pkl"])
@pytest.mark.parametrize("timeout", [False, True])
def test_resume(tmp_path, conflict, name, timeout, capsys):
    calls = []

    def run():
        return parallel.pmap(lambda x: calls.append(x) or x + 1, [7], checkpoint=tmp_path,
                             checkpoint_key="same", workers=1, exact=True, pin=False, log=None)

    chunk = tmp_path / "chunk-000000.pkl"
    if name == chunk.name:
        chunk.write_bytes(b"torn")
    attempts = conflict(name, source=name != chunk.name, timeout=timeout)
    if timeout:
        with pytest.raises(PermissionError):
            run()
        if name == chunk.name:
            assert chunk.read_bytes() == b"torn"
        else:
            assert not (tmp_path / "manifest.json").exists() and not calls
    else:
        assert run() == run() == [8]
        assert calls == [7]
        assert chunk.read_bytes() == pickle.dumps([8], protocol=pickle.HIGHEST_PROTOCOL)
        assert json.loads((tmp_path / "manifest.json").read_bytes())["key"] == "same"
        with pytest.raises(ValueError, match="another run"):
            parallel._Checkpoint(tmp_path, 1, 1, "different", "label")
    check_retry(attempts, capsys)


@pytest.mark.parametrize("name", ["values.npy", "_index.json"])
@pytest.mark.parametrize("timeout", [False, True])
def test_shared_and_index(tmp_path, conflict, name, timeout, capsys):
    target = tmp_path / name
    if name == "values.npy":
        np.save(target, [1, 2])
    else:
        target.write_bytes(b"old")
    previous = target.read_bytes()
    attempts = conflict(name, timeout=timeout)

    def publish():
        if name == "values.npy":
            parallel.save_shared({"values": [3, 5]}, tmp_path)
        else:
            return prep.write_index(tmp_path)

    if timeout:
        with pytest.raises(PermissionError):
            publish()
        assert target.read_bytes() == previous
        if name == "values.npy":
            shared = parallel.load_shared(tmp_path)
            assert set(shared) == {"values"}
            np.testing.assert_array_equal(shared["values"], [1, 2])
    elif name == "values.npy":
        publish()
        values = parallel.load_shared(tmp_path)["values"]
        assert isinstance(values, np.memmap) and not values.flags.writeable
        np.testing.assert_array_equal(values, [3, 5])
    else:
        assert publish() == json.loads(target.read_bytes())
    check_retry(attempts, capsys)


@pytest.fixture
def block(tmp_path, monkeypatch):
    spec = prep.sb.BlockSpec("S1", 1, "P1", "ses1", 1, "fixture", "block1", 1, "fake.fif", log="log")
    cfg = prep.get_config(maxwell_bads=False, tsss=False, check_23hz=False, pick_meg=False,
                          notch=None, l_freq=None, h_freq=None, robust_scale=False)
    data = np.arange(8, dtype=float).reshape(1, 8)
    raw = SimpleNamespace(info={"sfreq": cfg.sfreq_out, "chs": [{"loc": np.zeros(3)}], "dev_head_t": None},
                          filenames=["fake"], first_samp=0, times=[0.07], ch_names=["a"],
                          get_data=lambda: data.copy(), get_channel_types=lambda: ["mag"])
    mne = SimpleNamespace(__version__="fixture", set_log_level=lambda *_: None,
                          io=SimpleNamespace(read_raw_fif=lambda *a, **kw: raw),
                          find_events=lambda *a, **kw: [])
    monkeypatch.setitem(sys.modules, "mne", mne)
    alignment = SimpleNamespace(qc={}, key_samples=[], key_matched=[])
    monkeypatch.setattr(prep, "_choose_log", lambda *a: ("log", SimpleNamespace(trials=[]), alignment))
    monkeypatch.setattr(prep, "peak_memory_gb", lambda: 0.0)

    def write():
        prep.process_block(spec, tmp_path, tmp_path, cfg)

    write()
    data[:] += 10
    return write, spec, cfg, data


@pytest.mark.parametrize("name", ["ses1_block1.json", "ses1_block1.npz", "ses1_block1.json.tmp"])
@pytest.mark.parametrize("timeout", [False, True])
def test_block_refresh(tmp_path, block, conflict, name, timeout, capsys):
    write, spec, cfg, data = block
    npz, js = prep.cache_paths(tmp_path, spec)
    old = npz.read_bytes(), js.read_bytes()
    attempts = conflict(name, source=name != npz.name, timeout=timeout)
    if timeout:
        with pytest.raises(PermissionError):
            write()
        if name.endswith(".tmp"):
            assert not prep.is_cached(tmp_path, spec, cfg)
            assert not prep.write_index(tmp_path)["blocks"]
        else:
            assert (npz.read_bytes(), js.read_bytes()) == old
    else:
        write()
        assert prep.is_cached(tmp_path, spec, cfg)
        loaded = prep.load_cached_block(npz)
        assert loaded.data.dtype == np.float16
        np.testing.assert_array_equal(loaded.data, data)
        assert loaded.sidecar["n_times"] == data.shape[1]
    check_retry(attempts, capsys)


@pytest.mark.parametrize("error", [FileNotFoundError, IsADirectoryError])
def test_no_retry_on_unrelated_error(block, tmp_path, monkeypatch, capsys, error):
    write, spec, cfg, _ = block
    npz, js = prep.cache_paths(tmp_path, spec)
    old = npz.read_bytes(), js.read_bytes()
    calls = []

    def publish(src, dst):
        if dst == npz:
            calls.append(dst)
            raise error("synthetic")
        os.replace(src, dst)

    monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=publish))
    with pytest.raises(error, match="synthetic"):
        write()
    assert calls == [npz] and not capsys.readouterr().err
    assert (npz.read_bytes(), js.read_bytes()) == old
    assert prep.is_cached(tmp_path, spec, cfg)


def test_fresh_sidecar_timeout(tmp_path, block, conflict, capsys):
    write, spec, cfg, _ = block
    npz, js = prep.cache_paths(tmp_path, spec)
    js.unlink()
    npz.unlink()
    attempts = conflict("ses1_block1.json.tmp", source=True, timeout=True)
    with pytest.raises(PermissionError):
        write()
    assert npz.exists() and not js.exists()
    assert not prep.is_cached(tmp_path, spec, cfg)
    assert not prep.write_index(tmp_path)["blocks"]
    check_retry(attempts, capsys)


def test_manifest_interleaved_initializers(tmp_path, monkeypatch):
    attempts = []

    def publish(src, dst):
        if dst.name == "manifest.json":
            attempts.append(json.loads(src.read_bytes())["key"])
            if len(attempts) == 1:
                raise PermissionError("retry")
        os.replace(src, dst)

    def interrupt(delay):
        with pytest.raises(OSError):
            parallel._Checkpoint(tmp_path, 1, 1, "B", "B")

    monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=publish))
    monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: 0, sleep=interrupt))
    first = parallel._Checkpoint(tmp_path, 1, 1, "A", "A")
    first.save(0, [11])
    assert attempts == ["A", "A"]
    with pytest.raises(ValueError, match="another run"):
        parallel._Checkpoint(tmp_path, 1, 1, "B", "B")
    assert parallel._Checkpoint(tmp_path, 1, 1, "A", "A").load(1) == {0: [11]}


def test_refresh_interleaved_writers(block, tmp_path, monkeypatch):
    write, spec, cfg, data = block
    npz, js = prep.cache_paths(tmp_path, spec)
    attempts = []

    def publish(src, dst):
        if dst == npz:
            attempts.append(src.read_bytes())
            if len(attempts) == 1:
                raise PermissionError("retry")
        os.replace(src, dst)

    def interrupt(delay):
        assert not js.exists()
        data[:] += 100
        try:
            with pytest.raises(OSError):
                write()
        finally:
            data[:] -= 100

    monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=publish))
    monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: 0, sleep=interrupt))
    write()
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert prep.is_cached(tmp_path, spec, cfg)
    np.testing.assert_array_equal(prep.load_cached_block(npz).data, data)


@pytest.mark.parametrize("failure", ["success_log", "rollback"])
def test_ambiguous_refresh_leaves_no_marker(block, tmp_path, monkeypatch, failure):
    write, spec, cfg, _ = block
    npz, js = prep.cache_paths(tmp_path, spec)
    old_npz, old_js = npz.read_bytes(), js.read_bytes()
    attempts = []

    def publish(src, dst):
        if dst == npz:
            attempts.append(1)
            if failure == "rollback":
                raise FileNotFoundError("pre-publication")
            if len(attempts) == 1:
                raise PermissionError("retry")
        if dst == js:
            assert src.name.endswith(".previous")
            raise FileNotFoundError("rollback failed")
        os.replace(src, dst)

    def logger(message):
        if "ok after" in message:
            raise BrokenPipeError("success log failed")

    monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=publish))
    monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: 0, sleep=lambda _: None))
    monkeypatch.setattr(prep, "replace_retry", lambda a, b: atomic.replace_retry(a, b, log=logger))
    if failure == "success_log":
        with pytest.raises(BrokenPipeError, match="success log failed"):
            write()
        assert len(attempts) == 2 and npz.read_bytes() != old_npz
    else:
        with pytest.raises(FileNotFoundError, match="rollback failed"):
            write()
        assert npz.read_bytes() == old_npz
    assert not js.exists() and not prep.is_cached(tmp_path, spec, cfg)
    assert prep.write_index(tmp_path)["blocks"] == []
    backup, = js.parent.glob("*.previous")
    assert backup.read_bytes() == old_js
    monkeypatch.setattr(atomic, "os", os)
    write()
    assert prep.is_cached(tmp_path, spec, cfg)
    assert backup.read_bytes() == old_js
