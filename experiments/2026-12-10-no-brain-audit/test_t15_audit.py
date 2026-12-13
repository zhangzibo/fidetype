"""Generated HDF5 groups, decoder weights and LM resources only."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
import weakref

import h5py
import numpy as np
import pytest

from fidetype.lm import CharNgramLM
from fidetype.pretrained.toy import make_toy_manifest

spec = importlib.util.spec_from_file_location("t15_audit", Path(__file__).with_name("t15_audit.py"))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_generated_t15_entry(tmp_path, monkeypatch, capsys):
    sessions = ["day-a", "day-b"]
    split = {"dataset": "generated", "id_sessions": [], "trials": [], "n_real": 2}
    for i, session in enumerate(sessions):
        folder = tmp_path / session
        folder.mkdir()
        ref = ["red", "blue"][i]
        with h5py.File(folder / "data_val.hdf5", "w") as f:
            for j in range(4):
                g = f.create_group(str(j))
                if j == 3:  # even and excluded groups lack any readable features
                    g["input_features"] = np.random.default_rng(i).normal(size=(18 + i, 8))
                    g.attrs["sentence_label"] = ref.upper()
        split["id_sessions"].append({"session": session, "n_val_eval": 2, "excluded": [0]})
        split["trials"].append({"h": audit.trial_hash("generated", f"{session}|val|1"),
                                "text_sha256": hashlib.sha256(ref.encode()).hexdigest()[:16]})

    split_path = tmp_path / "split.json"
    split_path.write_text(json.dumps(split))
    monkeypatch.setattr(audit, "SPLIT", split_path)
    model_dir = tmp_path / "model"
    path = make_toy_manifest(model_dir, sessions=sessions, n_in=8, hidden=4, layers=1)
    manifest = json.loads(path.read_text())
    resources = {"lexicon": "words.dict", "word_counts": "counts.json", "char_lm": "lm.npz"}
    (model_dir / "words.dict").write_text("red R EH D\nblue B L UW\n")
    (model_dir / "counts.json").write_text('{"red":10,"blue":10}')
    CharNgramLM(order=3).train(["red blue", "blue red"]).save(model_dir / "lm.npz")
    settings = audit.pretrained.load_manifest("t15-m4-13").trust["decoder_settings"]
    manifest["trust"] = {"decode": "phoneme-words-v1", "text_files": resources, "decoder_settings": settings}
    for name in resources.values():
        data = (model_dir / name).read_bytes()
        manifest["files"].append({"name": name, "role": "text", "size": len(data),
                                  "sha256": hashlib.sha256(data).hexdigest(), "url": None})
    path.write_text(json.dumps(manifest))
    load = audit.pretrained.load
    calls = []
    interrupt_at = None

    def load_generated(name, *, cache_dir):
        assert name == "t15-m4-13" and cache_dir == model_dir
        model = load(str(path), weights=model_dir)
        decode_array = model.decode_array

        def observe(signal, *, session):
            if len(calls) == interrupt_at:
                raise InterruptedError("generated interruption")
            calls.append((session, signal.copy()))
            return decode_array(signal, session=session)

        monkeypatch.setattr(model, "decode_array", observe)
        return model

    monkeypatch.setattr(audit.pretrained, "load", load_generated)
    args = ["--sessions-root", str(tmp_path), "--cache-dir", str(model_dir)]
    assert audit.main(args) == 0
    eager_json = capsys.readouterr().out
    eager_calls = calls.copy()
    calls.clear()
    assert audit.main([*args, "--bounded-memory"]) == 0
    assert capsys.readouterr().out == eager_json
    for (ctx, x), (expected_ctx, expected_x) in zip(calls, eager_calls, strict=True):
        assert (ctx, x.dtype, x.shape, x.tobytes()) == (
            expected_ctx, expected_x.dtype, expected_x.shape, expected_x.tobytes())
    report = json.loads(eager_json)
    assert report["n_items"] == 2 and report["split"] == "generated"
    assert set(report["per_condition"]) == {"real", "zeroed", "phase", "shuffled", "contextswap", "noise", "lengthswap"}
    assert "value" in report["lm_share"]
    assert "output_length_null" in report
    assert report["weights_sha256"] == manifest["files"][0]["sha256"]
    assert len(calls) == 2 * len(report["conditions"])
    private = tmp_path / "derived/2026-12-10-no-brain-audit/decodes.sqlite"
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    resume_args = [*args, "--bounded-memory", "--checkpoint", str(private)]
    calls.clear()
    interrupt_at = 5
    with pytest.raises(InterruptedError):
        audit.main(resume_args)
    assert capsys.readouterr().out == ""
    with audit.closing(audit.sqlite3.connect(private)) as db:
        assert db.execute("SELECT count(*) FROM decodes").fetchone() == (5,)
    interrupt_at = None
    assert audit.main(resume_args) == 0
    assert capsys.readouterr().out == eager_json
    for (ctx, x), (expected_ctx, expected_x) in zip(calls, eager_calls, strict=True):
        assert ctx == expected_ctx and x.tobytes() == expected_x.tobytes()
    by_condition = {c: calls[2*j:2*j+2] for j, c in enumerate(report["conditions"])}
    for i, (session, real) in enumerate(by_condition["real"]):
        assert session == sessions[i] and real.shape == (18 + i, 8)
        assert not by_condition["zeroed"][i][1].any()
        for c in ("noise", "phase"):
            ctx, changed = by_condition[c][i]
            assert ctx == session and changed.shape == real.shape and not np.array_equal(changed, real)
        other_session, other = by_condition["real"][1-i]
        assert by_condition["shuffled"][i][0] == by_condition["contextswap"][i][0] == other_session
        np.testing.assert_array_equal(by_condition["shuffled"][i][1], other)
        np.testing.assert_array_equal(by_condition["contextswap"][i][1], real)
    calls.clear()
    assert audit.main([*args, "--checkpoint", str(private)]) == 0
    assert not calls and capsys.readouterr().out == eager_json
    with monkeypatch.context() as change:
        change.setattr(audit.no_brain, "CONDITIONS", audit.no_brain.CONDITIONS[::-1])
        with pytest.raises(ValueError, match="checkpoint identity mismatch"):
            audit.main(resume_args)
    # A valid replacement readout configuration can load, but cannot reuse these decodes.
    manifest["trust"]["decoder_settings"]["fallback_min_count"] += 1
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="checkpoint identity mismatch"):
        audit.main(resume_args)
    manifest["trust"]["decoder_settings"]["fallback_min_count"] -= 1
    path.write_text(json.dumps(manifest))
    with h5py.File(tmp_path / sessions[0] / "data_val.hdf5", "r+") as f:
        f["3/input_features"][0, 0] += 1
    with pytest.raises(ValueError, match="checkpoint identity mismatch"):
        audit.main(resume_args)
    assert not calls and capsys.readouterr().out == ""
    split["trials"][0]["text_sha256"] = "0" * 16
    with pytest.raises(ValueError, match="frozen split"):
        audit.read_split(tmp_path, split)


def test_checkpoint_stays_in_private_derived_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    for target in (tmp_path / "other.sqlite", Path(__file__).with_name("private.sqlite")):
        with pytest.raises(ValueError, match="private local file"):
            audit._checkpoint_path(target)


@pytest.mark.parametrize("suffix", ["", "-journal", "-wal", "-shm"])
@pytest.mark.parametrize("kind", ["hardlink", "symlink", "dangling"])
def test_checkpoint_rejects_link_before_connect(tmp_path, monkeypatch, suffix, kind):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    db = tmp_path / "derived/2026-12-10-no-brain-audit/state.sqlite"
    db.parent.mkdir(parents=True)
    if suffix:
        db.touch()
    outside = tmp_path / "sentinel"
    if kind != "dangling":
        outside.write_bytes(b"generated sentinel")
    entry = db.with_name(db.name + suffix)
    if kind == "hardlink":
        entry.hardlink_to(outside)
    else:
        try:
            entry.symlink_to(outside)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                pytest.skip("file symlink privilege unavailable")
            raise

    split = tmp_path / "split.json"
    split.write_text("{}")
    monkeypatch.setattr(audit, "SPLIT", split)
    monkeypatch.setattr(audit.pretrained, "load", lambda *a, **kw: SimpleNamespace(text_decoder=lambda: None))
    monkeypatch.setattr(audit, "read_split", lambda *a: ([], [], []))
    monkeypatch.setattr(audit.sqlite3, "connect", lambda *a: pytest.fail("opened unsafe checkpoint"))
    with pytest.raises(ValueError, match="singly linked|redirected"):
        audit.main(["--sessions-root", str(tmp_path), "--cache-dir", str(tmp_path), "--checkpoint", str(db)])
    if kind == "dangling":
        assert not outside.exists()
    else:
        assert outside.read_bytes() == b"generated sentinel"


@pytest.mark.parametrize("component", ["derived", "2026-12-10-no-brain-audit", "nested"])
def test_redirected_checkpoint_parent(tmp_path, monkeypatch, component):
    data = tmp_path / "data"
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(data))
    folder = data / "derived/2026-12-10-no-brain-audit/nested"
    entry = next(p for p in (folder, *folder.parents) if p.name == component)
    entry.parent.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(outside), str(entry))
    else:
        entry.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="redirected"):
        audit._checkpoint_path(folder / "db.sqlite")
    assert list(outside.iterdir()) == []


@pytest.mark.skipif(os.name != "nt", reason="Windows junctions")
@pytest.mark.parametrize("suffix", ["", "-journal", "-wal", "-shm"])
def test_checkpoint_rejects_junction_entry_below_data_root_junction(tmp_path, monkeypatch, suffix):
    import _winapi

    target = tmp_path / "volume"
    target.mkdir()
    data = tmp_path / "data"
    _winapi.CreateJunction(str(target), str(data))
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(data))
    db = data / "derived/2026-12-10-no-brain-audit/state.sqlite"
    assert audit._checkpoint_path(db) == db.resolve()
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "sentinel"
    sentinel.write_bytes(b"generated sentinel")
    _winapi.CreateJunction(str(outside), str(db.with_name(db.name + suffix)))
    with pytest.raises(ValueError, match="redirected"):
        audit._checkpoint_path(db)
    assert sentinel.read_bytes() == b"generated sentinel"


def test_public_roster_without_recordings():
    split = json.loads(audit.SPLIT.read_text())
    positions = audit.ids_from_rule(split)
    assert len(positions) == split["n_real"] == 701
    assert all(j % 2 == 1 for _, j in positions)
    assert [audit.trial_hash(split["dataset"], key) for key, _ in positions] == [t["h"] for t in split["trials"]]


def test_bounded_controls_release_previous_item():
    signals = [np.ones((n, 4), dtype=np.float32) for n in (7, 11, 5)]
    streams, _ = audit.no_brain.iter_conditions(signals, ["a", "b", "c"])
    for condition in ("zeroed", "noise", "phase", "lengthswap"):
        stream = iter(streams[condition])
        first = next(stream)
        ref = weakref.ref(first)
        del first
        next(stream)
        assert ref() is None
