"""Managed feedback files, using only generated decisions and disposable keys."""

import json
import os
import sqlite3
import time
from contextlib import closing

import pytest

from fidetype.typing_ui import feedback
from fidetype.typing_ui.__main__ import main as ui
from fidetype.typing_ui.feedback_store import KEY_ENV
from fidetype.typing_ui.session import TypingSession


def decision(seq):
    return {"type": "trust_decision", "action": "COMMIT", "is_final": True, "complete": True,
            "shown": ["synthetic orange square"], "session": "fixture", "seq": seq, "utterance": seq}


def make_key(path):
    fernet = pytest.importorskip("cryptography.fernet").Fernet
    path.write_bytes(fernet.generate_key())
    return path


def test_capture_reopen_export_and_key_checks(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv(KEY_ENV, raising=False)
    store = tmp_path / "capture.ftfeedback"
    key = make_key(tmp_path / "disposable.key")
    source = tmp_path / "synthetic.jsonl"
    source.write_text(json.dumps(decision(1)) + "\n", encoding="utf-8")
    assert ui(["--no-browser", "--port", "0", "--duration", ".4", "--decisions", str(source),
               "--save-feedback", str(store), "--feedback-key-file", str(key),
               "--feedback-retain-days", "3"]) == 0
    assert len(list(feedback.read_records(store, key_file=key))) == 1
    monkeypatch.setenv(KEY_ENV, str(key))
    with closing(feedback.FeedbackWriter(store)) as writer:
        page = TypingSession(feedback=writer)
        entry = page.add_decision(decision(2))
        page.act("correct", entry.id, text="synthetic green triangle")
    disk = store.read_bytes()
    assert b"orange square" not in disk and b"green triangle" not in disk
    assert key.read_bytes() not in disk
    output = tmp_path / "labels.jsonl"
    assert feedback.main(["export", str(store), "--out", str(output)]) == 0
    assert "synthetic green triangle" in output.read_text(encoding="utf-8")
    assert feedback.main(["summary", str(store)]) == 0
    assert json.loads(capsys.readouterr().out)
    monkeypatch.delenv(KEY_ENV)
    for args in ([], ["--key-file", str(make_key(tmp_path / "other.key"))]):
        assert feedback.main(["export", str(store), "--out", str(output), *args]) == 2
    assert "synthetic green triangle" in output.read_text(encoding="utf-8")
    assert feedback.main(["export", str(store), "--key-file", str(key), "--out", str(key)]) == 2
    assert len(list(feedback.read_records(store, key_file=key))) == 3


def test_retention_boundary_late_actions_and_reopen(tmp_path, monkeypatch):
    store = tmp_path / "expiry.ftfeedback"
    now = 1700000000.
    monkeypatch.setattr(time, "time", lambda: now)
    with closing(feedback.FeedbackWriter(store, retention_days=2)) as first:
        page = TypingSession(feedback=first)
        old = page.add_decision(decision(1))
        page.act("correct", old.id, text="first synthetic correction")
        now += 43200
        with closing(feedback.FeedbackWriter(store, retention_days=1)) as second:
            TypingSession(feedback=second).add_decision(decision(2))
        now += 43200
        assert len(list(feedback.read_records(store))) == 3
        now += 1
        assert [r["decision"]["seq"] for r in feedback.read_records(store)] == [2]
        page.act("correct", old.id, text="late synthetic correction")
        assert first.written == 2
        with closing(sqlite3.connect(store)) as db:
            assert db.execute("SELECT count(*) FROM records").fetchone() == (1,)
    now += 86400
    assert list(feedback.read_records(store)) == []


def test_failed_managed_append_rolls_back_and_can_retry(tmp_path):
    store = tmp_path / "retry.ftfeedback"
    with closing(feedback.FeedbackWriter(store, retention_days=1)) as writer:
        page = TypingSession(feedback=writer)
        entry = page.add_decision(decision(1))
        with closing(sqlite3.connect(store)) as db:
            db.execute("CREATE TRIGGER pause BEFORE INSERT ON records BEGIN SELECT RAISE(ABORT, 'fixture'); END")
            page.act("correct", entry.id, text="fixture revision")
            assert writer.written == 1
            db.execute("DROP TRIGGER pause")
        page.act("correct", entry.id, text="fixture retry")
        latest, = feedback.current_records(feedback.read_records(store))
        assert writer.written == 2 and latest["final_text"] == "fixture retry"


def test_legacy_and_wrong_modes_preserve_input(tmp_path):
    plain = tmp_path / "old.jsonl"
    with closing(feedback.FeedbackWriter(plain)) as writer:
        TypingSession(feedback=writer).add_decision(decision(1))
    original = plain.read_bytes()
    with pytest.raises(ValueError, match="ftfeedback"):
        feedback.FeedbackWriter(plain, retention_days=2)
    assert plain.read_bytes() == original
    assert len(list(feedback.read_records(plain))) == 1
    store = tmp_path / "renamed.ftfeedback"
    with pytest.raises(ValueError):
        feedback.FeedbackWriter(store, retention_days=0)
    assert not store.exists()
    plain.rename(store)
    with pytest.raises(sqlite3.DatabaseError):
        feedback.FeedbackWriter(store, retention_days=2)
    assert store.read_bytes() == original
    assert ui(["--feedback-retain-days", "7", "--no-browser"]) == 2


def test_corrupt_ciphertext_refuses_partial_export(tmp_path, capsys):
    store = tmp_path / "damaged.ftfeedback"
    key = make_key(tmp_path / "disposable.key")
    with closing(feedback.FeedbackWriter(store, key_file=key)) as writer:
        page = TypingSession(feedback=writer)
        page.add_decision(decision(1))
        page.add_decision(decision(2))
    with closing(sqlite3.connect(store)) as db, db:
        db.execute("UPDATE records SET body=? WHERE rowid=2", (b"damaged fixture",))
    output = tmp_path / "export.jsonl"
    assert feedback.main(["export", str(store), "--key-file", str(key), "--audit", "--out", str(output)]) == 2
    assert not output.exists()
    streams = capsys.readouterr()
    assert streams.out == "" and "authenticate" in streams.err


def test_live_outputs_preserve_store_and_effective_key(tmp_path, monkeypatch):
    store = tmp_path / "generated.ftfeedback"
    key = make_key(tmp_path / "stream.decisions.jsonl")
    with closing(feedback.FeedbackWriter(store, key_file=key)) as writer:
        TypingSession(feedback=writer).add_decision(decision(1))
    original = store.read_bytes(), key.read_bytes()
    alias = tmp_path / "alias.jsonl"
    os.link(store, alias)
    stream = tmp_path / "stream.jsonl"
    monkeypatch.setenv(KEY_ENV, str(key))
    start = ["--no-browser", "--port", "0", "--duration", ".1", "--save-feedback", str(store)]
    for options in (["--out", str(alias)], ["--out", str(key)], ["--out", str(stream)],
                    ["--out", str(stream), "--decisions-out", str(store)]):
        assert ui(start + ["--live", "--source", "synthetic", *options]) == 2
        assert (store.read_bytes(), key.read_bytes()) == original and not stream.exists()
    # Explicit key and a not-yet-created destination that aliases the future store.
    new = tmp_path / "new.ftfeedback"
    assert ui(["--no-browser", "--save-feedback", str(new), "--feedback-key-file", str(key),
               "--live", "--source", "synthetic", "--out", str(new)]) == 2
    assert not new.exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX mode bits")
def test_reopening_readable_retention_store_warns(tmp_path):
    path = tmp_path / "readable.ftfeedback"
    with closing(feedback.FeedbackWriter(path, retention_days=1)) as writer:
        TypingSession(feedback=writer).add_decision(decision(1))
    path.chmod(0o644)
    with closing(feedback.FeedbackWriter(path)) as writer:
        assert any("chmod 600" in msg for msg in writer.warnings)
