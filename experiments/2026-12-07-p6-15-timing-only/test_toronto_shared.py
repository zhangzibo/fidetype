"""Synthetic RHD and generated policy archives. Never open the private corpus."""
import json
from pathlib import Path
from runpy import run_path

import numpy as np
import pytest

from fidetype.benchmark import scorecard, tracks
from fidetype.benchmark.submission import SubmissionError
from fidetype.benchmark.timing_evidence import DECODERS, ReferenceDigest, run_binding

HERE = Path(__file__).resolve().parent
local = run_path(str(HERE / "live_bindings.py"))["local"]
ts = local("toronto_shared")
TRACK = ts.TRACK


@pytest.fixture
def generated(tmp_path, monkeypatch):
    for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(k, "-1")
    for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        monkeypatch.setenv(k, "1")
    raw = tmp_path / "raw" / TRACK / "extracted"
    raw.parent.mkdir(parents=True)
    local("test_emg_card").toronto_fixture(raw)
    corpus = tmp_path / "lm/eng_tatoeba_heldout.txt"
    corpus.parent.mkdir()
    corpus.write_text("\n".join("a"*i + " " + "a"*12 for i in range(1, 19)))
    prep = ts.EMG.module(ts.EMG.TORONTO / "prep.py")
    prep.RAW, prep.CACHE = raw, tmp_path / "cache" / TRACK / "v1"
    prep.main()
    opts = dict(cache=str(prep.CACHE), sentences=str(corpus))
    units = tracks.local_units(TRACK, raw, **opts)
    split = tracks.make_split(TRACK, units)
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    archive = tmp_path / "derived/p6-02b-v02-entries"
    rows = scorecard.build_truth(TRACK, raw, split=split, **opts)
    truth_file = archive / "truth/toronto-semg.jsonl"
    scorecard.write_truth(truth_file, TRACK, rows[::-1])
    truth = scorecard.read_truth(truth_file, TRACK, split)
    monkeypatch.setattr(ts, "ROSTER", (32, 96, len(rows), sum(len(r["text"]) for r in rows), 4))
    monkeypatch.setattr(ts, "CARDS", tmp_path / "cards")
    ts.CARDS.mkdir()
    pins = {}
    for regime, name in ts.REGIMES.items():
        pins[regime] = []
        for policy in ts.POLICIES:
            manifest = scorecard.manifest_dict(
                TRACK, dict(name=DECODERS[TRACK][0], version="fixture", weights_licence="MIT",
                            training_regime=name),
                policy=dict(name=policy), regime=name, controls={k: "synthetic" for k in scorecard.CONTROL_KINDS})
            outputs = [scorecard.unit_row(r["unit"], [r["text"]],
                                           action="commit" if policy == "always-commit" else "offer")
                       for r in rows]
            stem = f"{TRACK}__cnn-{regime}__{policy}"
            folder = scorecard.write_submission(archive / "submissions" / stem, manifest, outputs,
                                                {k: outputs for k in scorecard.CONTROL_KINDS})
            pins[regime].append(run_binding(folder, split)["submission_sha256"])
            old = scorecard.score(TRACK, folder, truth, B=2000, seed=0, split=split)
            ts.write(ts.CARDS / (stem + ".json"), ts.to_jsonable(old))
    monkeypatch.setattr(ts, "PINS", pins)
    return tmp_path


@pytest.fixture
def short_trainer(monkeypatch):
    torch = pytest.importorskip("torch")
    torch.set_num_threads(1)
    monkeypatch.setenv("TORCH_FORCE_WEIGHTS_ONLY_LOAD", "1")
    load = ts.EMG.module

    def small(path):
        m = load(path)
        if path.name == "train.py":
            m.TC.update(epochs=2, batch_size=16, val_fraction=.35)
        return m

    monkeypatch.setattr(ts.EMG, "module", small)
    return small(ts.EMG.TORONTO / "train.py")


def test_metadata_only_and_policy_binding(generated, monkeypatch):
    opened = Path.open

    def no_rhd(p, *args, **kwargs):
        assert p.suffix != ".rhd"
        return opened(p, *args, **kwargs)

    monkeypatch.setattr(Path, "open", no_rhd)
    monkeypatch.setattr(ts.T, "read_rhd", lambda *_: pytest.fail("signal read"))
    assert ts.main(["--root", str(generated), "--check"]) == 0
    assert not (generated / "derived" / HERE.name).exists()
    inputs = ts.admission(generated)
    regime, folder, _, _ = next(iter(inputs["entries"].values()))
    path = folder / "controls/zeros.jsonl"
    path.write_bytes(path.read_bytes().replace(b"aaa", b"baa", 1))
    with pytest.raises(ValueError, match="archived policy"):
        ts.admission(generated)
    ts.PINS[regime][0] = run_binding(folder, inputs["split"])["submission_sha256"]
    with pytest.raises(ValueError, match="share decoder"):
        ts.admission(generated)


def test_changed_press_times_stop_before_fit(generated, monkeypatch):
    inputs = ts.admission(generated)
    work = generated / "work"
    work.mkdir()
    prep = ts.EMG.module(ts.EMG.TORONTO / "prep.py")
    original = prep.main

    def changed(**kw):
        original(**kw)
        path = prep.CACHE / "windows.npz"
        with np.load(path) as archive:
            arrays = dict(archive)
        arrays["t"][0] += .001
        np.savez(path, **arrays)

    monkeypatch.setattr(prep, "main", changed)
    with pytest.raises(ValueError, match="alignment"):
        ts.prepare(prep, "noise", work, inputs, "generated")
    assert not (work / "noise").exists()


@pytest.mark.parametrize("changed_arm", ["real", "noise"])
def test_source_drift_never_promotes_partial_pair(generated, short_trainer, monkeypatch, changed_arm):
    inputs = ts.admission(generated)
    work = generated / "work"
    work.mkdir()
    folds, people = short_trainer.splits(inputs["files"], inputs["fi"])
    history = generated / "runs/emg-toronto/splits.json"
    history.parent.mkdir(parents=True)
    ts.write(history, {"xsubject_fold_of": people, **{k: list(map(len, v)) for k, v in folds.items()}})
    source = inputs["recs"][0].path
    raw = source.read_bytes()
    module = ts.EMG.module
    prep = module(ts.EMG.TORONTO / "prep.py")
    original = prep.main
    calls = []

    def change_signal(*, replace_samples):
        arm = "noise" if replace_samples else "real"
        calls.append(arm)
        if arm == changed_arm:
            # Preserve the header, counters, file size, and every event label.
            start = len(raw) - 24 * 4608 + 512  # amplifier block at 512 ms
            source.write_bytes(raw[:start] + b"\x00\x80" * 2048 + raw[start + 4096:])
        original(replace_samples=replace_samples)

    with monkeypatch.context() as patch:
        patch.setattr(ts.EMG, "module", lambda path: prep)
        patch.setattr(prep, "main", change_signal)
        with pytest.raises(ValueError, match="source or implementation drift"):
            ts.measure(generated, work, inputs, short_trainer)
    assert changed_arm in calls
    assert not any((work / arm).exists() for arm in ("real", "noise"))
    assert not list(work.glob("prep-*/seal"))
    reference = generated / "cache" / TRACK / "v1/windows.npz"
    if changed_arm == "real":
        with np.load(next(work.glob("prep-*/windows.npz"))) as stale, np.load(reference) as clean:
            assert not np.array_equal(stale["X"], clean["X"])
    source.write_bytes(raw)

    class ReadyToFit(Exception):
        pass

    def check_clean_cache(trainer, arm, work, key, cache, test, inputs):
        assert arm == "real"
        with np.load(cache / "windows.npz") as actual, np.load(reference) as clean:
            np.testing.assert_array_equal(actual["X"], clean["X"])
        raise ReadyToFit

    monkeypatch.setattr(ts, "train_arm", check_clean_cache)
    with pytest.raises(ReadyToFit):
        ts.measure(generated, work, ts.admission(generated), short_trainer)
    assert all((work / arm / "seal").is_file() for arm in ("real", "noise"))
    key = json.loads((work / "inputs.json").read_bytes())
    cache = work / changed_arm
    if changed_arm == "real":
        # Even a self-consistent seal from the previous publication scheme is unsafe.
        ts.save(cache / "seal", key + "real", ts.sha(cache / "windows.npz").encode())
    else:
        (cache / "windows.npz").write_bytes(b"damaged")
    with pytest.raises(ValueError, match="binding|cache"):
        ts.measure(generated, work, ts.admission(generated), short_trainer)


def test_one_fit_per_arm_nine_cards_and_oracle_parity(generated, short_trainer, monkeypatch):
    inputs = ts.admission(generated)
    work = generated / "derived" / HERE.name / "toronto-registered-01"
    folds, people = short_trainer.splits(inputs["files"], inputs["fi"])
    history = generated / "runs/emg-toronto/splits.json"
    history.parent.mkdir(parents=True)
    history.write_text("{}")
    with pytest.raises(ValueError, match="fold assignment"):
        ts.verify_splits(generated, short_trainer, inputs)
    history.write_text(json.dumps({"xsubject_fold_of": people, **{k: list(map(len, v))
                                                                   for k, v in folds.items()}}))
    originals = {p: ts.sha(p) for p in ts.CARDS.iterdir()}
    fits = []
    run = short_trainer.run_one

    def count(name, *args):
        fits.append(name)
        return run(name, *args)

    monkeypatch.setattr(short_trainer, "run_one", count)
    load = ts.EMG.module
    with monkeypatch.context() as patch:
        patch.setattr(ts.EMG, "module", lambda p: short_trainer if p.name == "train.py" else load(p))
        command = ["--root", str(generated), "--run"]
        assert ts.main(command) == 0
        with pytest.raises(ValueError, match="already completed"):
            ts.main(command)
    assert fits == ["xsession", "calib_a", "xsubject_f0", "xsubject_f1", "xsubject_f2", "xsubject_f3"] * 2
    assert all(ts.sha(p) == h for p, h in originals.items())
    dest = work / "result"
    assert len(list(dest.glob("*-card.json"))) == 9
    assert len(list(dest.glob("*-evidence.json"))) == 9
    baseline = {}
    for regime, name in ts.REGIMES.items():
        scratch = generated / regime
        scratch.mkdir()
        refs = ReferenceDigest()
        counts = ts.EMG.toronto_counts(inputs["raw"], inputs["split"], inputs["corpus"], name, scratch, refs)
        baseline[regime] = (list(map(list, counts)), refs.digest())
    for stem, (regime, folder, bound, _) in inputs["entries"].items():
        path = dest / (stem + "-evidence.json")
        evidence = json.loads(path.read_bytes())
        assert evidence["binding"] == bound
        assert (evidence["counts"], evidence["reference_sha256"]) == baseline[regime]
        assert ts.to_jsonable(scorecard.score(TRACK, folder, inputs["truth"], split=inputs["split"],
                                             timing_evidence=path, B=2000, seed=0)) == json.loads(
                                                 (dest / (stem + "-card.json")).read_bytes())
    wrong = dest / (next(iter(inputs["entries"])) + "-evidence.json")
    with pytest.raises(SubmissionError):
        scorecard.score(TRACK, folder, inputs["truth"], split=inputs["split"], timing_evidence=wrong)


def test_resume_restores_epoch_best_rng_and_rejects_drift(generated, short_trainer, monkeypatch):
    inputs = ts.admission(generated)
    work = generated / "work"
    work.mkdir()
    trainer = short_trainer
    prep = ts.EMG.module(ts.EMG.TORONTO / "prep.py")
    key = ts.binding(inputs, trainer, prep)
    cache, _ = ts.prepare(prep, "real", work, inputs, key)
    trainer.CACHE = cache
    x, y, fi, files = trainer.load()
    sp = trainer.splits(files, fi)[0]["xsession"]
    args = ("xsession", sp, trainer.torch.from_numpy(x), y, files, fi)
    store = ts.save

    def interrupt(path, *values):
        store(path, *values)
        if path.suffix == ".epoch":
            raise InterruptedError

    with monkeypatch.context() as patch:
        patch.setattr(ts, "save", interrupt)
        with pytest.raises(InterruptedError):
            ts.fit_one(trainer, "real", work, key, *args)
    assert not list(work.glob("*.pred"))
    with pytest.raises(ValueError, match="binding"):
        ts.fit_one(trainer, "real", work, "changed", *args)
    ts.fit_one(trainer, "real", work, key, *args)
    assert "resume at epoch 1" in trainer.LOGF.read_text()
    clean = generated / "clean"
    clean.mkdir()
    ts.fit_one(trainer, "real", clean, key, *args)
    pred = next(work.glob("*.pred"))
    assert pred.read_bytes() == (clean / pred.name).read_bytes()
    monkeypatch.setattr(trainer, "run_one", lambda *a: pytest.fail("unexpected refit"))
    ts.fit_one(trainer, "real", work, key, *args)
    pred.write_bytes(pred.read_bytes()[:-1])
    with pytest.raises(ValueError, match="binding"):
        ts.fit_one(trainer, "real", work, key, *args)
    source = inputs["recs"][0].path
    raw = source.read_bytes()
    source.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
    assert ts.binding(inputs, trainer, prep) != key
