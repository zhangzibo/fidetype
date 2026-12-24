"""Generated roster and role-only SDK rows. No dataset or recording loader."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ubm_meg import release, study  # noqa: E402
from tools.ubm_meg.test_study import roster  # noqa: E402


@pytest.fixture(scope="module")
def inventory():
    index, blocks = roster()
    return release.Inventory(index, blocks, expected=release.inventory_digest(index, blocks))


def payload(role):
    rows, refs = [], []
    for x in role.items:
        subject, rest = x.block.npz.split("/")
        session, block = rest[:-4].split("_")
        keys = x.trial.key_abs
        rows.append(SimpleNamespace(**vars(x.trial), subject=subject, session=session, block=block,
                                    participant=x.person, npz=x.block.npz, key_labels=(0, 1),
                                    target_text="ab", typed_text="ab", first_key=min(keys),
                                    last_key=max(keys), n_samples=x.block.n_times))
        digest = sha256(bytes([x.ordinal, x.trial.trial_idx])).hexdigest()
        refs.append(release.FeatureRef(role.scope, x.ordinal, x.trial.trial_idx, digest))
    return rows, refs


def test_u1_role_binding_and_snapshot(inventory):
    role = inventory.fit("val", "ubm")
    rows, refs = payload(role)
    pin = role.receipt(rows, refs)
    result = role.open(rows[::-1], refs, expected=pin)
    assert study.bind_role(role.items, result.segments) == tuple(range(80))
    assert result.features == tuple(refs)
    rows[0].key_labels = (1, 0)
    assert result.segments[0].key_labels == (0, 1)
    with pytest.raises(ValueError):
        role.open(rows, refs, expected=pin)
    first = result.items[0]
    result.features[0].verify(bytes([first.ordinal, first.trial.trial_idx]))
    with pytest.raises(ValueError):
        result.features[0].verify(b"stale")


def test_u2_alias_exclusion_and_exact_nested_prefixes(inventory):
    train = inventory.fit("train", "raw").items
    target = max({x.person for x in train}, key=lambda p: sum(x.person == p for x in train))
    personal = tuple(x for x in train if x.person == target)
    assert len({x.block.npz.split("/")[0] for x in personal}) > 1
    for split in ("train", "val"):
        source = inventory.fit(split, "raw", target=target)
        assert source.items == tuple(x for x in inventory.fit(split, "raw").items if x.person != target)
    for k in study.BUDGETS:
        role = inventory.fit("target_train", "raw", target=target, k=k)
        rows, refs = payload(role)
        result = role.open(rows[::-1], refs, expected=role.receipt(rows, refs))
        assert result.items == personal[:k] and len(result.segments) == len(result.features) == k
        scoring = inventory.scoring("raw", target=target, k=k)
        assert scoring.items == tuple(x for x in inventory.scoring("raw").items if x.person == target)


def test_reject_inventory_drift_outside_requested_role():
    index, blocks = roster()
    pin = release.inventory_digest(index, blocks)
    block = blocks[-1]
    test = block.trials[-1]
    changed = replace(block, trials=block.trials[:-1] + (replace(test, end=test.end - 1),))
    with pytest.raises(ValueError):
        release.Inventory(index, (*blocks[:-1], changed), expected=pin)
    index["blocks"][0]["version"] = "other"
    with pytest.raises(ValueError):
        release.Inventory(index, blocks, expected=pin)


@pytest.mark.parametrize("change", ["channels", "length", "test"])
def test_reconstructed_role_cannot_reuse_validation_scope(inventory, change):
    role = inventory.fit("val", "ubm")
    pin = role.receipt(*payload(role))
    index, blocks = roster()
    if change == "test":
        # Same ordinals and trial indices, now held out in the alternate roster.
        blocks = tuple(replace(b, trials=(*b.trials[:-2], replace(b.trials[-2], split="test"),
                                          replace(b.trials[-1], split="val"))) for b in blocks)
    elif change == "length":
        index["blocks"][0]["n_times"] += 1
        blocks = (replace(blocks[0], n_times=blocks[0].n_times + 1), *blocks[1:])
    else:
        blocks = (replace(blocks[0], ch_types=blocks[0].ch_types[::-1]), *blocks[1:])
    alternate, _ = study.folds(index, blocks)
    forged = replace(role, items=alternate.test if change == "test" else alternate.val)
    rows, refs = payload(forged if change == "test" else role)
    assert refs == payload(role)[1]
    if change == "test":
        for row in rows:
            del row.target_text, row.typed_text, row.key_labels
    else:
        assert forged.receipt(rows, refs).manifest != pin.manifest
    with pytest.raises(ValueError):
        forged.open(rows, refs, expected=pin)


@pytest.mark.parametrize("change", ["block", "trial", "person"])
def test_later_item_in_same_block_is_bound_before_labels(inventory, change):
    target = inventory.fit("train", "raw").items[0].person
    role = inventory.fit("target_train", "raw", target=target, k=5)
    pin = role.receipt(*payload(role))
    last = role.items[-1]
    assert last.block is role.items[0].block
    if change == "block":
        last = replace(last, block=replace(last.block, n_times=last.block.n_times + 1))
    elif change == "trial":
        last = replace(last, trial=replace(last.trial, end=last.trial.end - 1))
    else:
        last = replace(last, person="other")
    forged = replace(role, items=(*role.items[:-1], last))
    rows, refs = payload(forged)
    del rows[0].typed_text
    with pytest.raises(ValueError):
        forged.open(rows, refs, expected=pin)


@pytest.mark.parametrize("field,value", [
    ("participant", "other"), ("subject", "other"), ("split", "test"), ("trial_idx", 999),
    ("key_abs", (0, 0)), ("typed_text", "ba"), ("target_text", "ba"),
    ("first_key", 99), ("n_samples", 200), ("key_labels", (0, 27)),
])
def test_sdk_drift(inventory, field, value):
    role = inventory.fit("val", "raw")
    rows, refs = payload(role)
    pin = role.receipt(rows, refs)
    setattr(rows[-1], field, value)
    with pytest.raises(ValueError):
        role.open(rows, refs, expected=pin)


def test_unrelated_role_rejected_before_any_label_access(inventory):
    role = inventory.fit("val", "raw")
    rows, refs = payload(role)
    pin = role.receipt(rows, refs)
    for row in rows:
        del row.typed_text, row.target_text, row.key_labels
    with pytest.raises(ValueError):
        role.open(rows, payload(inventory.fit("val", "raw_timing"))[1], expected=pin)
    rows[-1].split = "test"
    with pytest.raises(ValueError):
        role.open(rows, refs, expected=pin)


def test_wrong_prefix_and_stale_or_misordered_references(inventory):
    target = inventory.fit("train", "ubm").items[0].person
    role = inventory.fit("target_train", "ubm", target=target, k=5)
    larger = inventory.fit("target_train", "ubm", target=target, k=10)
    rows, refs = payload(role)
    extra, other = payload(larger)
    pin = role.receipt(rows, refs)
    stale = replace(refs[0], sha256="0" * 64)
    for sdk, features in [
        (extra, other), (extra[1:6], refs), (rows, other[:5]), (rows[:-1], refs[:-1]),
        (rows, refs[::-1]), (rows, [stale, *refs[1:]]), ([rows[0], *rows[:-1]], refs),
    ]:
        with pytest.raises(ValueError):
            role.open(sdk, features, expected=pin)
    with pytest.raises(ValueError):
        role.open(rows, refs, expected=larger.receipt(extra, other))
    # Even a self-consistent wider role must not read the excess labels.
    del extra[-1].key_labels
    with pytest.raises(ValueError):
        larger.open(extra, other, expected=pin)


def test_fit_cannot_request_test_or_invalid_target_budget(inventory):
    target = inventory.fit("train", "raw").items[0].person
    for role, person, k in [("test", None, None), ("val", target, 0), ("target_train", None, 5),
                            ("target_train", target, True), ("target_train", target, 1),
                            ("train", "unknown", None)]:
        with pytest.raises(ValueError):
            inventory.fit(role, "raw", target=person, k=k)
    with pytest.raises(ValueError):
        inventory.scoring("raw", target=target)
