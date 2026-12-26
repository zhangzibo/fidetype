"""Generated P11-01 arrays only. No cache, training or Torch imports."""

from hashlib import sha256
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from session_sampler import SessionSampler


path = Path(__file__).resolve().parents[2] / "experiments/2026-12-17-training-controls/controls.py"
spec = importlib.util.spec_from_file_location("training_controls", path)
controls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)


class Store:
    def __init__(self):
        users = [str(i) for i in range(108)]
        excluded = sorted(users, key=lambda u: sha256(
            b"fidetype-p11-01-2026-11-16" + u.encode()).digest())[:8]
        admitted = [u for u in users if u not in excluded]
        names = [f"s{i:04}" for i in range(1036)]
        rows = [dict(session=s, user=admitted[i % 100], n_frames=413 + i % 9,
                     n_keys=413 + i % 9) for i, s in enumerate(names)]
        hidden = [dict(session=f"h{u}-{i}", user=u) for u in excluded for i in range(8)]
        self.layers = controls.session_layers({"sessions": hidden + rows[::-1]},
                                              dict(generic_train=names, test_users=sorted(excluded)))
        self.meta = {r["session"]: r for r in rows}
        self.vocab = ["<blank>"] + list(map(chr, range(32, 127))) + ["\u232b", "\u23ce"]
        self.reads = []

    def n_frames(self, s):
        return self.meta[s]["n_frames"]

    def feat(self, s):
        self.reads.append(("feat", s))
        n = self.n_frames(s)
        # Encode both time and original layer without allocating a full cache.
        a = np.empty((n, 1, 12), np.float16)
        a[:, :, 0] = np.arange(n)[:, None]
        a[:, :, 1:] = self.layers[s][0]
        return np.broadcast_to(a, (n, 32, 12))

    def lab(self, s):
        self.reads.append(("lab", s))
        frames = np.arange(self.n_frames(s), dtype=np.int64)
        return dict(key_frame=frames, key_tok=((frames + self.layers[s][0]) % 97 + 1).astype(np.int16))


def test_layer_and_window_alignment_after_mixed_repeated_draws():
    store = Store()
    sampler = SessionSampler(store, store.layers)
    assert store.reads == [(kind, s) for s in store.layers for kind in ("feat", "lab")]
    for k in (0, 29999):
        batch = sampler.batch_at(k)
        assert batch["step"] == k and isinstance(batch["step"], np.int64)
        assert batch["x"].shape == (64, 400, 32, 12) and batch["x"].dtype == np.float16
        for field in ("targets", "target_lengths", "session_index"):
            assert batch[field].dtype == np.int64
        w = 1 + np.arange(1036) % 9
        rng = np.random.default_rng([0, k])
        ids = rng.choice(1036, 64, p=w / w.sum())
        assert 1 < len(set(ids)) < 64
        np.testing.assert_array_equal(batch["session_index"], ids)
        np.testing.assert_array_equal(batch["target_lengths"], np.full(64, 400))
        labels = batch["targets"].reshape(64, 400)
        shifts = set()
        for i, x, t in zip(ids, batch["x"], labels):
            left = rng.integers(6, 7 + w[i]) + np.arange(400)
            shift = rng.integers(-6, 7)
            shifts.add(shift)
            assert np.all(x[:, :, 1:] == i)
            assert np.all(x[:, :16, 0] == left[:, None])
            assert np.all(x[:, 16:, 0] == left[:, None] + shift)
            np.testing.assert_array_equal(t, (left + i) % 97 + 1)
        assert {-6, 6} <= shifts
    for field, value in sampler.batch_at(29999).items():
        np.testing.assert_array_equal(value, batch[field])


@pytest.mark.parametrize("length", [0, 201, 202])
def test_coincident_keys_and_ctc_repeats(length):
    store = Store()
    for row in store.meta.values():
        row["n_keys"] = length
    # At 201 keys, 199 repeats need exactly 400 frames.
    tokens = np.ones(length, np.int16)
    tokens[200:] = 97
    store.lab = lambda s: dict(key_frame=np.full(length, 20, np.int64), key_tok=tokens)
    sampler = SessionSampler(store, store.layers)
    if length == 202:
        with pytest.raises(ValueError, match="CTC"):
            sampler.batch_at(0)
    else:
        batch = sampler.batch_at(0)
        np.testing.assert_array_equal(batch["targets"], np.tile(tokens, 64))
        np.testing.assert_array_equal(batch["target_lengths"], np.full(64, length))


def test_step_and_roster_rejections():
    store = Store()
    layers = store.layers
    for bad in [dict(list(layers.items())[1:]), dict(reversed(layers.items())),
                dict(layers, s0001=(0, 2)), dict(layers, s0001=(True, 2)),
                dict(layers, s0001=(1, 0)), dict(layers, s0001=(1, 2.0))]:
        with pytest.raises(ValueError):
            SessionSampler(store, bad)
    # A structurally valid mapping with a missing or misaligned last session.
    for last in (dict(layers, s1035=(1035, 99)), dict(list(layers.items())[:-1], z=(1035, 1))):
        with pytest.raises(ValueError, match="metadata"):
            SessionSampler(store, last)
    assert not store.reads
    sampler = SessionSampler(store, layers)
    for k in (-1, True, 1.0, 30000):
        with pytest.raises(ValueError):
            sampler.batch_at(k)


@pytest.mark.parametrize("issue", ["mass", "count", "vocab", "feature_shape", "feature_type",
                                    "nan", "inf", "masked", "short", "unsorted", "negative",
                                    "past_end", "blank", "too_high", "token_type", "frame_type"])
def test_preflight_rejects_bad_input_even_outside_draw(issue):
    store = Store()
    s = "s0000"
    x = store.feat(s).copy()
    lab = store.lab(s)
    frames, tokens = lab["key_frame"], lab["key_tok"]
    if issue == "mass":
        store.layers[s] = (0, 2)
    elif issue == "count":
        store.meta[s]["n_keys"] -= 1
    elif issue == "vocab":
        store.vocab.reverse()
    elif issue == "feature_shape":
        x = x[:, :-1]
    elif issue == "feature_type":
        x = x.astype(np.float32)
    elif issue in ("nan", "inf"):
        x[-1, -1, -1] = float(issue)
    elif issue == "masked":
        x = np.ma.array(x, mask=True)
    elif issue == "short":
        lab["key_tok"] = tokens[:-1]
    elif issue == "unsorted":
        frames[0] = 2
    elif issue == "negative":
        frames[0] = -1
    elif issue == "past_end":
        frames[-1] = len(x)
    elif issue == "blank":
        tokens[0] = 0
    elif issue == "too_high":
        tokens[-1] = 98
    elif issue == "token_type":
        lab["key_tok"] = tokens.astype(float)
    elif issue == "frame_type":
        lab["key_frame"] = frames.astype(float)
    feat, labels = store.feat, store.lab
    store.feat = lambda name: x if name == s else feat(name)
    store.lab = lambda name: lab if name == s else labels(name)
    with pytest.raises(ValueError):
        SessionSampler(store, store.layers)
