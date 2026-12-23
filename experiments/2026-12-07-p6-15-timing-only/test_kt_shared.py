"""Generated KT recordings, policy outputs and historical cards only."""
from datetime import datetime
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from fidetype.adapters import kt_semg as K
from fidetype.benchmark import scorecard, tracks
from fidetype.benchmark.__main__ import main as score_cli
from fidetype.benchmark.submission import SubmissionError
from fidetype.benchmark.timing_evidence import DECODERS, ReferenceDigest, run_binding

spec = importlib.util.spec_from_file_location("kt_shared", Path(__file__).with_name("kt_shared.py"))
kt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kt)


def recording(raw, i, samples=650):
    base = raw / f"run{i}"
    header = "Time\t" + "\t".join(f"c{j}" for j in range(32))
    rng = np.random.default_rng(i)
    np.savetxt(base.with_suffix(".csv"), rng.integers(0, 10, (samples, 33)),
               fmt="%d", delimiter="\t", header=header, comments="")
    clock = K.start_unix(datetime(2020, 9, 13, 8, 26, 40), -4)
    (raw / f"run{i}_ts.txt").write_text("2020-09-13 08:26:40")
    end = samples / K.SAMPLE_RATE_HZ
    times = [0, .051, .051, .13, .141, .151, end-.022, end-.0001]
    (raw / f"run{i}_keys.txt").write_text("".join(
        f"{c} {clock + t:.6f}\n" for c, t in zip("aba1!cab", times)
    ))


@pytest.mark.parametrize("chunk", [701, 32768, 1 << 20])
def test_exact_stream_parity_clipping_overlap_and_tail(tmp_path, monkeypatch, chunk):
    recording(tmp_path, 1, 4201)
    csv = tmp_path / "run1.csv"
    head, rest = csv.read_bytes().split(b"\n", 1)
    csv.write_bytes(head + b"\n  \r\n" + rest.rstrip())
    run = tracks.local_units(kt.TRACK, tmp_path)[0]
    labels, whole = kt.emg.kt_features(run, 7)
    monkeypatch.setattr(kt, "CHUNK", chunk)
    cached, arms = kt.cached_pair(tmp_path, run, 7, "split")
    np.testing.assert_array_equal(cached, labels)
    assert -1 in labels
    for actual, expected in zip(arms, whole):
        np.testing.assert_array_equal(actual, expected)
    with np.load(next(tmp_path.glob("*.npz"))) as record:
        identity = json.loads(record["identity"].item())
        assert identity["samples"] == 4201 and identity["offset_hours"] == -4


@pytest.fixture
def archive(tmp_path, monkeypatch):
    for key in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(key, "-1")
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        monkeypatch.setenv(key, "1")
    raw = tmp_path / "raw" / kt.TRACK
    raw.mkdir(parents=True)
    for i in range(1, 11):
        recording(raw, i)
    split = tracks.make_split(kt.TRACK, tracks.local_units(kt.TRACK, raw))
    monkeypatch.setattr(tracks, "load_split", lambda track: split)
    folder = tmp_path / "derived/p6-02-scorer"
    rows = scorecard.build_truth(kt.TRACK, raw, split=split)
    truth_file = folder / "truth/kt-semg.jsonl"
    scorecard.write_truth(truth_file, kt.TRACK, rows[::-1])
    truth = scorecard.read_truth(truth_file, kt.TRACK, split)
    monkeypatch.setattr(kt, "CARDS", tmp_path / "cards")
    kt.CARDS.mkdir()
    pins = {}
    for policy in kt.SUBMISSIONS:
        guard = policy == "guard"
        man = scorecard.manifest_dict(
            kt.TRACK, {"name": DECODERS[kt.TRACK][0], "version": "fixture", "weights_licence": "MIT",
                       "training_regime": "cross-session"},
            regime="cross-session", policy={"name": policy},
            controls={k: "generated" for k in scorecard.CONTROL_KINDS},
        )
        outputs = [scorecard.unit_row(r["unit"], [r["text"], "KeyB"] if guard else [r["text"]],
                                      action="offer" if guard else "commit") for r in rows]
        sub = scorecard.write_submission(folder / "submissions" / (kt.PREFIX + policy), man, outputs,
                                         {k: outputs for k in scorecard.CONTROL_KINDS})
        pins[policy] = run_binding(sub, split)["submission_sha256"]
        card = scorecard.score(kt.TRACK, sub, truth, B=2000, seed=0, split=split)
        kt.write_json(kt.CARDS / (sub.name + ".json"), kt.to_jsonable(card))
    monkeypatch.setattr(kt, "SUBMISSIONS", pins)
    monkeypatch.setattr(kt, "TEST_KEYS", 42)
    monkeypatch.setattr(kt, "IN_VOCAB", 36)
    monkeypatch.setattr(kt, "HISTORY", tmp_path / "history.json")
    refs = ReferenceDigest()
    for r in rows:
        refs.add(r["unit"], tracks.group_hash(kt.TRACK, r["group"]), r["text"])
    counts = kt.emg.kt_counts(raw, split, ReferenceDigest())
    kt.write_json(kt.HISTORY, dict(n_train_keys=6, n_cal=3, n_test=6,
                                   test_key_accuracy=sum(c[1] for c in counts) / 36))
    return tmp_path, counts, refs.digest()


def command(root):
    return ["--root", str(root), "--run", "fixture"]


def work(root):
    return root / "derived" / kt.HERE.name / "kt-fixture"


def test_resume_one_fit_per_arm_and_both_score_commands(archive, monkeypatch):
    root, expected, digest = archive
    original = {p: kt.sha(p) for p in kt.CARDS.iterdir()}
    fits, reads = [], []
    fit = K.LdaKeyDecoder.fit
    stream = kt.stream_pair

    def fit_once(x, y, shrinkage):
        fits.append(shrinkage)
        return fit(x, y, shrinkage=shrinkage)

    def interrupt(path, ordinal, *args):
        if reads == [0]:
            reads.append("stop")
            raise InterruptedError
        reads.append(ordinal)
        return stream(path, ordinal, *args)

    monkeypatch.setattr(K.LdaKeyDecoder, "fit", staticmethod(fit_once))
    monkeypatch.setattr(kt, "stream_pair", interrupt)
    monkeypatch.setattr(K, "read_emg_csv", lambda *_: pytest.fail("whole CSV"))
    with pytest.raises(InterruptedError):
        kt.main(command(root))
    dest = work(root) / "result"
    assert not dest.exists() and not fits
    assert kt.main(command(root)) == 0
    assert reads == [0, "stop", 4, 5, 6, 7, 8, 9] and fits == [.1, .1]
    assert all(kt.sha(p) == h for p, h in original.items())
    comparison = json.loads((dest / "comparison.json").read_bytes())
    assert comparison["historical_checks_passed"]
    assert comparison["in_vocabulary_diagnostic"] == kt.timing_only.paired_accuracy(expected)
    assert comparison["card_diagnostic"]["n"] == 42
    _, truth, folders, _, _ = kt.admission(root)
    for policy, folder in folders.items():
        evidence = dest / (policy + "-evidence.json")
        content = json.loads(evidence.read_bytes())
        assert content["binding"]["submission_sha256"] == kt.SUBMISSIONS[policy]
        assert content["reference_sha256"] == digest
        assert content["counts"] == [[n+1, a, b] for n, a, b in expected]
        out = root / (policy + ".json")
        rc = score_cli(["score", kt.TRACK, str(folder), "--truth", str(root / "derived/p6-02-scorer/truth/kt-semg.jsonl"),
                        "--timing-evidence", str(evidence), "--out", str(out), "--B", "2000", "--seed", "0"])
        actual = json.loads(out.read_bytes())
        assert rc == int(actual["status"] != "scored")
        assert actual == json.loads((dest / (policy + "-card.json")).read_bytes())
    with pytest.raises(SubmissionError):
        scorecard.score(kt.TRACK, folders["guard"], truth, timing_evidence=dest / "always-commit-evidence.json")
    with pytest.raises(FileExistsError):
        kt.main(command(root))


def test_metadata_only_and_reject_drift_before_extraction(archive, monkeypatch):
    root, _, _ = archive
    opened = Path.open

    def no_signal(self, *a, **kw):
        assert self.suffix != ".csv"
        return opened(self, *a, **kw)

    monkeypatch.setattr(Path, "open", no_signal)
    assert kt.main(["--root", str(root), "--check"]) == 0
    assert not work(root).exists()
    split, _, folders, _, _ = kt.admission(root)
    path = folders["always-commit"] / "controls/zeros.jsonl"
    path.write_bytes(path.read_bytes().replace(b"KeyA", b"KeyZ", 1))
    with pytest.raises(ValueError, match="registered policy"):
        kt.main(command(root))
    monkeypatch.setitem(kt.SUBMISSIONS, "always-commit", run_binding(folders["always-commit"], split)["submission_sha256"])
    with pytest.raises(ValueError, match="top choice"):
        kt.main(command(root))


def test_same_size_signal_drift_and_damaged_checkpoint(tmp_path):
    recording(tmp_path, 1)
    run = tracks.local_units(kt.TRACK, tmp_path)[0]
    kt.cached_pair(tmp_path, run, 2, "split")
    path = Path(run.ref["csv"])
    path.write_bytes(path.read_bytes().replace(b"\t2\t", b"\t8\t", 1))
    with pytest.raises(ValueError, match="inputs changed"):
        kt.cached_pair(tmp_path, run, 2, "split")
    next(tmp_path.glob("*.npz")).write_bytes(b"broken")
    with pytest.raises(ValueError, match="damaged"):
        kt.cached_pair(tmp_path, run, 2, "split")


@pytest.mark.parametrize("field", ["ts", "keys"])
def test_interrupted_alignment_change_then_resume(tmp_path, monkeypatch, field):
    recording(tmp_path, 1)
    csv = tmp_path / "run1.csv"
    header, rows = csv.read_bytes().split(b"\n", 1)
    csv.write_bytes(header + b"\n" + rows * 5)  # both clock alignments are admissible
    run = tracks.local_units(kt.TRACK, tmp_path)[0]
    path = Path(run.ref[field])
    before = path.read_bytes()
    after = before.replace(b":40", b":39") if field == "ts" else before.replace(b"a ", b"b ", 1)
    assert before != after
    align = kt.emg.kt_alignment

    def change_after_alignment(*args):
        result = align(*args)
        path.write_bytes(after)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(kt.emg, "kt_alignment", change_after_alignment)
        with pytest.raises(ValueError, match="alignment metadata changed"):
            kt.cached_pair(tmp_path, run, 0, "split")
    assert not list(tmp_path.glob("*.npz"))

    labels, arms = kt.cached_pair(tmp_path, run, 0, "split")
    expected_labels, expected = kt.emg.kt_features(run, 0)
    np.testing.assert_array_equal(labels, expected_labels)
    for arm, clean in zip(arms, expected):
        np.testing.assert_array_equal(arm, clean)

    # Changing metadata while a valid checkpoint loads must also stop reuse.
    load = np.load

    def change_during_load(*args, **kwargs):
        path.write_bytes(before)
        return load(*args, **kwargs)

    monkeypatch.setattr(np, "load", change_during_load)
    with pytest.raises(ValueError, match="alignment metadata changed"):
        kt.cached_pair(tmp_path, run, 0, "split")
    with pytest.raises(ValueError, match="inputs changed"):
        kt.cached_pair(tmp_path, run, 0, "split")


def test_reject_clock_change_during_extraction_before_checkpoint(tmp_path, monkeypatch):
    recording(tmp_path, 1)
    run = tracks.local_units(kt.TRACK, tmp_path)[0]
    stream = kt.stream_pair

    def change_during_extraction(*args):
        arms = stream(*args)
        Path(run.ref["ts"]).write_text("2020-09-13 08:26:39")
        return arms

    monkeypatch.setattr(kt, "stream_pair", change_during_extraction)
    with pytest.raises(ValueError, match="alignment metadata changed"):
        kt.cached_pair(tmp_path, run, 0, "split")
    assert not list(tmp_path.glob("*.npz"))


def test_invalid_csv_stops_before_checkpoint(tmp_path):
    recording(tmp_path, 1)
    run = tracks.local_units(kt.TRACK, tmp_path)[0]
    path = Path(run.ref["csv"])
    original = path.read_bytes()
    for bad in (original.replace(b"Time", b"Bad", 1), original + b"1\t2\n",
                original.replace(b"\t2\t", b"\tnan\t", 1)):
        path.write_bytes(bad)
        with pytest.raises(ValueError):
            kt.cached_pair(tmp_path, run, 0, "split")
        assert not list(tmp_path.glob("*.npz"))


def test_stop_before_fit_on_identity_or_reference_drift(archive, monkeypatch):
    root, _, _ = archive
    split, _, folders, _, _ = kt.admission(root)
    path = folders["guard"] / "submission.json"
    old = path.read_bytes()
    with monkeypatch.context() as patch:
        changed = json.loads(old)
        changed["decoder"]["version"] = "another"
        path.write_text(json.dumps(changed))
        patch.setitem(kt.SUBMISSIONS, "guard", run_binding(folders["guard"], split)["submission_sha256"])
        with pytest.raises(ValueError, match="registered policy"):
            kt.main(command(root))
    path.write_bytes(old)
    truth = root / "derived/p6-02-scorer/truth/kt-semg.jsonl"
    rows = [json.loads(line) for line in truth.read_text().splitlines()]
    rows[-1]["text"] = rows[-1]["text"].replace("KeyA", "KeyC")
    truth.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(ValueError, match="reference mismatch"):
        kt.main(command(root))
    assert not work(root).exists()


def test_historical_mismatch_is_retained_and_flagged(archive):
    root, _, _ = archive
    h = json.loads(kt.HISTORY.read_bytes())
    kt.HISTORY.write_text(json.dumps(dict(h, test_key_accuracy=.123)))
    p = kt.CARDS / (kt.PREFIX + "guard.json")
    p.write_text(json.dumps(dict(json.loads(p.read_bytes()), metrics={})))
    assert kt.main(command(root)) == 1
    report = json.loads((work(root) / "result/comparison.json").read_bytes())
    assert not report["historical_checks_passed"] and not report["real_matches_history"]
    assert not report["policies"]["guard"]["metrics_match"]
    assert report["policies"]["always-commit"]["metrics_match"]


def test_recheck_after_scoring(archive, monkeypatch):
    root, _, _ = archive
    original = scorecard.score

    def score(*a, **kw):
        result = original(*a, **kw)
        if a[1].name.endswith("__always-commit"):
            with (a[1].parent / (kt.PREFIX + "guard") / "units.jsonl").open("a") as dst:
                dst.write("\n")
        return result

    monkeypatch.setattr(scorecard, "score", score)
    with pytest.raises(ValueError, match="registered policy"):
        kt.main(command(root))
    assert not (work(root) / "result").exists()
