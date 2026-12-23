"""Generated inputs only. Never open private recordings or prior scores."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("_g2_memory_rank", HERE / "run.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))


@pytest.fixture(scope="module")
def modules():
    return m.dependencies()


def fake(old, width=224):
    rng = np.random.default_rng(32)
    lab = np.concatenate([rng.permutation(np.repeat([old.R, old.K, old.F], [10 if i < 33 else 9,
                                                                             50 if i < 33 else 51, 60]))
                          for i in range(76)])
    lab = lab.reshape(2, 38, 120).transpose(1, 2, 0).ravel()
    n = len(lab)
    a = rng.normal(size=(n, 18))
    e = rng.normal(size=(n, width))
    e[:, 0] += (lab == old.R) * .6
    data = dict(person=np.repeat(np.arange(1, 39), 240), cond=np.arange(n)%2,
                lab=lab, ok=np.ones(n, bool), A=a, E=e, wid=np.arange(n)%360,
                norms=rng.normal(size=(n, 4)), block=np.arange(n)//60%4+1, trial=np.arange(n)%60+1)
    return data


@pytest.fixture(scope="module")
def observed(modules):
    old, detector = modules
    ctx = m.prepare(fake(old), old)
    p, veto = m.predict(ctx, old, detector)
    return ctx, p, veto


def test_integrity_and_masked_command(tmp_path, monkeypatch, capsys):
    pins, sources = m.verify()
    assert len(pins["sha256_bytes"]) == 4 and len(sources) == 2
    monkeypatch.setattr(m, "LOCK", "0"*64)
    with pytest.raises(ValueError):
        m.verify()
    item = tmp_path / "candidate"
    item.write_bytes(b"new")
    with pytest.raises(ValueError):
        m.checked(tmp_path, item.name, m.digest(b"old"))
    with pytest.raises(ValueError):
        m.checked(tmp_path, "../" + tmp_path.name + "/candidate", m.digest(b"new"))

    def broken(root):
        assert root == tmp_path.resolve()
        print("private-tag", root)
        raise SystemExit("private-tag")

    monkeypatch.setattr(m, "run", broken)
    assert m.main(["--output", "generated"]) == 1
    folder = tmp_path / "derived" / HERE.name
    result = folder / "generated/aggregate.json"
    assert json.loads(result.read_bytes()) == {"status": "invalid"}
    monkeypatch.setattr(m, "run", lambda _: {"status": "complete"})
    assert m.main(["--output", "generated"]) == 1
    assert m.main(["--output", "../escape"]) == 1
    assert m.main(["--output", "fresh"]) == 0
    assert json.loads(result.read_bytes()) == {"status": "invalid"}
    assert [p.name for p in (folder/"fresh").iterdir()] == ["aggregate.json"]
    text = str(capsys.readouterr())
    assert "private-tag" not in text and str(tmp_path) not in text


def generated_events():
    lines = ["trial_type\tonset\tsample\tcondition\tresponse\tresponse_time\tsubsequent_memory"]
    for k in reversed(range(240)):
        condition = "aloud" if k%2 else "silent"
        lines.append(f"study_{condition}\t{3*k+1}\t{1500*k+500}\t{condition}\tn/a\tn/a\tknow")
    lines.append("test\t900\t450000\tsilent\t1\t.55\tremember")
    return ("\n".join(lines)+"\n").encode()


def test_encoding_fields_and_windows(modules):
    _, detector = modules
    raw = generated_events()
    items, samples = m.study(raw)
    assert len(items) == 240 and np.array_equal(samples, 500+1500*np.arange(240))
    for k, value in ((b"\tn/a\tn/a", b"\tn/a\t.4"), (b"\tn/a\tn/a", b"\t1\tn/a"),
                     (b"\t500\t", b"\t501\t"), (b"know", b"other")):
        with pytest.raises(ValueError):
            m.study(raw.replace(k, value, 1))
    x = np.random.default_rng(12).normal(size=(1750, 31)).astype("<f4")
    scale = np.linspace(1., 2., 31)
    names = detector.DS009147_CHANNELS[::-1]
    header = names, scale, 500, "IEEE_FLOAT_32"
    a, e, ok = m.extract(x.tobytes(), np.array([499, 500, 501]), header, detector)
    assert ok.tolist() == [False, True, False]
    direct = detector.MatteredDetector(channels=names).raw_features((x*scale).T)
    np.testing.assert_allclose(np.r_[a[1], e[1]], direct[0], atol=1e-10)
    x[0, 0] = np.nan
    assert not m.extract(x.tobytes(), np.array([500]), header, detector)[2].any()
    with pytest.raises(ValueError):
        m.extract(x.tobytes(), np.array([500]), (names, scale, 250, header[3]), detector)


def test_hash_inventory_and_fake_loader(tmp_path, modules, monkeypatch):
    old, detector = modules
    base = tmp_path / "raw/ds009147"
    (base / "stimuli").mkdir(parents=True)
    (tmp_path / "derived/ghost-datasets").mkdir(parents=True)
    manifest = tmp_path / "raw/ds009147.manifest.tsv"
    manifest.write_bytes(b"generated")
    (base / "participants.tsv").write_bytes(b"generated")
    norms = "stimulus_list\tlist_index\tLength\tLgSUBTLWF\tConcreteness_Rating\tNSyll\n"
    norms += "".join(f"{i//120+1}\t{i%120+1}\t5\t2\t3\t2\n" for i in range(360))
    (base / "stimuli/word_lists.tsv").write_text(norms)
    tsv = generated_events().decode().splitlines()
    events = "\n".join([tsv[0]+"\tstimulus_list\tlist_index"] +
                       [s+f"\t{i//120+1}\t{i%120+1}" for i, s in enumerate(tsv[1:])])
    header = ("DataOrientation=MULTIPLEXED\nSamplingInterval=2000\nBinaryFormat=IEEE_FLOAT_32\n"
              + "".join(f"Ch{i+1}={name},,1,uV\n" for i, name in enumerate(detector.DS009147_CHANNELS)))
    for i in range(1, 39):
        folder = base / f"sub-{i:02}/eeg"
        folder.mkdir(parents=True)
        for suffix, data in [("events.tsv", events), ("eeg.vhdr", header), ("eeg.eeg", "mock")]:
            path = folder / f"sub-{i:02}_task-productioneffect_{suffix}"
            path.write_text(data)
    hashes = {p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in base.rglob("*") if p.is_file()}
    checksum = tmp_path / "derived/ghost-datasets/ds009147.sha256"
    checksum.write_text("".join(f"{sha}  {name}\n" for name, sha in hashes.items()))
    pins = dict(checksums=m.digest(checksum.read_bytes()), norms=hashes["stimuli/word_lists.tsv"],
                participants=hashes["participants.tsv"], manifest=m.digest(manifest.read_bytes()))

    def no_samples(binary, samples, info, module):
        assert binary == b"mock" and len(samples) == 240 and info[2] == 500
        return np.zeros((240, 18)), np.zeros((240, 224)), np.ones(240, bool)

    monkeypatch.setattr(m, "extract", no_samples)
    data = m.load(tmp_path, pins, old, detector)
    assert data["cond"].sum() == 4560 and data["E"].shape == (9120, 224)
    m.load(tmp_path, pins, old, detector, audit=True)
    path.write_bytes(b"changed")
    with pytest.raises(ValueError):
        m.load(tmp_path, pins, old, detector, audit=True)


def test_heldout_isolation_and_original_scores(modules, observed):
    old, detector = modules
    ctx, p, ab = observed
    orig, veto, _, _ = old.cv_predict(ctx["data"], ctx["blocks"], ctx["y"], ctx["scored"],
                                     ctx["mem"], [m.MAIN, m.FULL, m.BASE], extra=ctx["silent"])
    for key in orig:
        np.testing.assert_allclose(orig[key], p[key], atol=1e-10, rtol=0)
        np.testing.assert_array_equal(ab[key], veto[key])
    data = fake(old)
    held = np.isin(data["person"], old.SPLITS[0][0])
    data["lab"][held] = np.where(data["lab"][held] == old.F, old.R,
                                np.where(data["lab"][held] == old.R, old.F, old.K))
    other = m.prepare(data, old)
    q, abstain = m.predict(other, old, detector)
    for key in p:
        np.testing.assert_equal(q[key][held], p[key][held])
        np.testing.assert_equal(abstain[key][held], ab[key][held])
    data["ok"][0] = False
    with pytest.raises(ValueError):
        m.prepare(data, old)


def test_parent_null_and_person_boundaries(modules, observed, monkeypatch):
    old, detector = modules
    ctx, p, _ = observed
    ref = m.auc(ctx, old, p[m.BASE])
    prepared = m.prepare_null(ctx, old, p[m.BASE])
    rows, folds, groups, mix = prepared
    state = dict(D=ctx["data"], blocks=ctx["blocks"], y=ctx["y"], scored=ctx["scored"],
                 mem_rf=ctx["mem"], people=ctx["eligible"], cp_folds=[], auc_ab=ref)
    monkeypatch.setattr(old, "_G", state, raising=False)
    expected = old._null_rep(3)
    probs, _ = m.predict(ctx, old, detector, seed=3)
    for arm in probs:
        assert m.auc(ctx, old, probs[arm]).mean() == pytest.approx(expected[arm], abs=1e-12)
    assert mix[:, 1].sum() == 8*len(rows)
    for ab, fitted, residual, masks, bins in folds:
        roles = sum(j*mask for j, mask in enumerate(masks))
        assert np.all(np.sum(masks, axis=0) == 1)
        assert len(bins) == 30 and all(np.all(roles[b] == j//10) for j, b in enumerate(bins))
        np.testing.assert_allclose(fitted+residual, ctx["blocks"]["E"][rows], atol=1e-12)
        state["cp_folds"].append(dict(rows=rows, role=roles, X_ab=ab, Ehat=fitted, R=residual,
                                 bins={name:bins[j*10:j*10+10] for j, name in enumerate(("fit","cal","test"))}))
    actual = m.gain_draw(ctx, old, prepared, ref, 7, False)
    assert actual == pytest.approx(old._cp_rep(7), abs=1e-12)
    idx = m.donors(np.random.default_rng(23004), groups, True)
    assert np.all(idx != np.arange(len(rows)))
    np.testing.assert_equal(ctx["person"][rows], ctx["person"][rows[idx]])
    assert np.isfinite(m.gain_draw(ctx, old, prepared, ref, 23004, True))


def test_gates_and_plus_one():
    labels = {m.FULL: dict(mean=.45), "E": dict(upper_tail=.05)}
    edge = dict(mean=.02, ci95=[.001, .03])
    cp = dict(mean=0., upper_tail=.05)
    assert m.gates(edge, edge, labels, cp, True)["conditional"] == "PASS"
    assert m.gates(edge, edge, labels, cp, False)["conditional"] == "INVALID"
    assert m.gates(edge, edge, labels, dict(cp, mean=-.031), True)["conditional"] == "INVALID"
    assert m.gates(edge, edge, labels, dict(cp, mean=.001), True)["conditional"] == "FAIL"
    assert m.gates(dict(edge, ci95=[0., .1]), edge, labels, cp, True)["parent"] == "FAIL"
    labels[m.FULL]["mean"] = .551
    assert m.gates(edge, edge, labels, cp, True)["parent"] == "INVALID"
    assert m.null_summary(np.array([1., 2., 3.]), 2.)["upper_tail"] == .75


def test_ties_abstained_fill_and_shift_direction():
    p = np.array([[.99, .5, .5, .3, .95]])
    ab = np.array([[True, False, False, False, True]])
    order = np.array([[4, 3, 2, 0, 1]])
    assert m.priority(p, ab, order).tolist() == [[2, 1, 3, 4, 0]]
    rng = np.random.default_rng(48)
    p = rng.random((3, 120))
    ab = p < .2
    ab[0] = True
    order = np.stack([rng.permutation(120) for _ in p])
    truth = rng.random((2, 120)) < .4
    valid = np.array([True, False, True])
    counts = m.shift_counts(p, ab, order, truth, valid)
    for j in (1, 100):
        offsets = np.random.default_rng([2302,j]).integers(10,111,3)
        for r, i in enumerate([0,2]):
            values, veto = np.roll(p[i], offsets[i]), np.roll(ab[i], offsets[i])
            choice = sorted(order[i], key=lambda pos: -values[pos] if not veto[pos] else 1)
            assert counts[j-1, r].tolist() == [truth[r,choice[:k]].sum() for k in (4,8,16)]


def test_selection_accounting_know_missing_and_bootstrap(modules, observed):
    old, _ = modules
    ctx, p, ab = observed
    data = dict(ctx["data"], lab=ctx["data"]["lab"].copy())
    data["lab"][0] = old.NA
    result = m.ranking(dict(ctx, data=data), old, p, ab, True)
    assert result["people"] == 37 and result["observed_dwell"] == "unavailable"
    assert result["encoding_rt"] == "unavailable"
    for k in (4,8,16):
        arms = result["budgets"][str(k)]["arms"]
        assert arms["chance"]["coverage"]["mean"] == pytest.approx(k/120)
        assert all(row["slots"] == 37*k for name,row in arms.items() if name != "chance" and row)
    q = p[m.MAIN][ctx["silent"]].reshape(38,120)
    v = ab[m.MAIN][ctx["silent"]].reshape(38,120)
    y = data["lab"][ctx["silent"]].reshape(38,120) == old.R
    cov = []
    for i in range(1,38):
        tie = np.random.default_rng([2301,i+1]).permutation(120)
        picks = sorted(tie,key=lambda j: -q[i,j] if not v[i,j] else 1)[:8]
        cov.append(y[i,picks].sum()/y[i].sum())
    draws = np.random.default_rng(2303).integers(0,37,(10000,37))
    diff = (np.array(cov)-8/120)*100
    main = result["budgets"]["8"]
    np.testing.assert_allclose(main["detector_minus_pp"]["chance"]["ci95"],
                               np.quantile(diff[draws].mean(1), [.025,.975]))
    assert main["arms"][m.MAIN]["coverage"]["mean"] == pytest.approx(np.mean(cov))
    assert main["shifted"]["draws"] == 100
    assert "NaN" not in json.dumps(result,allow_nan=False)
    assert m.rank_screen(False, main["detector_minus_pp"], main["shifted"])["chance"] == "INVALID"


def test_chance_precision_cannot_reveal_excluded_remember_count(modules, observed):
    old, _ = modules
    ctx, p, ab = observed
    full = m.ranking(ctx, old, p, ab, True)
    labels = ctx["data"]["lab"].copy()
    silent = ctx["silent"]
    whole = int((labels[silent] == old.R).sum())
    for row in full["budgets"].values():
        assert row["arms"]["chance"]["precision"]["mean"] == pytest.approx(whole/(38*120))

    # A missing non-hit removes one recording without changing the known total.
    excluded = silent & (ctx["person"] == 1)
    labels[np.flatnonzero(excluded & (labels == old.K))[0]] = old.NA
    partial = m.ranking(dict(ctx, data=dict(ctx["data"], lab=labels)), old, p, ab, True)
    assert partial["people"] == 37
    leaked = (labels[silent & ~excluded] == old.R).mean()
    assert whole - round(leaked*37*120) == (labels[excluded] == old.R).sum()
    assert set(partial["screens"]) == {"chance", "robustness"}
    for k in (4, 8, 16):
        row = partial["budgets"][str(k)]
        chance = row["arms"]["chance"]
        assert chance["precision"] is None
        assert chance["coverage"]["mean"] == pytest.approx(k/120)
        assert set(row) == {"arms", "shifted", "detector_minus_pp"}
        # No precision contrast. The surviving paired comparison is exactly
        # coverage minus the public K/120, including its interval.
        delta = row["detector_minus_pp"]["chance"]
        model = row["arms"][m.MAIN]
        if model is None:
            assert delta is None
        else:
            coverage = model["coverage"]
            assert delta["mean"] == pytest.approx(100*(coverage["mean"]-k/120))
            np.testing.assert_allclose(delta["ci95"], 100*(np.array(coverage["ci95"])-k/120))


def test_small_cell_complements_and_decisions(modules, observed):
    old, _ = modules
    ctx, p, ab = observed
    mask = np.zeros((20,120),bool)
    mask[:, :8] = True
    truth = np.zeros_like(mask)
    truth[:,::2] = True
    narrow = mask.copy()
    narrow[:,4:] = False
    truth[:,4:8] = False
    truth[0,4] = True
    assert m.releasable(mask, truth, []) and m.releasable(narrow, truth, [])
    assert not m.releasable(narrow, truth, [mask])
    assert not m.supported(np.ones((4,100),bool))
    leak = dict(p)
    leak[m.MAIN] = ctx["y"].astype(float)
    result = m.ranking(ctx, old, leak, {**ab,m.MAIN:np.zeros_like(ab[m.MAIN])}, True)
    main = result["budgets"]["8"]
    assert main["arms"][m.MAIN] is main["shifted"] is None
    assert all(x is None for x in main["detector_minus_pp"].values())
    assert result["screens"] == dict(chance=None,robustness=None)
    diffs = {k:dict(ci95=[.1,2]) for k in ("chance","shifted",m.BASE,"A","O+B")}
    assert m.rank_screen(True,diffs,dict(upper_tail=.05)) == dict(chance="PASS",robustness="PASS")
    diffs["O+B"] = None
    assert m.rank_screen(True,diffs,dict(upper_tail=.05))["robustness"] is None


def test_aggregate_command_and_recheck(tmp_path, modules, monkeypatch):
    # Exercise the full command with generated features. Stub only the repeated
    # null fits after one real fit of each kind. Their parity is tested above.
    old, _ = modules
    data = fake(old)
    data["lab"][0] = old.NA
    audits = []
    seeds, shifts, cache = [], [], {}
    predict, gain = m.predict, m.gain_draw

    def generated(root, *args, audit=False):
        assert root == tmp_path.resolve()
        audits.append(audit)
        if audit and len(audits) == 4:
            raise ValueError("changed generated input")
        return data

    def predictions(ctx, parent, detector, seed=None):
        if seed is None:
            return predict(ctx, parent, detector)
        seeds.append(seed)
        if "labels" not in cache:
            cache["labels"] = predict(ctx, parent, detector, seed)
        return cache["labels"]

    def control(ctx, parent, prepared, ref, seed, circular):
        shifts.append((seed, circular))
        if circular not in cache:
            cache[circular] = gain(ctx, parent, prepared, ref, seed, circular)
        return cache[circular]

    monkeypatch.setattr(m, "load", generated)
    monkeypatch.setattr(m, "predict", predictions)
    monkeypatch.setattr(m, "gain_draw", control)
    folder = tmp_path / "derived" / HERE.name
    assert m.main(["--output", "demo"]) == 0
    assert audits == [False, True]
    assert seeds == list(range(1, 100))
    assert shifts == ([(i, False) for i in range(1, 1000)] + [(i, True) for i in range(23001, 23200)])
    text = (folder / "demo/aggregate.json").read_text()
    result = json.loads(text)
    assert result["conditional"]["eligible"] == 33
    assert result["selection"]["people"] == 37
    assert result["selection"]["budgets"]["8"]["arms"]["chance"]["coverage"]["mean"] == pytest.approx(8/120)
    for s in ("sub-", "stimulus_list", "response_time", "per_person", "weights", str(tmp_path)):
        assert s not in text
    assert m.main(["--output", "tampered"]) == 1
    assert audits == [False, True]*2
    assert json.loads((folder/"tampered/aggregate.json").read_bytes()) == {"status": "invalid"}
