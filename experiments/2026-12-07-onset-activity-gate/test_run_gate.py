"""Normal fit/test CLI on a generated file tree. No real input discovery."""

import io
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import run_gate as R
from fidetype.utils import atomic
from fidetype.live.model import KeyWindowModel
from fidetype.live.onset import LinearOnsetDetector, save_onset


@pytest.mark.skipif(R.os.name != "nt", reason="Windows destination sharing semantics")
def test_state_write_retries_reader(tmp_path, monkeypatch, capsys):
    target = tmp_path / "fit-state.json"
    target.write_bytes(b"{}")
    data = {"results": {"generated": ["\u00e9", 1.5]}}
    with target.open("rb") as reader:
        def release(delay):
            assert delay > 0 and reader.read() == b"{}"
            reader.close()

        monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=atomic.time.monotonic, sleep=release))
        R.write(target, data)
    assert ": retry 1 " in capsys.readouterr().err
    assert target.read_bytes() == json.dumps(data, allow_nan=False).encode("utf-8")
    assert list(tmp_path.iterdir()) == [target]


def test_results_write_propagates_timeout(tmp_path, monkeypatch):
    target = tmp_path / "results.json"
    target.write_bytes(b"{}")
    failure = PermissionError("target still held")

    def held(tmp, dest):
        assert dest == target and tmp.read_bytes() == b'{"complete": true}'
        raise failure

    ticks = iter([0, atomic.DEFAULT_TIMEOUT_S])
    monkeypatch.setattr(atomic.os, "replace", held)
    monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
    with pytest.raises(PermissionError) as caught:
        R.write(target, {"complete": True})
    assert caught.value is failure
    assert target.read_bytes() == b"{}"
    assert list(tmp_path.iterdir()) == [target]


@pytest.fixture
def generated(tmp_path, monkeypatch):
    root = tmp_path / "data"
    raw = root / "raw/kt-semg"
    base = root / "derived/p4-10-onset"
    models = root / "derived/p14-04-live/kt"
    for folder in (raw, base, models):
        folder.mkdir(parents=True)
    rng = np.random.default_rng(6)
    detector = LinearOnsetDetector(2000, 32, rng.normal(size=640), 0., np.zeros(32),
                                   np.ones(32), context=20, theta=-1000)
    save_onset(detector, base / "d-lin.onset.json")
    model = KeyWindowModel(R.kt.LdaKeyDecoder(np.zeros((32,64)), np.eye(64), np.zeros(32),
                                              np.zeros(64), np.ones(64)),
                           dict(sample_rate=2000, channels=32, window=dict(pre_s=.15, post_s=.05, n_sub=2)))
    model.save(models / "kt-semg-lda")
    signal = rng.integers(-4, 5, (5000, 32))
    times = np.arange(len(signal)) / 2000
    peaks = detector.process(signal, times)
    kept = [t for t in peaks if .3 < t < 1.8][::2]
    assert len(kept) >= 5
    buf = io.StringIO()
    np.savetxt(buf, np.column_stack([np.arange(len(signal)),signal]), fmt="%d", delimiter="\t",
               header="\t".join(["i"] + [f"c{i}" for i in range(32)]), comments="")
    data = buf.getvalue().encode()
    entries = []
    for number in (*R.FIT,*R.SELECT,*R.TEST):
        csv, keys, ts = R.paths(raw, number)
        csv.write_bytes(data)
        keys.write_text("".join(f"a {1577836800+t:.7f}\n" for t in kept), encoding="ascii")
        ts.write_text("2020-01-01 00:00:00", encoding="ascii")
        rid = f"run{number}"
        def entry(kind, name, group, payload):
            return dict(u=kind, h=R.tracks.id_hash("kt-semg", name), s="test" if number in R.TEST else "train",
                        g=R.tracks.group_hash("kt-semg", group), fp=R.tracks.fingerprint("kt-semg", name,payload))
        entries.append(entry("run", rid, "2020-01-01", f"{len(data)}|{R.sha(keys)[:16]}"))
        if number in R.TEST:
            entries.append(entry("segment", rid+"#0", rid, " ".join([R.kt.key_code("a")]*len(kept))))
    manifest = tmp_path / "split.json"
    manifest.write_text(json.dumps({"entries": entries}))
    monkeypatch.setattr(R.tracks, "split_path", lambda _: manifest)
    monkeypatch.setattr(R,"SPLIT_DIGEST",R.tracks.entries_digest(entries))
    monkeypatch.setattr(R,"reviewed_revision",lambda: "generated")
    for k in ("HIP_VISIBLE_DEVICES","CUDA_VISIBLE_DEVICES","OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
        monkeypatch.setenv(k,"-1" if "DEVICES" in k else "1")
    return root,len(kept)


def test_normal_entry(generated, monkeypatch, capsys):
    root, keys = generated
    args = ["--execute-reviewed-study","--data-root",str(root)]
    opened = []
    original = R.verify_run
    def observe(files, number, manifest):
        opened.append(number)
        return original(files, number, manifest)
    monkeypatch.setattr(R,"verify_run",observe)
    protected = {p for number in R.TEST for p in R.paths(root / "raw/kt-semg", number)}
    path_open = Path.open
    def no_test_reads(p, *args, **kwargs):
        assert p not in protected
        return path_open(p, *args, **kwargs)
    with monkeypatch.context() as during_fit:
        during_fit.setattr(Path, "open", no_test_reads)
        assert R.main(["fit",*args]) == 0
    gate = json.loads(capsys.readouterr().out)["gate_sha256"]
    assert opened == [*R.FIT,*R.SELECT]
    opened.clear()
    with pytest.raises(ValueError,match="digest"):
        R.main(["test",*args,"--gate-sha256","wrong"])
    assert not opened
    assert R.main(["test",*args,"--gate-sha256",gate]) == 0
    res = json.loads(capsys.readouterr().out)
    assert opened == list(R.TEST)
    assert res["baseline"]["true"] == res["gated"]["true"] == 6*keys
    assert res["gated"]["detected"] <= res["baseline"]["detected"]
    assert res["oracle_cer"]["segments"] == res["detected_cer"]["segments"] == 6
    assert res["oracle_cer"]["chars"] == res["detected_cer"]["chars"] == 6*keys
    assert res["gated"]["f1"] == 2*res["gated"]["tp"]/(res["gated"]["true"]+res["gated"]["detected"])
    opened.clear()
    assert R.main(["test",*args,"--gate-sha256",gate]) == 0
    assert json.loads(capsys.readouterr().out) == res and not opened
    (root/"raw/kt-semg/run24_ts.txt").write_text("changed")
    with pytest.raises(ValueError,match="bindings"):
        R.main(["test",*args,"--gate-sha256",gate])
    assert not opened


def test_denied_without_opt_in(tmp_path):
    with pytest.raises(SystemExit) as error:
        R.main(["fit","--data-root",str(tmp_path)])
    assert error.value.code == 2
    assert not list(tmp_path.iterdir())


def test_interrupted_selection_reuses_single_fit(generated, monkeypatch):
    root, _ = generated
    args = ["fit", "--execute-reviewed-study", "--data-root", str(root)]
    work = root / "derived/p4-12-onset-activity"
    trained = []
    original = R.train

    def observe(runs):
        result = original(runs)
        trained.append(result)
        return result

    monkeypatch.setattr(R, "train", observe)
    verify = R.verify_run

    def interrupt(files, number, manifest):
        if number in R.SELECT:
            raise InterruptedError("generated interruption")
        verify(files, number, manifest)

    with monkeypatch.context() as once:
        once.setattr(R, "verify_run", interrupt)
        with pytest.raises(InterruptedError):
            R.main(args)
    assert not (work / "gate.json").exists()
    assert R.main(args) == 0
    assert len(trained) == 1
    w, b, thresholds = trained[0]
    rows = []
    for number in R.SELECT:
        with np.load(work / f"fit-features-{number}.npz") as z:
            rows.append(R.PeakRun(z["truth"], z["peaks"], z["features"]))
    gate = json.loads((work / "gate.json").read_bytes())
    assert gate["w"] == w.tolist() and gate["b"] == b
    assert gate["threshold"] == R.select(rows, w, b, thresholds)


@pytest.mark.parametrize("stop", ["cap", "interruption"])
def test_held_out_attempt_cannot_restart(generated, monkeypatch, stop):
    root, _ = generated
    work = root / "derived/p4-12-onset-activity"
    args = ["--execute-reviewed-study", "--data-root", str(root)]
    R.main(["fit", *args])
    evaluate = R.evaluate
    seen = []

    def run(*values):
        seen.append(values[1])
        result = evaluate(*values)
        if stop == "interruption":
            raise InterruptedError("generated interruption")
        monkeypatch.setattr(R, "peak_memory", lambda: 2 * 1024**3)
        return result

    monkeypatch.setattr(R, "evaluate", run)
    args = ["test", *args, "--gate-sha256", R.sha(work / "gate.json")]
    with pytest.raises((R.BudgetExceeded, InterruptedError)):
        R.main(args)
    monkeypatch.setattr(R, "peak_memory", lambda: 1)
    monkeypatch.setattr(R, "verify_run", lambda *a: pytest.fail("reopened a test run"))
    with pytest.raises(RuntimeError, match="cap" if stop == "cap" else "interrupted"):
        R.main(args)
    assert seen == [R.TEST[0]]
    assert not (work / "results.json").exists()


@pytest.mark.parametrize("operation", ["train", "select"])
def test_ambiguous_development_attempt_is_terminal(generated, monkeypatch, operation):
    root, _ = generated
    args = ["fit", "--execute-reviewed-study", "--data-root", str(root)]
    original = getattr(R, operation)
    def interrupted(*values):
        original(*values)
        raise InterruptedError("generated interruption")
    monkeypatch.setattr(R, operation, interrupted)
    with pytest.raises(InterruptedError):
        R.main(args)
    monkeypatch.setattr(R, "verify_run", lambda *a: pytest.fail("reopened a development run"))
    with pytest.raises(RuntimeError, match="interrupted"):
        R.main(args)
    assert not (root / "derived/p4-12-onset-activity/gate.json").exists()


def test_silent_reference_and_eof_tail():
    decoder = SimpleNamespace(t_now=2.0, collected=[([{"text": "a"}], 0., 1.),
                                                   ([{"text": "tail"}], 1.8, 2.)])
    measure = R.align_output(decoder, np.array([1., 1.5]), ["a", "bb"])
    assert (measure["segments"], measure["empty"], measure["edits"], measure["eof_outside_roster"]) == (2, 1, 2, 1)
    decoder.collected[-1] = ([], 1.7, 1.8)
    with pytest.raises(ValueError, match="reference end"):
        R.align_output(decoder, np.array([1., 1.5]), ["a", "bb"])


def test_resource_limits(monkeypatch):
    monkeypatch.setattr(R.time, "time", lambda: 1000)
    monkeypatch.setattr(R, "peak_memory", lambda: 1)
    with pytest.raises(RuntimeError, match="cap"):
        R.budget(1000, previous=14400)
    monkeypatch.setattr(R, "peak_memory", lambda: 2 * 1024**3)
    with pytest.raises(RuntimeError, match="cap"):
        R.budget(1000)
