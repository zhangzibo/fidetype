"""Generated recordings only, through the experiment's paired card entry."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from fidetype.adapters import bigp3bci as p300
from fidetype.benchmark import hub, tracks
from fidetype.benchmark.timing_only import noise_samples, paired_accuracy


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HERE = Path(__file__).resolve().parent
runner = load_module("timing_runner", HERE / "run.py")
bindings = load_module("live_bindings", HERE / "live_bindings.py")


def test_overlap_and_paired_cluster_denominator():
    a = noise_samples(2, 4080, 4130, 3)
    b = noise_samples(2, 4090, 4150, 3)
    np.testing.assert_array_equal(a[10:], b[:40])
    assert not np.array_equal(b, noise_samples(3, 4090, 4150, 3))
    card = paired_accuracy([(2, 0, 2), (8, 7, 1)])
    assert card["difference"] == .4 and card["paired_cluster_ci95"] == [-1., .75]
    assert card["timing_ambiguous"] is True
    assert paired_accuracy([(2, 2, 0), (8, 8, 1)])["timing_ambiguous"] is False
    assert paired_accuracy([(1, 1, 0)])["timing_ambiguous"] is None
    with pytest.raises(ValueError):
        paired_accuracy([(0, 0, 0)])


def test_meg_cli_keeps_aligned_test_keys(tmp_path, capsys):
    rng = np.random.default_rng(81)
    rows = []
    for subject in ("one", "two"):
        stem = tmp_path / subject
        data = rng.normal(0, .01, (2, 1400)).astype(np.float16)
        segments = []
        for i in range(7):
            start = i * 180
            times = [8, 48, 87, 127]
            chars = ["a", "b", "a", "b"]
            for t, ch in zip(times, chars):
                data[int(ch == "b"), start+t:start+t+8] += 5
            split = "train" if i < 4 else "test"
            segments.append(dict(start_sample=start, key_samples=times, key_chars=chars, split=split,
                                 trial_idx=i, is_training=i == 6,
                                 target_text="abab", typed_text="abab"))
        np.savez(stem.with_suffix(".npz"), data=data, sfreq=100., ch_names=["x","y"],
                 ch_types=["mag","mag"], ch_pos=np.zeros((2,3)))
        stem.with_suffix(".json").write_text(json.dumps(dict(subject=subject, session="s", block="b",
                                                              segments=segments)))
        rows.append(dict(subject=subject, npz=stem.with_suffix(".npz").name))
    (tmp_path / "_index.json").write_text(json.dumps({"blocks": rows}))
    assert runner.main(["spanishbcbl-sync-lr", "--data", str(tmp_path)]) == 0
    card = json.loads(capsys.readouterr().out)
    assert card["n"] == card["real_correct"] == 16 and card["clusters"] == 2
    for row in rows:
        path = tmp_path / row["npz"]
        with np.load(path, allow_pickle=False) as z:
            fields = dict(z)
        fields["data"].fill(0)
        np.savez(path, **fields)
    runner.main(["spanishbcbl-sync-lr", "--data", str(tmp_path)])
    other = json.loads(capsys.readouterr().out)
    assert other["real_correct"] < card["real_correct"]
    assert other["timing_only_correct"] == card["timing_only_correct"]
    # Two independently fitted recording IDs of the same person form one bootstrap unit.
    for row in rows:
        path = (tmp_path / row["npz"]).with_suffix(".json")
        sidecar = json.loads(path.read_bytes())
        path.write_text(json.dumps(dict(sidecar, participant="shared")))
    runner.main(["spanishbcbl-sync-lr", "--data", str(tmp_path)])
    grouped = json.loads(capsys.readouterr().out)
    assert grouped["clusters"] == 1 and grouped["paired_cluster_ci95"] is None
    for field in ("n", "real_correct", "timing_only_correct"):
        assert grouped[field] == other[field]


@pytest.mark.parametrize("track,text,n", [("kt-semg", "KeyA ? KeyB", 2), ("toronto-semg", "a b", 3)])
def test_binding_checks_actual_labels_and_group(track, text, n):
    unit = tracks.LocalUnit("segment", "generated", "group", text if track == "kt-semg" else text+"|detail", "test", {})
    key = tracks.id_hash(track, unit.id)
    row = dict(text=text, group="group")
    assert bindings.verify_truth(track, [unit], {key: row}) == dict(units=1, keys=n, clusters=1)
    for bad in ({}, {key: dict(row, text=text[::-1])}, {key: dict(row, group="wrong")}):
        with pytest.raises(ValueError):
            bindings.verify_truth(track, [unit], bad)


def test_eeg_cli_actual_speller_folds(tmp_path, capsys, monkeypatch):
    rng = np.random.default_rng(0)
    manifest = []
    for phase, words in (("Train", ("AB","BA","CD")), ("Test", ("ABCD",))):
        folder = tmp_path / "StudyA" / "generated" / "SE1" / phase / "RC"
        folder.mkdir(parents=True)
        for i, word in enumerate(words):
            run = p300.synthetic_run(word, rng, sequences=2)
            signal, labels = p300.run_signals(run)
            path = folder / f"{i}.edf"
            p300.write_edf(path, signal, labels, run.sample_rate)
            manifest.append(dict(name="bigP3BCI-data/" + path.relative_to(tmp_path).as_posix(),
                                 bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    monkeypatch.setattr(hub, "load_manifest", lambda _: {"files": manifest})
    assert runner.main(["bigp3bci-rc-lda", "--data", str(tmp_path)]) == 0
    card = json.loads(capsys.readouterr().out)
    assert card["n"] == 4 and card["clusters"] == 1 and card["timing_ambiguous"] is None
    assert "ABCD" not in str(card)

    manifest.append(dict(manifest[0], name=manifest[0]["name"].replace("/generated/", "/absent/")))
    with pytest.raises(ValueError, match="registered file manifest"):
        runner.main(["bigp3bci-rc-lda", "--data", str(tmp_path)])
    manifest.pop()
    manifest[0]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="registered checksum"):
        runner.main(["bigp3bci-rc-lda", "--data", str(tmp_path)])

    partial = tmp_path / "StudyA" / "partial" / "SE1" / "Train" / "RC"
    partial.mkdir(parents=True)
    (partial / "1.edf").touch()
    with pytest.raises(ValueError, match="both training and test"):
        runner.main(["bigp3bci-rc-lda", "--data", str(tmp_path / "StudyA")])


def test_eeg_rejects_another_study_before_decoding(tmp_path):
    study = tmp_path / "StudyB"
    for phase in ("Train", "Test"):
        folder = study / "generated" / "SE1" / phase / "RC"
        folder.mkdir(parents=True)
        (folder / "1.edf").touch()
    with pytest.raises(ValueError, match="registered bigP3BCI StudyA"):
        runner.main(["bigp3bci-rc-lda", "--data", str(study)])


def test_emg_cli_matches_fixture_split_and_prompt_roster(tmp_path, monkeypatch, capsys):
    fixture = load_module("generated_sessions", HERE.parents[1] / "tests/test_adapter_emg2qwerty.py")
    rows = ["user,session,condition,duration_mins,num_keystrokes,num_prompts,quality_check_tags"]
    for j in range(4):
        name = f"2020-01-0{j+1}-160000000{j}-keystrokes-00000001"
        fixture._write_session(tmp_path / f"{name}.hdf5", name=name, seed=j, n_prompts=3)
        rows.append(f"00000001,{name},on_keyboard,1.5,100,3,[]")
    (tmp_path / "metadata.csv").write_text("\n".join(rows) + "\n")
    split = tracks.make_split("emg2qwerty", tracks.local_units("emg2qwerty", tmp_path))
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    assert runner.main(["emg2qwerty-oracle-lda", "--data", str(tmp_path)]) == 0
    card = json.loads(capsys.readouterr().out)
    assert card["clusters"] == 1 and card["real_accuracy"] > .9 and card["timing_ambiguous"] is None
    from fidetype.benchmark.scorecard import _e2q_prompts
    assert card["n"] == sum(len(codes.split()) for _, codes, _ in _e2q_prompts(str(tmp_path / f"{name}.hdf5")))
