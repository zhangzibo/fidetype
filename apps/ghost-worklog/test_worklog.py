import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest

pytest.importorskip("cryptography")
APP = Path(__file__).parent
sys.path.insert(0, str(APP))
try:
    import worklog
finally:
    sys.path.pop(0)

PASSWORD = "generated test passphrase"
QUESTION = "What did I find important yesterday?"


def test_only_constant_stub_and_encrypted_search(tmp_path, monkeypatch):
    from fidetype.ghost.contract import ConstantDetector

    assert worklog.ConstantDetector is ConstantDetector
    def observe(detector, epoch):
        assert type(detector) is ConstantDetector
        assert epoch.data.shape == (6, 16)
        assert epoch.marker in ("screen_change", "ai_action")
        return original(detector, epoch)

    original = ConstantDetector.predict
    monkeypatch.setattr(ConstantDetector, "predict", observe)
    log = worklog.open_log(tmp_path, PASSWORD, {"synthetic"})
    log.demo()
    log.demo()
    rows = list(log.vault.events())
    assert len(rows) == 3 * len(worklog.DAY)
    assert {x.model for x in rows} == {"constant-stub"}
    assert {x.state for x in rows} == set(worklog.STATES)
    assert b"Planning board" not in (tmp_path / "ghost-v1.enc").read_bytes()
    reopened = worklog.open_log(tmp_path, PASSWORD, {"synthetic"})
    top = reopened.search(QUESTION)
    assert len(top) == 5
    assert top[0].title == "Draft comparison"
    assert all(x.demo and x.rank >= .90 for x in top)
    assert reopened.search("today") == []
    assert reopened.search("yesterday calendar")[0].rank == -1
    assert reopened.search(top[0].time[:10] + " design")[0].title == "Design review"
    reopened.delete_all()
    assert not list(tmp_path.iterdir())


def test_disabled_by_default(tmp_path):
    log = worklog.open_log(tmp_path, PASSWORD, set())
    with pytest.raises(PermissionError):
        log.demo()
    with pytest.raises(PermissionError):
        log.record("screen_change", 1., [])
    assert not log.search("all")


def test_live_never_ranked(tmp_path):
    if not importlib.util.find_spec("pylsl"):
        pytest.skip("needs LSL")
    log = worklog.open_log(tmp_path, PASSWORD, {"synthetic", "face", "gaze", "ai"})
    frames = [(1 + i/20, [0., 0., 0., .2, .3, .1]) for i in range(16)]
    with pytest.raises(PermissionError):
        log.record("screen_change", 1., frames)
    log.record("ai_action", 1., frames)
    assert log.search("important today") == []
    assert log.search("all")[0].status == "Stub abstained"
    assert all(e.abstain and e.model == "constant-stub" for e in log.vault.events())


def test_single_command(tmp_path):
    code = """
import runpy, sys
class BlockRealDetectors:
    def find_spec(self, fullname, path, target=None):
        if fullname.startswith("fidetype.ghost.detectors"):
            raise AssertionError("demo imported a real detector")
sys.meta_path.insert(0, BlockRealDetectors())
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
    run = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(APP / "app.py"), "--demo"],
                         check=True, text=True, capture_output=True, cwd=tmp_path)
    assert run.stdout.count("Simulated highlight") == 5
    assert "Draft comparison" in run.stdout and "Mattered 98%" in run.stdout
    assert not list(tmp_path.iterdir())
