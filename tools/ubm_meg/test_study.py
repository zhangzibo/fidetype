"""Generated SDK metadata, MEG arrays and encoder doubles only."""

import sys
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from fidetype.benchmark.timing_only import noise_samples
from fidetype.data import spanishbcbl as sb

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ubm_meg import study as m  # noqa: E402

TYPES = ("grad", "grad", "mag") * 102


def roster():
    numbers = [i for i in range(1, 25) if i not in sb.EXCLUDED_SUBJECTS]
    pairs = [(n, session, block) for i, n in enumerate(numbers)
             for session in range(1, 3 if i < 17 else 2) for block in (1, 2)]
    rows, blocks = [], []
    for n, day, part in sorted(pairs, key=lambda x: (str(x[0]), x[1:])):
        stem = f"S{n}/ses{day}_block{part}"
        rows.append(dict(subject=f"S{n}", session=f"ses{day}", block=f"block{part}", npz=stem + ".npz",
                         sidecar=stem + ".json", participant=sb.participant_id(n), n_times=5000, sfreq=100.,
                         n_segments=29, split_counts=dict(train=26, val=2, test=1)))
        trials = tuple(m.Trial(i + 2, role, 100*i, 100*i+95, (100*i+30, 100*i+55))
                       for i, role in enumerate(["train"]*25 + ["val", "test"]))
        blocks.append(m.Block(stem + ".npz", 5000, TYPES, trials))
    return dict(schema=1, blocks=rows), tuple(blocks)


def test_full_r1_and_all_nested_leave_person_out_folds():
    index, manifest = roster()
    u1, u2 = m.folds(index, manifest)
    assert (len(u1.train), len(u1.val), len(u1.test)) == (2000, 80, 80)
    assert len(u2) == 19
    seen = []
    for fold in u2:
        people = {x.person for x in fold.test}
        assert len(people) == 1
        assert {x.person for x in fold.train} == {x.person for x in fold.val}
        assert len({x.person for x in fold.train}) == 18
        assert not people.intersection(x.person for x in fold.train + fold.val)
        expected = tuple(x for x in u1.train if x.person in people)
        for k in (0, 5, 10, 20, 50):
            assert fold.calibration(k) == expected[:k]
            assert len(fold.calibration(k)) == k
        assert fold.train == tuple(x for x in u1.train if x.person not in people)
        assert all(manifest[x.ordinal] is x.block for x in fold.train + fold.val + fold.test)
        seen.extend(fold.test)
    assert sorted(seen, key=lambda x: x.ordinal) == list(u1.test)
    assert max(len(f.test) for f in u2) > 4  # repeated recording codes travel together


@pytest.mark.parametrize("bad", ["missing", "order", "alias", "clock", "practice", "duplicate",
                                 "key", "short", "coils", "ordinal", "split"])
def test_no_partial_study(bad):
    index, manifest = roster()
    rows, blocks = index["blocks"], list(manifest)
    a = blocks[0]
    if bad == "missing":
        rows.pop()
    elif bad == "order":
        rows.reverse()
    elif bad == "alias":
        rows[0]["participant"] = "unverified"
    elif bad == "clock":
        rows[0]["sfreq"] = 200
    elif bad == "coils":
        blocks[0] = replace(a, ch_types=("grad",)*306)
    elif bad == "ordinal":
        blocks[1] = a
    elif bad == "short":
        blocks = [replace(b, trials=b.trials[-3:]) for b in blocks]
    else:
        edit = {"practice": dict(trial_idx=1), "duplicate": dict(trial_idx=3),
                "key": dict(key_abs=(0, 95)), "split": dict(split="extra")}[bad]
        blocks[0] = replace(a, trials=(replace(a.trials[0], **edit), *a.trials[1:]))
    with pytest.raises(ValueError):
        m.folds(index, tuple(blocks))


@pytest.mark.parametrize("counts", [
    None, {"train": 0, "val": 28, "test": 1}, {"train": 24, "val": 3, "test": 2},
    {"train": 28, "val": 0, "test": 1}, {"train": 27, "val": 2, "test": 0},
    {"train": 26, "val": 2}, {"train": 26, "val": 2, "test": True},
    {"train": 26., "val": 2, "test": 1}, {"train": 28, "val": 2, "test": -1},
    {"train": 25, "val": 1, "test": 1}, {"train": 26, "val": 2, "test": 1, "extra": 0},
])
def test_split_counts_are_capacities_including_practice(counts):
    index, manifest = roster()
    row = index["blocks"][0]
    if counts is None:
        del row["split_counts"]
    else:
        row["split_counts"] = counts
    with pytest.raises(ValueError):
        m.folds(index, manifest)


def test_identical_inputs_cannot_cross_splits():
    index, manifest = roster()
    block = manifest[0]
    copy = replace(block.trials[0], trial_idx=block.trials[-1].trial_idx, split="test")
    bad = replace(block, trials=(*block.trials[:-1], copy))
    with pytest.raises(ValueError):
        m.folds(index, (bad, *manifest[1:]))


@pytest.mark.parametrize("left,right,gap", [(24, 25, 52), (24, 26, 52), (25, 26, 50), (26, 24, 52)])
def test_raw_jitter_half_open_boundary(left, right, gap):
    index, manifest = roster()
    block = manifest[0]
    trials = list(block.trials)
    # Narrow segments isolate the raw windows. Train alone has two samples of jitter.
    trials[left] = replace(trials[left], start=3000, end=3001, key_abs=(3000,))
    for distance in (gap, gap - 1):
        k = 3000 + distance
        trials[right] = replace(trials[right], start=k, end=k + 1, key_abs=(k,))
        candidate = (replace(block, trials=tuple(trials)), *manifest[1:])
        if distance == gap:
            m.folds(index, candidate)
        else:
            with pytest.raises(ValueError):
                m.folds(index, candidate)


def test_ubm_context_overlap_beyond_raw_windows():
    index, manifest = roster()
    block = manifest[0]
    trials = list(block.trials)
    trials[-1] = replace(trials[-1], start=3300, end=3390, key_abs=(3350,))
    for end in (3300, 3301):
        trials[0] = replace(trials[0], start=3000, end=end, key_abs=(3050,))
        candidate = (replace(block, trials=tuple(trials)), *manifest[1:])
        if end == 3300:
            m.folds(index, candidate)
        else:
            with pytest.raises(ValueError):
                m.folds(index, candidate)


def test_sdk_segment_binding_and_fixed_budgets():
    index, manifest = roster()
    u1, u2 = m.folds(index, manifest)
    item = u1.train[0]
    seg = SimpleNamespace(**index["blocks"][0], **vars(item.trial))
    item.verify(seg)
    seg.key_abs = (31, 55)
    with pytest.raises(ValueError):
        item.verify(seg)
    for k in (True, 1, 51, -1):
        with pytest.raises(ValueError):
            u2[0].calibration(k)


def test_role_binding_bijection_and_reordering():
    index, manifest = roster()
    u1, u2 = m.folds(index, manifest)
    items = u2[0].target_train
    rows = [SimpleNamespace(**index["blocks"][item.ordinal], **vars(item.trial)) for item in items]
    assert m.bind_role(items, rows[::-1]) == tuple(reversed(range(len(rows))))
    for changed in (rows[1:], rows + rows[:1], [rows[1], *rows[1:]]):
        with pytest.raises(ValueError):
            m.bind_role(items, changed)
    rows[-1].split = "test"
    with pytest.raises(ValueError):
        m.bind_role(items, rows)
    with pytest.raises(ValueError):
        u1.calibration(0)


def example(keys=(0, 1, 49, 50, 749, 750, 810, 1500, 1699), start=0, end=1700):
    t = m.Trial(2, "train", start, end, keys)
    return m.Item(7, "generated", m.Block("generated", 1700, TYPES, (t,)), t)


def test_raw_window_sdk_edges_and_null_parity():
    item = example()
    x = np.random.default_rng(1).normal(size=(306, 1700)).astype(np.float16)
    noise = noise_samples(7, 0, 1700, 306, seed=0).T
    for signal, result in [(x, m.raw_windows(item, signal=x)), (noise, m.raw_windows(item, timing=True))]:
        padded = np.pad(signal, ((0, 0), (20, 29)), mode="edge")
        expected = np.stack([padded[:, k:k+50] for k in item.trial.key_abs])
        assert result.dtype == np.float32 and result.flags.c_contiguous
        np.testing.assert_array_equal(result, expected)
    with pytest.raises(ValueError):
        m.raw_windows(item, signal=x, timing=True)


def geometry():
    pos = np.zeros((1, 306, 8), np.float32)
    pos[0, :, 0] = np.arange(306) / 1000
    pos[0, :, 6] = np.array(TYPES) == "mag"
    pos[0, :, 7] = 1 - pos[0, :, 6]
    return pos


def tokens():
    # Broadcast the base width without allocating a full encoder.
    values = np.arange(306, dtype=np.float32)[:, None] + np.arange(16, dtype=np.float32) * 400
    return np.broadcast_to(values.reshape(1, -1, 1), (1, 4896, 768))


def test_processor_offsets_successor_and_decoder_input():
    calls, windows = [], []
    pos = geometry()

    def processor(path, *, starts, duration):
        assert path is marker and duration == 8 and len(starts) == 1
        lo = int(starts[0] * 200)
        calls.append(lo)
        return dict(channel_positions=pos, x=np.broadcast_to(np.arange(lo, lo+1600, dtype="f"), (1, 306, 1600)))

    def encoder(*, x, channel_positions):
        assert np.array_equal(channel_positions, pos)
        windows.append(x[0, 0].copy())
        return tokens()

    marker, item = object(), example()
    features = m.pooled_keys(item, 3400, pos, encoder, processor=processor, recording=marker)
    assert calls == [0, 1500, 1800]
    for w, origin in zip(windows, (0, 1500, 3000), strict=True):
        np.testing.assert_array_equal(w, np.minimum(origin + np.arange(1600), 3399))
    assert features.dtype == np.float16 and features.shape == (9, 3072)
    mag = np.array(TYPES) == "mag"
    for row, p in zip(features, (0, 0, 0, 1, 14, 0, 1, 0, 3), strict=True):
        expected = [400*t + np.mean(np.flatnonzero(mask)) for t in (p, p+1) for mask in (mag, ~mag)]
        np.testing.assert_array_equal(row, np.repeat(np.array(expected, np.float16), 768))
    x, fields = m.decoder_input(features)
    assert fields == dict(n_channels=1536, window_samples=2, time_bins=2)
    assert x.dtype == np.float32 and x.flags.c_contiguous
    np.testing.assert_array_equal(x[:, :, 0], features[:, :1536])
    np.testing.assert_array_equal(x[:, :, 1], features[:, 1536:])


def test_null_before_encoder_matches_absolute_noise_overlaps_and_edges():
    captured = []

    def encode(*, x, channel_positions):
        captured.append(x.copy())
        return tokens()

    m.pooled_keys(example((749, 750), 600, 790), 3400, geometry(), encode, timing=True)
    expected = noise_samples(7, 0, 3400, 306, seed=0).T
    for origin, x in zip((0, 1500), captured, strict=True):
        ticks = np.clip(origin + np.arange(1600), 1200, 1579)
        np.testing.assert_array_equal(x[0], expected[:, ticks])
    np.testing.assert_array_equal(captured[0][:, :, -100:], captured[1][:, :, :100])
    with pytest.raises(ValueError):
        m.pooled_keys(example(), 3400, geometry(), encode, timing=True, processor=object(), recording=object())


@pytest.mark.parametrize("bad", ["positions", "order", "width", "registers", "clock", "nan", "samples"])
def test_processor_and_token_drift(bad):
    pos = geometry()
    other = pos.copy()
    x = np.zeros((1, 306, 1600), np.float32)
    if bad == "positions":
        pos[0, 0, 6:] = 0
    if bad == "order":
        other[:, [0, 1]] = other[:, [1, 0]]
    if bad == "samples":
        x = x[:, :, :-1]
    if bad == "nan":
        x[0, 0, 0] = np.nan
    t = tokens()
    if bad == "width":
        t = t[:, :, :128]
    if bad == "registers":
        t = t[:, :4, :]
    with pytest.raises(ValueError):
        m.pooled_keys(example(), 3410 if bad == "clock" else 3400, pos, lambda **kw: t,
                      processor=lambda *a, **kw: dict(x=x, channel_positions=other), recording=object())


def test_frozen_model_rechecked_on_every_call():
    torch = SimpleNamespace(inference_mode=nullcontext, from_numpy=np.asarray)
    parameter = SimpleNamespace(requires_grad=False)

    class Model:
        training = False

        def parameters(self):
            return [parameter]

        def __call__(self, **kwargs):
            return tokens()

    model = Model()
    encode = m.frozen_encoder(model, torch)
    assert encode(x=np.zeros(1), channel_positions=geometry()).shape == (1, 4896, 768)
    model.training = True
    with pytest.raises(ValueError):
        encode(x=None, channel_positions=None)
    model.training = False
    parameter.requires_grad = True
    with pytest.raises(ValueError):
        encode(x=None, channel_positions=None)
