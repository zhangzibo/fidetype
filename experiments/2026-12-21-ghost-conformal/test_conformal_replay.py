"""Generated caches only, including the private-output entry point."""

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "src"), str(HERE)]
try:
    import conformal_replay as cr

    spec = importlib.util.spec_from_file_location("ghost_conformal_runner", HERE / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
finally:
    del sys.path[:2]


def archive(**data):
    b = io.BytesIO()
    np.savez(b, **data)
    return b.getvalue()


def generated(n):
    ix = np.arange(n)
    y = ix % 2
    p = np.where(y, .8, .2)
    ab = ix % 5 == 0
    return y, p, ab, dict(brier=.04, abstain_rate=float(ab.mean()))


def visits():
    raw, primary = {}, {}
    for s, n, offset in (("S2", 3840, 0), ("S3", 3483, 300)):
        y, p, ab, metrics = generated(n)
        i = np.arange(n)
        person, local = divmod(i, 240 if s == "S2" else 218)
        raw[s] = archive(person=person, index=offset + local + person * 600,
                         y=y, M0__p=p, M0__abstain=ab)
        primary[s] = dict(maps=dict(M0=metrics))
    return raw, dict(primary=primary)


def windows():
    y, p, ab, metrics = generated(3552)
    f = archive(subject=np.repeat(np.arange(1, 49), 74), window=np.tile(np.repeat(np.arange(37), 2), 48),
                y=y, AE__p=p, AE__abstain=ab)
    folds = []
    for k, test in enumerate(np.split(np.random.default_rng(0).permutation(np.arange(1, 49)), 8)):
        others = sorted(set(range(1, 49)) - set(test))
        np.random.default_rng(100 + k).shuffle(others)
        folds.append(dict(test=sorted(test.tolist()), fit=sorted(others[8:]), cal=sorted(others[:8])))
    return {run.BENCH: f}, dict(folds=folds, primary_fit_split_norm=dict(AE=metrics))


def flashes():
    provenance = dict(synthetic=True)
    binding = hashlib.sha256(json.dumps(provenance).encode()).digest()
    sizes = [7, 7, 7, 7, 8]
    keys = dict(binding=np.frombuffer(binding, np.uint8), person=np.repeat(np.arange(13), 36),
                run=np.tile(np.repeat(np.arange(6, 11), sizes), 13),
                trial=np.tile(np.concatenate([np.arange(n) for n in sizes]), 13))
    target = np.arange(468) % 72
    ix = np.arange(55692).reshape(468, 7, 17)
    mask = np.zeros_like(ix, bool)
    for i, t in enumerate(target):
        row, col = divmod(t, 8)
        mask[i, :, [row, col + 9]] = True
    policy = dict(**keys, occurrence=np.arange(1, 8), axis=np.repeat([0, 1], [9, 8]),
                  group=np.r_[0:9, 0:8], onset=205 + ix * 20, rate=np.full(468, 256.),
                  probability=np.where(mask, .7, .3), abstain=mask)
    truth = dict(**keys, target=target)
    parent = dict(provenance=provenance, flash=dict(
        target=dict(flashes=6552, abstain=dict(count=6552)),
        other=dict(flashes=49140, abstain=dict(count=0))))
    raw = {"policy.npz": archive(**policy), "truth.npz": archive(**truth),
           "aggregate.json": json.dumps(parent).encode()}
    raw["cache.json"] = json.dumps(dict(binding=binding.hex(), sha256={
        k: hashlib.sha256(raw[k + ".npz"]).hexdigest() for k in ("policy", "truth")})).encode()
    return raw, parent


def change(raw, name, field, value):
    with np.load(io.BytesIO(raw[name]), allow_pickle=False) as z:
        d = dict(z)
    d[field].flat[0] = value
    raw[name] = archive(**d)
    if name.endswith(".npz"):
        cache = json.loads(raw["cache.json"])
        cache["sha256"][name[:-4]] = run.digest(raw[name])
        raw["cache.json"] = json.dumps(cache).encode()


def test_rank_and_ties():
    p = np.array([.2, .8, .5, .8 - 5e-13, .8 - 2e-12])
    assert cr.predict(np.ones(8), np.ones(8), p).all()
    sets = cr.predict(np.full(9, .8), np.ones(9), p)
    assert sets.tolist() == [[True, False], [False, True], [False, False], [False, True], [False, False]]
    # Rank 18/19 permits one larger score. The two labels can both survive.
    cal = np.r_[np.full(17, .9), .3, .1]
    assert cr.predict(cal, np.ones(19), np.array([.5, .8])).tolist() == [[True, True], [False, True]]


def test_masks_risk_and_missing_contributors():
    e = cr.Events(np.zeros(5, int), np.array([1, 0, 1, 1, 0]), np.full(5, .5),
                  np.array([True, False, False, False, False]))
    sets = np.array([[0, 1], [0, 1], [0, 0], [1, 1], [1, 0]], bool)
    a = cr.counts(e, np.arange(5), sets, True)
    assert a[0, 0].tolist() == [5, 3, 1, 1, 3, 1, 1, 2, 1]
    s = cr.summary(a[:, 0])
    assert s["pooled"]["singleton_risk"] == 1 / 3 and s["pooled"]["retained_risk"] == .5
    assert cr.summary(a[:, 2])["person"]["retained_risk"] == dict(mean=None, contributors=0)
    assert cr.summary(a[:, 2])["zero_retained"]
    assert cr.summary(np.zeros((2, 9), int))["pooled"]["coverage"] is None


def test_paired_and_block_intervals():
    blocks = np.array([[2, 0], [1, 3]])
    draws = cr.bootstrap(blocks)
    expected = np.random.default_rng(621).integers(0, 2, (10000, 2))
    assert np.array_equal(draws, blocks[expected].reshape(10000, 4))
    x = np.array([0., .2, .4, .8])
    assert cr.estimate(x, draws)["ci95"] == pytest.approx([.2, .5])
    within = np.array([[4, 3, 0, 0, 4, 1, 0, 4, 1], [4, 2, 0, 0, 4, 2, 4, 0, 0]])
    across = np.array([[4, 2, 0, 0, 4, 2, 0, 4, 2], [4, 1, 0, 0, 4, 3, 0, 4, 3]])
    d = cr.differences(within, across, np.array([[0, 0], [0, 1], [1, 1]]))
    assert d["coverage"]["ci95"] == [.25, .25]
    assert d["retained_risk"] == dict(mean=-.25, contributors=1, undefined_draws=1, ci95=None)


def test_errp_chronology_and_label_isolation():
    raw, parent = visits()
    e, roles, _ = run.errp(raw, parent)
    for (a, b), (c, d), (f, g), (h, j) in zip(*roles.values(), strict=True):
        m = len(b) // 2
        assert np.array_equal(c, a[-m:]) and np.array_equal(f, b[:m])
        assert np.array_equal(d, g) and np.array_equal(d, b[m:])
        assert np.array_equal(np.r_[h, j], a) and len(h) == len(a) // 2
    used, original = cr.replay(e, roles["primary"])
    assert used.sum() == 3483
    e.y[used] ^= 1
    assert np.array_equal(original, cr.replay(e, roles["primary"])[1])
    with pytest.raises(ValueError):
        cr.replay(e, [(a, a)])
    change(raw, "S3", "index", 1)
    with pytest.raises(ValueError):
        run.errp(raw, parent)


def test_flash_keys_and_roles():
    e, roles, _, r = run.p300(*flashes())
    assert np.array_equal(e.veto, e.y)
    for i, (a, b) in enumerate(roles["primary"]):
        assert np.all(e.person[np.r_[a, b]] == i)
        assert set(r[a]) == {6, 7} and set(r[b]) == {8, 9, 10}
    assert e.y.reshape(-1, 17)[-1].nonzero()[0].tolist() == [4, 12]


@pytest.mark.parametrize("file,field,bad", [
    ("truth.npz", "target", 72), ("truth.npz", "trial", 2), ("truth.npz", "binding", 111),
    ("policy.npz", "group", 1), ("policy.npz", "onset", 225), ("policy.npz", "rate", 255),
    ("policy.npz", "probability", np.nan), ("policy.npz", "abstain", False)])
def test_invalid_flash_cache_even_if_rehashed(file, field, bad):
    raw, parent = flashes()
    change(raw, file, field, bad)
    with pytest.raises(ValueError):
        run.p300(raw, parent)


def test_workload_roles_and_reproduction():
    raw, parent = windows()
    e, roles, blocks = run.workload(raw, parent)
    for k, b in enumerate(blocks):
        (a, t), (c, d) = roles["primary"][2*k:2*k+2]
        assert set(e.person[a]) == set(b[:3]) and set(e.person[t]) == set(b[3:])
        assert np.array_equal(a, d) and np.array_equal(t, c)
    assert cr.replay(e, roles["primary"])[0].all()
    parent["primary_fit_split_norm"]["AE"]["brier"] += 1e-6
    with pytest.raises(ValueError):
        run.workload(raw, parent)
    raw, parent = windows()
    parent["folds"][0]["fit"].pop()
    with pytest.raises(ValueError):
        run.workload(raw, parent)
    raw, parent = windows()
    change(raw, run.BENCH, "window", 1)
    with pytest.raises(ValueError):
        run.workload(raw, parent)


def test_target_uses_equal_people_and_ties_use_absence():
    person = np.repeat([0, 1], [10, 19])
    y = np.zeros(29, int)
    y[9] = 1
    p = np.zeros(29)
    p[9] = .5
    roles = [(np.arange(9), np.arange(9, 10)), (np.arange(10, 19), np.arange(19, 29))]
    e = cr.Events(person, y, p, np.zeros(29, bool))
    result, _ = cr.analyse(e, {"primary": roles}, np.arange(2)[:, None])
    table = result["splits"]["primary"]
    assert table["argmax"]["all"]["counts"]["wrong_singleton"] == 1
    assert table["conformal"]["all"]["pooled"]["coverage"] > .90
    assert table["conformal"]["all"]["person"]["coverage"]["mean"] == .5
    assert result["verdict"] == "below target"


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    root, data = tmp_path / "synthetic", tmp_path / "private"
    base = data / "derived"
    here = root / "experiments" / HERE.name
    here.mkdir(parents=True)
    monkeypatch.setattr(run, "ROOT", root)
    monkeypatch.setattr(run, "HERE", here)
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(data))
    for name in ("run.py", "conformal_replay.py"):
        (here / name).write_bytes((HERE / name).read_bytes())
    pins = {}
    for study, builder in ((run.ERRP, visits), (run.P300, flashes), (run.WORK, windows)):
        raw, parent = builder()
        ref = root / "experiments" / study / "results"
        ref.mkdir(parents=True)
        path = ref / ("summary.json" if study == run.ERRP else "aggregate.json")
        path.write_bytes(json.dumps(parent).encode())
        pins[path.relative_to(root).as_posix()] = run.digest(path.read_bytes())
        for k, blob in raw.items():
            if study == run.ERRP:
                file = base / study / f"per_trial_primary_{k}.npz"
            elif study == run.P300:
                file = base / study / "generated" / k
            else:
                file = base / "ghost-workload" / "per_window_predictions.npz"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(blob)
    lock = json.dumps({"sha256_lf": pins}).encode()
    (here / "freeze.json").write_bytes(lock)
    monkeypatch.setattr(run, "LOCK", run.digest(lock))
    return base


def test_generated_entry_and_private_outputs(sandbox, capsys):
    args = ["--output", "generated"]
    assert run.main(args) == 0
    assert str(sandbox) not in capsys.readouterr().out
    folder = sandbox / HERE.name / "generated"
    report = json.loads((folder / "aggregate.json").read_bytes())
    assert set(report) == {"results", "provenance"}
    assert set(report["results"]) == {"ErrP visits", "P300 runs", run.BENCH}
    for name, n in (("ErrP visits", 3483), ("P300 runs", 13 * 22 * 119), (run.BENCH, 3552)):
        domain = report["results"][name]
        assert domain["verdict"] == "observed target met"
        table = domain["splits"]["primary"]
        assert table["conformal"]["all"]["counts"]["events"] == n
        assert table["conformal"]["all"]["person"]["coverage"]["ci95"] == [1., 1.]
        assert table["constant_half"]["all"]["counts"]["both"] == n
        assert table["constant_half"]["all"]["zero_retained"]
    p3 = report["results"]["P300 runs"]["splits"]
    assert p3["primary"]["conformal"]["presence"]["zero_retained"]
    assert p3["run_10"]["conformal"]["all"]["counts"]["events"] == 13 * 8 * 119
    detail = json.loads((folder / "counts.json").read_bytes())
    assert len(detail[run.BENCH]["counts"]["primary"]["conformal"]) == 48
    assert len(json.loads((folder / "receipt.json").read_bytes())["input_sha256"]) == 7
    assert run.main(args) == 2
    assert run.main(["--output", "../outside"]) == 2


@pytest.mark.parametrize("failure", ["source", "hash", "duplicate", "changed"])
def test_invalid_no_aggregate(sandbox, monkeypatch, failure):
    p3 = sandbox / run.P300 / "generated"
    if failure == "source":
        (run.HERE / "freeze.json").write_bytes(b"{}")
    elif failure == "hash":
        with (p3 / "truth.npz").open("ab") as f:
            f.write(b"changed")
    elif failure == "duplicate":
        (p3.parent / "second").mkdir()
        for name in run.CACHE:
            (p3.parent / "second" / name).write_bytes(b"")
    else:
        def simulate_change(*args):
            (p3 / "truth.npz").write_bytes(b"changed")
            return {}, {}
        monkeypatch.setattr(run, "analyse", simulate_change)
    assert run.main(["--output", "invalid"]) == 2
    folder = sandbox / HERE.name / "invalid"
    assert not (folder / "aggregate.json").exists() and not (folder / "counts.json").exists()
