"""Generated U1 and U2 source roles only. No cache scan, checkpoints or optimizer."""

from copy import copy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

torch = pytest.importorskip("torch")
from fidetype.decoders import sentence_context as sdk  # noqa: E402
from fidetype.decoders.dataset import KEY_IGNORE, Segment  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ubm_meg import decoder, release, study  # noqa: E402


def role():
    # Two recording aliases share one affine row. The shorter sequence is first.
    items, segments = [], []
    for i, (p, keys) in enumerate([(8, (0,)), (2, (125, 125, 799)), (8, (6, 20))]):
        s = f"alias{i}"
        t = study.Trial(2, "val", 0, 800, keys)
        b = study.Block(f"{s}/ses1_block1.npz", 800, ("mag", "grad", "grad") * 102, (t,))
        items.append(study.Item(i + 9, f"p{p:02d}", b, t))
        segments.append(Segment(s, items[-1].person, "ses1", "block1", b.npz, 2, "val",
                                0, 800, "a", "a", keys[0], keys[-1], 800, keys, (i,) * len(keys)))
    train, rows = [], []
    for i in range(19):
        stem, person = f"r{i}", f"p{i:02d}"
        trial = replace(items[1].trial, split="train")
        block = replace(items[1].block, npz=f"{stem}/ses1_block1.npz", trials=(trial,))
        train.append(study.Item(i + 20, person, block, trial))
        rows.append(replace(segments[1], subject=stem, participant=person, npz=block.npz, split="train"))
    return study.Fold(tuple(train), tuple(items), ()), segments[::-1], rows


def signal(block):
    return np.broadcast_to(np.arange(block.n_times, dtype=np.float32), (306, block.n_times))


def pooled(item, *, timing):
    values = np.arange(3072, dtype=np.float16) / np.float16(4096)
    return np.tile(values + np.float16(item.ordinal + timing), (len(item.trial.key_abs), 1))


def test_protocol_pins():
    for path, pin in [(decoder._FULL_R1, "0374cd22f1b1"), (Path(sdk.__file__), "a4603eed3037")]:
        data = path.read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest().startswith(pin)


@pytest.mark.parametrize("arm", ["raw", "raw_timing", "ubm", "ubm_timing"])
def test_uneven_forward(arm):
    fold, seg, _ = role()
    ubm, timing = arm.startswith("ubm"), arm.endswith("timing")
    ds = decoder.U1Sentences(fold, "val", seg, arm, signal=signal if arm == "raw" else None,
                             pooled=pooled if ubm else None)
    assert ds.lengths() == [1, 3, 2] and ds.augment is None
    cfg = json.loads(decoder._FULL_R1.read_bytes())["model"]
    if ubm:
        cfg.update(n_channels=1536, window_samples=2, time_bins=2)
    assert ds.model_config == sdk.SentenceModelConfig(**cfg, n_subjects=19)
    assert ds.window_samples() == (2 if ubm else 50)
    model = sdk.SentenceContextDecoder(ds.model_config).eval()
    with torch.inference_mode():
        batch, out = decoder.batch_forward(ds, [0, 1, 2], model)
        assert batch["subjects"].tolist() == [8, 2, 8]
        assert batch["index"] == [0, 1, 2]
        assert batch["subject_id"] == [s.subject for s in seg[::-1]]
        assert batch["key_labels"].tolist() == [[0, KEY_IGNORE, KEY_IGNORE], [1]*3, [2, 2, KEY_IGNORE]]
        assert batch["key_mask"].equal(batch["key_labels"] != KEY_IGNORE)
        assert batch["x"].shape == ((3, 3, 1536, 2) if ubm else (3, 3, 306, 50))
        assert batch["x"].dtype == torch.float32 and not batch["x"][~batch["key_mask"]].any()
        for i, item in enumerate(fold.val):
            n = len(item.trial.key_abs)
            if ubm:
                expected = pooled(item, timing=timing).reshape(n, 2, 1536).transpose(0, 2, 1)
            else:
                expected = study.raw_windows(item, timing=timing, signal=None if timing else signal(item.block))
            np.testing.assert_array_equal(batch["x"][i, :n].numpy(), expected)
            times = np.pad(item.trial.key_abs, (0, 3-n), mode="edge") / 100
            np.testing.assert_allclose(batch["key_times"][i].numpy(), times)
            single = model(batch["x"][i:i+1, :n], batch["key_mask"][i:i+1, :n], batch["subjects"][i:i+1])
            for head in ("key_logits", "logits"):
                assert out[head].shape == (3, 3, 27)
                torch.testing.assert_close(out[head][i, :n], single[head][0], atol=1e-5, rtol=1e-5)


def test_raw_timing_jitter_and_augmentation_match_sdk():
    # One training item per participant, supplied in reverse order.
    fold, _, rows = role()
    ds = decoder.U1Sentences(fold, "train", rows[::-1], "raw_timing")
    ds.set_epoch(3)
    block = study.noise_samples(fold.train[1].ordinal, 0, 800, 306, seed=0).T
    raw = decoder.U1Sentences(fold, "train", rows, "raw", signal=lambda _: block)
    raw.set_epoch(3)
    assert ds.augment == sdk.KeyAugmentConfig(channel_mask_n=2, channel_mask_max=60)
    assert torch.equal(ds[1]["x"], sdk.KeySentences.__getitem__(raw, 1)["x"])


def test_ubm_timing_from_study_pooling():
    fold, seg, _ = role()
    pos = np.zeros((1, 306, 8), np.float32)
    pos[0, ::3, 6] = 1
    pos[0, :, 7] = 1 - pos[0, :, 6]

    def encode(*, x, channel_positions):
        assert x.shape == (1, 306, 1600)
        codes = np.arange(16) + 100 * channel_positions[0, :, 7:8]
        return np.broadcast_to(codes.reshape(1, -1, 1), (1, 4896, 768))

    def features(item, *, timing):
        return study.pooled_keys(item, 1600, pos, encode, timing=timing)

    ds = decoder.U1Sentences(fold, "val", seg, "ubm_timing", pooled=features)
    x = ds[1]["x"]
    assert x[:2, ::768].tolist() == [[[2, 3], [102, 103]]] * 2
    assert x[-1, ::768].tolist() == [[0, 1], [100, 101]]


def test_reject_unsupported_or_misaligned_inputs():
    fold, seg, _ = role()
    for invalid, rows, arm, kwargs in [
        (replace(fold, target_train=fold.train), seg, "raw_timing", {}),
        (fold, seg, "unknown", {}),
        (replace(fold, val=fold.train), seg, "raw_timing", {}),
        (replace(fold, train=fold.train[:-1]), seg, "raw_timing", {}),
        (fold, seg, "raw_timing", {"signal": signal}),
        (fold, seg, "ubm_timing", {"signal": signal, "pooled": pooled}),
        (fold, seg[:-1], "raw_timing", {}),
        (fold, [replace(seg[0], participant="other"), *seg[1:]], "raw_timing", {}),
        (fold, [replace(seg[0], key_labels=(1,)), *seg[1:]], "raw_timing", {}),
    ]:
        with pytest.raises(ValueError):
            decoder.U1Sentences(invalid, "val", rows, arm, **kwargs)
    with pytest.raises(ValueError):
        decoder.U1Sentences(fold, "val", seg, "ubm", pooled=lambda *a, **k: np.zeros((2, 3072), np.float16))[0]
    with pytest.raises(ValueError):
        decoder.U1Sentences(fold, "val", seg, "raw", signal=lambda _: np.zeros((305, 800), np.float32))[0]


@pytest.fixture(scope="module")
def source_fold():
    from tools.ubm_meg.test_study import roster

    index, blocks = roster()
    # Training ties at the left edge, validation at the right edge.
    def edges(b):
        first, *middle, val, test = b.trials
        return replace(b, trials=(replace(first, key_abs=(0, 0)), *middle, replace(val, split="test"),
                                  replace(test, split="val", end=5000, key_abs=(4998, 4999))))

    blocks = tuple(map(edges, blocks))
    inventory = release.Inventory(index, blocks, expected=release.inventory_digest(index, blocks))
    train = inventory.fit("train", "raw").items
    people = sorted({x.person for x in train})
    target = max(people, key=lambda p: sum(x.person == p for x in train))
    aliases = {x.block.npz.split("/")[0] for x in train if x.person == target}
    assert len(aliases) > 1
    return inventory, target, aliases, [p for p in people if p != target]


def source_release(inventory, target, role, arm):
    from tools.ubm_meg.test_release import payload

    scope = inventory.fit(role, arm, target=target)
    rows, refs = payload(scope)
    # Only the first two items are fetched. Compute their pins independently.
    for i, item in enumerate(scope.items[:2]):
        if arm.startswith("ubm"):
            data = pooled(item, timing=arm.endswith("timing"))
        else:
            lo, hi = (-22, 32) if role == "train" else (-20, 30)
            ticks = np.asarray(item.trial.key_abs)[:, None] + np.arange(lo, hi)
            ticks = np.clip(ticks, 0, item.block.n_times - 1)
            block = (signal(item.block) if arm == "raw" else
                     study.noise_samples(item.ordinal, 0, item.block.n_times, 306, seed=0).T)
            data = block[:, ticks].transpose(1, 0, 2)
        refs[i] = replace(refs[i], sha256=hashlib.sha256(data.tobytes()).hexdigest())
    return dict(target=target, segments=rows[::-1], features=refs, expected=scope.receipt(rows, refs),
                signal=signal if arm == "raw" else None, pooled=pooled if arm.startswith("ubm") else None)


@pytest.mark.parametrize("arm", ["raw", "raw_timing", "ubm", "ubm_timing"])
@pytest.mark.parametrize("role", ["train", "val"])
def test_u2_source(source_fold, arm, role):
    inv, target, aliases, people = source_fold
    args = source_release(inv, target, role, arm)
    ds = decoder.U2SourceSentences(inv, role, arm=arm, **args)
    expected = inv.fit(role, arm, target=target)
    assert ds.scope == expected.scope and ds.items == expected.items
    assert ds.subject_map == {p: i for i, p in enumerate(people)}
    assert ds.model_config.n_subjects == 18 and ds.model_config.n_channels == (1536 if ds.ubm else 306)
    assert not aliases.intersection(seg.subject for seg in ds.segments)
    assert (ds.augment is not None) == (role == "train" and not ds.ubm)
    if role == "val":
        model = sdk.SentenceContextDecoder(ds.model_config).eval()
        with torch.inference_mode():
            _, out = decoder.batch_forward(ds, [0, 1], model)
        assert out["logits"].shape == out["key_logits"].shape == (2, 2, 27)
    ds.set_epoch(7)
    for i in (0, 1):
        row = ds[i]
        assert row["subject"] == people.index(ds.items[i].person)
        if ds.ubm:
            expected_x, _ = study.decoder_input(pooled(ds.items[i], timing=ds.timing))
            np.testing.assert_array_equal(row["x"], expected_x)
        else:
            # Direct SDK read on the original clock, same seed and manifest index.
            view = copy(ds)
            item = ds.items[i]
            x = (study.noise_samples(item.ordinal, 0, item.block.n_times, 306, seed=0).T
                 if ds.timing else signal(item.block))
            view.base = SimpleNamespace(_array=lambda _: x, _sfreq={item.block.npz: 100.})
            reference = sdk.KeySentences.__getitem__(view, i)
            assert torch.equal(row["x"], reference["x"])
            assert torch.equal(row["key_time"], reference["key_time"])


def test_u2_role_before_labels_or_features(source_fold, monkeypatch):
    inv, target, _, people = source_fold
    args = source_release(inv, target, "val", "raw")

    def forbidden(*args, **kwargs):
        raise AssertionError("unexpected payload access")

    monkeypatch.setattr(release.Inventory, "scoring", forbidden)
    args["signal"] = forbidden
    args["segments"][0].key_labels = (3, 4)
    with pytest.raises(ValueError):
        decoder.U2SourceSentences(inv, "val", arm="raw", **args)
    for row in args["segments"]:
        del row.key_labels
    for role, change in [("target_train", {}), ("test", {}), ("train", {}),
                         ("val", dict(target=None)), ("val", dict(target=people[0])),
                         ("val", dict(expected=replace(args["expected"], manifest="stale"))),
                         ("val", dict(features=args["features"][::-1]))]:
        with pytest.raises(ValueError):
            decoder.U2SourceSentences(inv, role, arm="raw", **dict(args, **change))
    with pytest.raises(ValueError):
        decoder.U2SourceSentences(inv, "val", arm="raw_timing", **dict(args, signal=None))


def test_u2_rechecks_jitter_context(source_fold):
    inv, target, *_ = source_fold
    args = source_release(inv, target, "train", "raw")
    item = inv.fit("train", "raw", target=target).items[1]
    block = signal(item.block).copy()
    args["signal"] = lambda _: block
    ds = decoder.U2SourceSentences(inv, "train", arm="raw", **args)
    ds[1]
    for t in (min(item.trial.key_abs) - 22, max(item.trial.key_abs) + 31):
        block[0, t] += 1
        with pytest.raises(ValueError):
            ds[1]
        block[0, t] -= 1
    # Even a separately pinned 50-sample feature cannot cover training jitter.
    refs = args["features"]
    refs[1] = replace(refs[1], sha256=hashlib.sha256(study.raw_windows(item, signal=block)).hexdigest())
    args["expected"] = inv.fit("train", "raw", target=target).receipt(args["segments"], refs)
    with pytest.raises(ValueError):
        decoder.U2SourceSentences(inv, "train", arm="raw", **args)[1]


@pytest.mark.parametrize("arm", ["ubm", "ubm_timing"])
def test_u2_rechecks_pooled_bytes(source_fold, arm):
    inv, target, *_ = source_fold
    args = source_release(inv, target, "val", arm)
    x = pooled(inv.fit("val", arm, target=target).items[0], timing=arm == "ubm_timing")
    args["pooled"] = lambda item, timing: x
    ds = decoder.U2SourceSentences(inv, "val", arm=arm, **args)
    ds[0]
    x[0, 0] += 1
    with pytest.raises(ValueError):
        ds[0]
