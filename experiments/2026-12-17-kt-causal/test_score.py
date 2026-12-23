"""Generated KT files, model weights and split only. No archived recordings."""

import hashlib
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.adapters import kt_semg as kt
from fidetype.benchmark import scorecard, tracks
from fidetype.live.model import KeyWindowModel
from fidetype.live.onset import LinearOnsetDetector, save_onset

HERE = Path(__file__).resolve().parent


def generated_model():
    lda = kt.LdaKeyDecoder(np.zeros((32, 64)), np.eye(64), np.full(32, -np.log(32)),
                           np.zeros(64), np.ones(64))
    fit = [f"run{i}" for i in (*range(1, 12), 13)]
    return KeyWindowModel(lda, dict(sample_rate=2000, channels=32, scaler_n0=20,
                                   training={"model_runs": fit, "signal_preset": "raw"},
                                   window=dict(pre_s=.15, post_s=.05, n_sub=2)))


@pytest.fixture
def script(monkeypatch):
    monkeypatch.setattr(scorecard, "DEFAULT_B", 12)
    runner = runpy.run_path(str(HERE / "score.py"))["main"].__globals__
    runner["monkeypatch"] = monkeypatch
    return runner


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


FIT = ["run1", "run2", "run3", "run4", "run8", "run10"]


def cli(script, files, model, fit=FIT, tune="run21"):
    # Replace only the trusted metadata for this generated corpus. Exercise
    # the normal CLI, file hashing, linear detector, split and scorer checks.
    data, out = files
    weights, card = model.save(data.parent / "generated-model")
    detector = LinearOnsetDetector(2000, 32, np.r_[np.zeros(608), np.ones(32) / 32],
                                   0., np.full(32, -27.), np.ones(32), context=20)
    untuned = save_onset(detector, data.parent / "d-lin.untuned.onset.json")
    detector.params.update(theta=2., lag_s=-.005)
    onset = save_onset(detector, data.parent / "d-lin.onset.json")
    record = {"run": "run21", "lin": {"theta": 2., "lag_s": -.005}}
    (data.parent / "tune.json").write_text(json.dumps(record), encoding="ascii")

    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    entries = {role: SimpleNamespace(name=p.name, size=p.stat().st_size, sha256=sha(p))
               for role, p in (("card", card), ("weights", weights))}
    manifest = SimpleNamespace(file=entries.__getitem__, raw={"training": {"signal_preset": "raw"}})
    inventory = {"schema": "fidetype.hub.manifest/0.1",
                 "files": [dict(name=p.name, bytes=p.stat().st_size, sha256=sha(p)) for p in data.iterdir()]}
    proof = script["proof"]
    script["monkeypatch"].setattr(proof["pretrained"], "load_manifest", lambda name: manifest)
    script["monkeypatch"].setattr(proof["hub"], "load_manifest", lambda name: inventory)
    proof["PINS"].update(
        split=tracks.load_split("kt-semg")["digest"], inventory=proof["digest"](inventory),
        card=sha(card), onset=sha(onset), untuned=sha(untuned), tuning_record=proof["digest"](record))
    return [str(data), str(out), "--model", str(card), "--onset", str(onset),
            "--detector-fit", *fit, "--detector-tune", tune]


@pytest.mark.parametrize("name", [
    "generated-model.model.json", "generated-model.weights.json",
    "d-lin.untuned.onset.json", "d-lin.onset.json", "tune.json", "generated/run29.csv",
])
def test_substitution_stops_before_decode(script, files, monkeypatch, name):
    args = cli(script, files, generated_model())
    path = files[0].parent / name
    raw = path.read_bytes()
    # Keep the byte count, including for the last test CSV.
    if name.endswith(".csv"):
        changed = raw.replace(b"\t0", b"\t1", 1)
    elif "weights" in name:
        changed = raw.replace(b'"scaler_mu":[0.', b'"scaler_mu":[1.', 1)
    else:
        changed = raw.replace(b"run21", b"run22", 1) if name == "tune.json" else raw.replace(b"0", b"1", 1)
    assert raw != changed and len(raw) == len(changed)
    path.write_bytes(changed)
    monkeypatch.setitem(script, "read_recording", lambda *a: pytest.fail("unexpected signal read"))
    assert script["main"](args) == 2
    assert not files[1].exists()


def test_recomputed_split_digest_is_not_the_pin(script, files, monkeypatch):
    args = cli(script, files, generated_model())
    split = tracks.load_split("kt-semg")
    split["entries"][0]["fp"] = "a" * 16
    split["digest"] = tracks.entries_digest(split["entries"])
    assert not tracks.check_split(split)
    monkeypatch.setitem(script, "read_recording", lambda *a: pytest.fail("unexpected signal read"))
    assert script["main"](args) == 2


@pytest.mark.parametrize("suffix", [".csv", "_ts.txt", "_keys.txt"])
def test_replacement_only_during_consumption(script, files, monkeypatch, suffix):
    data, out = files
    csv = data / "run24.csv"
    lines = csv.read_bytes().splitlines(keepends=True)
    lines[6001] = lines[6001].replace(b"0", b"1")
    csv.write_bytes(b"".join(lines))
    stamp = data / "run24_ts.txt"
    stamp.write_bytes(stamp.read_bytes() + b".000")
    args = cli(script, files, generated_model())
    path = data / ("run24" + suffix)
    original = path.read_bytes()
    changed = {".csv": original.replace(b"1\t1", b"0\t0"),
               "_ts.txt": original.replace(b".000", b".290"),
               "_keys.txt": original.replace(b"a ", b"b ", 1)}[suffix]
    assert original != changed and len(original) == len(changed)
    checked = []
    check = script["proof"]["check_file"]

    def verify(p, *rest):
        check(p, *rest)
        if p == path:
            checked.append(True)

    monkeypatch.setitem(script["proof"], "check_file", verify)
    reader = "read_recording" if suffix == ".csv" else "reference_clock"
    consume = script[reader]
    replaced = []

    def swap(*params):
        if params[0] == csv or params[1] == "run24":
            assert checked
            replaced.append(True)
            path.write_bytes(changed)
            try:
                return consume(*params)
            finally:
                # A post-hoc check alone would now see the original bytes.
                path.write_bytes(original)
        return consume(*params)

    monkeypatch.setitem(script, reader, swap)
    assert script["main"](args) == 2
    assert replaced == [True] and not out.exists()


def test_streamed_rows_equal_adapter(script, files):
    data, _ = files
    path = data / "run24.csv"
    raw = path.read_bytes().replace(b"\t0", b"\t-0.0012", 33).replace(b"\n", b"\r\n").rstrip()
    path.write_bytes(raw)
    item = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    expected = kt.read_emg_csv(path)
    actual = script["read_recording"](path, item, chunk_bytes=401)
    assert expected.channel_names == actual.channel_names
    np.testing.assert_array_equal(expected.emg, actual.emg)


def test_reject_drift_in_reopened_scorer_truth(script, files, monkeypatch):
    args = cli(script, files, generated_model())
    build = scorecard.build_truth

    def drift(*a, **kw):
        rows = build(*a, **kw)
        rows[0]["neural_s"] += .29
        return rows

    monkeypatch.setattr(scorecard, "build_truth", drift)
    assert script["main"](args) == 2
    assert not files[1].exists()


def test_loaded_card_must_match_pinned_card(script, files, monkeypatch):
    args = cli(script, files, generated_model())
    load = script["load_model"]

    def changed(path):
        model = load(path)
        model.card["scaler_n0"] += 1
        return model

    monkeypatch.setitem(script, "load_model", changed)
    monkeypatch.setitem(script, "read_recording", lambda *a: pytest.fail("unexpected signal read"))
    assert script["main"](args) == 2
    assert not files[1].exists()


@pytest.mark.parametrize("suffix", ["keys", "ts"])
def test_label_hash_only_after_inference(script, files, monkeypatch, suffix):
    args = cli(script, files, generated_model())
    path = files[0] / f"run24_{suffix}.txt"
    path.write_bytes(path.read_bytes().replace(b"0", b"1", 1))
    calls = []
    monkeypatch.setitem(script, "read_recording",
                        lambda p, item: calls.append(p) or kt.EmgRecording(np.zeros((10, 32)), []))
    monkeypatch.setattr(tracks, "local_units", lambda *a, **kw: pytest.fail("read changed labels"))
    assert script["main"](args) == 2
    assert len(calls) == 6 and not files[1].exists()


def test_cli_no_firing_with_real_decoder_and_scorer(script, files):
    args = cli(script, files, generated_model())
    assert script["main"](args) == 1  # identical errors on both controls
    _, out = files
    report = json.loads((out / "report.json").read_bytes())
    card = report["card"]
    assert report["provenance"]["detector_fit"] == FIT
    assert card["overlap_check"]["passed"] is True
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
    assert script["main"](cli(script, files, generated_model())) in (0, 1)
    real, _ = scorecard.read_outputs(out / "submission")
    assert real[tracks.id_hash("kt-semg", "run24#0")].action == "abstain"
    assert real[tracks.id_hash("kt-semg", "run24#1")].action == "commit"
    zeros, _ = scorecard.read_outputs(out / "submission", "zeros")
    assert all(u.action == "abstain" for u in zeros.values())


def test_reject_mismatched_truth_before_writing(script, files):
    data, out = files
    keys = data / "run24_keys.txt"
    keys.write_bytes(keys.read_bytes().replace(b"a ", b"b ", 1))
    assert script["main"](cli(script, files, generated_model())) == 2
    assert not out.exists()


@pytest.mark.parametrize("bad", ["model", "missing", "fit", "tune", "duplicate", "subset", "cal", "envelope"])
def test_cli_provenance_before_signal(script, files, monkeypatch, bad):
    model = generated_model()
    if bad == "model":
        model.card["training"]["model_runs"] = ["run24"]
    if bad == "missing":
        del model.card["training"]
    fit = {"fit": ["run21"], "duplicate": FIT + ["run1"], "subset": FIT[:-1]}.get(bad, FIT)
    args = cli(script, files, model, fit, {"tune": "run29", "cal": "run22"}.get(bad, "run21"))
    if bad == "envelope":
        args[args.index("--onset") + 1] = "envelope"
    monkeypatch.setitem(script, "read_recording", lambda *a: pytest.fail("unexpected signal read"))
    assert script["main"](args) == 2
    assert not files[1].exists()


@pytest.mark.parametrize("flag", ["--detector-fit", "--detector-tune"])
def test_cli_requires_explicit_detector_history(script, tmp_path, flag):
    args = ["data", str(tmp_path / "new"), "--model", "model", "--onset", "linear",
            "--detector-fit", "run1", "--detector-tune", "run21"]
    args.remove(flag)
    with pytest.raises(SystemExit) as exc:
        script["main"](args)
    assert exc.value.code == 2


def test_continuous_controls_then_alignment(script, files, monkeypatch):
    data, out = files
    calls = []
    signal = np.arange(6800 * 32, dtype=np.float32).reshape(-1, 32)
    monkeypatch.setitem(script, "read_recording", lambda p, item: kt.EmgRecording(signal.copy(), []))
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
    args = cli(script, files, generated_model())
    report = script["evaluate"](data, out, Path(args[3]), Path(args[5]), decoder, FIT, ["run21"])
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


def test_alignment_edges_on_all_inputs(script, files):
    data, _ = files
    units = tracks.local_units("kt-semg", data)
    split = tracks.load_split("kt-semg")
    streams = {}
    clocks = {}
    truth = {r["unit"]: r for r in scorecard.build_truth("kt-semg", data, split=split)}
    for run in tracks.select_units(split, units, "test", "run"):
        # 0.3 s is not exact when subtracting Unix times. Use the adapter clock.
        origin = kt.start_unix(kt.read_start_time(run.ref["ts"]), 0)
        keys = kt.read_keys(run.ref["keys"])
        clocks[run.id] = kt.read_start_time(run.ref["ts"]), [k.unix_s for k in keys]
        lo, hi = keys[0].unix_s - origin - .25, keys[4].unix_s - origin + .25
        times = np.array([np.nextafter(lo, -np.inf), lo, np.nextafter(hi, -np.inf), hi])
        streams[run.id] = 3.4, {k: (times, ["KeyA", "KeyB", "KeyB", "KeyC"])
                                for k in ("real", "shuffled", "zeros")}
    rows, outside = script["align"](streams, units, split, clocks, truth)
    assert outside == {"real": 12, "shuffled": 12, "zeros": 12}
    for group in rows.values():
        assert len(group) == 12
        assert [r["nbest"] for r in group if r["action"] == "commit"] == [[{"text": "KeyB KeyB"}]] * 6
        assert sum(r["action"] == "abstain" for r in group) == 6


@pytest.mark.parametrize("bounds", [(1.4, 2.), (3., 2.), (np.nan, 4.)])
def test_reject_invalid_intervals(script, bounds):
    units = [SimpleNamespace(ref={"t0_unix": t0, "t1_unix": t1}) for t0, t1 in [(.1, 1.), bounds]]
    with pytest.raises(ValueError, match="intervals"):
        list(script["intervals"](units, 0.))
