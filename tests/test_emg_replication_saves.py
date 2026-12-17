"""Generated publication tests. No training, external models or recordings."""

import ast
import importlib.util
import json
import os
import pickle
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest

from fidetype.utils import atomic

ROOT = Path(__file__).resolve().parents[1] / "experiments"
SCRIPTS = {
    "shift": "2026-11-21-p11-20-emg-shift-robust/run.py",
    "trust": "2026-11-19-p11-09-emg-trust/run.py",
    "beam": "2026-11-19-p11-11-emg-nonvacuous/run.py",
    "blocked": "2026-11-20-p15-38-e1-lm-willett-blocked/common.py",
    "replication": "2026-11-19-p15-26-replication/run.py",
}


def test_read_only_helpers_keep_historical_sdk(tmp_path):
    """The rank replay imports both helpers with an SDK predating utils.atomic."""
    sdk = tmp_path / "snapshot" / "fidetype"
    for package in (sdk, sdk / "adapters", sdk / "utils"):
        package.mkdir(parents=True)
        (package / "__init__.py").touch()
    (sdk / "adapters" / "emg2qwerty.py").write_text(
        'LICENCE = "fixture"\nKEY_VOCAB = ["Backspace", "Enter"]\ndef key_chars(): return ["b", "e"]\n',
        encoding="utf-8",
    )
    # A fresh process excludes the SDK imported by pytest during collection.
    probe = """
import importlib.util
import sys
from pathlib import Path

snapshot = Path("snapshot").resolve()
sys.path.insert(0, str(snapshot))
import fidetype

spec = importlib.util.spec_from_file_location("p1111run", sys.argv[1])
beam = importlib.util.module_from_spec(spec)
spec.loader.exec_module(beam)
trust = beam.p1109()
assert Path(trust.__file__).resolve() == Path(sys.argv[2])
assert beam.A is trust.A and trust.A.LICENCE == "fixture"
assert importlib.util.find_spec("fidetype.utils.atomic") is None
for name, module in sys.modules.items():
    if name == "fidetype" or name.startswith("fidetype."):
        assert Path(module.__file__).resolve().is_relative_to(snapshot)
"""
    env = dict(os.environ, FIDETYPE_BCI_DATA=str(tmp_path), HIP_VISIBLE_DEVICES="-1",
               CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    subprocess.run([sys.executable, "-I", "-B", "-c", probe, ROOT / SCRIPTS["beam"], ROOT / SCRIPTS["trust"]],
                   cwd=tmp_path, env=env, check=True, timeout=30)


@pytest.fixture
def runner(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setattr(sys, "path", sys.path.copy())

    def load(key):
        path = ROOT / SCRIPTS[key]
        if key == "replication":
            # Avoid loading and mutating the other experiments' global pipelines.
            mod = ModuleType(key)
            tree = ast.parse(path.read_text(encoding="utf-8"))
            tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                         or (isinstance(node, ast.Import) and node.names[0].name in {
                             "json", "shutil", "sqlite3", "time", "numpy"})
                         or (isinstance(node, ast.ImportFrom) and node.module in {
                             "__future__", "pathlib", "types", "fidetype.utils.atomic"})]
            exec(compile(tree, str(path), "exec"), vars(mod))
        else:
            spec = importlib.util.spec_from_file_location(key, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        mod.OWN = tmp_path
        mod.OUT = tmp_path / "out"
        mod.messages = []
        mod.log = mod.messages.append
        return mod

    return load


@pytest.fixture
def held(monkeypatch):
    """Hold the destination (or a new file's staged source) until back-off."""
    readers = []
    attempts = []
    elapsed = [0.]

    def install(target, timeout=False):
        def replace(src, dst):
            assert dst == target and src.parent == dst.parent and src != dst
            attempts.append(dst)
            if not readers:
                readers.append((dst if dst.exists() else src).open("rb"))
            if os.name != "nt" and not readers[0].closed:
                raise PermissionError("reader")
            os.replace(src, dst)

        def sleep(delay):
            assert delay > 0
            elapsed[0] += atomic.DEFAULT_TIMEOUT_S if timeout else delay
            if not timeout:
                readers[0].close()

        monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=replace, getpid=os.getpid))
        monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: elapsed[0], sleep=sleep))
        return attempts

    yield install
    for reader in readers:
        reader.close()


@pytest.mark.parametrize("key", SCRIPTS)
@pytest.mark.parametrize("timeout", [False, True])
def test_json_bytes_and_retry_logging(runner, held, tmp_path, key, timeout):
    mod = runner(key)
    dst = tmp_path / "stage.json"
    dst.write_bytes(b"old")
    calls = held(dst, timeout)
    obj = {"value": "é"}
    text = json.dumps(obj, indent=1, ensure_ascii=False) + "\n"

    def publish():
        if key == "replication":
            mod.save_text(dst, text)
        else:
            mod.save_json(obj, dst)

    if timeout:
        with pytest.raises(PermissionError):
            publish()
        assert dst.read_bytes() == b"old"
    else:
        publish()
        expected = text.replace("\n", os.linesep) if key == "replication" else text
        assert dst.read_bytes() == expected.encode()
    assert calls == [dst, dst]
    assert "retry 1" in mod.messages[0]


def test_blocked_output_boundary(runner, tmp_path):
    mod = runner("blocked")
    mod.OWN = tmp_path / "allowed"
    with pytest.raises(AssertionError):
        mod.save_json({}, tmp_path / "other" / "stage.json")
    assert not (tmp_path / "other").exists()


@pytest.mark.parametrize("key,name", [("shift", "lp"), ("trust", "real"), ("trust", "shuf33"), ("trust", "zeros")])
def test_array_retry(runner, held, tmp_path, key, name):
    mod = runner(key)
    dst = tmp_path / (name + ".npy")
    data = np.arange(6, dtype=np.float32).reshape(2, 3)
    calls = held(dst)
    mod.save_array(dst, data)
    assert calls == [dst, dst]
    np.testing.assert_array_equal(np.load(dst, allow_pickle=False), data, strict=True)


@pytest.mark.parametrize("key,suffix", [("trust", ".json"), ("beam", ".npz"), ("replication", ".json")])
def test_artifact_retry(runner, held, tmp_path, key, suffix):
    mod = runner(key)
    dst = tmp_path / ("model" + suffix)
    dst.write_bytes(b"previous")

    def save(path):
        assert path.suffix == suffix and path != dst
        path.write_bytes(b"generated")

    calls = held(dst)
    mod.save_artifact(SimpleNamespace(save=save), dst)
    assert calls == [dst, dst] and dst.read_bytes() == b"generated"


@pytest.mark.parametrize("key", ["beam", "shift"])
@pytest.mark.parametrize("timeout", [False, True])
def test_pickle_resume(runner, held, tmp_path, key, timeout):
    mod = runner(key)
    dst = tmp_path / ("nbest.pkl" if key == "beam" else "feat-w2.pkl")
    old = pickle.dumps({"x": 1}, protocol=4)
    dst.write_bytes(old)
    if key == "beam":
        obj = mod.Decoder()
        obj.load_cache()
        data, save = obj.cache, obj.save_cache
    else:
        class Base:
            def __init__(self):
                self.memo = {}
                self.dirty = 1

        mod.p17 = lambda: SimpleNamespace(m14=lambda: SimpleNamespace(Analyser=Base))
        mod.P1118D = tmp_path / "unused"
        obj = mod.make_analyser(2)
        data, save = obj.memo, obj.save
    assert data == {"x": 1}
    data["y"] = 2
    calls = held(dst, timeout)
    if timeout:
        with pytest.raises(PermissionError):
            save()
        assert dst.read_bytes() == old
    else:
        save()
        assert dst.read_bytes() == pickle.dumps(data, protocol=4)
    assert calls == [dst, dst]
    if key == "shift":
        assert obj.dirty == int(timeout)


def test_merge_cache_once(runner, held, tmp_path):
    mod = runner("replication")
    src, dst = tmp_path / "seed.db", tmp_path / "cache.db"
    db = mod.sqlite3.connect(src)
    db.execute("CREATE TABLE scores (k TEXT PRIMARY KEY, v TEXT)")
    db.execute("INSERT INTO scores VALUES ('fixture', '1')")
    db.commit()
    db.close()
    calls = held(dst)
    assert mod.merged_llm_cache(dst, [src]) == 1
    assert mod.merged_llm_cache(dst, []) == 1
    assert calls == [dst, dst]


def test_seed_cache_once(runner, held, tmp_path):
    mod = runner("replication")
    src, dst = tmp_path / "seed.pkl", tmp_path / "base-nbest-fake.pkl"
    src.write_bytes(b"generated")
    mod.F = SimpleNamespace(DiskDict=tuple_stub, Pipeline=tuple_stub)
    mod.LazyLLM = mod.CachedScorer = mod.CachedRewriter = tuple_stub
    calls = held(dst)
    mod.make_pipe("fake", tmp_path, None, None, src)
    src.write_bytes(b"changed")
    mod.make_pipe("fake", tmp_path, None, None, src)
    assert calls == [dst, dst] and dst.read_bytes() == b"generated"


def tuple_stub(*args):
    return args


@pytest.mark.parametrize("key", ["trust", "beam"])
def test_done_after_generated_stages(runner, held, tmp_path, monkeypatch, key):
    mod = runner(key)
    monkeypatch.setattr(sys, "argv", ["fixture", "all"])
    for name in vars(mod):
        if name.startswith("stage_") or name in {"keep_awake", "prompts"}:
            setattr(mod, name, tuple_stub)
    mod.p1109 = lambda: SimpleNamespace(check_track_splits=tuple_stub, sessions=tuple_stub)
    mod.DEC = SimpleNamespace(save_cache=tuple_stub)
    dst = tmp_path / "DONE"
    dst.write_bytes(b"old")
    calls = held(dst)
    assert mod.main() == 0
    assert calls == [dst, dst]
    assert dst.read_bytes()[19:] == os.linesep.encode()


def test_refused_arm_resumes_without_calibration(runner, held, tmp_path):
    mod = runner("replication")

    class Refused(Exception):
        report = []

    def refuse(*args, **kwargs):
        raise Refused("fixture")

    mod.ft = SimpleNamespace(calibrate=refuse, NullControlError=Refused)
    mod.ARM_DEF = {"demo": (None, {})}
    mod.ALPHA, mod.DELTA, mod.NULL_TRIALS = 0.05, 0.1, 2
    unit = SimpleNamespace(own=tmp_path, name="generated", pipe=None, B=SimpleNamespace(SYMBOL_VOCAB=[]),
                           cph=[], seed=0, cx=[], ct=[])
    dst = tmp_path / "arm-demo.json"
    calls = held(dst)
    expected = {"status": "refused", "controls": [], "message": "fixture"}
    assert mod.run_arm(unit, "demo") == expected
    assert dst.read_bytes() == json.dumps(expected).encode()
    mod.ft.calibrate = pytest.fail
    assert mod.run_arm(unit, "demo") == expected
    assert calls == [dst, dst]


def test_records_keep_native_lines(runner, held, tmp_path):
    mod = runner("replication")
    dst = tmp_path / "records.jsonl"
    rec = SimpleNamespace(track="fixture", item=1, signal_trial=2, language_trial=3,
                          action="offer", text="a", truth="b")
    calls = held(dst)
    mod.save_records(dst, [rec, rec])
    expected = dict(track="fixture", item=1, signal=2, language=3, action="offer", text="a", truth="b")
    assert dst.read_bytes() == (json.dumps(expected) + os.linesep).encode() * 2
    assert calls == [dst, dst]
