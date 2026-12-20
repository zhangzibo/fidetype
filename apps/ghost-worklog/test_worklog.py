from dataclasses import replace
import importlib.util
from pathlib import Path
import runpy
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


@pytest.fixture
def replay_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setenv("FIDETYPE_DATA", str(tmp_path / "unrelated"))
    folder = tmp_path / "derived" / "ghost-replay" / "generated"
    folder.mkdir(parents=True)
    return folder


def trial(number=1, state="error", p=.99, abstain=False):
    """Generated events share the same virtual clock across both states."""
    licence = "internal benchmark" if state == "error" else "CC BY 4.0"
    return worklog.StateEvent(state, p, abstain, "generated", ("eeg",), 0., 1., 1.,
                              "test", "1", {"ordinal": str(number), "licence": licence})


def test_replay_one_row_per_ordinal_encrypted_and_unranked(replay_dir):
    log = worklog.open_log(replay_dir, PASSWORD, {"eeg"})
    for i in (10, 2, 1, 4, 5, 6):
        event = trial(i, "surprise" if i % 2 else "error", p=.5 if i == 1 else .99, abstain=i == 2)
        log.record_replay(event, "ABSTAIN" if i <= 2 else "OFFER", 812.25)
    archive = replay_dir / "ghost-v1.enc"
    before = archive.read_bytes()
    assert b"internal benchmark" not in before and b"812.25" not in before
    reader = worklog.open_log(replay_dir, PASSWORD, {"eeg"}, read_only=True)
    assert all(e.provenance["marker_to_guard_ms"] == "812.25" for e in reader.vault.events())
    rows = reader.search("all")
    assert [m.time for m in rows] == [f"Trial {i}" for i in (1, 2, 4, 5, 6, 10)]
    assert all(not m.demo and m.rank == -1 and "812.25 ms" in m.scores for m in rows)
    assert rows[0].status == "ABSTAIN" and "abstain=False" in rows[0].scores
    assert rows[1].status == "ABSTAIN" and "abstain=True" in rows[1].scores
    assert "p=0.99" in rows[1].scores and rows[2].status == "OFFER"
    assert reader.search("error") == [rows[i] for i in (1, 2, 4, 5)]
    assert reader.search("Surprise") == [rows[0], rows[3]]
    assert all("internal benchmark" in m.title for m in reader.search("error"))
    assert all("CC BY 4.0" in m.title for m in reader.search("surprise"))
    assert not reader.search("important")
    with pytest.raises(PermissionError):
        reader.record_replay(trial(7), "OFFER", 12.)
    with pytest.raises(PermissionError):
        reader.delete_all()
    with pytest.raises(PermissionError):
        reader.vault.save(trial(7))
    with pytest.raises(PermissionError):
        reader.vault.delete_all()
    with pytest.raises(PermissionError):
        log.demo()
    with pytest.raises(PermissionError):
        log.record("ai_action", 0., [])
    writer = worklog.open_log(replay_dir, PASSWORD, {"eeg"})
    with pytest.raises(ValueError, match="duplicate"):
        writer.record_replay(trial(2, "surprise"), "OFFER", 10.)
    assert archive.read_bytes() == before


def test_invalid_replay_events_never_saved(replay_dir):
    log = worklog.open_log(replay_dir, PASSWORD, {"eeg"})
    good = trial()
    for event in (
        replace(good, sources=("synthetic",)), replace(good, sources=("eeg", "face")),
        replace(good, state="attention"), replace(good, state="surprise"),
        replace(good, provenance={}), replace(good, provenance={"ordinal": "1"}),
        *(trial(x) for x in ("0", "-1", "01", "1.0", " 1", "１")),
    ):
        with pytest.raises(ValueError):
            log.record_replay(event, "OFFER", 1.)
    for value in (-1., float("nan"), float("inf"), True, "2"):
        with pytest.raises(ValueError):
            log.record_replay(good, "OFFER", value)
    for event, decision in ((trial(abstain=True), "OFFER"), (trial(p=.5), "OFFER"),
                            (good, "ABSTAIN"), (good, "COMMIT")):
        with pytest.raises(ValueError):
            log.record_replay(event, decision, 1.)
    assert not list(log.vault.events())


def test_replay_path_and_consent_checks_before_creation(replay_dir, tmp_path):
    for folder in (replay_dir.parent, replay_dir / "missing", tmp_path, replay_dir / ".." / "..",
                   Path("//host/share/run"), Path("https://example.invalid/run")):
        with pytest.raises(ValueError):
            worklog.open_log(folder, PASSWORD, {"eeg"})
    for enabled in ({"synthetic"}, {"eeg", "face"}, {"eeg", "synthetic"}, set()):
        with pytest.raises(PermissionError):
            worklog.open_log(replay_dir, PASSWORD, enabled)
    with pytest.raises(ValueError):
        worklog.open_log(replay_dir, PASSWORD, {"eeg"}, read_only=True)
    assert not list(replay_dir.iterdir())
    assert not (tmp_path / "ghost-v1.enc").exists()
    stub = worklog.open_log(tmp_path / "private", PASSWORD, {"synthetic"})
    with pytest.raises(PermissionError):
        stub.record_replay(trial(), "OFFER", 1.)


def test_replay_refuses_non_eeg_archive(replay_dir):
    vault = worklog.Vault(replay_dir, PASSWORD, worklog.Consent({"synthetic"}))
    vault.save(replace(trial(), sources=("synthetic",)))
    with pytest.raises(ValueError, match="mixed"):
        worklog.open_log(replay_dir, PASSWORD, {"eeg"})


def test_replay_refuses_link_to_another_archive(replay_dir, tmp_path):
    external = tmp_path / "generated.enc"
    external.touch()
    (replay_dir / "ghost-v1.enc").hardlink_to(external)
    with pytest.raises(ValueError, match="regular vault"):
        worklog.open_log(replay_dir, PASSWORD, {"eeg"}, read_only=True)
    assert external.stat().st_size == 0


def test_replay_revalidates_stored_decision(replay_dir):
    vault = worklog.Vault(replay_dir, PASSWORD, worklog.Consent({"eeg"}))
    event = trial(abstain=True)
    info = dict(event.provenance, decision="OFFER", marker_to_guard_ms="800")
    vault.save(replace(event, provenance=info))
    reader = worklog.open_log(replay_dir, PASSWORD, {"eeg"}, read_only=True)
    with pytest.raises(ValueError, match="guard"):
        reader.search("all")


def test_replay_desktop_route_and_headless_search(replay_dir, monkeypatch, capsys):
    args = [str(APP / "app.py"), "--replay-folder", str(replay_dir)]
    monkeypatch.setattr(sys, "argv", args)
    monkeypatch.setattr(worklog, "getpass", lambda: pytest.fail("unexpected password prompt"))
    with pytest.raises(SystemExit):
        worklog.cli()
    assert not list(replay_dir.iterdir())
    writer = worklog.open_log(replay_dir, PASSWORD, {"eeg"})
    writer.record_replay(trial(abstain=True), "ABSTAIN", 850.)
    assert worklog.cli() == replay_dir.resolve()
    for extra in (["--query", "error"], ["--demo"], ["--folder", str(replay_dir)],
                  ["--query", "all", "--enable", "synthetic"]):
        monkeypatch.setattr(sys, "argv", args + extra)
        with pytest.raises(SystemExit):
            worklog.cli()
    monkeypatch.setattr(sys, "argv", args + ["--query", "error", "--enable", "eeg"])
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setitem(sys.modules, "tkinter", None)
    monkeypatch.setattr(worklog, "getpass", lambda: PASSWORD)
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(args[0], run_name="__main__")
    assert exit_info.value.code is None
    output = capsys.readouterr().out
    assert "internal benchmark" in output and "ABSTAIN" in output and "850 ms" in output
    assert PASSWORD not in output and "generated" not in output and "Constant detector" not in output


def test_replay_write_time_receipt(replay_dir):
    log = worklog.open_log(replay_dir, PASSWORD, {"eeg"})
    log.record_replay(trial(abstain=True), "ABSTAIN", 801.25)
    log.vault.save_delays("internal benchmark", 0, [802.3])
    reader = worklog.open_log(replay_dir, PASSWORD, {"eeg"}, read_only=True)
    row, = reader.search("error")
    assert "marker to log=802.300 ms" in row.scores
    assert "internal benchmark" in row.title and row.status == "ABSTAIN"
    with pytest.raises(PermissionError):
        reader.vault.save_delays("internal benchmark", 0, [802.3])
