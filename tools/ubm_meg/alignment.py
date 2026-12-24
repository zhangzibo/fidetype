"""Generated P19-10 clock and geometry check. No encoder, weights or data loader."""
from hashlib import sha256
from importlib.metadata import version
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from fidetype.data.preprocess import build_segments
from . import base, study


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _geometry(mne, rate):
    # Triplets have one centre and two orthogonal planar gradient axes.
    kinds = ("grad", "mag", "grad") * 102
    names = [f"MEG{(i * 37) % 306:04d}" for i in range(306)]
    info = mne.create_info(names, rate, kinds)
    turn = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
    device = np.eye(4)
    device[:3, :3], device[:3, 3] = turn, (.01, -.02, .03)
    info["dev_head_t"] = mne.transforms.Transform("meg", "head", device)
    fs = Path(mne.__file__).parent / "data" / "fsaverage" / "fsaverage-trans.fif"
    transform = mne.read_trans(fs)["trans"] @ device
    expected = np.empty((1, 306, 8), np.float32)
    for i, ch in enumerate(info["chs"]):
        site, slot = divmod(i, 3)
        xyz = np.array([.01 * (site % 17 - 8), .01 * (site // 17 - 3), .09])
        axes = turn.T if slot == 2 else np.eye(3)
        ch["loc"][:] = np.r_[xyz, axes.ravel()]
        mag = slot == 1
        expected[0, i, :3] = transform[:3, :3] @ xyz + transform[:3, 3]
        expected[0, i, 3:6] = transform[:3, :3] @ axes[2 if mag else 0]
        expected[0, i, 6:] = (mag, not mag)
    return info, kinds, expected


def _recording(mne, path, rate, first, size):
    info, kinds, expected = _geometry(mne, rate)
    # Distinct peaks identify every signal row, including same-type permutations.
    centres = np.linspace(25, 100 * size / rate - 25, 306).round().astype(int)
    native = np.rint(centres * rate / 100).astype(int)
    samples = np.arange(size)
    data = np.empty((306, size))
    for row, peak in zip(data, native, strict=True):
        t = (samples - peak) / rate
        row[:] = 1e-12 * (np.cos(2 * np.pi * 9 * t) + 9 * np.exp(-.5 * (t / .012) ** 2))
    raw = mne.io.RawArray(data, info, first_samp=first, verbose=False)
    raw.save(path, verbose=False)  # one generated FIF reused for every SDK read
    # The cache and Base each start from native samples. No upsampling.
    raw.pick("meg", exclude=[])
    raw.resample(100, n_jobs=1, verbose=False)
    _check(raw.ch_names == info["ch_names"], "cache channel order changed")
    _check(np.array_equal(raw.get_data().argmax(axis=1), centres), "100 Hz peak displaced")
    return tuple(raw.ch_names), kinds, expected, raw.n_times, centres


def _verify(names, cached, pos, expected, x, n100, centres):
    _check(tuple(names) == tuple(cached) and len(set(names)) == 306, "channel names or order changed")
    _check(pos.shape == (1, 306, 8) and pos.dtype == np.float32 and np.isfinite(pos).all()
           and np.array_equal(pos[:, :, 6:], expected[:, :, 6:])
           and np.array_equal(pos[0, :, 6:].sum(0), [102, 204])
           and np.allclose(pos[:, :, :6], expected[:, :, :6], rtol=0, atol=1e-7), "geometry mismatch")
    _check(x.ndim == 3 and x.shape[:2] == (1, 306) and x.dtype == np.float32
           and np.isfinite(x).all() and abs(x.shape[2] - 2 * n100) <= 1, "duration or signal mismatch")
    _check(np.array_equal(x[0].argmax(axis=1), 2 * centres), "200 Hz peak displaced")


def _windows(processor, path, kinds, pos, signal, n100, rate, first):
    # Raw trigger coordinates include first_samp. Test the SDK sidecar conversion
    # independently of the processor's start in seconds and the pooling code.
    keys = (0, 49, 50, 749, 750, 750, 751, 1499, 1500, 2250, 2999, 3000, n100 - 1)
    triggers = first + np.rint(np.array(keys) * rate / 100).astype(int)
    trial = SimpleNamespace(idx=0, sentence="a" * len(keys), is_training=False,
                            keys=[SimpleNamespace(char="a")] * len(keys))
    seg, = build_segments(SimpleNamespace(trials=[trial]), {0: triggers - first}, rate, 100, n100)
    ticks = tuple(seg["start_sample"] + k for k in seg["key_samples"])
    _check(ticks == keys, "unexpected 100 Hz key mapping")
    n200 = signal.shape[-1]
    mag = np.array(kinds) == "mag"
    for start, end, onsets in [(0, n100, ticks), (739, 765, (749, 750, 751))]:
        segment = study.Trial(0, "train", start, end, onsets)
        item = study.Item(0, "synthetic", study.Block("generated", n100, kinds, (segment,)), segment)
        origins = iter(dict.fromkeys(k // 750 * 1500 for k in onsets))

        def encode(*, x, channel_positions):
            # Compare every sample against the full, independently processed block.
            # A fixed projection selects first/last samples in each patch.
            origin = next(origins)
            idx = np.clip(np.arange(origin, origin + 1600), start * 2, min(end * 2, n200) - 1)
            _check(np.array_equal(x, signal[:, :, idx]), "logical read or clipping mismatch")
            patches = x.reshape(1, 4896, 100)
            return np.tile(patches[:, :, ::99], (1, 1, 384))

        pooled = study.pooled_keys(item, n200, pos, encode, processor=processor, recording=path)
        _check(next(origins, None) is None, "missing window")
        decoded, _ = study.decoder_input(pooled)
        for j, key in enumerate(onsets):
            for slot in (0, 1):
                patch = (key // 50 + slot) * 100
                edges = np.clip([patch, patch + 99], start * 2, min(end * 2, n200) - 1)
                for coil, mask in enumerate((mag, ~mag)):
                    mean = signal[0, mask][:, edges].mean(0, dtype=np.float32).astype(np.float16)
                    actual = decoded[j, coil * 768:(coil + 1) * 768, slot]
                    _check(np.array_equal(actual, np.tile(mean, 384)), "onset or successor mismatch")


def verify(config_folder, scratch):
    """Run only in an admitted, offline CPU test process with private scratch."""
    limits = dict(base.LIMITS, HF_HUB_OFFLINE="1")
    if any(os.environ.get(k) != v for k, v in limits.items()):
        raise RuntimeError("require offline, masked, single-thread CPU")
    if tuple(version(k) for k in ("torch", "universal-brain", "neuralset", "neuraltrain")) != (
            "2.16.0+cpu", "0.1.1", "0.5.0", "0.5.0"):
        raise RuntimeError("unexpected SDK versions")
    import torch
    if torch.get_num_interop_threads() != 1:
        raise RuntimeError("require serial interop")
    import mne
    reference = None
    for rate, first, size in [(1000, 0, 35116), (1000, 12347, 35116), (2048, 12347, 71680)]:
        path = Path(scratch) / f"generated-{rate}-{first}_raw.fif"
        names, kinds, expected, n100, centres = _recording(mne, path, rate, first, size)
        processor = base.load_meg_processor(config_folder)
        batch = processor(path)
        x, pos = (study._numpy(batch[k]) for k in ("x", "channel_positions"))
        _verify(tuple(processor.neuro._channels), names, pos, expected, x, n100, centres)
        if rate == 1000:
            digest = sha256(x).digest()
            if first:
                _check(digest == reference, "sample origin changed the output")
            reference = digest
        _windows(processor, path, kinds, pos, x, n100, rate, first)
        yield rate, first, n100, x.shape[-1]
