"""Privacy checks with generated values, fresh processes and temporary homes."""

import base64
import json
import os
from pathlib import Path
import runpy
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock

import pytest

PASSWORD = "generated vault test phrase"
SAMPLES = [123456.789123, -987654.321987]
LABEL = "generated-event-96247"
ARCHIVE = "ghost-v1.enc"


def _event(*sources):
    from fidetype.ghost.contract import StateEvent

    return StateEvent("attention", .65, True, "generated", sources, 1, 2, 3,
                      "stub", "0", {"label": LABEL})


def _vault_cycle(home):
    from fidetype.ghost.io.privacy import Consent, Vault

    allowed = Consent({"eeg", "emg"}, {"emg"})
    event = _event("eeg", "emg")
    default = Vault(home, PASSWORD)
    with pytest.raises(PermissionError):
        default.save(event)
    with pytest.raises(PermissionError):
        default.save_raw("emg", SAMPLES)
    vault = Vault(home, PASSWORD, allowed)
    vault.save(event)
    vault.save_raw("emg", SAMPLES)
    reader = Vault(home, PASSWORD, allowed)
    assert list(reader.events()) == [event]
    assert list(reader.raw_channels()) == [("emg", SAMPLES)]
    reader.delete_all()
    assert not list(home.iterdir())


def _worklog_cycle(home):
    # Exercise the no-argument entry point without a display or a native Tk loop.
    class Variable:
        def __init__(self, master, value=None):
            self.value = value

        def get(self):
            return self.value

        def set(self, value):
            self.value = value

    tk = MagicMock(BooleanVar=Variable, StringVar=Variable)
    tk.ttk.Button.side_effect = lambda *a, command, **kw: MagicMock(invoke=command)
    sys.modules["tkinter"] = tk
    app_path = Path(__file__).resolve().parents[1] / "apps/ghost-worklog/app.py"
    sys.argv = [str(app_path)]
    runpy.run_path(str(app_path), run_name="__main__")
    root = tk.Tk.return_value
    root.mainloop.assert_called_once_with()
    root.after.assert_not_called()
    # Retrieve the actual app registered for window close.
    app = root.protocol.call_args.args[1].__self__
    assert app.log is app.listener is app.timer is None
    assert set(app.signals) == {"synthetic", "ai", "behaviour", "gaze", "face"}
    assert not any(var.get() for var in app.signals.values())
    assert not list(home.iterdir())

    app.signals["synthetic"].set(True)
    app.password.get.return_value = PASSWORD
    app.access.invoke()
    app.demo.invoke()
    assert app.log.search("all")
    assert app.listener is None
    folder = home / ".fidetype-worklog"
    assert list(folder.iterdir()) == [folder / ARCHIVE]
    events = list(app.log.vault.events())
    assert len(events) == 21
    for event in events:
        assert event.sources == ("synthetic",)
        assert set(event.provenance) == {"moment", "local", "title", "kind", "mode"}
    # Count every record on disk, including any the consent filter would hide.
    assert len((folder / ARCHIVE).read_bytes()[16:].splitlines()) == 1 + len(events)
    app.delete.invoke()
    assert app.log is None and not any(var.get() for var in app.signals.values())
    assert list(home.rglob("*")) == [folder]


def _offline_probe(mode, home):
    # An audit hook is process-wide and permanent. Install only in this child,
    # before importing Fidetype, and retain even attempts caught by the app.
    attempts = []

    def audit(name, args):
        if name.startswith("socket.") or name in {"subprocess.Popen", "os.system"}:
            attempts.append(name)
            raise AssertionError(name)
        if name == "import" and args[0] in {"pylsl", "cv2", "mediapipe", "brainflow"}:
            attempts.append(args[0])
            raise AssertionError(args[0])

    sys.addaudithook(audit)
    with pytest.raises(AssertionError, match="socket.__new__"):
        socket.socket()
    # Synthetic audit events exercise both address classes without opening sockets.
    for address in ("127.0.0.1", "::1", "192.0.2.1"):
        with pytest.raises(AssertionError, match="socket.connect"):
            sys.audit("socket.connect", None, (address, 1234))
    assert attempts == ["socket.__new__"] + ["socket.connect"] * 3
    attempts.clear()
    assert Path.home().resolve() == home.resolve()
    {"vault": _vault_cycle, "worklog": _worklog_cycle}[mode](home)
    assert not attempts, attempts


@pytest.mark.parametrize("mode", ["vault", "worklog"])
def test_no_network_from_import_through_delete(tmp_path, mode):
    env = dict(os.environ, TEMP=str(tmp_path), TMP=str(tmp_path), TMPDIR=str(tmp_path))
    result = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), mode],
                            env=env, cwd=tmp_path, timeout=60, check=True, stdout=subprocess.PIPE)
    assert result.stdout.strip() == b"offline checks completed"


@pytest.mark.parametrize("signal,other", [("eeg", "emg"), ("emg", "eeg")])
def test_raw_opt_in_is_separate_and_revocable(tmp_path, signal, other):
    from fidetype.ghost.io.privacy import Consent, Vault

    both = {signal, other}
    event = _event(signal, other)
    path = tmp_path / ARCHIVE
    vault = Vault(tmp_path, PASSWORD, Consent(both))
    vault.save(event)
    derived = path.read_bytes()
    for channel in both:
        with pytest.raises(PermissionError):
            vault.save_raw(channel, SAMPLES)
    assert path.read_bytes() == derived

    enabled = Vault(tmp_path, PASSWORD, Consent(both, {signal}))
    assert list(enabled.events()) == [event] and not list(enabled.raw_channels())
    with pytest.raises(PermissionError):
        enabled.save_raw(other, SAMPLES)
    enabled.save_raw(signal, SAMPLES)
    saved = path.read_bytes()
    # Signal permission alone still permits only the derived event.
    assert list(vault.events()) == [event] and not list(vault.raw_channels())
    swapped = Vault(tmp_path, PASSWORD, Consent(both, {other}))
    assert list(swapped.events()) == [event] and not list(swapped.raw_channels())
    reduced = Vault(tmp_path, PASSWORD, Consent({other}, {other}))
    assert not list(reduced.events()) and not list(reduced.raw_channels())
    with pytest.raises(PermissionError):
        reduced.save(event)
    with pytest.raises(PermissionError):
        reduced.save_raw(signal, SAMPLES)
    assert path.read_bytes() == saved
    restored = Vault(tmp_path, PASSWORD, Consent(both, both))
    assert list(restored.events()) == [event]
    assert list(restored.raw_channels()) == [(signal, SAMPLES)]


def test_only_enabled_eeg_and_emg_can_opt_in(tmp_path):
    from fidetype.ghost.contract import SOURCE_KINDS
    from fidetype.ghost.io.privacy import Consent, Vault

    vault = Vault(tmp_path, PASSWORD)
    empty = (tmp_path / ARCHIVE).read_bytes()
    for source in SOURCE_KINDS:
        with pytest.raises(PermissionError):
            vault.save(_event(source))
        with pytest.raises(PermissionError):
            vault.save_raw(source, SAMPLES)
        with pytest.raises(ValueError):
            Consent(set(), {source})
        if source not in {"eeg", "emg"}:
            with pytest.raises(ValueError):
                Consent({source}, {source})
    assert (tmp_path / ARCHIVE).read_bytes() == empty


def test_delete_all_removes_hidden_records_and_preserves_neighbor(tmp_path):
    from fidetype.ghost.io.privacy import Consent, Vault

    folder = tmp_path / "private"
    neighbor = tmp_path / "unrelated.txt"
    neighbor.write_bytes(b"keep")
    vault = Vault(folder, PASSWORD, Consent({"eeg", "emg"}, {"eeg", "emg"}))
    for source in ("eeg", "emg"):
        vault.save(_event(source))
        vault.save_raw(source, SAMPLES)
    assert len(list(vault.events())) == len(list(vault.raw_channels())) == 2
    locked = Vault(folder, PASSWORD)
    assert not list(locked.events()) and not list(locked.raw_channels())
    locked.delete_all()
    assert set(tmp_path.rglob("*")) == {folder, neighbor}
    assert neighbor.read_bytes() == b"keep"


def test_encrypted_file_contains_only_authenticated_records(tmp_path):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    from fidetype.ghost.io.privacy import Consent, Vault

    event = _event("eeg")
    vault = Vault(tmp_path, PASSWORD, Consent({"eeg"}, {"eeg"}))
    for _ in range(2):
        vault.save(event)
        vault.save_raw("eeg", SAMPLES)
    path = tmp_path / ARCHIVE
    assert list(tmp_path.rglob("*")) == [path]
    blob = path.read_bytes()
    salt = blob[:16]
    # Verify the on-disk format independently of the vault's own read path.
    key = Scrypt(salt=salt, length=32, n=2**16, r=8, p=1).derive(PASSWORD.encode())
    cipher = AESGCM(key)
    records = [base64.b64decode(line, validate=True) for line in blob[16:].splitlines()]
    assert len(records) == len({r[:12] for r in records}) == 5
    for marker in (key, PASSWORD.encode(), LABEL.encode(), str(SAMPLES[0]).encode()):
        assert marker not in blob and all(marker not in r for r in records)
    header, *body = records
    assert cipher.decrypt(header[:12], header[12:], b"ghost-local-v1header") == b"ghost-local-v1"
    plain = [cipher.decrypt(r[:12], r[12:], b"ghost-local-v1record") for r in body]
    assert [r[:1] for r in plain] == [b"E", b"R"] * 2
    assert [json.loads(r[1:]) for r in plain] == [event.to_dict(), ["eeg", SAMPLES]] * 2


def test_modified_raw_record_is_rejected(tmp_path):
    from cryptography.exceptions import InvalidTag
    from fidetype.ghost.io.privacy import Consent, Vault

    allowed = Consent({"emg"}, {"emg"})
    Vault(tmp_path, PASSWORD, allowed).save_raw("emg", SAMPLES)
    path = tmp_path / ARCHIVE
    blob = path.read_bytes()
    header, raw = blob[16:].splitlines()
    record = bytearray(base64.b64decode(raw, validate=True))
    record[-1] ^= 1
    path.write_bytes(blob[:16] + header + b"\n" + base64.b64encode(record) + b"\n")
    reader = Vault(tmp_path, PASSWORD, allowed)
    with pytest.raises(InvalidTag):
        list(reader.raw_channels())


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        os.environ["HOME"] = os.environ["USERPROFILE"] = temporary
        os.environ["FIDETYPE_BCI_DATA"] = str(Path(temporary) / "unused")
        _offline_probe(sys.argv[1], Path(temporary))
    print("offline checks completed")
