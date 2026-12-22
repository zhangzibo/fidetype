"""Generated Study A layouts and scores only."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("_confirm_replay", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
old_path = sys.path.copy()
proxy, c3, edf, adapter = run.modules()
sys.path[:] = old_path


def synthetic(n=2, seed=11):
    rng = np.random.default_rng(seed)
    cells = np.arange(72)
    masks = [cells // 8 == i for i in range(9)] + [cells % 8 == i for i in range(8)]
    groups = np.concatenate([rng.permutation(17) for _ in range(n * 7)])
    on = 205 + np.arange(n * 119) * 4
    eeg = rng.normal(size=(on[-1] + 205, 32)).astype("f4")
    trial, target = np.repeat(np.arange(n), 119), np.arange(n) * 11 % 72
    items = np.stack(masks)[groups]
    names = ["EEG_FP1", "EEG_FP2"] + [f"EEG_{i}" for i in range(30)]
    raw = adapter.P300Run(eeg, names, 256., [f"i{i}" for i in cells], (9, 8), on,
                          40 - groups, items, trial, items[np.arange(len(on)), target[trial]], target)
    sig, labels = adapter.run_signals(raw, flash_s=1 / 256)
    return raw, dict(signal=sig, labels=labels, units=["uV"] * len(labels), sample_rate=256.)


def test_generated_edf_matches_pinned_loader(tmp_path):
    raw, block = synthetic()
    path = adapter.write_edf(tmp_path / "generated.edf", block["signal"], block["labels"], 256)
    seen = set()
    actual = run.load(edf.read_edf(path), adapter, c3, seen, None)
    expected = c3.load_run(path)
    for key in ("post", "pre", "trial", "code", "rep", "y"):
        np.testing.assert_array_equal(actual[key], expected[key])
    for g in range(17):
        assert np.all(raw.flash_codes[actual["idx"][:, :, g]] == 40 - g)
    with pytest.raises(ValueError):
        run.load(edf.read_edf(path), adapter, c3, seen, None)
    with pytest.raises(ValueError):
        run.load(block, adapter, c3, set(), actual["channels"][::-1])


@pytest.mark.parametrize("bad", ["unit", "rate", "nonfinite", "target", "membership", "code",
                                 "collision", "early", "late", "outside", "layout", "binary"])
def test_invalid_recording(bad):
    raw, block = synthetic()
    sig, names = block["signal"], block["labels"]
    s = raw.flash_samples[0]
    if bad == "unit":
        block["units"][0] = "mV"
    elif bad == "rate":
        block["sample_rate"] += 0.01
    elif bad == "nonfinite":
        sig[0, 0] = np.inf
    elif bad == "target":
        sig[s + 1, names.index("CurrentTarget")] = 7
    elif bad == "membership":
        sig[s, names.index("StimulusType")] = 1 - raw.flash_is_target[0].item()
    elif bad == "code":
        sig[s, names.index("StimulusCode")] = 80
    elif bad == "collision":
        col = sig[:, names.index("StimulusCode")]
        col[col == 40] = 39
    elif bad == "early":
        block["signal"] = sig[1:]
    elif bad == "late":
        block["signal"] = sig[:-1]
    elif bad == "outside":
        sig[s, names.index("PhaseInSequence")] = 0
    elif bad == "layout":
        sig[s, 32] = 1 - sig[s, 32]
    else:
        sig[s, names.index("StimulusType")] = 2
    with pytest.raises((ValueError, KeyError)):
        run.load(block, adapter, c3, set(), None)


def test_manifest_numerical_roles_and_byte_checks(tmp_path):
    entries = []
    for p in range(13):
        for n in range(1, 11):
            phase = "Train" if n <= 5 else "Test"
            name = f"bigP3BCI-data/StudyA/p{p:02}/SE1/{phase}/RC/run{n:02}.edf"
            path = tmp_path / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(name.encode())
            entries.append(dict(name=name, sha256=hashlib.sha256(name.encode()).hexdigest()))
    roster = run.inventory(tmp_path, entries[::-1])
    assert [p.relative_to(tmp_path).as_posix() for runs in roster for p, _ in runs] == [
        e["name"] for e in entries]
    with pytest.raises(ValueError):
        run.inventory(tmp_path, [entries[1], *entries[1:]])
    path.write_bytes(b"changed")
    with pytest.raises(ValueError):
        run.inventory(tmp_path, entries)


def test_fits_match_parent_and_test_labels_cannot_change_scores():
    runs = [run.load(synthetic(n, seed)[1], adapter, c3, set(), None)
            for seed, n in enumerate([7, 7, 7, 7, 8] * 2)]
    for arm in run.ARMS:
        key = "pre" if arm == "pre-stimulus" else "post"
        names = runs[0]["channels"][:2 if arm == "artefact-only" else 32]
        model = c3.P300Detector(names, 256., c3.WIN_PRE if key == "pre" else c3.WIN_POST)
        cols = np.arange(len(names) * 16)
        expected = c3.evaluate(model, cols, c3.cat(runs[:4], key), c3.cat(runs[:4], "y"),
                               runs[4][key], runs[4]["y"], runs[5:], feat=key)
        metrics, scores = run.predict(runs, arm, c3)
        assert metrics[0] == pytest.approx(expected["auc"])
        if arm == "full":
            np.testing.assert_allclose(metrics[1:], [expected["ece"], expected["abstain_rate"],
                                                      *expected["avg_k_auc"]], rtol=0, atol=1e-12)
        expected_scores = np.concatenate([model.score_features(r[key][:, cols])[r["idx"]] for r in runs[5:]])
        np.testing.assert_allclose(scores["score"], expected_scores, atol=1e-12)
        changed = runs[:5] + [dict(r, y=~r["y"]) for r in runs[5:]]
        _, other = run.predict(changed, arm, c3)
        for name in scores:
            np.testing.assert_array_equal(scores[name], other[name])


def test_parent_check_enforces_all_averages():
    ref = {arm: {"auc": {"mean": .5}} for arm in run.ARMS}
    ref["full"].update(ece={"mean": .5}, abstain_rate={"mean": .5},
                       avg_k_auc={f"k{k}": {"mean": .5} for k in range(1, 8)})
    metrics = {arm: np.full((13, 10 if arm == "full" else 1), .5) for arm in run.ARMS}
    assert run.reproduce(metrics, ref)["full"]["k7"] == .5
    for name, column in (("full", 9), ("full", 2), ("pre-stimulus", 0), ("artefact-only", 0)):
        metrics[name][:, column] = .50000002
        with pytest.raises(ValueError):
            run.reproduce(metrics, ref)
        metrics[name][:, column] = .5


def test_fixed_votes_ambiguity_and_timing():
    p = np.zeros((5, 7, 17))
    p[:, :2, [8, 16]] = .5
    p[1, 1, 16] = np.nextafter(.5, 0)
    p[2, :2, 0] = 1
    p[3, 2:4, 9] = 1
    ab = np.zeros_like(p, bool)
    ab[4] = True
    v = proxy.votes(p, ab)
    np.testing.assert_array_equal(proxy.resolve(v, 1), [71, 71, -1, 71, -1])
    np.testing.assert_array_equal(proxy.resolve(v, 3), [71, 71, -1, -1, -1])
    np.testing.assert_array_equal(proxy.resolve(v, 7), [71, -1, -1, -1, -1])
    s = np.arange(119).reshape(1, 7, 17)[:, :, ::-1] * 32 + 300
    s[0, 1, -1] = s[0, 0, 0] - 1
    for k in (1, 3, 7):
        assert proxy.elapsed(s, np.array([256.0001]), k)[0] == ((17*k-1)*32+205)/256.0001
    p[4, 0, 0] = np.nan
    with pytest.raises(ValueError):
        proxy.votes(p, ab)


def test_false_matches_and_zero_coverage():
    target = np.zeros(468, int)
    draws = np.random.default_rng(431).integers(0, 13, (10000, 13))
    cell = np.full(468, -1)
    withheld = proxy.summary(cell, target, draws)
    assert withheld["wrong_among_resolved"] is None and withheld["rates"]["miss"]["mean"] == 1
    cell[:4] = [0, 1, 8, 9]
    result = proxy.summary(cell, target, draws)
    assert result["counts"] == dict(H=1, W=3, U=464, shared_axis_wrong=2)
    assert result["wrong_among_resolved"] == .75
    for name, value in dict(false_match=3/(71*468), hard_false_match=2/(15*468), wrong=3/468,
                            miss=467/468, coverage=4/468).items():
        assert result["rates"][name]["mean"] == pytest.approx(value)
    w = (cell >= 1).reshape(13, 36).mean(axis=1)
    np.testing.assert_allclose(result["rates"]["wrong"]["ci95"], np.percentile(w[draws].mean(1), [2.5, 97.5]))


def test_draw_order_and_intact_pairs():
    rng = np.random.default_rng(12)
    p = rng.random((5, 7, 17))
    a = rng.random(p.shape) < .2
    onset = rng.random(p.shape)
    order = onset.argsort(axis=2)
    chronological = np.take_along_axis(proxy.votes(p, a), order, axis=2)
    actual, expected = np.random.default_rng(999), np.random.default_rng(999)
    got = proxy.shuffled(chronological, order.argsort(axis=2), actual)
    want = np.zeros_like(a)
    for t in range(5):
        for j in range(7):
            dest = np.argsort(onset[t, j])
            src = dest[expected.permutation(17)]
            want[t, j, dest] = (p[t, j, src] >= .5) & ~a[t, j, src]
    np.testing.assert_array_equal(got, want)
    assert actual.bit_generator.state == expected.bit_generator.state


def test_gate_edges():
    def passed(hit, wrong, gain):
        primary = dict(rates=dict(hit=dict(ci95=[hit, 1]), wrong=dict(ci95=[0, wrong])))
        return all(proxy.checks(primary, dict(paired_hit_gain=dict(ci95=[gain, 1]))).values())
    assert passed(.50, .05, 1e-9)
    assert not passed(.50, .05, 0)
    assert not passed(.49999, .05, .1)
    assert not passed(.50, .050001, .1)


def fixture_policy():
    onset = np.arange(119).reshape(1, 7, 17) * 32 + 205
    p = np.zeros((468, 7, 17))
    p[:, :, [0, 9]] = 0.75
    return dict(person=np.repeat(np.arange(13), 36), run=np.full(468, 6),
                trial=np.tile(np.arange(36), 13), rate=np.full(468, 256.0),
                onset=np.repeat(onset, 468, axis=0), score=p * 2 - 1,
                probability=p, abstain=np.zeros_like(p, bool))


def test_complete_summary_and_all_999_ties(monkeypatch):
    policy = fixture_policy()
    p, ab = policy["probability"], policy["abstain"]
    controls = {arm: (p, ab.copy()) for arm in run.ARMS[1:]}
    ab[:] = True
    seeds = []
    original = np.random.default_rng

    def record(seed):
        seeds.append(seed)
        return original(seed)

    # The exact permutation path is tested above. A constant vote is invariant.
    monkeypatch.setattr(proxy, "shuffled", lambda votes, inverse, rng: votes)
    monkeypatch.setattr(np.random, "default_rng", record)
    out = proxy.analyse(policy, np.zeros(468, int), controls)
    assert seeds == [431, *range(1, 1000)]
    assert out["verdict"] == "fail" and out["alignment"]["tail"] == 1
    assert out["flash"]["target"]["flashes"] == 468 * 14
    assert out["flash"]["other"]["abstain"]["mean"] == 1
    assert out["person_fraction_upper95"] == pytest.approx(1 - .05 ** (1/13))
    assert out["controls"]["pre-stimulus"]["paired_hit_gain"]["mean"] == -1
    assert out["budgets"]["7"]["wrong_among_resolved"] is None
    json.dumps(out, allow_nan=False)


def test_private_cache_and_fresh_destination(tmp_path):
    folder = run.workspace(tmp_path, "generated")
    with pytest.raises(FileExistsError):
        run.workspace(tmp_path, "generated")
    for bad in ("../escape", "a/b", ""):
        with pytest.raises(ValueError):
            run.workspace(tmp_path, bad)
    report = dict(provenance=dict(source="fixture"), verdict="fail")
    payload = run.save(folder, fixture_policy(), np.zeros(468, int), report)
    assert json.loads(payload) == json.loads((folder / "aggregate.json").read_text()) == report
    meta = json.loads((folder / "cache.json").read_text())
    for key in ("policy", "truth"):
        path = folder / (key + ".npz")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == meta["sha256"][key]
        with np.load(path, allow_pickle=False) as part:
            assert part["binding"].tobytes().hex() == meta["binding"]
            assert all(part[k].dtype.kind in "biuf" for k in part.files)
            assert ("target" in part) == (key == "truth")
            assert ("probability" in part) == (key == "policy")


def test_cli_stops_before_analysis_on_failed_reproduction(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    manifest = tmp_path / "generated.json"
    manifest.write_text('{"files":[]}')
    monkeypatch.setattr(run, "provenance", lambda: (manifest, {}))
    monkeypatch.setattr(run, "modules", lambda: (proxy, c3, edf, adapter))
    monkeypatch.setattr(run, "inventory", lambda *args: [])
    monkeypatch.setattr(run, "extract", lambda *args: (None, None, None, {}))
    monkeypatch.setattr(run, "PARENT", tmp_path)
    (tmp_path / "results").mkdir()
    (tmp_path / "results/aggregate.json").write_text('{"within_subject":{}}')
    monkeypatch.setattr(proxy, "analyse", lambda *a: pytest.fail("reproduction bypass"))
    assert run.main(["--output", "generated"]) == 2
    assert json.loads(capsys.readouterr().out) == dict(verdict="invalid", gate="parent reproduction")
    assert not list(tmp_path.rglob("*.npz"))
