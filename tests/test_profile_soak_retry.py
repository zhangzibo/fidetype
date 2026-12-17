"""Generated profile and supervisor state. No child processes or live inputs."""

import importlib.util
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from fidetype.trust.personal import UserProfile
from fidetype.utils import atomic


@pytest.fixture
def soak(monkeypatch, tmp_path):
    path = Path(__file__).resolve().parents[1] / "experiments/2026-11-13-m6-13-soak/soak.py"
    monkeypatch.setenv("SOAK_RUN_DIR", str(tmp_path))
    monkeypatch.setenv("SOAK_RESULTS_DIR", str(tmp_path / "unused"))
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.delitem(sys.modules, "common", raising=False)
    spec = importlib.util.spec_from_file_location("fixture_soak", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.modules.pop("common", None)
    return mod


@pytest.fixture
def hold(monkeypatch):
    handles = []

    def install(path, timeout):
        old = path.read_bytes()
        reader = path.open("rb")
        handles.append(reader)
        delays = []

        def replace(src, dst):
            assert Path(src).parent == path.parent and dst == path
            if os.name != "nt" and not reader.closed:
                raise PermissionError("held", str(path))
            os.replace(src, dst)

        def sleep(delay):
            assert path.read_bytes() == old
            delays.append(delay)
            if not timeout and len(delays) == 2:
                reader.close()

        def now():
            return atomic.DEFAULT_TIMEOUT_S if timeout and delays else sum(delays)

        monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=replace))
        monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=now, sleep=sleep))
        return delays

    yield install
    for handle in handles:
        handle.close()


@pytest.mark.parametrize("timeout", [False, True])
def test_profile_reader(tmp_path, hold, timeout, caplog, capsys):
    path = tmp_path / "generated-user" / "profile.json"
    profile = UserProfile.new("fixture", salt=b"generated")
    assert profile.save(path) == path
    previous = path.read_bytes()
    profile.add_history("update", count=2)
    delays = hold(path, timeout)
    if timeout:
        with pytest.raises(PermissionError):
            profile.save(path)
        assert path.read_bytes() == previous
        assert UserProfile.load(path).profile_version == profile.profile_version - 1
    else:
        assert profile.save(path) == path
        expected = json.dumps(profile.to_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        assert path.read_bytes() == expected.encode()
        assert UserProfile.load(path).content_sha256() == profile.content_sha256()
    assert list(path.parent.iterdir()) == [path]
    assert delays == ([0.05] if timeout else [0.05, 0.1])
    assert caplog.text.count("Retrying user profile save") == len(delays)
    logs = caplog.text + capsys.readouterr().err
    assert "generated-user" not in logs and profile.user_hash not in logs


@pytest.mark.parametrize("timeout", [False, True])
def test_soak_resume(soak, hold, timeout, capsys):
    path = soak.RUN_DIR / "state.json"
    assert soak.load_state() == {}
    old = {"epoch": 1, "resumes": 0, "active_s": 5.25, "cycle": 2}
    soak.save_state(old)
    current = dict(soak.load_state(), epoch=2, resumes=1)
    delays = hold(path, timeout)
    if timeout:
        with pytest.raises(PermissionError):
            soak.save_state(current)
    else:
        soak.save_state(current)
    expected = old if timeout else current
    assert soak.load_state() == expected
    assert path.read_bytes() == json.dumps(expected, indent=2).replace("\n", os.linesep).encode()
    assert delays == ([0.05] if timeout else [0.05, 0.1])
    diagnostics = capsys.readouterr().err
    assert diagnostics.count("Retrying soak state save") == len(delays)
    assert str(path.parent) not in diagnostics and "PermissionError" not in diagnostics
    assert "ok after" not in diagnostics


@pytest.mark.parametrize("broken", [False, True])
@pytest.mark.parametrize("timeout", [False, True])
def test_soak_log_is_private_and_best_effort(soak, monkeypatch, broken, timeout):
    soak.RUN_DIR = soak.RUN_DIR / "private-fixture"
    soak.RUN_DIR.mkdir()
    soak.save_state({"active_s": 1})
    messages = []
    attempts = []
    clock = [0.]

    def replace(src, dst):
        attempts.append(dst)
        if timeout or len(attempts) == 1:
            raise PermissionError("sensitive reader details", str(src))
        os.replace(src, dst)

    def sink(message):
        messages.append(message)
        if broken:
            raise BrokenPipeError("closed stderr")

    def sleep(delay):
        clock[0] += atomic.DEFAULT_TIMEOUT_S if timeout else delay

    monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=replace))
    monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=sleep))
    monkeypatch.setattr(soak, "log", sink)
    if timeout:
        with pytest.raises(PermissionError, match="sensitive reader details"):
            soak.save_state({"active_s": 2})
    else:
        soak.save_state({"active_s": 2})
    assert len(attempts) == 2
    assert soak.load_state() == {"active_s": 1 if timeout else 2}
    assert messages == ["Retrying soak state save after file contention"]


def test_profile_nonsharing_failure(tmp_path, monkeypatch):
    def fail(src, dst):
        raise OSError("disk fault")

    monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=fail))
    monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: 0, sleep=pytest.fail))
    with pytest.raises(OSError, match="disk fault"):
        UserProfile.new("fixture").save(tmp_path / "profile.json")
    assert not list(tmp_path.iterdir())
