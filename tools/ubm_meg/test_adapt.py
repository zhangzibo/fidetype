"""Generated U2 inventories, SDK models and CPU tensors only."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
import pytest

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ubm_meg import adapt as a, decoder, release, study  # noqa: E402
from tools.ubm_meg.test_release import payload, roster  # noqa: E402


@pytest.fixture(scope="module")
def inventory():
    index, blocks = roster()
    return release.Inventory(index, blocks, expected=release.inventory_digest(index, blocks))


@pytest.fixture(scope="module")
def target(inventory):
    train = inventory.fit("train", "raw").items
    return max(sorted({x.person for x in train}), key=lambda p: sum(x.person == p for x in train))


def source(inv, target, arm, n=18):
    train = inv.fit("train", arm, target=target)
    val = inv.fit("val", arm, target=target)
    assert all(x.person != target for x in train.items + val.items)
    people = sorted({x.person for x in train.items})
    config = dict(n_channels=1536, window_samples=2, time_bins=2) if arm.startswith("ubm") else {}
    model = decoder.SentenceContextDecoder(decoder.SentenceModelConfig(
        n_subjects=n, label_smoothing=.05, **config))
    with torch.no_grad():
        model.subj_b.normal_()
        model.subj_w.add_(.01)
    return a.Source(model, dict(zip(people, range(18), strict=True)), train.scope, val.scope)


def signal(block):
    return np.broadcast_to(np.linspace(-1, 1, block.n_times, dtype=np.float32), (306, block.n_times))


def pooled(item, *, timing):
    return np.random.default_rng([item.ordinal, item.trial.trial_idx, timing]).standard_normal(
        (len(item.trial.key_abs), 3072)).astype(np.float16)


def evidence(inv, target, arm, k):
    role = inv.fit("target_train", arm, target=target, k=k)
    rows, refs = payload(role)
    timing = arm.endswith("timing")
    for i, item in enumerate(role.items):
        if arm.startswith("ubm"):
            x = pooled(item, timing=timing)
        else:
            x = study.raw_windows(item, timing=timing, signal=None if timing else signal(item.block))
        refs[i] = replace(refs[i], sha256=sha256(x).hexdigest())
    return dict(segments=rows[::-1], features=refs, expected=role.receipt(rows, refs),
                signal=signal if arm == "raw" else None, pooled=pooled if arm.startswith("ubm") else None)


def forbidden(*args, **kwargs):
    raise AssertionError("unexpected access")


def test_zero_is_independent_and_blind(inventory, target, monkeypatch):
    src = source(inventory, target, "raw")
    monkeypatch.setattr(release.Role, "open", forbidden)
    monkeypatch.setattr(release.Inventory, "scoring", forbidden)
    monkeypatch.setattr(a, "_fit", forbidden)
    state = torch.get_rng_state()
    model, mapping = a.adapt(src, inventory, target=target, arm="raw", k=0,
                             segments=object(), features=object(), signal=forbidden)
    assert torch.equal(torch.get_rng_state(), state)
    assert mapping == {**src.subject_map, target: 18} and model.cfg.n_subjects == 19
    assert not model.training and src.model.training and src.model.cfg.n_subjects == 18
    assert torch.equal(model.subj_w[18], torch.eye(128)) and not model.subj_b[18].any()
    for name, param in src.model.named_parameters():
        new = model.get_parameter(name)
        assert param.data_ptr() != new.data_ptr()
        assert torch.equal(param, new[:18] if name.startswith("subj_") else new)


@pytest.mark.parametrize("arm,k", [("raw", 5), ("ubm_timing", 20)])
def test_update(inventory, target, arm, k, monkeypatch):
    src = source(inventory, target, arm)
    src.model.requires_grad_(False).eval()
    before = {name: p.detach().clone() for name, p in src.model.named_parameters()}
    args = evidence(inventory, target, arm, k)
    monkeypatch.setattr(release.Inventory, "scoring", forbidden)
    batches = []
    collate = decoder.collate_sentences

    def capture(rows):
        b = collate(rows)
        assert b["subjects"].eq(18).all() and set(b["participant"]) == {target}
        assert len(rows) <= 16
        batches.append(b["index"])
        return b

    monkeypatch.setattr(decoder, "collate_sentences", capture)
    model, _ = a.adapt(src, inventory, target=target, arm=arm, k=k, **args)
    assert len(batches) == 10 * ((k + 15) // 16)
    for epoch in np.array_split(np.arange(len(batches)), 10):
        assert sorted(i for j in epoch for i in batches[j]) == list(range(k))
    assert batches[0] != batches[1]
    assert not model.training and all(p.grad is None for p in model.parameters())
    assert all(torch.equal(before[name], p) for name, p in src.model.named_parameters())
    assert torch.equal(model.subj_w[:18], before["subj_w"])
    assert torch.equal(model.subj_b[:18], before["subj_b"])
    assert not torch.equal(model.subj_w[18], torch.eye(128)) and model.subj_b[18].any()
    for name in ("spatial.conv.weight", "head.weight", "key_head.weight"):
        assert not torch.equal(model.get_parameter(name), before[name])


@pytest.mark.parametrize("arm,k", [("ubm", 50), ("raw_timing", 10)])
def test_fixed_prefix_only(inventory, target, monkeypatch, arm, k):
    src = source(inventory, target, arm)
    args = evidence(inventory, target, arm, k)
    role = inventory.fit("target_train", arm, target=target, k=k)
    seen = []

    def fit(model, original, rows, cfg):
        assert len(rows) == k
        for item, row in zip(role.items, rows, strict=True):
            if arm == "ubm":
                expected, _ = study.decoder_input(pooled(item, timing=False))
            else:
                expected = study.raw_windows(item, timing=True)
            np.testing.assert_array_equal(row["x"].numpy(), expected)
            seen.append(item)

    monkeypatch.setattr(a, "_fit", fit)
    a.adapt(src, inventory, target=target, arm=arm, k=k, **args)
    assert tuple(seen) == role.items


def test_fresh_seeded_fit_across_budgets(inventory, target):
    src = source(inventory, target, "ubm")

    def fit(k):
        args = evidence(inventory, target, "ubm", k)
        return a.adapt(src, inventory, target=target, arm="ubm", k=k, **args)[0]

    first = fit(5)
    other = fit(10)
    assert not torch.equal(first.subj_b[-1], other.subj_b[-1])
    with pytest.raises(ValueError):
        a.adapt(replace(src, model=other), inventory, target=target, arm="ubm", k=0)
    torch.rand(11)
    repeat = fit(5)
    assert all(torch.equal(p, q) for p, q in zip(first.parameters(), repeat.parameters(), strict=True))


def test_source_and_budget_before_open(inventory, target, monkeypatch):
    src = source(inventory, target, "raw")
    other = next(iter(src.subject_map))
    swapped = dict(zip(reversed(src.subject_map), range(18)))
    monkeypatch.setattr(release.Role, "open", forbidden)
    for bad, who, arm, k in [
        (source(inventory, target, "raw", 19), target, "raw", 0),
        (replace(src, subject_map=swapped), target, "raw", 5),
        (replace(src, train_scope=inventory.fit("train", "raw").scope), target, "raw", 5),
        (replace(src, val_scope=""), target, "raw", 5),
        (src, other, "raw", 5), (src, target, "raw_timing", 5),
        (src, target, "raw", True), (src, target, "raw", 7),
        (replace(src, model=source(inventory, target, "ubm").model), target, "raw", 5),
    ]:
        with pytest.raises(ValueError):
            a.adapt(bad, inventory, target=who, arm=arm, k=k)


def test_stale_or_wider_payload_rejected_before_fit(inventory, target, monkeypatch):
    src = source(inventory, target, "ubm")
    args = evidence(inventory, target, "ubm", 5)
    larger = evidence(inventory, target, "ubm", 10)
    stale = dict(args, pooled=lambda item, timing: pooled(item, timing=not timing))
    monkeypatch.setattr(a, "_fit", forbidden)
    for bad in (stale, dict(args, expected=None), dict(args, segments=larger["segments"][:5], pooled=forbidden),
                dict(larger, pooled=forbidden), dict(args, expected=larger["expected"], pooled=forbidden),
                dict(args, features=args["features"][::-1], pooled=forbidden)):
        with pytest.raises(ValueError):
            a.adapt(src, inventory, target=target, arm="ubm", k=5, **bad)
