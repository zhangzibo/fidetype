"""Generated fixtures only. Never discover the original feature directory."""
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np
import pytest

B = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("b1b.py"))))


def fixture(folder, count=3, test_labels=False):
    records = []
    for rank in range(1, count + 1):
        record = dict(subject=f"synthetic-{rank}", rank=rank, sessions=[])
        records.append(record)
        for number in (2, 5, 8, 11):
            record["sessions"].append({"session": number})
            n = 48 if number != 2 else 24
            rng = np.random.default_rng([rank, number])
            x = rng.normal(size=(n, 2, 3))
            row = dict(labels=np.array(["keep", "bad"]), main=x, p0=x.copy(),
                       lst=np.repeat(np.arange(n // 6), 6), sp=np.tile(np.arange(1, 7), n // 6))
            if number != 11 or test_labels:
                row["y"] = np.tile([0, 0, 1, 0, 1, 1], n // 6)
            if number == 11:
                row.update(n2=x.copy(), n3a=x.copy(), n3b=rng.normal(size=x.shape))
                row["n3a"][0, 1, 1] = np.nan
            np.savez(folder / f"r{rank:02d}_ses{number}.npz", **row)
    return records


def cohort(folder, test=False):
    return [B.load_person(folder, c, "sample", test) for c in fixture(folder, test_labels=test)]


def test_frozen_end_to_end_without_test_labels_at_fit(tmp_path, monkeypatch):
    train = cohort(tmp_path)
    assert all(p["test"] is None and p["train"]["main"].shape == (72, 3) for p in train)
    assert all(p["order"].sum() == 12 for p in train)
    frozen = B.fit_bundle(train)
    np.savez(tmp_path / "fixture.npz", **frozen)
    with np.load(tmp_path / "fixture.npz", allow_pickle=False) as archive:
        restored = dict(archive)
    meta = json.loads(restored["metadata"].tobytes())
    assert len(meta["cases"]) == 44
    assert meta["matched"] == [0, 1, 2]
    for model in meta["cases"]["main"]["models"]:
        assert model["base"] == .5
        assert model["plus_target"] == .6
        assert model["minus_target"] == .55
    for i in range(3):
        assert np.all(restored[f"n4_{i}"] != np.arange(48))
    monkeypatch.setattr(B.G, "fit_logreg", lambda *_: pytest.fail("refit"))
    report = B.evaluate(cohort(tmp_path, True), restored, boots=80)
    assert report["full"] == report["matched"]
    assert report["full"]["main"]["plus"]["words"] == 144
    assert report["full"]["n2"]["agreement"] == 1
    assert report["full"]["n5"]["auc"]["mean"] == .5
    assert len(report["nulls"]) == 40
    text = B.encode(report).decode()
    for private in ("synthetic-", "rank", "sessions", "platt", "lengths", "intercept"):
        assert private not in text


def test_b1_order_and_n1(tmp_path):
    p = cohort(tmp_path)
    lists = np.array([1, 1, 3])
    assert B.order_mask("fixture", 2, lists).all()
    labels = B.layout(p)
    rng = np.random.default_rng([4, 2026])
    expected = np.concatenate([rng.permutation(labels[part]) for person in p for part in person["slots"]])
    m = B.permutation(p, {}, "n1", 4)
    np.testing.assert_array_equal(labels[m], expected)
    assert np.all(labels[m[p[0]["roles"][-1]]] == -1)


def artificial(sizes):
    people = []
    for rank, (train, positive, order, cert, test) in enumerate(sizes):
        people.append(dict(lengths=[train, order + cert, test], order=np.arange(order + cert) < order,
                           labels=np.r_[np.zeros(train), np.ones(positive), np.zeros(order-positive+cert+test)]))
    return people, B.layout(people)


def test_unequal_slots_multiple_strata_and_boundaries():
    people, y = artificial([(5, 2, 10, 6, 5), (3, 2, 10, 3, 3), (2, 2, 10, 3, 2),
                            (4, 5, 5, 0, 4), (4, 5, 5, 0, 4)])
    bins, omitted = B.strata(people, y)
    assert bins == {2: [0, 1, 2], 9: [3, 4]} and not omitted
    for seed in range(20):
        m = B.permutation(people, bins, "n6", seed)
        # Reconstruct the registered donor positions without using the runner's rotation.
        expected = np.arange(len(y))
        for j, members in bins.items():
            for r in range(4):
                rng = np.random.default_rng([seed, 2026, 6, j, r])
                ids = [i for i in members if people[i]["roles"][r].size]
                if not ids:
                    continue
                rng.shuffle(ids)
                order = []
                largest = 0
                for i in ids:
                    slots = people[i]["roles"][r].copy()
                    rng.shuffle(slots)
                    order.extend(slots)
                    largest = max(largest, len(slots))
                shift = rng.integers(largest, len(order) - largest, endpoint=True)
                for t, recipient in enumerate(order):
                    expected[recipient] = order[(t + shift) % len(order)]
        np.testing.assert_array_equal(m, expected)
        np.testing.assert_array_equal(np.sort(m), np.arange(len(m)))
        for group in bins.values():
            for i in group:
                for r, slots in enumerate(people[i]["roles"]):
                    others = np.concatenate([people[j]["roles"][r] for j in group if i != j])
                    assert np.isin(m[slots], others).all()


def test_incompatible_support():
    people, y = artificial([(3, 1, 4, 2, 5), (3, 1, 4, 2, 6), (3, 0, 0, 0, 3)])
    assert B.strata(people, y) == ({}, {"test": 2, "no_order": 1})


def test_disabled_gates_and_targets(tmp_path, monkeypatch):
    people = cohort(tmp_path)
    y = B.layout(people)
    person = people[0]
    train, order, _, _ = person["roles"]
    y[order] = 1
    assert B.fit_one(person, y, "main")[0]["reason"] == "single_order"
    y[order[0]] = 0
    calls = []
    def gate(*args, **kw):
        calls.append(kw["delta"])
        return {"lambda": None}
    monkeypatch.setattr(B.G, "fit_gate", gate)
    model, _ = B.fit_one(person, y, "main")
    assert model["plus_reason"] == "target_outside" and calls == [.1 / 30]
    y[train] = 0
    assert B.fit_one(person, y, "main")[0]["reason"] == "single_train"


def test_weighting_and_zero_flags():
    def row(y, flag, base):
        return dict(y=np.array(y), plus=np.array(flag, bool), model=dict(base=base))
    rows = [row([1, 1, 0], [1, 1, 0], .5), row([0, 1, 1], [1, 0, 0], .3),
            row([0, 0, 0], [0, 0, 0], .2)]
    d = B.direction(rows, "plus", np.array([[0, 0, 1], [2, 2, 2]]))
    assert d["order_excess"] == pytest.approx(.7 / 3)
    assert d["order_equal"] == pytest.approx(.1)
    assert d["test_excess"] == pytest.approx(0)
    assert d["wrong_rate"] == pytest.approx(1/3)
    assert d["wrong_rate_boot"]["omitted"] == 1
    assert d["flag_rate_boot"]["omitted"] == 0


def test_freeze_and_separation(tmp_path):
    data = b"synthetic"
    fields = dict(inputs="a", code="b", plan="c", environment="d")
    manifest = dict(fields, bundle=B.digest(data))
    B.verify(data, manifest, fields)
    for k in manifest:
        with pytest.raises(ValueError):
            B.verify(data, {**manifest, k: "changed"}, fields)
    with pytest.raises(ValueError):
        B.verify(data + b"x", manifest, fields)
    for path in (B.HERE, tmp_path / "cache/child"):
        with pytest.raises(ValueError):
            B.bundle_path(path, tmp_path / "cache")


@pytest.mark.parametrize("failure", ["absent", "empty", "projection", "extra", "lost", "changed", "unlisted"])
def test_private_inventory_is_required(tmp_path, failure):
    folder = tmp_path / "feat"
    folder.mkdir()
    roster = fixture(folder, count=1)
    files = {p.name: B.digest(p.read_bytes()) for p in folder.glob("*.npz")}
    public = dict(n_sessions=4, index_mode="sample", a0={"pass": True})
    private = dict(public, features_sha256=files)
    gate = tmp_path / "gate.json"
    gate.write_bytes(B.encode(private))
    assert B.verify_inventory(tmp_path, public, roster) == files
    if failure == "absent":
        private.pop("features_sha256")
    elif failure == "empty":
        private["features_sha256"] = {}
    elif failure == "projection":
        private["a0"] = {"pass": False}
    elif failure == "extra":
        (folder / "r01_ses2_onset.npz").write_bytes(b"alternate")
    elif failure == "lost":
        files["r01_ses99.npz"] = B.digest(b"missing")
    elif failure == "changed":
        (folder / "r01_ses11.npz").write_bytes(b"changed")
    else:
        roster[0]["sessions"][-1]["session"] = 99
    gate.write_bytes(B.encode(private))
    with pytest.raises(ValueError):
        B.verify_inventory(tmp_path, public, roster)


def test_outcome_precedence_and_partial_support():
    def group():
        real = dict(flags=1, flag_rate=.05, order_excess=.10,
                    order_excess_boot={"ci": [0., .2]}, test_excess_boot={"ci": [.01, .2]})
        noise = dict(flag_rate=.10, flag_cp=[0, .20], flag_rate_boot={"ci": [0, .20]})
        auc = dict(n=3, mean=.55, p_two_sided=.009)
        return dict(main=dict(people=3, auc=auc, plus=real), n3b=dict(plus=noise),
                    n4=dict(plus=dict(flags=1, test_excess=.05)))
    full, matched = group(), group()
    counts = {"n1": 4, "n6": 4}
    assert B.verdict(full, matched, counts) == "A"
    assert B.verdict(full, None, {"n1": 4}) == "incomplete"
    matched["main"]["plus"]["flag_rate"] = .049
    assert B.verdict(full, matched, counts) == "B"
    assert B.verdict(full, matched, dict(counts, n6=5)) == "C"
    matched["n4"]["plus"]["test_excess"] = .051
    assert B.verdict(full, matched, counts) == "C"
    full["main"]["auc"]["n"] = 2
    assert B.verdict(full, matched, counts) == "N"
