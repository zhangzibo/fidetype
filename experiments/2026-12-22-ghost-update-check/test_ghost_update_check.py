"""Synthetic update decisions, private cache layout and source checks only."""
import importlib.util
import io
import json
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("update_check_cli", Path(__file__).with_name("run.py"))
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def synthetic(visit):
    n = {2: 3840, 3: 3483}[visit]
    rng = np.random.default_rng(445 + visit)
    person = np.arange(n) * 16 // n
    idx = np.empty(n, int)
    for i in range(16):
        where = person == i
        idx[where] = i * 2000 + (visit - 2)*500 + np.arange(where.sum())
    y = rng.integers(0, 2, n)
    p = r.expit(rng.normal(0, .5, n) + (2*y-1)*.7)
    return dict(person=person, index=idx, y=y, M0__p=p, M0__abstain=np.arange(n) % 7 == 0)


def encoded(arrays):
    buffer = io.BytesIO()
    np.savez(buffer, **arrays)
    return buffer.getvalue()


def reference(z):
    y = z["y"]
    return dict(n_R=len(y), n_R_err=int(y.sum()),
                maps=dict(M0=dict(brier=float(((y-z["M0__p"])**2).mean()),
                                  abstain_rate=float(z["M0__abstain"].mean()))))


def test_order_membership_and_integrity():
    a, b = synthetic(2), synthetic(3)
    parent = dict(S2=reference(a), S3=reference(b))
    one, two = encoded(a), encoded(b)
    rows = r.load((one, two), parent)
    assert len(rows) == 16 and all(len(pair) == 2 for pair in rows)
    for i, pair in enumerate(rows):
        for (p, y, veto), z in zip(pair, (a, b)):
            for actual, k in ((p, "M0__p"), (y, "y"), (veto, "M0__abstain")):
                np.testing.assert_array_equal(actual, z[k][z["person"] == i])
    for key, invalid in [
        ("index", b["index"][::-1]), ("index", b["index"]-500),
        ("index", np.zeros_like(b["index"])), ("person", b["person"][::-1]),
        ("person", b["person"] + 1), ("y", b["y"] + 1), ("M0__p", b["M0__p"] * np.nan),
        ("M0__p", b["M0__p"].astype("f")), ("M0__p", 1-b["M0__p"]),
        ("M0__abstain", ~b["M0__abstain"]), ("M0__abstain", b["M0__abstain"][:-1])]:
        with pytest.raises(ValueError):
            r.load((one, encoded({**b, key: invalid})), parent)
    parent["S3"]["n_R_err"] += 1
    with pytest.raises(ValueError):
        r.load((one, two), parent)


def test_supply_and_penalized_fit():
    y = np.tile([0, 0, 1], 21)
    original = y.copy()
    arms = [r.supplied(y, 2, 3, j) for j in range(4)]
    np.testing.assert_array_equal(arms[0], y)
    np.testing.assert_array_equal(arms[1], 1-y)
    np.testing.assert_array_equal(arms[2], np.random.default_rng([1221, 2, 3, 2]).permutation(y))
    assert (arms[3] != y).sum() == 12
    assert not np.array_equal(arms[3], r.supplied(y, 2, 2, 3))
    np.testing.assert_array_equal(original, y)
    x = (2*y-1).astype(float)
    for j, labels in enumerate(arms + [np.zeros_like(y)]):
        a, b = r.fit(x, labels)
        residual = r.expit(a*x+b) - labels
        assert abs(np.mean(x*residual)+.01*(a-1)) < 1e-6
        assert abs(residual.mean()+.01*b) < 1e-6
        if j < 2:
            assert (a > 0) == (j == 0)


def test_saturated_probabilities_and_rare_labels():
    rng = np.random.default_rng(951)
    for i in range(12):
        n = rng.integers(120, 264)
        y = rng.binomial(1, rng.choice([.02, .35, .99]), n)
        p = rng.choice([0, 1, .01, .15, .5, .8, .98], n)
        cases = r.propose(p, y[:n//3], y[n//3:2*(n//3)], i, 2+i%2)
        assert len(cases) == 5
        assert all(np.all((0 <= new) & (new <= 1)) for _, new, _ in cases)


def test_gate_checks():
    y = np.tile([0, 1], 20)
    old = np.full(len(y), .5)
    better = .2 + .6*y
    assert r.gate(y, 1., old, better, y)
    assert not r.gate(y, 1., old, old, y)
    assert not r.gate(y, 0., old, better, y)
    assert not r.gate(y, 1., old, better, 1-y)
    assert not r.gate(y, 1., old, better+.02, y)
    assert not r.gate(y, 1., old, .4999 + .0002*y, y)
    for n in (2, 3):
        labels = (np.arange(40) < n).astype(int)
        assert r.gate(labels, 1., old, better, y) == (n == 3)
        assert r.gate(y, 1., old, labels, labels) == (n == 3)


def test_audit_labels_cannot_enter_decision(monkeypatch):
    y = np.tile([0, 1], 61)
    p = .3+.4*y
    veto = np.ones_like(y, bool)
    before = r.propose(p, y[:40], y[40:80], 0, 2)
    assert all(len(old) == len(new) == 42 for old, new, _ in before)
    assert before[0][2] and not before[1][2] and before[-1][2]
    np.testing.assert_array_equal(before[-1][1], p[80:])
    np.testing.assert_allclose(before[-1][0], r.expit(r.logit(p[80:])+2))
    after = r.propose(p, y[:40], 1-y[40:80], 0, 2)
    assert not after[0][2]
    for (_, a, _), (_, b, _) in zip(before, after):
        np.testing.assert_array_equal(a, b)
    # Capture the actual inputs at the scoring boundary.
    recorded = []
    def spy(p_in, fit_y, check_y, i, j):
        assert np.array_equal(fit_y, y[:40]) and np.array_equal(check_y, y[40:80])
        assert len(p_in) == 122
        recorded.append((i, j))
        return before
    monkeypatch.setattr(r, "propose", spy)
    monkeypatch.setattr(r, "summarize", lambda old, new, a: dict(policy=a, audit=new))
    def replay(labels):
        return r.analyse([[(p, labels, veto)]*2 for _ in range(16)])
    normal = replay(y)
    altered = replay(np.r_[y[:80], 1-y[80:]])
    assert recorded[:32] == [(i, j) for i in range(16) for j in (2, 3)]
    np.testing.assert_array_equal(normal["policy"], altered["policy"])
    assert not np.allclose(normal["audit"], altered["audit"])
    assert normal["roles"] == dict(fit=1280, check=1280, audit=1344)
    assert normal["native_abstention"]["fraction"] == 1.
    short = [(p[:119], y[:119], veto[:119])]*2
    assert r.analyse([short]*16) == {"status": "insufficient_coverage"}


def fixture():
    old = np.full((16, 2, 5), .2)
    new = old + np.array([-.03, .1, .05, .02, -.04])
    yes = new < old
    return old, new, yes


def test_matched_random_ties_and_paired_bounds():
    old, new, yes = fixture()
    bits = yes[:, :, :4]
    draw = r.assignments(bits)
    assert draw.shape == (9999, 16, 2, 4)
    assert np.all(draw.sum(axis=3) == bits.sum(axis=2))
    assert r.matched(old[:, :, :4], old[:, :, :4], bits)["lower_tail"] == 1.
    report = r.summarize(old, new, yes)
    assert report["screen"] == "pass"
    table = report["learned"]["counts"]
    assert table["harmful"]["refused"] == 96 and table["useful"]["refused"] == 0
    assert report["learned"]["matched"]["lower_tail"] == .0001
    assert report["learned"]["losses"]["random"]["mean"] == pytest.approx(.2+.25*.14/4)
    assert report["arms"]["repair"]["counts"]["useful"]["accepted"] == 32
    yes[:6, :, 0] = False
    new[:, :, 0] -= np.arange(16)[:, None]/1000
    report = r.summarize(old, new, yes)
    assert report["screen"] == "fail"
    assert report["learned"]["counts"]["useful"]["refused"] == 12
    got = report["arms"]["clean"]["losses"]
    assert got["random"]["mean"] == pytest.approx(.2+(.625 * (-.03-.0075)))
    boot = np.random.default_rng(1223).integers(0, 16, size=(10000, 16))
    diffs = (old[:, 0, 0]-new[:, 0, 0]) * yes[:, 0, 0]
    expected = np.percentile(diffs[boot].mean(axis=1), [2.5, 97.5])
    np.testing.assert_allclose(got["gains"]["always_keep"]["ci95"], expected)


def test_randomization_against_manual_reassignment():
    from itertools import permutations

    rng = np.random.default_rng(233)
    old, new = rng.random((2, 16, 2, 4))
    yes = rng.random(old.shape) > .5
    orders = list(permutations(range(4)))
    codes = np.random.default_rng(1222).integers(0, 24, (9999, 16, 2))
    bits = r.assignments(yes)
    for k in (0, 10, 9998):
        for i in range(16):
            for v in (0, 1):
                np.testing.assert_array_equal(bits[k, i, v], yes[i, v, list(orders[codes[k, i, v]])])
    observed = np.where(yes, new, old).mean()
    null = np.where(bits, new, old).mean(axis=(1, 2, 3))
    match = r.matched(old, new, yes)
    assert match["at_or_below"] == int((null <= observed).sum())
    assert match["mean"] == pytest.approx(null.mean())
    np.testing.assert_allclose(match["range95"], np.percentile(null, [2.5, 97.5]))


def test_loss_weight_and_material_boundaries():
    delta = np.tile([.002, -.002, .0019, -.0019], (16, 1))
    accepted = delta < 0
    accepted[:4, 0] = True
    delta[:4, 0] = .01
    t = r.counts(delta, accepted)
    assert t["indeterminate"]["total"] == 32
    assert t["harmful"]["refusal_rate"] == .75
    assert t["harmful"]["loss_fraction_refused"] == pytest.approx(.024/.064)
    assert t["useful"]["accepted"] == 16
    old, new, yes = fixture()
    assert r.summarize(old, old, yes)["screen"] == "insufficient_evidence"


def test_count_and_loss_complements():
    old, new, yes = fixture()
    yes[:2, :, 1] = True
    report = r.summarize(old, new, yes)
    assert report["screen"] == "insufficient_evidence"
    assert report["learned"]["counts"]["harmful"] == {"total": 96}
    for k in r.ARMS[:4]:
        assert report["arms"][k]["counts"] is None
        assert set(report["arms"][k]["losses"]) == {"always_keep", "always_accept"}
    yes[2, :, 1] = True
    report = r.summarize(old, new, yes)
    assert report["learned"]["counts"]["harmful"]["accepted"] == 6
    new[:2, :, 0] = .2
    assert r.summarize(old, new, yes)["learned"]["counts"] is None
    yes[:] = False
    yes[0, :, 4] = True
    yes[1, :, 0] = True
    report = r.summarize(old, new, yes)
    assert report["learned"]["matched"] is None
    assert "gated" not in report["arms"]["repair"]["losses"]
    assert report["arms"]["repair"]["counts"]["useful"] == {"total": 32}


@pytest.fixture
def fake_root(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(root))
    repo = root / "repo"
    here = repo / "experiments" / r.HERE.name
    parent = here.with_name(r.PARENT)
    ref = here.with_name(r.REFERENCE)
    cache = root / "derived" / r.PARENT
    history = cache.with_name(r.REFERENCE) / "previous"
    for folder in (here, parent / "results", ref, cache, history):
        folder.mkdir(parents=True)
    monkeypatch.setattr(r, "ROOT", repo)
    monkeypatch.setattr(r, "HERE", here)
    for path in (here/"run.py", ref/"run.py", ref/"conformal_replay.py", ref/"freeze.json", parent/"run.py"):
        path.write_bytes(b"synthetic\n")
    primary, hashes = {}, {}
    for i in (2, 3):
        z = synthetic(i)
        name = f"S{i}"
        raw = encoded(z)
        (cache / f"per_trial_primary_{name}.npz").write_bytes(raw)
        primary[name] = reference(z)
        hashes[name] = r.digest(raw)
    info = dict(freeze_sha256_lf=r.source(ref/"freeze.json"),
                sources_sha256_lf={k: r.source(ref/k) for k in ("run.py", "conformal_replay.py")})
    (history/"aggregate.json").write_text("{}")
    (history/"receipt.json").write_text(json.dumps(dict(provenance=info, input_sha256=hashes)))
    frozen = {"prereg.md": "generated"}
    checks = dict(I0={"prereg.md": True, "label_counts_output": True}, I1=True, I2=True, I3=True, I4_pass=True)
    result = dict(primary=primary, integrity=checks, frozen_hashes=frozen, prereg_sha256="generated",
                  run_py_sha256=r.source(parent/"run.py"))
    (parent/"freeze.json").write_text(json.dumps({"sha256": frozen}))
    (parent/"results/summary.json").write_text(json.dumps(result))
    pins = {p.relative_to(repo).as_posix(): r.source(p) for p in repo.rglob("*") if p.is_file()}
    (here/"freeze.json").write_text(json.dumps(dict(sha256_lf=pins)))
    monkeypatch.setattr(r, "LOCK", r.source(here/"freeze.json"))
    return root / "derived"


def test_generated_cli(fake_root, capsys):
    base = fake_root / r.HERE.name
    assert r.main(["--output", "example"]) == 0
    directory = base / "example"
    assert [p.name for p in directory.iterdir()] == ["aggregate.json"]
    text = (directory/"aggregate.json").read_text()
    report = json.loads(text)["result"]
    assert report["people"] == 16 and report["visits"] == report["no_change_rejections"] == 32
    assert report["rows"] == sum(report["roles"].values()) == 7323
    assert report["learned"]["proposals"] == 128
    assert report["status"] == "scored"
    assert not any(k in text for k in ('"index"', '"person"', 'M0__', 'input_sha256', 'npz', 'derived'))
    assert r.main(["--output", "example"]) == r.main(["--output", "../escape"]) == 2
    (r.HERE/"freeze.json").write_text("{}")
    assert r.main(["--output", "new"]) == 2
    assert not (base/"new").exists()
    output = capsys.readouterr()
    assert output.out == "scored\n" and str(fake_root) not in output.err


def test_receipt_rejection_and_changed_input(fake_root, monkeypatch):
    receipt = fake_root / r.REFERENCE / "previous/receipt.json"
    other = receipt.parent.with_name("other")
    other.mkdir()
    wrong = json.loads(receipt.read_bytes())
    wrong["input_sha256"]["S2"] = "wrong"
    (other/"receipt.json").write_text(json.dumps(wrong))
    (other/"aggregate.json").write_text("{}")
    with pytest.raises(ValueError):
        r.inputs(fake_root)
    (other/"receipt.json").write_bytes(receipt.read_bytes())
    assert len(r.inputs(fake_root)) == 2

    def changed(_):
        (fake_root/r.PARENT/"per_trial_primary_S2.npz").write_bytes(b"changed")
        return dict(status="scored")

    monkeypatch.setattr(r, "analyse", changed)
    assert r.main(["--output", "changed"]) == 2
    assert not list((fake_root/r.HERE.name/"changed").iterdir())


def test_no_real_inputs_for_source_and_mask_checks(fake_root, monkeypatch):
    parent = r.HERE.with_name(r.PARENT)
    summary = parent / "results/summary.json"
    ref = json.loads(summary.read_bytes())
    ref["integrity"]["I4_pass"] = False
    summary.write_text(json.dumps(ref))
    with pytest.raises(ValueError):
        r.parent_checks(parent)
    with pytest.raises(ValueError):
        r.provenance()
    monkeypatch.setenv("OPENBLAS_NUM_THREADS", "2")
    with pytest.raises(ValueError):
        r.provenance()
