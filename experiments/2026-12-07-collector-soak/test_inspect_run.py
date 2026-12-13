"""Generated checkpoint, summary and process observations only."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import inspect_run


@pytest.fixture
def root(tmp_path):
    state = dict(mode="registered", revision="a" * 40, epoch=1, completed=3721,
                 status="running", source_resumes=41, client_resumes=41, lsl_resumes=20)
    (tmp_path / "state.json").write_text(json.dumps(state))
    return tmp_path


@pytest.mark.parametrize(("actual", "birth", "observation", "reading"), [
    ("windows-101", "windows-101", "alive", "controller-present"),
    ("windows-102", "windows-101", "pid-reused", "interrupted"),
    ("windows-102", None, "unknown", "undetermined"),
    ("windows-102", "invalid", "unknown", "undetermined"),
    ("absent", None, "absent", "interrupted"),
    ("unknown", "windows-101", "unknown", "undetermined"),
])
def test_running(root, actual, birth, observation, reading):
    def probe(pid):
        assert pid == 123
        return actual

    report = inspect_run.inspect(root, pid=123, epoch=1, revision="a"*40, birth=birth, probe=probe)
    assert report["checkpoint_status"] == "running"
    assert report["controller_observation"] == observation
    assert report["running_checkpoint_observation"] == reading
    assert report["completed"] == 3721 and report["epoch_peak_mib"] is None


def test_unavailable_and_old_identity(root):
    def denied(pid):
        raise PermissionError

    args = dict(pid=123, epoch=1, revision="a"*40, birth="windows-101")
    assert inspect_run.inspect(root, **args, probe=denied)["controller_observation"] == "unknown"
    for change in ({"epoch": 2}, {"revision": "b"*40}):
        result = inspect_run.inspect(root, **(args | change), probe=lambda pid: pytest.fail("stale identity"))
        assert result["controller_observation"] == "unknown"


def test_read_only_cli(root):
    work = root / "epoch-1"
    work.mkdir()
    (work / "summary.json").write_text('{"peak_mib":55.5}')
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    run = subprocess.run([sys.executable, "-I", "-B", str(HERE / "inspect_run.py"), str(root)],
                         capture_output=True, text=True, check=True)
    report = json.loads(run.stdout)
    assert report["epoch_peak_mib"] == 55.5 and report["controller_observation"] == "unknown"
    assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("output,expected", [
    ("absent", "absent"), ("unknown", "unknown"), ("1234567", "windows-1234567"), ("", "unknown"),
])
def test_windows_probe(monkeypatch, output, expected):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess([], 0, output))
    assert inspect_run.controller(123) == expected


def test_linux_probe_with_parentheses_in_process_name(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(inspect_run.os, "kill", lambda pid, signal: None)
    boot = "12345678-1234-1234-1234-123456789012"
    stat = "123 (worker) name) S " + "0 " * 18 + "9876"
    monkeypatch.setattr(Path, "read_text", lambda p: boot if p.name == "boot_id" else stat)
    assert inspect_run.controller(123) == f"linux-{boot}-9876"


def test_resumed_report_reads_own_epoch_only(root):
    path = root / "state.json"
    state = json.loads(path.read_text())
    path.write_text(json.dumps(state | {"epoch": 2, "status": "incomplete", "completed": 8640}))
    (root / "epoch-1").mkdir()
    (root / "epoch-1/summary.json").write_text('{"peak_mib":55.5}')
    report = inspect_run.inspect(root)
    assert report["epoch_peak_mib"] is None
    assert report["uninterrupted_result"] == "ineligible-resumed"


def test_progress_published_during_probe(root):
    path = root / "state.json"
    state = json.loads(path.read_text())
    state.update(completed=89, source_resumes=0, client_resumes=0, lsl_resumes=0)
    path.write_text(json.dumps(state))

    def publish_then_exit(pid):
        state.update(completed=91, source_resumes=1, client_resumes=1)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(state))
        temp.replace(path)
        return "absent"

    args = dict(pid=123, epoch=1, revision=state["revision"])
    with pytest.raises(ValueError, match="checkpoint changed"):
        inspect_run.inspect(root, **args, probe=publish_then_exit)
    report = inspect_run.inspect(root, **args, probe=lambda pid: "absent")
    assert report["running_checkpoint_observation"] == "interrupted"
    assert (report["completed"], report["source_resumes"], report["client_resumes"]) == (91, 1, 1)


@pytest.mark.parametrize("changes", [
    dict(status="pass", completed=0), dict(status="pass", completed=8640, epoch=2),
    dict(status="smoke-complete", completed=8640), dict(status="incomplete", epoch=2),
    dict(mode="smoke", status="smoke-complete", completed=5), dict(completed=8641),
    dict(completed=False), dict(client_resumes=-1), dict(revision=None), dict(status="unknown"),
])
def test_cli_refuses_invalid_checkpoint(root, changes):
    path = root / "state.json"
    path.write_text(json.dumps(json.loads(path.read_text()) | changes))
    result = subprocess.run([sys.executable, "-I", "-B", str(HERE / "inspect_run.py"), str(root)],
                            capture_output=True)
    assert result.returncode == 1 and result.stdout == b""
    assert b"Repeat the check" in result.stderr


@pytest.mark.parametrize(("mode", "revision"), [("smoke", None), ("registered", "a"*40)])
def test_initial_checkpoint_and_zero_peak(root, mode, revision):
    state = dict(mode=mode, revision=revision, completed=0, status="running", epoch=1,
                 source_resumes=0, client_resumes=0, peak_within_limit=None)
    (root / "state.json").write_text(json.dumps(state))
    work = root / "epoch-1"
    work.mkdir()
    (work / "summary.json").write_text('{"peak_mib":0}')
    report = inspect_run.inspect(root)
    assert report["lsl_resumes"] is None and report["epoch_peak_mib"] is None
