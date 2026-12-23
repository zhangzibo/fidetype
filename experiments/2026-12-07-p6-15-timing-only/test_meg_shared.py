"""Generated blocks only. No private cache, stream, weights or roster access."""
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pytest


spec = importlib.util.spec_from_file_location("meg_shared", Path(__file__).with_name("meg_shared.py"))
meg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(meg)


@pytest.fixture
def generated(monkeypatch):
    monkeypatch.setattr(meg, "CHANNELS", 2)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        cache = root / "cache"
        cache.mkdir()
        people = {"S1": "a", "S10": "a", "S2": "b"}
        rows = []
        for ordinal, s in enumerate(people):
            path = cache / (s + ".npz")
            x = np.random.default_rng(ordinal).normal(0, .05, (2, 700)).astype(np.float16)
            segments = []
            for i, split in enumerate(["train"] * 4 + ["val", "test", "test"]):
                # Include a dropped key, overlapping windows, a left edge and a training prompt.
                first = i * 100
                start = max(0, first - 40)
                segments.append(dict(start_sample=start, end_sample=min(x.shape[1], first + 62 + 51),
                                     key_samples=[first + k - start for k in (0, 2, 40, 62)],
                                     key_chars=["a", "?", "b", "a"], trial_idx=i, split=split,
                                     is_training=i == 6,
                                     target_text={"train": "aa", "val": "ae", "test": "ai"}[split]))
                x[0, i*100:i*100+5] += 3
                x[1, i*100+40:i*100+45] += 3
            side = dict(subject=s, participant=people[s], session="ses1", block="block1",
                        n_times=x.shape[1], sfreq=100., segments=segments)
            path.with_suffix(".json").write_text(json.dumps(side))
            np.savez(path, data=x, sfreq=100., ch_names=["x", "y"], ch_types=["mag", "mag"],
                     ch_pos=np.zeros((2, 3)))
            rows.append(dict(subject=s, noise_ordinal=ordinal, npz=str(path)))
        totals = dict(train=36, val=9, test=9)
        monkeypatch.setitem(meg.BINDINGS, "meg_roster", lambda _: (rows, people, totals))
        reference = {s: dict(n_keys=3, key_acc=0.) for s in people}
        reference["all"] = dict(n_keys=9, key_acc=0.)
        old = dict(decoder_metrics={k: dict(val=reference, test=reference) for k in ("lr", "mlp", "real")},
                   model_selection={}, chosen_model="lr", subjects={s: dict(lr_lam=0) for s in people},
                   mlp=dict(best_epoch=-1))
        monkeypatch.setattr(meg, "_historical", lambda: old)
        yield cache, root / "run", rows, people, totals, old


def hashes(rows):
    return {p: meg._file_hash(p) for r in rows
            for p in (Path(r["npz"]), Path(r["npz"]).with_suffix(".json"))}


def test_pinned_historical_recipe():
    old = meg._historical()
    assert meg.CONFIG["seed"] == 0
    assert meg.CONFIG["mlp"]["epochs"] == 40
    assert meg.CONFIG["window_s"] == [-.2, .3] and meg.CONFIG["n_bins"] == 10
    assert set(old["model_selection"]) == {"lr", "mlp"}


def test_pairing_ordinals_and_grouped_cv(generated, monkeypatch):
    _, _, rows, _, _, _ = generated
    row = rows[1]
    fingerprints = hashes(rows)
    real, noise = [meg._trials([row], "a", arm, fingerprints) for arm in meg.ARMS]
    assert len(real) == len(noise) == 6
    for a, b in zip(real, noise, strict=True):
        assert a.trial_id == b.trial_id and a.split == b.split
        np.testing.assert_array_equal(a.labels, b.labels)
    continuous = meg.timing_only.noise_samples(1, 0, 700, 2).T
    np.testing.assert_array_equal(noise[0].features, meg.keys.window_features(continuous, [0, 40, 62], 100))
    original = meg.keys.fit_logreg_cv
    seen = []

    def check(x, y, groups, **options):
        np.testing.assert_array_equal(groups, np.repeat(np.arange(4), 3))
        assert options == dict(lams=meg.CONFIG["lr_lams"], n_folds=3, seed=0)
        seen.append(y.copy())
        return original(x, y, groups, **options)

    monkeypatch.setattr(meg.keys, "fit_logreg_cv", check)
    for trials in (real, noise):
        score = meg._regression(trials)
        assert score["val"][0] == score["test"][0] == 3
    np.testing.assert_array_equal(*seen)


@pytest.mark.parametrize("arm", meg.ARMS)
@pytest.mark.parametrize("damage, reason", [
    ("shared_target", "sentence split"), ("normalized_target", "sentence split"),
    ("negative_start", "geometry"), ("past_end", "geometry"), ("empty", "geometry"),
    ("negative_offset", "geometry"), ("at_end", "geometry"), ("past_recording", "geometry"),
    ("fraction", "geometry"), ("bool", "geometry"), ("wrong_start", "padding"),
    ("wrong_end", "padding"), ("same_windows", "different splits"),
])
def test_bad_sidecar_stops_before_extraction(generated, monkeypatch, arm, damage, reason):
    _, _, rows, _, _, _ = generated
    path = Path(rows[0]["npz"]).with_suffix(".json")
    side = json.loads(path.read_bytes())
    train, *_, val, test, prompt = side["segments"]
    if damage == "shared_target":
        val["target_text"] = test["target_text"] = train["target_text"]
    elif damage == "normalized_target":
        test["target_text"] = train["target_text"].upper()
    elif damage == "negative_start":
        train["start_sample"] = -1
    elif damage == "past_end":
        prompt["end_sample"] = side["n_times"] + 1
    elif damage == "empty":
        test["end_sample"] = test["start_sample"]
    elif damage == "negative_offset":
        test["key_samples"][1] = -1  # dropped key still belongs to the segment
    elif damage == "at_end":
        test["key_samples"][-1] = test["end_sample"] - test["start_sample"]
    elif damage == "past_recording":
        test["key_samples"][-1] = side["n_times"] - test["start_sample"]
    elif damage == "fraction":
        test["key_samples"][0] = 40.5
    elif damage == "bool":
        train["key_samples"][0] = False
    elif damage == "wrong_start":
        test["start_sample"] = 0
    elif damage == "wrong_end":
        test["end_sample"] -= 1
    else:
        # Both segments have valid padding, but point at identical key windows.
        for field in ("start_sample", "end_sample", "key_samples"):
            test[field] = train[field]
    path.write_text(json.dumps(side))

    def unexpected(*args, **kwargs):
        pytest.fail("invalid metadata reached signal processing")

    monkeypatch.setattr(meg.preprocess, "load_cached_block", unexpected)
    monkeypatch.setattr(meg.timing_only, "noise_samples", unexpected)
    monkeypatch.setattr(meg.keys, "trials_from_segments", unexpected)
    with pytest.raises(ValueError, match=reason):
        meg._trials(rows[:1], "a", arm, hashes(rows))


@pytest.mark.parametrize("damage", ["unit", "signal", "sidecar", "duplicate"])
def test_refuse_changed_inputs(generated, monkeypatch, damage):
    _, _, rows, _, _, _ = generated
    path = Path(rows[0]["npz"])
    expected = hashes(rows)
    if damage == "unit":
        cut = meg.keys.trials_from_segments

        def corrupt(*args):
            trials = cut(*args)
            trials[5].labels[0] += 1
            return trials

        monkeypatch.setattr(meg.keys, "trials_from_segments", corrupt)
    elif damage == "duplicate":
        rows = [rows[0]] * 2
    else:
        target = path if damage == "signal" else path.with_suffix(".json")
        target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(ValueError, match="mismatch|changed|duplicate"):
        meg._trials(rows[:2], "a", "real", expected)


def test_selection_and_person_clusters(generated):
    _, _, _, people, totals, old = generated
    stats = {}
    for arm in meg.ARMS:
        stats[arm] = dict(best_epoch=-1)
        for kind in meg.MODELS:
            stats[arm][kind] = {s: dict(val=[3, 1], test=[3, 0], losses=[3.], lam=0) for s in people}
    assert meg._select(stats["real"], list(people))[0] == "lr"
    stats["real"]["mlp"]["S1"]["losses"] = [2.9]
    stats["real"]["mlp"]["S1"]["test"][1] = 1
    stats["real"]["mlp"]["S10"]["test"][1] = 3
    stats["real"]["lr"]["S1"]["test"][1] = 3
    stats["timing_only"]["lr"]["S2"]["val"][1] = 2
    stats["timing_only"]["lr"]["S2"]["losses"] = [30.]
    stats["timing_only"]["lr"]["S2"]["test"][1] = 2
    report = meg._report(stats, people, totals, old)
    assert report["chosen"] == {"real": "mlp", "timing_only": "lr"}
    assert report["comparisons"]["selected"] == meg.timing_only.paired_accuracy([(6, 4, 0), (3, 0, 2)])
    assert "chosen_model" in report["real_mismatches"]
    assert "selected.test.accuracy" in report["real_mismatches"]
    assert report["historical_signal_identity"] == "unverified"
    stats["timing_only"]["lr"]["S1"]["test"][0] -= 1
    with pytest.raises(ValueError, match="denominator"):
        meg._report(stats, people, totals, old)


def test_streamed_fit_matches_eager_original(generated):
    torch = pytest.importorskip("torch")
    torch.set_num_threads(1)
    _, _, rows, people, _, _ = generated
    subjects = ["S1", "S2", "S10"]
    trials = {r["subject"]: meg._trials([r], people[r["subject"]], "real", hashes(rows)) for r in rows}
    actual, epoch = meg._shared(subjects, trials.__getitem__)
    hp = {k: v for k, v in meg.CONFIG["mlp"].items() if k != "enabled"}
    data = {s: meg.M2["stack"]([t for t in trials[s] if t.split == "train"]) for s in subjects}
    model = meg.keys.SharedMLPDecoder(20, subjects, device="cpu", seed=0, **hp).fit(data)
    assert epoch == model.best_epoch
    for s in subjects:
        for trial in trials[s][-2:]:
            lp = model.predict_log_proba(s, trial.features)
            assert actual[s][trial.split] == [3, int((lp.argmax(1) == trial.labels).sum())]
            if trial.split == "val":
                assert actual[s]["losses"] == [-float(lp[np.arange(3), trial.labels].sum())]


def test_resume_after_shared_fit_and_partial_lr(generated, monkeypatch):
    pytest.importorskip("torch")
    cache, work, rows, _, _, _ = generated
    fit = meg._regression
    calls = []

    def interrupt(trials):
        calls.append(trials[0].subject)
        if len(calls) == 5:
            raise InterruptedError
        return fit(trials)

    monkeypatch.setattr(meg, "_regression", interrupt)
    with pytest.raises(InterruptedError):
        meg.run(cache, work)
    assert calls == ["S1", "S2", "S10", "S1", "S2"]
    assert not (work / "aggregate.json").exists()
    result = meg.run(cache, work, resume=True)
    assert calls[5:] == ["S2", "S10"]
    assert all(c["n"] == 9 and c["clusters"] == 2 for c in result["comparisons"].values())
    monkeypatch.setattr(meg, "_regression", fit)
    assert meg.run(cache, work.parent / "other") == result
    monkeypatch.setattr(meg, "_trials", lambda *a: pytest.fail("repeated a finished fit"))
    assert meg.run(cache, work, resume=True) == result
    assert json.loads((work / "aggregate.json").read_bytes()) == result
    assert set(p.name for p in work.iterdir()) == {"progress.json", "aggregate.json"}
    checkpoint = work / "progress.json"
    raw = checkpoint.read_bytes()
    doc = json.loads(raw)
    doc["stats"]["real"]["lr"]["S1"]["val"][1] = 12
    checkpoint.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="changed"):
        meg.run(cache, work, resume=True)
    checkpoint.write_bytes(raw)
    path = Path(rows[0]["npz"])
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="changed"):
        meg.run(cache, work, resume=True)
