"""Generated fixtures only. Nothing here opens either private dataset."""
import importlib.util
from itertools import combinations
import json
from math import comb
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("_layouts_runner", HERE / "run.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
s, m, data = run.ranks, run.model, run.data
PLAN = json.loads((HERE / "freeze.json").read_bytes())
COMMON = PLAN["sites"]
EXTRA = ["FCz", "C1", "C2"] + [f"X{i}" for i in range(29)]


def scores(size=12, positive=4, people=6):
    a = np.random.default_rng(37).integers(-2, 3, (people, 2, positive, size), dtype=np.int64)
    a[..., 0] = a[..., 1]
    a[..., 2:5] = 0
    return a


def ignore(*args):
    pass


def test_pins():
    assert run.lf((HERE / "freeze.json").read_bytes()) == run.LOCK
    for path, pin in PLAN["sha256_lf"].items():
        assert run.lf((run.ROOT / path).read_bytes()) == pin
    assert PLAN["rank_index"]["max_scores_per_chunk"] == s.CHUNK
    for size, counts in [(32, PLAN["subsets_per_task"]), (64, PLAN["supplemental_errp"]["subsets"])]:
        for k, count in counts.items():
            assert comb(size, int(k)) == count


@pytest.mark.parametrize("k", [2, 4, 8])
@pytest.mark.parametrize("people,draw", [(6, 4), (13, 16)])
def test_exact_order_rank_and_ties(tmp_path, k, people, draw):
    a = scores(12, draw, people)
    res = s.search(tmp_path, a, k, "generated", ignore, length=37)
    panels = list(combinations(range(12), k))
    units = []
    for i, panel in enumerate(panels):
        assert s.unrank(12, k, i) == panel and s.offset(12, panel) == i
        q = a[..., list(panel)].sum(-1).reshape(people, -1)
        r = rankdata(q, axis=1)[:, draw:].sum(1)
        units.append(int(2 * r.sum() - people * draw * (draw + 1)))
    ranks = rankdata(-np.array(units), method="min")
    assert res["winner"] == list(panels[units.index(max(units))])
    assert res["count"] == len(panels)
    for panel, u, rank in zip(panels, units, ranks):
        actual = s.lookup(tmp_path, res, panel, 12, 37)
        assert actual == dict(rank=rank, ties=units.count(u), units=u, auc=u / (2 * people * draw**2))


def test_large_offsets_and_math():
    n = comb(64, 8)
    assert n == 4426165368
    for j in (0, 2**32 - 1, 2**32, 2**32 + 1, n - 1):
        assert s.offset(64, s.unrank(64, 8, j)) == j
    assert s.unrank(64, 8, n - 1) == tuple(range(56, 64))
    assert len(set(map(tuple, run.controls(2, 64, 8, n)))) == 99
    assert sum(comb(i, 3) * comb(63-i, 4) for i in range(3, 61)) == n
    a = scores()
    a[:, 1] += 2**30
    d = s.differences(a)
    assert d.dtype == np.int64
    assert np.all(np.concatenate(list(s.blocks(d, 8, 0, np.uint8, 7))) == 192)
    a[0, 1, 1, 1] = 2**62
    with pytest.raises(ValueError):
        s.differences(a)


def test_restart_inside_prefix(tmp_path):
    x = scores()
    def fail(n, total):
        if n == 34:
            raise InterruptedError
    with pytest.raises(InterruptedError):
        s.search(tmp_path, x, 8, "seed", fail, length=17)
    (tmp_path / "stale.partial").write_bytes(b"ignored")
    seen = []
    r = s.search(tmp_path, x, 8, "seed", lambda n, _: seen.append(n), length=17)
    assert seen[0] == 51
    other = s.search(tmp_path / "reference", x, 8, "seed", ignore, length=17)
    assert r == other


@pytest.mark.parametrize("fault", ["gap", "byte", "histogram", "pins", "scores", "trailing", "maximum"])
def test_refuse_damaged_or_mixed_chunks(tmp_path, fault):
    a = scores()
    s.search(tmp_path, a, 4, "seed", ignore, length=60)
    path = sorted(tmp_path.glob("*.bin"))[1]
    head, body = path.read_bytes().split(b"\n", 1)
    info = json.loads(head)
    if fault == "gap":
        path.unlink()
    elif fault == "byte":
        path.write_bytes(head + b"\n" + body[:-1] + bytes([body[-1] ^ 1]))
    elif fault == "histogram":
        info["histogram"][0] += 1
        path.write_bytes(s.encode(info) + b"\n" + body)
    elif fault == "maximum":
        info["earliest_max"] += 1
        path.write_bytes(s.encode(info) + b"\n" + body)
    elif fault == "scores":
        a[0, 0, 0, 0] += 1
    elif fault == "trailing":
        path.write_bytes(head + b"\n" + body + b"\0")
    with pytest.raises(ValueError):
        s.search(tmp_path, a, 4, "new" if fault == "pins" else "seed", ignore, length=60)


def test_site_mapping_and_markers():
    names = list(reversed(COMMON + EXTRA))
    ordered, ix = data.montage(names, COMMON, 0)
    assert ordered == COMMON + EXTRA[:3] + sorted(EXTRA[3:])
    assert [names[i] for i in ix] == ordered
    assert data.montage(["EEG_" + x.upper() for x in COMMON], COMMON, 1)[1] == list(range(32))
    for invalid in (names[:-1], names[1:] + ["cz"], names[1:] + ["Status"]):
        with pytest.raises(ValueError):
            data.montage(invalid, COMMON, 0)
    h = SimpleNamespace(Subject=1, Session=1, Label=names + ["Status"], SampleRate=512,
                        EVENT=SimpleNamespace(TYP=[1, 5, 6, 9, 10, 6], POS=[1, 2, 3, 4, 591, 592]))
    r = SimpleNamespace(header=h, eeg=np.zeros((1000, 64)))
    b = data.checked(data.errp(r, 0, 1), COMMON, 0, 1, 1)
    assert b.on.tolist() == [1, 2, 3, 590]
    assert b.y.tolist() == [False, True, True, False] and b.dropped.tolist() == [True]
    with pytest.raises(ValueError):
        data.errp(r, 0, 2)
    h.EVENT.POS[2] = 2
    with pytest.raises(ValueError):
        data.checked(data.errp(r, 0, 1), COMMON, 0, 1, 1)


def test_p300_reader_and_truth():
    from fidetype.adapters import bigp3bci
    _, decode, slots = data.study_a()
    cells = np.arange(72)
    groups = np.tile(np.arange(17), 7)
    masks = np.vstack([cells // 8 == i for i in range(9)] + [cells % 8 == i for i in range(8)])
    raw = SimpleNamespace(eeg=np.zeros((4608, 32)), channel_names=["EEG_" + s for s in COMMON],
                          sample_rate=256, grid=(9, 8), n_trials=1, item_labels=["x"]*72,
                          flash_samples=np.arange(119)*32+256, flash_items=masks[groups],
                          flash_codes=groups+1, flash_trial=np.zeros(119), trial_target=[0],
                          flash_is_target=masks[groups, 0])
    sig, cols = bigp3bci.run_signals(raw)
    block = dict(signal=sig, labels=cols, units=["uV"]*len(cols), sample_rate=256)
    b = data.checked(data.p300(block, decode, slots), COMMON, 1, 1, 1)
    assert len(b.on) == 119 and b.y.sum() == 14
    sig[b.on[1], cols.index("StimulusType")] = 1
    with pytest.raises(ValueError):
        data.p300(block, decode, slots)


def test_scores_and_draws():
    rng = np.random.default_rng(43)
    fit = rng.normal(size=(56, 4, 16))
    y = np.arange(56) % 2 == 0
    fit[y, :, 0] += 3
    fit[:, -1] = 2
    z = m.lda(fit, y, fit)
    assert not z[:, -1].any() and m.auc(z, y, [3]) == .5
    assert m.auc(z, y, [0, 1]) > .9
    for col in range(3):
        x = fit[:, col]
        a, b = x[y].mean(0), x[~y].mean(0)
        cov = (np.cov(x[y].T) + np.cov(x[~y].T)) / 2
        w = np.linalg.solve(.9 * cov + .1 * np.eye(16) * cov.trace() / 16, a-b)
        np.testing.assert_array_equal(z[:, col], np.rint(1e5 * ((x - (a+b)/2) @ w)))
    draws, sampled = m.screen_person(y, y, {0: ([fit], [fit])}, 0, 2)
    for label in range(2):
        pop = np.flatnonzero(y == label)
        ix = pop[np.sort(np.random.default_rng([511, 0, 2, label]).choice(28, 16, replace=False))]
        assert draws[0][label] == ix.tolist()
        assert set(draws[2][label]) < set(ix) and len(draws[2][label]) == 4
        np.testing.assert_array_equal(sampled[2][label], z[draws[2][label]])
    with pytest.raises(ValueError):
        m.rows(y[:20], 0, 0, 1)


def test_noise_features_rates_and_bounds():
    x = np.arange(1500, dtype=float).reshape(2, 750)
    r = SimpleNamespace(x=x, on=np.array([1, 340]), session=1, number=4)
    got = dict(m.variants(r, 0, 2, True))
    assert len(got) == 12
    edges = np.arange(17)*410//16 + 1
    expected = np.array([x[:, a:b].mean(1) for a, b in zip(edges, edges[1:])]).T
    np.testing.assert_allclose(got[512, 0][0], expected - expected.mean(1, keepdims=True))
    noise = m.simulate(x, (0, 2, 1, 4, 512), 1)
    np.testing.assert_array_equal(noise, m.simulate(x, (0, 2, 1, 4, 512), 1))
    np.testing.assert_array_equal(noise[1], x[1] + 5*np.random.default_rng(
        [513, 0, 2, 1, 4, 1, 512, 1]).standard_normal(750))
    assert not np.array_equal(noise, m.simulate(x, (0, 2, 2, 4, 512), 1))
    np.testing.assert_array_equal(got[512, 1], m.features(noise, r.on, 512))
    with pytest.raises(ValueError):
        m.features(x, np.array([341]), 512)


def test_bootstrap_is_paired():
    results = []
    for a in (.25, .5, .75):
        results.append({"512Hz_0uV": dict(win=a, all32=a, random_win=a-.125),
                        "128Hz_5uV": dict(win=a-.25, all32=a-.25)})
    stats = m.summary(0, results, ["win", "all32"], ["win"])
    assert stats["paired_native"]["win"]["minus_random"]["ci95"] == [.125, .125]
    assert stats["conditions"]["128Hz_5uV"]["win"]["change"]["ci95"] == [-.25, -.25]


def test_checkpoint_provenance_and_workspace(tmp_path):
    path = run.workspace(tmp_path, "generated", False)
    with pytest.raises(FileExistsError):
        run.workspace(tmp_path, "generated", False)
    for invalid in ("../new", ".", "a/b", "x:y"):
        with pytest.raises(ValueError):
            run.workspace(tmp_path, invalid, False)
    checkpoint = path / "check"
    assert run.checkpoint(checkpoint, "a", lambda: [1]) == [1]
    assert run.checkpoint(checkpoint, "a", lambda: [2]) == [1]
    with pytest.raises(ValueError):
        run.checkpoint(checkpoint, "b", lambda: [1])
    checkpoint.write_bytes(checkpoint.read_bytes().replace(b"[1]", b"[3]"))
    with pytest.raises(ValueError):
        run.checkpoint(checkpoint, "a", lambda: [3])


def test_synthetic_cli_seals_both_tasks_and_resumes(tmp_path, monkeypatch, capsys):
    """Small search universes, genuine draws, refits, gates, rankings and bootstrap."""
    root = tmp_path / "generated"
    folder = root / "derived" / HERE.name / "check"
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(root))
    plan = json.loads(json.dumps(PLAN))
    for counts in (plan["subsets_per_task"], plan["supplemental_errp"]["subsets"]):
        for key in counts:
            counts[key] = comb(15, int(key))
    monkeypatch.setattr(run, "provenance", lambda: (plan, {"threads": 1}))
    monkeypatch.setattr(data, "inventory", lambda *args: [{}])
    monkeypatch.setattr(run, "fixed", lambda sites, task: {"all32": list(range(15))})
    calls = []
    sites = COMMON[:15]

    def generated(files, common, task, person, final):
        if final:
            assert (folder / "selection.json").is_file()
            assert (folder / "errp64_supplemental_8").is_dir()
            assert (folder / "p30032_8").is_dir()
        calls.append((task, final))
        for session in range(1, 3 if final and not task else 2):
            for number in range(1, 6 if task and not final else 11):
                n = (8 if number in (1, 6) else 7) * 119 if task else 20
                y = np.arange(n) % 2 == 0
                yield SimpleNamespace(sites=sites, session=session, number=number, y=y,
                                      dropped=y[:0], fingerprint=f"private-{task}-{session}-{number}")

    seen = []

    def synthetic_features(block, task, person, final):
        rates = (256 if task else 512, 200, 128)
        for rate in rates if final else rates[:1]:
            for rep in range(4 if final else 1):
                rng = np.random.default_rng([task, block.session, block.number, rate, rep])
                x = rng.normal(size=(len(block.y), 15, 16))
                x[block.y, :, 0] += 1
                yield (rate, rep), x

    def fitted(fit, y, test):
        seen.append((len(y), len(test)))
        return real_lda(fit, y, test)

    real_lda = m.lda
    monkeypatch.setattr(data, "recordings", generated)
    monkeypatch.setattr(m, "variants", synthetic_features)
    monkeypatch.setattr(m, "lda", fitted)
    assert run.main(["--output", "check", "--progress-every", "0"]) == 0
    out = capsys.readouterr()
    assert calls == [(0, False), (1, False), (0, True), (1, True)]
    assert seen == [(120, 32), (29*119, 32)] + [(200, 200)]*12 + [(36*119, 36*119)]*12
    assert "private-" not in out.out + out.err and str(root) not in out.out + out.err
    assert "selection sealed" in out.err and "internal benchmark" in out.out
    report = json.loads(out.out)
    assert report == json.loads((folder / "aggregate.json").read_bytes())
    assert len(report["errp"]["rankings"]) == 6 and len(report["p300"]["rankings"]) == 3
    for task in ["errp", "p300"]:
        for arm in report[task]["conditions"].values():
            assert set(arm) == set(report[task]["panels"])
    calls.clear()
    resume = ["--output", "check", "--resume", "--quiet"]
    assert run.main(resume) == 0
    again = capsys.readouterr()
    assert not again.err and out.out == again.out
    assert calls == [(0, False), (1, False)]
    (folder / "selection.json").write_text("{}")
    assert run.main(resume) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "invalid"


def test_split_isolation_and_duplicate_check():
    assert [m.role(0, 1, i) for i in range(1, 11)] == ["fit"]*6 + ["screen"]*4
    assert [m.role(0, 2, i) for i in range(1, 11)] == ["test"]*10
    assert [m.role(1, 1, i) for i in range(1, 11)] == ["fit"]*4 + ["screen"] + ["test"]*5
    r = SimpleNamespace(session=2, number=1, fingerprint="duplicate")
    with pytest.raises(ValueError):
        m.assemble([r], 0, 0, False, None, set())
    r.session = 1
    with pytest.raises(ValueError):
        m.assemble([r], 0, 0, False, None, {"duplicate"})


def test_generated_manifest_change_and_duplicate(tmp_path, monkeypatch):
    from hashlib import sha256
    monkeypatch.setattr(data, "ROOT", tmp_path)
    folder = tmp_path / "mock"
    folder.mkdir()
    manifest = tmp_path / "inventory.json"
    source = dict(task=0, raw="mock", inventory=manifest.name, people=6, files=12)
    records = []
    for i in range(12):
        name = f"Subject0{i//2+1}_s{i%2+1}.mat"
        payload = bytes([i])
        (folder / name).write_bytes(payload)
        records.append(dict(file=name, bytes=1, sha256=sha256(payload).hexdigest()))

    def save():
        manifest.write_text(json.dumps({"datasets": [{}, {}, {"checksums": {"files": records}}]}))

    save()
    found = data.inventory(tmp_path, source)
    assert len(found) == 6 and list(found[0]) == [1, 2]
    records[0], records[1] = records[1], records[0]
    save()
    assert data.inventory(tmp_path, source) == found
    records[0] = records[1]
    save()
    with pytest.raises(ValueError):
        data.inventory(tmp_path, source)
    found[-1][2][0].write_bytes(b"changed")
    with pytest.raises(ValueError):
        data.unchanged(found)


def test_invalid_source_does_not_decode_or_leak(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(run, "provenance", lambda: (PLAN, {"threads": 1}))
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    def invalid(*args):
        raise s.Invalid("private file")
    monkeypatch.setattr(data, "inventory", invalid)
    monkeypatch.setattr(data, "recordings", lambda *args: pytest.fail("opened recording"))
    assert run.main(["--output", "bad"]) == 1
    out = capsys.readouterr()
    assert "private file" not in out.err + out.out and str(tmp_path) not in out.err + out.out
    assert all(json.loads(out.out)[name]["status"] == "invalid" for name in run.SOURCES)


def test_64_site_boundary_slice():
    z = scores(64)
    start = 2**32-5
    values = next(s.chunks(s.blocks(s.differences(z), 8, start, np.uint8), 12))
    assert len(values) == 12
    for j, q in enumerate(values):
        assert q == s.direct(z, s.unrank(64, 8, start+j))

