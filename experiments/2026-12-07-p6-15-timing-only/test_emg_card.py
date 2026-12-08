"""Two raw, generated EMG datasets through paired fitting and the scorecard CLI."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from fidetype.benchmark import scorecard, tracks
from fidetype.benchmark.__main__ import main as score_cli
from fidetype.benchmark.timing_evidence import DECODERS


HERE = Path(__file__).resolve().parent


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


producer = module(HERE / "emg_card.py")


def submission(tmp, track, regime, units, split):
    selected = tracks.select_units(split, units, "test")
    actual = [u.payload.split("|")[0] for u in selected]
    keys = [tracks.id_hash(track, u.id) for u in selected]
    rows = [scorecard.unit_row(k, [text]) for k, text in zip(keys, actual)]
    manifest = scorecard.manifest_dict(track, {"name": DECODERS[track][0], "weights_licence": "MIT"}, regime=regime)
    return scorecard.write_submission(tmp / "sub", manifest, rows)


def test_kt_bursts_through_score_command(tmp_path, monkeypatch):
    from fidetype.adapters import kt_semg as K
    from datetime import datetime

    data = tmp_path / "raw"
    data.mkdir()
    clock = K.start_unix(datetime(2020, 9, 13, 8, 26, 40), -4)
    rng = np.random.default_rng(0)
    header = "Time\t" + "\t".join(f"c{i}" for i in range(32))
    samples = rng.integers(-9, 9, (5000, 33))
    for r in range(10):
        np.savetxt(data / f"run{r+1}.csv", samples, delimiter="\t", fmt="%d", header=header, comments="")
        (data / f"run{r+1}_ts.txt").write_text("2020-09-13 08:26:40")
        (data / f"run{r+1}_keys.txt").write_text("".join(f"{c} {clock + .1 + j*.35:.3f}\n"
                                                        for j, c in enumerate("ababa")))
    track = "kt-semg"
    units = tracks.local_units(track, data)
    split = tracks.make_split(track, units)
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    sub = submission(tmp_path, track, "cross-session", units, split)
    evidence = tmp_path / "evidence.json"
    producer.main(["--submission", str(sub), "--out", str(evidence), "--data", str(data)])
    out = tmp_path / "card.json"
    args = ["score", track, str(sub), "--data", str(data), "--out", str(out), "--B", "5"]
    assert score_cli(args) == 1  # generated submission has no guard controls
    base = json.loads(out.read_bytes())
    opted = [*args, "--timing-evidence", str(evidence)]
    assert score_cli(opted) == 1
    card = json.loads(out.read_bytes())
    diagnostic = card.pop("decoder_timing_control")
    assert diagnostic["clusters"] == 6 and diagnostic["n"] == 30 and diagnostic["cluster"] == "run"
    assert isinstance(diagnostic["timing_ambiguous"], bool)
    assert "decoder_timing_control" not in base
    card.pop("rerun")
    base.pop("rerun")
    assert card == base
    changed = scorecard.build_truth(track, data, split=split)
    changed[0]["text"] = changed[0]["text"].replace("KeyA", "KeyC", 1)
    wrong = tmp_path / "changed.jsonl"
    scorecard.write_truth(wrong, track, changed)
    assert score_cli([*opted, "--truth", str(wrong)]) == 2
    old = json.loads(evidence.read_bytes())
    for change in ({"track": "emg2qwerty"}, {"split_digest": "other"}, {"submission_sha256": "0"*64}):
        evidence.write_text(json.dumps(dict(old, binding=dict(old["binding"], **change))))
        assert score_cli(opted) == 2
    evidence.write_text(json.dumps(dict(old, counts=[[31, 0, 0]])))
    assert score_cli(opted) == 2
    evidence.write_text(json.dumps(old))
    with (sub / "units.jsonl").open("a") as f:
        f.write("\n")
    assert score_cli(opted) == 2


def test_emg_prompt_references_and_membership(tmp_path, monkeypatch):
    sessions = module(HERE.parents[1] / "tests/test_adapter_emg2qwerty.py")
    track = "emg2qwerty"
    data = tmp_path / "sessions"
    data.mkdir()
    csv = ["user,session,condition,duration_mins,num_keystrokes,num_prompts,quality_check_tags"]
    for i in range(4):
        name = f"2020-01-0{i+1}-160000000{i}-keystrokes-00000001"
        sessions._write_session(data / f"{name}.hdf5", seed=i, name=name, n_prompts=3)
        csv.append(f"00000001,{name},on_keyboard,1.5,100,3,[]")
    (data / "metadata.csv").write_text("\n".join(csv))
    split = tracks.make_split(track, tracks.local_units(track, data))
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    truth = scorecard.build_truth(track, data, split=split)
    man = scorecard.manifest_dict(track, {"name": DECODERS[track][0], "weights_licence": "MIT"}, regime="personalised")
    sub = scorecard.write_submission(tmp_path / "sub", man, [scorecard.unit_row(r["unit"], [r["text"]]) for r in truth])
    evidence, refs, card = [tmp_path / name for name in ("evidence.json", "truth.jsonl", "new.json")]
    producer.main(["--submission", str(sub), "--out", str(evidence), "--data", str(data)])
    scorecard.write_truth(refs, track, list(reversed(truth)))
    args = ["score", track, str(sub), "--truth", str(refs), "--out", str(card), "--B", "5",
            "--timing-evidence", str(evidence)]
    assert score_cli(args) == 1
    first, second = truth[:2]
    assert first["text"] != second["text"] and len(first["text"].split()) == len(second["text"].split())
    first["text"], second["text"] = second["text"], first["text"]
    scorecard.write_truth(refs, track, truth)
    before = card.read_bytes()
    assert score_cli(args) == 2 and card.read_bytes() == before


def toronto_fixture(data):
    write_rhd = module(HERE.parents[1] / "tests/test_pretrained_t12_toronto.py").write_rhd
    rng = np.random.default_rng(45)
    data.mkdir()
    (data / "Warnings.csv").write_text("Filename,Used\n")
    amp = rng.integers(32000, 33500, size=(16, 4096), dtype=np.uint16)
    for pid in range(1, 5):
        for session in ("T1", "T2"):
            target = data / "CleanData" / f"P{pid}" / session
            (target / "Data").mkdir(parents=True)
            lags = ["Filename,Lag,Error"]
            logs = []
            for index in range(4):
                stamp = f"10{index:02d}00"
                stem = f"A_220901_{stamp}"
                write_rhd(target / "Data" / (stem + ".rhd"), amp)
                lags.append(stem + ",0,0")
                for ms, key in ((550, "'a'"), (800, "Key.space"), (1250, "'a'")):
                    logs.append(f"2022-09-01 10:{index:02d}:{ms//1000:02d},{ms%1000:03d} - {key}")
            (target / "Keylogs.txt").write_text("\n".join(logs) + "\n")
            (target / "LAG_TIMINGS.csv").write_text("\n".join(lags) + "\n")


@pytest.mark.parametrize("regime", ["session-calibrated", "cross-session", "cross-subject"])
def test_toronto_generated_rhd_composition_and_cnn(tmp_path, monkeypatch, regime):
    pytest.importorskip("torch")
    root = tmp_path / "raw"
    toronto_fixture(root)
    corpus = tmp_path / "corpus"
    corpus.write_text("\n".join("a"*j + " " + "a"*12 for j in range(1, 12)))
    prep = producer.module(producer.TORONTO / "prep.py")
    prep.RAW, prep.CACHE = root, tmp_path / "reference"
    prep.main()
    units = tracks.local_units("toronto-semg", root, cache=str(prep.CACHE), sentences=str(corpus))
    split = tracks.make_split("toronto-semg", units)
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    sub = submission(tmp_path, "toronto-semg", regime, units, split)
    original = producer.module

    def short_fit(path):
        m = original(path)
        if path.name == "train.py":
            m.TC.update(epochs=2, batch_size=16, val_fraction=.35)
        return m

    monkeypatch.setattr(producer, "module", short_fit)
    evidence = tmp_path / "oracle.json"
    producer.main(["--submission", str(sub), "--out", str(evidence), "--data", str(root),
                   "--sentences", str(corpus), "--work", str(tmp_path)])
    out = tmp_path / "new.json"
    assert score_cli(["score", "toronto-semg", str(sub), "--data", str(root), "--cache", str(prep.CACHE),
                      "--sentences", str(corpus), "--timing-evidence", str(evidence),
                      "--out", str(out), "--B", "5"]) == 1
    diagnostic = json.loads(out.read_bytes())["decoder_timing_control"]
    assert diagnostic["n"] == sum(len(u.payload.split("|")[0]) for u in units if u.set == "sentence" and u.split == "test")
    assert diagnostic["clusters"] == 4 and diagnostic["regime"] == regime
    truth = scorecard.build_truth("toronto-semg", root, cache=str(prep.CACHE), sentences=str(corpus))
    truth[0]["text"] = truth[0]["text"].replace("a", "b", 1)
    changed = tmp_path / "changed.jsonl"
    scorecard.write_truth(changed, "toronto-semg", truth)
    before = out.read_bytes()
    assert score_cli(["score", "toronto-semg", str(sub), "--truth", str(changed), "--out", str(out),
                      "--timing-evidence", str(evidence), "--B", "5"]) == 2 and out.read_bytes() == before
