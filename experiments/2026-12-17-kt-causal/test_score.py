"""Generated KT files, model weights and split only. No archived recordings."""

import json
from pathlib import Path
import runpy

import numpy as np
import pytest

from fidetype.adapters import kt_semg as kt
from fidetype.benchmark import scorecard, tracks
from fidetype.live.model import KeyWindowModel
from fidetype.live.onset import LinearOnsetDetector, load_onset, save_onset

HERE = Path(__file__).resolve().parent


def generated_model():
    lda = kt.LdaKeyDecoder(np.zeros((32, 32)), np.eye(32), np.full(32, -np.log(32)),
                           np.zeros(32), np.ones(32))
    return KeyWindowModel(lda, dict(sample_rate=2000, channels=32, training={"model_runs": ["run1"]},
                                   window=dict(pre_s=.02, post_s=.02, n_sub=1)))


@pytest.fixture
def script(monkeypatch):
    monkeypatch.setattr(scorecard, "DEFAULT_B", 12)
    return runpy.run_path(str(HERE / "score.py"))


@pytest.fixture
def files(tmp_path, monkeypatch):
    data = tmp_path / "generated"
    data.mkdir()
    header = "Time" + "".join(f"\tc{i}" for i in range(32)) + "\n"
    for i in range(1, 30):
        start = 1577836800 + i
        (data / f"run{i}_ts.txt").write_text(f"2020-01-01 00:00:{i:02d}", encoding="ascii")
        keys = "".join(f"a {start + base + j * .05:.3f}\n" for base in (.3, 2.9) for j in range(5))
        (data / f"run{i}_keys.txt").write_text(keys, encoding="ascii")
        signal = ("0" + "\t0"*32 + "\n") * 6800 if i >= 24 else ""
        (data / f"run{i}.csv").write_text(header + signal, encoding="ascii")
    split = tracks.make_split("kt-semg", tracks.local_units("kt-semg", data))
    monkeypatch.setattr(tracks, "load_split", lambda track: split)
    return data, tmp_path / "private"


def cli(files, model, fit=(), tune="run21"):
    data, out = files
    _, card = model.save(data.parent / "generated-model")
    return [str(data), str(out), "--model", str(card), "--onset", "envelope",
            "--detector-fit", *fit, "--detector-tune", tune]


def test_cli_no_firing_with_real_decoder_and_scorer(script, files):
    args = cli(files, generated_model())
    assert script["main"](args) == 1  # identical errors on both controls
    _, out = files
    report = json.loads((out / "report.json").read_bytes())
    card = report["card"]
    assert card["status"] == "scored: controls failed"
    assert card["coverage"]["n_covered"] == 12
    assert card["controls"]["null_commit"]["commit_rate_zeros"] == 0
    for kind in ("real", "zeros", "shuffled"):
        units, _ = scorecard.read_outputs(out / "submission", kind)
        assert len(units) == 12 and all(u.action == "abstain" and not u.texts for u in units.values())
        assert report["outside_bursts"][kind] == 0
        if kind != "real":
            assert card["controls"][kind]["cer_control"] == 1
    assert scorecard.check_submission("kt-semg", out / "submission")["n_rows"] == 12


def test_cli_generated_pulse_in_second_burst(script, files):
    data, out = files
    path = data / "run24.csv"
    lines = path.read_bytes().splitlines(keepends=True)
    lines[6001] = lines[6001].replace(b"0", b"1")
    path.write_bytes(b"".join(lines))
    assert script["main"](cli(files, generated_model())) in (0, 1)
    real, _ = scorecard.read_outputs(out / "submission")
    assert real[tracks.id_hash("kt-semg", "run24#0")].action == "abstain"
    assert real[tracks.id_hash("kt-semg", "run24#1")].action == "commit"
    zeros, _ = scorecard.read_outputs(out / "submission", "zeros")
    assert all(u.action == "abstain" for u in zeros.values())


def test_reject_mismatched_truth_before_writing(script, files):
    data, out = files
    keys = data / "run24_keys.txt"
    keys.write_bytes(keys.read_bytes().replace(b"a ", b"b ", 1))
    assert script["main"](cli(files, generated_model())) == 2
    assert not out.exists()


@pytest.mark.parametrize("bad", ["model", "missing", "fit", "tune", "duplicate", "linear"])
def test_cli_provenance_before_signal(script, files, monkeypatch, bad):
    model = generated_model()
    if bad == "model":
        model.card["training"]["model_runs"] = ["run24"]
    if bad == "missing":
        del model.card["training"]
    fit = {"fit": ["run21"], "duplicate": ["run1", "run1"]}.get(bad, [])
    args = cli(files, model, fit, "run29" if bad == "tune" else "run21")
    if bad == "linear":
        onset = LinearOnsetDetector(2000, 32, np.zeros(320), 0., np.zeros(32), np.ones(32))
        args[args.index("envelope")] = str(save_onset(onset, files[0].parent / "linear.json"))
    monkeypatch.setattr(kt, "read_emg_csv", lambda p: pytest.fail("unexpected signal read"))
    assert script["main"](args) == 2
    assert not files[1].exists()


@pytest.mark.parametrize("flag", ["--detector-fit", "--detector-tune"])
def test_cli_requires_explicit_detector_history(script, tmp_path, flag):
    args = ["data", str(tmp_path / "new"), "--model", "model", "--onset", "envelope",
            "--detector-fit", "--detector-tune", "run1"]
    args.remove(flag)
    with pytest.raises(SystemExit) as exc:
        script["main"](args)
    assert exc.value.code == 2


def test_continuous_controls_then_alignment(script, files, monkeypatch):
    data, out = files
    calls = []
    signal = np.arange(6800 * 32, dtype=np.float32).reshape(-1, 32)
    monkeypatch.setattr(kt, "read_emg_csv", lambda p: kt.EmgRecording(signal.copy(), []))
    original = tracks.local_units

    def load_units(*args, **kwargs):
        assert len(calls) == 18
        return original(*args, **kwargs)

    monkeypatch.setattr(tracks, "local_units", load_units)
    decoder = runpy.run_path(str(HERE / "decode.py"))

    def decode(x, model, detector):
        kind = len(calls) % 3
        calls.append(detector)
        assert x.shape == (6800, 32)
        if kind == 0:
            np.testing.assert_array_equal(x, signal)
        elif kind == 1:
            assert not np.array_equal(x, signal)
            np.testing.assert_array_equal(x[x[:, 0].argsort()], signal)
        else:
            assert not x.any()
            return np.empty(0), np.empty((0, 32))
        # Six detections in a five-key burst, one between bursts and none in the second.
        lp = np.full((7, 32), -100.)
        lp[:, 0] = 0
        return np.array([.1, .2, .3, .4, .5, .6, 1.5]), lp

    decoder["decode"] = decode
    onset = load_onset("envelope", 2000, 32).to_dict()
    report = script["evaluate"](data, out, generated_model(), onset, decoder, [], ["run21"])
    assert len({id(d) for d in calls}) == 18
    assert report["outside_bursts"] == {"real": 6, "shuffled": 6, "zeros": 0}
    for kind in ("real", "shuffled"):
        units, _ = scorecard.read_outputs(out / "submission", kind)
        committed = [u.texts[0] for u in units.values() if u.action == "commit"]
        assert committed == [" ".join([kt.KEY_VOCAB[0]] * 6)] * 6
        assert sum(u.action == "abstain" for u in units.values()) == 6


@pytest.mark.parametrize("times", [[-.1], [1.], [.2, .1], [np.nan]])
def test_bad_onsets(script, times):
    with pytest.raises(ValueError):
        script["predictions"]((np.array(times), np.full((len(times), 32), -np.log(32))), 1.)
