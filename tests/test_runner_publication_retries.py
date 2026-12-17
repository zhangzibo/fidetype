"""Generated Windows contention and resume checks without loading study pipelines."""

import ast
import json
import os
import sys
from contextlib import ExitStack, nullcontext
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from fidetype.utils import atomic

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = {
    "29": "2026-11-20-p15-29-calibration-ci/run.py",
    "37": "2026-11-21-p15-37-multi-split/run.py",
    "40": "2026-11-21-p15-40-sqrt-n-check/run.py",
    "crt": "2026-11-21-p3-13-streaming-crt-loop/run.py",
    "null": "2026-11-25-p5-42-per-user-null/run_e2q.py",
    "pool": "2026-11-25-pooled-guard-check/run.py",
}


def runner(key, folder):
    path = ROOT / "experiments" / SCRIPTS[key]
    tree = ast.parse(path.read_text(encoding="utf-8"))
    # Avoid importing the historical modules that rebind other experiments' loggers.
    names = {"save_text", "save_json", "_publisher", "load_json", "run_draw", "own", "stage_check",
             "guard_path", "out_path", "E2Q", "run_arm", "stage_e2q_null"}
    tree.body = [n for n in tree.body
                 if (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names)
                 or (isinstance(n, ast.ImportFrom) and n.module in {"__future__", "functools", "pathlib"})
                 or (isinstance(n, ast.Import) and n.names[0].name in {"json", "time", "importlib.util", "os"})]
    m = ModuleType(key)
    m.messages = []
    vars(m).update(log=m.messages.append, REPO=ROOT, ROOT=folder, OWN=folder)
    exec(compile(tree, str(path), "exec"), vars(m))
    return m


def hold(monkeypatch, publisher, dst, save, timeout=False):
    calls = []
    elapsed = 0.0
    reader = None

    def replace(src, target):
        nonlocal reader
        assert target == dst and src != dst and src.parent == dst.parent
        if reader is None:
            reader = stack.enter_context((dst if dst.exists() else src).open("rb"))
        calls.append(src)
        if os.name != "nt" and not reader.closed:
            raise PermissionError("held")
        os.replace(src, target)

    def sleep(delay):
        nonlocal elapsed
        assert delay > 0
        elapsed += publisher.DEFAULT_TIMEOUT_S if timeout else delay
        if not timeout:
            reader.close()

    with monkeypatch.context() as patch:
        patch.setattr(publisher, "os", SimpleNamespace(replace=replace, getpid=os.getpid))
        patch.setattr(publisher, "time", SimpleNamespace(monotonic=lambda: elapsed, sleep=sleep))
        with ExitStack() as stack:
            if timeout:
                with pytest.raises(PermissionError):
                    save()
                assert dst.read_bytes() == b"old"
            else:
                save()
    assert len(calls) == 2 and calls[0] == calls[1]


@pytest.mark.parametrize("key", SCRIPTS)
@pytest.mark.parametrize("timeout", [False, True])
def test_save_resume(key, timeout, tmp_path, monkeypatch):
    m = runner(key, tmp_path)
    dst = tmp_path / {"29": "draw-x.json", "37": "t15/draw-x.json", "40": "draws/x.json",
                      "crt": "check.json", "null": "e2q-S.json", "pool": "e2q/runs/S-NX-01.json"}[key]
    dst.parent.mkdir(exist_ok=True, parents=True)
    dst.write_bytes(b"old")
    obj = {"result": "é"}
    publisher = atomic
    if key in ("pool", "null"):
        # Neither archived SDK has to provide the checkout's retry module.
        sdk = ModuleType("fidetype")
        sdk.trust = ModuleType("fidetype.trust")
        monkeypatch.setitem(sys.modules, "fidetype", sdk)
        monkeypatch.setitem(sys.modules, "fidetype.trust", sdk.trust)
        monkeypatch.setitem(sys.modules, "fidetype.utils.atomic", None)
        alias = ModuleType("pgc_run")
        monkeypatch.setitem(sys.modules, "pgc_run", alias)
        monkeypatch.setitem(sys.modules, "_publication", alias)
        publisher = m._publisher()
        assert sys.modules["pgc_run"] is sys.modules["_publication"] is alias
        assert Path(publisher.__file__).resolve() == ROOT / "src/fidetype/utils/atomic.py"
    if key.isdigit():
        expected = json.dumps(obj)
        args = (dst, obj)
    else:
        expected = json.dumps(obj, indent=1, ensure_ascii=key == "null") + "\n"
        args = (obj, dst)
    hold(monkeypatch, publisher, dst, lambda: m.save_json(*args), timeout)
    assert "retry 1" in m.messages[0]
    if timeout:
        return
    assert dst.read_bytes() == expected.encode()
    if key.isdigit():
        assert m.run_draw(SimpleNamespace(out=tmp_path), {"name": "x"}) == obj
    elif key == "crt":
        assert m.stage_check(None) == obj
    elif key == "null":
        assert m.run_arm(None, None, "S") == obj
    else:
        assert m.E2Q.run_job(None, "S", "NX", 1) == obj
    if key in ("pool", "null"):
        assert sys.modules["fidetype"] is sdk


@pytest.mark.parametrize("key", ["29", "37", "40"])
def test_report_native_newlines(key, tmp_path, monkeypatch):
    m = runner(key, tmp_path)
    dst = tmp_path / "results.json"
    dst.write_bytes(b"old")
    hold(monkeypatch, atomic, dst, lambda: m.save_text(dst, "{}\n"))
    assert dst.read_bytes() == b"{}" + os.linesep.encode()


def test_worker_marker(tmp_path, monkeypatch):
    m = runner("pool", tmp_path)
    m.below_normal = lambda: None
    m.E2Q = object
    m.jobs_all = list
    dst = tmp_path / "e2q/DONE-w0"
    dst.parent.mkdir()
    dst.write_bytes(b"old")
    hold(monkeypatch, m._publisher(), dst, lambda: m.stage_e2q_null(0, 1))
    assert dst.read_bytes() == b"done" + os.linesep.encode()


@pytest.mark.parametrize("refuse", [False, True])
def test_draw_branch_publishes_once(refuse, tmp_path, monkeypatch):
    m = runner("29", tmp_path)

    class Refused(Exception):
        report = []

    def calibrate(*args, **kwargs):
        if refuse:
            raise Refused()
        return SimpleNamespace(config=SimpleNamespace(frame_temperature=1), config_id="generated",
                               audit_log=[], sheet=SimpleNamespace(to_dict=lambda: {"controls": []}))

    m.ft = SimpleNamespace(calibrate=calibrate, NullControlError=Refused)
    m.P22 = SimpleNamespace(ARM_B1="demo")
    m.P26 = SimpleNamespace(peak_mb=lambda: 0)
    fields = "value status n_commits n_wrong_commits measured_wrong_commit measured_wrong_commit_cp95 unguarded_wpm n_cal"
    m.P524 = SimpleNamespace(score=lambda *args: dict.fromkeys(fields.split(), 0))
    m.format_line = lambda _: "generated"
    m.draw_order = lambda *args: ([], {})
    m.pinned_frame_temperature = nullcontext
    m.ALPHA, m.DELTA, m.NULL_TRIALS = 0.05, 0.1, 2
    pipe = SimpleNamespace(base={}, save_base=lambda: None,
                           scorer=SimpleNamespace(store=SimpleNamespace(flush=lambda: None)))
    u = SimpleNamespace(out=tmp_path, pipe=pipe, cx=[], hx=[], T=1, unit="demo", B=SimpleNamespace(SYMBOL_VOCAB=[]),
                        durs=[], base_start=0, lazy=SimpleNamespace(texts_scored=0))
    job = dict(name="x", seed=1, boot_seed=2)
    dst = tmp_path / "draw-x.json"
    hold(monkeypatch, atomic, dst, lambda: m.run_draw(u, job))
    result = json.loads(dst.read_bytes())
    assert result["status"] == ("refused" if refuse else "ok")
    m.ft.calibrate = pytest.fail
    assert m.run_draw(u, job) == result
