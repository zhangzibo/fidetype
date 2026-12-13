"""Check the private installer action with generated weights and an in-memory dialog."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "tools" / "installer"
spec = importlib.util.spec_from_file_location("check_local_model", INSTALLER / "check_local_model.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


@pytest.fixture(scope="module")
def generated_guard():
    from fidetype import trust

    keys = ("a", "b", "c")
    texts = [keys[i % len(keys)] for i in range(60)]
    candidates = [[(key, 0.0 if key == text else -2.0) for key in keys] for text in texts]
    nulls = [[(key, 0.0) for key in keys] for _ in range(20)]
    return trust.calibrate(candidates, texts, null_inputs=nulls, null_trials=len(nulls),
                           decoder_name="generated-keys", modality="emg")


@pytest.fixture
def installation(tmp_path, monkeypatch, generated_guard):
    from fidetype.pretrained import manifest, make_toy_manifest

    app = tmp_path.resolve() / "Local install"
    folder = app / "models" / checker.MODEL
    toy = make_toy_manifest(folder, name=checker.MODEL, runtime="key-lda", n_in=2)
    doc = json.loads(toy.read_text(encoding="utf-8"))
    # Only the package registry supplies the trusted hashes.
    registry = tmp_path / "package-manifests"
    registry.mkdir()
    toy.unlink()
    guard = folder / f"{checker.MODEL}.guard.json"
    generated_guard.save(guard)
    doc["files"].append(dict(name=guard.name, role="guard", url=None, size=guard.stat().st_size,
                             sha256=hashlib.sha256(guard.read_bytes()).hexdigest()))
    doc["trust"] = dict(config="file:" + guard.name, config_id=generated_guard.config_id)
    (registry / toy.name).write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(manifest, "manifest_dir", lambda: registry)
    return app


@pytest.mark.parametrize("damage", [None, "model.json", "weights.json", "guard.json", "missing"])
def test_local_check(installation, damage, monkeypatch, capsys):
    app = installation
    folder = app / "models" / checker.MODEL
    if damage == "missing":
        # A copy in the user's cache must never fill a missing installed slot.
        cache = app.parent / "cache"
        (cache / checker.MODEL).mkdir(parents=True)
        guard = folder / f"{checker.MODEL}.guard.json"
        guard.rename(cache / checker.MODEL / guard.name)
        monkeypatch.setenv("FIDETYPE_PRETRAINED_DIR", str(cache))
    elif damage:
        path = folder / f"{checker.MODEL}.{damage}"
        data = path.read_bytes()
        path.write_bytes(b"!" + data[1:])  # same size, wrong digest
    shown = []
    assert checker.main(app, lambda ok, message: shown.append((ok, message))) == int(bool(damage))
    (ok, message), = shown
    assert ok == (damage is None)
    assert "one typist" in message and "Nokia" in message and "Keep the guard enabled" in message
    assert str(app) not in message
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("role", ["card", "guard"])
def test_check_loads_verified_files(installation, role):
    # Make the fixture digest valid for malformed JSON. Hash verification alone
    # would pass, but loading either the real model or the real guard must fail.
    from fidetype.pretrained.manifest import manifest_dir

    trusted = manifest_dir() / f"{checker.MODEL}.json"
    doc = json.loads(trusted.read_text(encoding="utf-8"))
    entry, = [f for f in doc["files"] if f["role"] == role]
    data = b"{"
    (installation / "models" / checker.MODEL / entry["name"]).write_bytes(data)
    entry.update(size=len(data), sha256=hashlib.sha256(data).hexdigest())
    trusted.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError):
        checker.check(installation)


def test_shortcut_and_guide_require_private_component():
    script = (INSTALLER / "fidetype.iss").read_text(encoding="utf-8-sig")
    for label in ('Source: "check_local_model.py"', 'Source: "local-model.md"',
                  'Name: "{group}\\Fidetype local model check"'):
        before, rest = script.split(label)
        directives = [s for s in before.splitlines() if s.startswith("#")]
        assert directives[-1] in ("#ifdef PrivateModelDir", "#if defined(PrivateModelDir)")
        line = rest.splitlines()[0]
        assert "Components: ktsemg" in line
        if label.startswith("Name:"):
            assert '{app}\\runtime\\pythonw.exe' in line
            assert '-I -B ""{app}\\check_local_model.py""' in line
