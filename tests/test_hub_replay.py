"""Registered replay through the console entry point, with generated inputs only."""

import hashlib
import json
import pickle

import numpy as np
import pytest

from fidetype.adapters import b2t25
from fidetype.benchmark import tracks
from fidetype.benchmark.hub.replay import registered_streams
from fidetype.cli import main
from fidetype.conformance.io import load_stream


@pytest.mark.parametrize(("track", "vocab_type"), [
    ("b2t25-t15", "phoneme"), ("spanishbcbl-meg", "char"), ("toronto-semg", "key"),
])
def test_registered_replay(track, vocab_type, tmp_path, monkeypatch):
    spec = tracks.get_track(track)
    args = ["hub", "replay", spec.dataset, "--track", track, "--data", str(tmp_path)]
    decoder = tmp_path / "replay-inputs"
    decoder.mkdir()
    units = []
    trials = []
    for index in range(2):
        local_id = f"S01_s1_b1_{index}"
        presses = [f"private-{index}#0", f"private-{index}#1"]
        unit = tracks.LocalUnit(spec.scored_set, local_id, "S01", "private-payload", "test",
                                {"id": local_id, "index": index, "pkl": "generated", "presses": presses})
        units.append(unit)
        path = decoder / (tracks.id_hash(track, local_id) + ".npz")
        provenance = ({"decoder_name": "fixture", "decoder_version": "v7", "weights_sha256": "ab" * 32}
                      if index == 1 else {})
        if track == "spanishbcbl-meg":
            scores = b2t25.log_softmax(np.eye(2, 28, k=index))
            np.savez(path, unit_hash=path.stem, log_probs=scores, frame_period_s=0.04, **provenance)
        elif track == "toronto-semg":
            np.savez(path, log_probs=np.zeros((2, 27)), key_times=[0.1, 0.4], press_ids=presses, **provenance)
        else:
            trials.append(b2t25.CopyTaskTrial(index, 1, 125000, "", [], np.zeros((2, 41)), [], "", [], 0.4))
    split = tracks.make_split(track, list(reversed(units)))
    monkeypatch.setattr(tracks, "load_split", lambda slug: split)
    monkeypatch.setattr(tracks, "local_units", lambda *a, **kw: units)
    monkeypatch.setattr(b2t25, "load_copytask", lambda path: trials)
    streams = registered_streams(spec.dataset, track, tmp_path)
    assert [(s.meta["benchmark.track"], s.meta["benchmark.unit_hash"]) for s in streams] == [
        (track, e["h"]) for e in split["entries"]]
    for dest in ("first", "second"):
        out = tmp_path / dest
        assert main([*args, "--out", str(out)]) == 0
        assert len(list(out.iterdir())) == 2
        for entry in split["entries"]:
            path = out / (entry["h"] + ".jsonl")
            stream = load_stream(path).stream
            assert stream.vocab_type == vocab_type
            assert stream.meta["benchmark.track"] == track
            assert stream.meta["benchmark.unit_hash"] == entry["h"]
            assert "data.licence" in stream.meta
            if track != "b2t25-t15":
                supplied = entry["h"] == tracks.id_hash(track, units[1].id)
                assert stream.meta["decoder.name"] == ("fixture" if supplied else "unknown")
                assert stream.meta["decoder.version"] == ("v7" if supplied else "unknown")
                assert stream.meta.get("decoder.weights_sha256") == ("ab" * 32 if supplied else None)
                assert "decoder.causal" not in stream.meta
                assert "calibration.applied" not in stream.meta
                assert "spanishbcbl.checkpoint" not in stream.meta
                assert "spanishbcbl.model" not in stream.meta
                assert stream.source == track
            assert all(u.id not in path.read_text() for u in units)
            assert path.read_bytes() == (tmp_path / "first" / path.name).read_bytes()

    if track == "toronto-semg":
        # A bad second unit must not publish the first stream.
        np.savez(decoder / (split["entries"][1]["h"] + ".npz"), log_probs=np.zeros((2, 27)),
                 key_times=[0.1, 0.4], press_ids=["other", "order"])
        assert main([*args, "--out", str(tmp_path / "partial")]) == 1
        assert not (tmp_path / "partial").exists()
    if track == "spanishbcbl-meg":
        first, second = [decoder / (e["h"] + ".npz") for e in split["entries"]]
        second.write_bytes(first.read_bytes())
        assert main([*args, "--out", str(tmp_path / "swapped")]) == 1
        assert not (tmp_path / "swapped").exists()


@pytest.mark.parametrize("bad", ["truncated", "zero_bytes", "empty_npz", "npy", "complex_period",
                                 "vector_period", "complex_scores", "bad_digest"])
def test_bad_second_archive_reports_error_and_cleans_stage(tmp_path, monkeypatch, capsys, bad):
    track = "spanishbcbl-meg"
    spec = tracks.get_track(track)
    units = [tracks.LocalUnit(spec.scored_set, str(i), "S01", "generated", "test",
                              {"id": f"S01_s1_b1_{i}"}) for i in range(2)]
    split = tracks.make_split(track, units)
    monkeypatch.setattr(tracks, "load_split", lambda slug: split)
    monkeypatch.setattr(tracks, "local_units", lambda *a, **kw: units)
    cache = tmp_path / "replay-inputs"
    cache.mkdir()
    for entry in split["entries"]:
        path = cache / (entry["h"] + ".npz")
        fields = dict(unit_hash=path.stem, frame_period_s=0.1, log_probs=b2t25.log_softmax(np.eye(2, 28)))
        np.savez(path, **fields)
    if bad == "truncated":
        path.write_bytes(path.read_bytes()[:-12])
    elif bad == "zero_bytes":
        path.write_bytes(b"")
    elif bad == "empty_npz":
        np.savez(path)
    elif bad == "npy":
        with path.open("wb") as handle:
            np.save(handle, [1])
    else:
        fields.update({"complex_period": {"frame_period_s": 1j}, "vector_period": {"frame_period_s": [0.1]},
                       "complex_scores": {"log_probs": np.eye(2, 28, dtype=complex)},
                       "bad_digest": {"weights_sha256": "invalid"}}[bad])
        np.savez(path, **fields)
    out = tmp_path / "results" / "streams"
    assert main(["hub", "replay", spec.dataset, "--track", track, "--data", str(tmp_path), "--out", str(out)]) == 1
    assert "hub replay:" in capsys.readouterr().err
    assert list(out.parent.iterdir()) == []
    path.unlink()  # On Windows this also checks that the archive handle was released.


def test_registered_pickle_replay(tmp_path, monkeypatch):
    # Pin the generated artifact like the official download. Exercise the real
    # restricted reader, track selection and adapter, including digest rejection.
    track = "b2t25-t15"
    pkl = tmp_path / "t15_copyTask.pkl"
    scores = np.arange(82).reshape(2, 41).tolist()
    data = {"post_implant_day": [1], "vocab_size": [125000], "cue_sentence": ["generated"],
            "cue_sentence_phonemes": [[]], "decoded_logits": [scores], "decoded_phonemes_raw": [[]],
            "decoded_sentence": [""], "decoded_sentence_phonemes": [[]], "speech_duration_s": [0.5]}
    pkl.write_bytes(pickle.dumps(data))
    monkeypatch.setattr(b2t25, "DRYAD_SHA256", hashlib.sha256(pkl.read_bytes()).hexdigest())
    split = tracks.make_split(track, tracks.local_units(track, tmp_path))
    monkeypatch.setattr(tracks, "load_split", lambda slug: split)
    args = ["hub", "replay", "brain-to-text-25", "--data", str(tmp_path), "--track", track, "--out"]
    out = tmp_path / "out"
    assert main([*args, str(out)]) == 0
    h = split["entries"][0]["h"]
    stream = load_stream(out / f"{h}.jsonl").stream
    np.testing.assert_allclose(stream.log_probs, b2t25.log_softmax(scores), atol=1e-5)
    pkl.write_bytes(pkl.read_bytes() + b"x")
    assert main([*args, str(tmp_path / "invalid")]) == 1
    assert not (tmp_path / "invalid").exists()


def test_toronto_prepared_default_layout(tmp_path, monkeypatch):
    from fidetype.adapters.toronto_semg import KEY_CHARS

    track = "toronto-semg"
    cache = tmp_path / "replay-inputs"
    cache.mkdir()
    folder = tmp_path / "CleanData" / "P1" / "T2" / "Data"
    folder.mkdir(parents=True)
    files = []
    for order in (1, 2):
        stem = f"A_220901_10433{order}"
        (folder / (stem + ".rhd")).touch()
        files.append({"participant": "P1", "session": "T2", "key": f"P1/T2/{stem}", "order": order})
    (cache / "files.json").write_text(json.dumps(files))
    np.savez(cache / "windows.npz", label=[KEY_CHARS.index("a"), KEY_CHARS.index(" ")] * 2,
             file_idx=[0, 0, 1, 1])
    sentences = cache / "eng_tatoeba_heldout.txt"
    sentences.write_text("\n".join(" ".join(["a" * n] * 2) for n in (6, 7)))
    local = tracks.local_units(track, tmp_path, cache=str(cache), sentences=str(sentences))
    split = tracks.make_split(track, local)
    monkeypatch.setattr(tracks, "load_split", lambda slug: split)
    unit, = tracks.select_units(split, local, "test")
    h = tracks.id_hash(track, unit.id)
    presses = unit.ref["presses"]
    np.savez(cache / (h + ".npz"), press_ids=presses, key_times=np.arange(len(presses)) * 0.2,
             log_probs=np.zeros((len(presses), 27)))
    monkeypatch.chdir(tmp_path)
    assert main(["hub", "replay", track, "--track", track, "--data", str(tmp_path)]) == 0
    assert load_stream(tmp_path / "hub-replay" / track / "test" / (h + ".jsonl")).stream.n_frames == len(presses)


def test_meg_prepared_default_layout(tmp_path, monkeypatch):
    from fidetype.data.preprocess import assign_split

    track = "spanishbcbl-meg"
    target = next("a" * n for n in range(1, 200) if assign_split("a" * n) == "test")
    block = tmp_path / "S01" / "block1"
    block.parent.mkdir()
    np.savez(block.with_suffix(".npz"), generated=[0])
    block.with_suffix(".json").write_text(json.dumps({
        "subject": "S01", "session": "d1", "block": "block1",
        "segments": [{"trial_idx": 0, "typed_text": target, "target_text": target}],
    }))
    split = tracks.make_split(track, tracks.local_units(track, tmp_path))
    monkeypatch.setattr(tracks, "load_split", lambda slug: split)
    h = split["entries"][0]["h"]
    decoder = tmp_path / "replay-inputs"
    decoder.mkdir()
    scores = b2t25.log_softmax(np.eye(3, 28))
    np.savez(decoder / (h + ".npz"), unit_hash=h, log_probs=scores, frame_period_s=0.05)
    monkeypatch.chdir(tmp_path)
    assert main(["hub", "replay", "spanishbcbl", "--track", track, "--data", str(tmp_path)]) == 0
    stream = load_stream(tmp_path / "hub-replay" / track / "test" / (h + ".jsonl")).stream
    np.testing.assert_allclose(stream.log_probs, scores, atol=1e-5)
