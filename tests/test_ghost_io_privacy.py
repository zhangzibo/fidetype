from dataclasses import replace
import socket

import pytest

pytest.importorskip("cryptography")
from cryptography.exceptions import InvalidTag

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.privacy import Consent, NOTICE, Vault

PW = "temporary generated example"
EVENT = StateEvent("attention", .8, False, "cal", ("gaze", "face"), 1, 2, 3, "demo", "0")


def test_disabled_and_per_signal(tmp_path):
    with pytest.raises(ValueError):
        Consent({"eeg": False})
    with pytest.raises(ValueError):
        Consent({"eeg"}, {"eeg": False})
    assert not Consent().signals
    allowed = {"gaze"}
    vault = Vault(tmp_path, PW, Consent(allowed))
    allowed.add("face")
    with pytest.raises(PermissionError):
        vault.save(EVENT)
    vault.save(replace(EVENT, sources=("gaze",)))
    assert list(Vault(tmp_path, PW).events()) == []


def test_local_only_no_telemetry(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("network access")
    monkeypatch.setattr(socket, "socket", fail)
    monkeypatch.setattr(socket, "getaddrinfo", fail)
    with pytest.raises(ValueError):
        Vault("//host/share", PW)
    vault = Vault(tmp_path, PW, Consent(EVENT.sources))
    vault.save(EVENT)
    assert list(vault.events()) == [EVENT]


def test_derived_only_and_delete(tmp_path):
    vault = Vault(tmp_path, PW, Consent({"eeg", *EVENT.sources}))
    vault.save(EVENT)
    with pytest.raises(PermissionError):
        vault.save_raw("eeg", [1.0])
    assert list(vault.raw_channels()) == []
    with pytest.raises(ValueError):
        Consent({"face"}, {"face"})
    vault = Vault(tmp_path, PW, Consent({"eeg"}, {"eeg"}))
    vault.save_raw("eeg", [1.25])
    assert list(vault.raw_channels()) == [("eeg", [1.25])]
    vault.delete_all()
    assert not list(tmp_path.iterdir())
    other = Vault(tmp_path, PW)
    with pytest.raises(ValueError, match="replaced"):
        vault.delete_all()
    other.delete_all()


def test_authenticated_encryption(tmp_path):
    vault = Vault(tmp_path, PW, Consent(EVENT.sources))
    vault.save(EVENT)
    file, = tmp_path.iterdir()
    assert b"attention" not in file.read_bytes()
    with pytest.raises(InvalidTag):
        Vault(tmp_path, PW + "x")
    data = bytearray(file.read_bytes())
    data[-10] = 65 if data[-10] != 65 else 66
    file.write_bytes(data)
    with pytest.raises(InvalidTag):
        list(vault.events())


def test_no_emotion_and_notice():
    assert NOTICE == "not for workplace or school emotion monitoring"
    with pytest.raises(ValueError):
        replace(EVENT, state="emotion")
