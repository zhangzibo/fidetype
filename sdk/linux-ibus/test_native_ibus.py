"""Opt-in Linux integration test. Collection imports no IBus or GUI libraries."""

from contextlib import ExitStack
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import pytest

from native_ibus_harness import PRIVATE_DIRS, private_environment, validate_launch, validate_layout


native = pytest.mark.skipif(
    sys.platform != "linux" or os.environ.get("FIDETYPE_TEST_NATIVE_IBUS") != "1",
    reason="requires Linux and FIDETYPE_TEST_NATIVE_IBUS=1",
)


def prepare(root):
    for key in PRIVATE_DIRS:
        (root / key.lower()).mkdir(mode=0o700)
    return private_environment(root)


def stop(process):
    if process.poll() is None:
        process.kill()
    process.wait()


def supervise(root, env, dbus_command, ibus_command, scenario, *, timeout=40):
    validate_launch(root, env)
    # No activation directories in this private session bus.
    with (root / "bus.conf").open("x", encoding="utf-8") as config:
        config.write(f"""<busconfig><type>session</type><listen>unix:path={root}/session</listen>
<auth>EXTERNAL</auth><policy context="default"><allow own="*"/><allow send_destination="*"/>
<allow receive_sender="*"/></policy></busconfig>""")
    deadline = time.monotonic() + timeout

    def tick():
        if time.monotonic() >= deadline:
            raise TimeoutError("private scenario timed out")
        time.sleep(0.01)

    with ExitStack() as stack:
        def launch(command):
            process = subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.DEVNULL)
            stack.callback(stop, process)
            return process

        def start_daemon(command, socket_name):
            process = launch(command)
            while not (root / socket_name).is_socket():
                if process.poll() is not None:
                    raise RuntimeError("private daemon exited during startup")
                tick()
            return process

        start_daemon(dbus_command, "session")
        ibus = start_daemon(ibus_command, "ibus")
        child = launch(scenario)
        requested = False
        while child.poll() is None:
            if not requested and (root / "disconnect").is_file():
                requested = True
                ibus.terminate()
            tick()
        assert child.returncode == 0 and requested, "private IBus scenario failed"


@native
def test_private_native_ibus():
    with tempfile.TemporaryDirectory(prefix="ft-ibus-", dir="/tmp") as tmp:
        root = Path(tmp)
        env = prepare(root)
        harness = Path(__file__).resolve().with_name("native_ibus_harness.py")
        supervise(root, env, ["dbus-daemon", "--nofork", f"--config-file={root / 'bus.conf'}"],
                  ["ibus-daemon", "--single", "--panel=disable", "--config=disable",
                   "--emoji-extension=disable", "--cache=none", f"--address={env['IBUS_ADDRESS']}"],
                  [sys.executable, "-I", "-B", str(harness)])


@native
def test_timeout_reaps_regrouped_children():
    # Generated stand-ins create readiness sockets, move groups and wait indefinitely.
    daemon = """
import os, socket, sys, time
from pathlib import Path
os.setpgid(0, 0)
name = sys.argv[1]
Path(name + ".pid").write_text(str(os.getpid()))
sock = socket.socket(socket.AF_UNIX)
sock.bind(name)
time.sleep(60)
"""
    with tempfile.TemporaryDirectory(prefix="ft-ibus-", dir="/tmp") as tmp:
        root = Path(tmp)
        env = prepare(root)
        python = [sys.executable, "-I", "-B", "-c"]
        with pytest.raises(TimeoutError):
            supervise(root, env, [*python, daemon, "session"], [*python, daemon, "ibus"],
                      [*python, "import time; time.sleep(60)"], timeout=3)
        for name in ("session", "ibus"):
            pid = int((root / (name + ".pid")).read_text())
            with pytest.raises(ChildProcessError):
                os.waitpid(pid, os.WNOHANG)
            with pytest.raises(ProcessLookupError):
                os.kill(pid, 0)


@pytest.mark.parametrize("key", ["HOME", "DBUS_SESSION_BUS_ADDRESS", "DBUS_SYSTEM_BUS_ADDRESS",
                                 "IBUS_ADDRESS", "IBUS_ADDRESS_FILE", "DISPLAY", *PRIVATE_DIRS])
def test_reject_redirected_environment(tmp_path, key):
    env = prepare(tmp_path)
    env[key] = str(tmp_path.parent / "outside")
    with pytest.raises(ValueError, match="environment"):
        validate_layout(tmp_path, env)


@pytest.mark.parametrize("name", ["session", "ibus", "unused-system", "ibus.address", "bus.conf", "disconnect"])
def test_require_unused_destinations(tmp_path, name):
    env = prepare(tmp_path)
    validate_layout(tmp_path, env)
    (tmp_path / name).touch()
    with pytest.raises(ValueError, match="unexpected"):
        validate_layout(tmp_path, env)


def test_reject_prepopulated_component_directory(tmp_path):
    env = prepare(tmp_path)
    (Path(env["IBUS_COMPONENT_PATH"]) / "existing").touch()
    with pytest.raises(ValueError, match="empty"):
        validate_layout(tmp_path, env)


@pytest.mark.parametrize("failure", ["second launch", "scenario launch", "timeout"])
def test_supervisor_reaps_started_children(tmp_path, monkeypatch, failure):
    processes = []

    class Process:
        def __init__(self, command, **kwargs):
            if command == failure:
                raise OSError("generated startup failure")
            self.killed = self.reaped = False
            processes.append(self)

        def poll(self):
            return None

        def kill(self):
            self.killed = True

        def wait(self):
            assert self.killed
            self.reaped = True

    monkeypatch.setattr(sys.modules[__name__], "validate_launch", validate_layout)
    monkeypatch.setattr(subprocess, "Popen", Process)
    monkeypatch.setattr(Path, "is_socket", lambda path: path.name in {"session", "ibus"})
    with pytest.raises(TimeoutError if failure == "timeout" else OSError):
        supervise(tmp_path, prepare(tmp_path), "first launch", "second launch", "scenario launch",
                  timeout=0)
    expected = {"second launch": 1, "scenario launch": 2, "timeout": 3}
    assert len(processes) == expected[failure]
    assert all(process.reaped for process in processes)
