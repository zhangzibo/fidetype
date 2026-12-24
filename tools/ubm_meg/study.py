"""P19-10. In-memory full-r1 folds and feature adapters. No file or model loader."""

from __future__ import annotations

from dataclasses import dataclass
import re

import numpy as np

from fidetype.benchmark.timing_only import noise_samples
from fidetype.data.spanishbcbl import EXCLUDED_SUBJECTS, N_TRAINING_TRIALS, participant_id

BUDGETS = (0, 5, 10, 20, 50)
CHANNELS, PATCHES, WIDTH = 306, 16, 768
WINDOW, PATCH = 1600, 100  # 200 Hz processor clock
STRIDE = WINDOW - PATCH  # last patch is always available as a successor
RAW_BEGIN, RAW_END = -20, 30
TRAIN_JITTER = 2  # full-r1 key_jitter_s = 0.02 at 100 Hz


def check(ok):
    if not ok:
        raise ValueError("invalid full-r1 inventory, input or fold")


@dataclass(frozen=True, repr=False)
class Trial:
    """Private, independently frozen KeySentences manifest entry, in 100 Hz samples."""
    trial_idx: int
    split: str
    start: int
    end: int
    key_abs: tuple[int, ...]


@dataclass(frozen=True, repr=False)
class Block:
    npz: str
    n_times: int
    ch_types: tuple[str, ...]
    trials: tuple[Trial, ...]


@dataclass(frozen=True, repr=False)
class Item:
    ordinal: int  # absolute position in the original cache index, never a fold index
    person: str
    block: Block
    trial: Trial

    def verify(self, segment):
        """Match a KeySentences.segments entry when its role is released."""
        check(segment.npz == self.block.npz and segment.participant == self.person)
        check(f"{segment.subject}/{segment.session}_{segment.block}.npz" == self.block.npz)
        check(Trial(segment.trial_idx, segment.split, segment.start, segment.end,
                    tuple(segment.key_abs)) == self.trial)


@dataclass(frozen=True, repr=False)
class Fold:
    train: tuple[Item, ...]
    val: tuple[Item, ...]
    test: tuple[Item, ...]
    target_train: tuple[Item, ...] = ()

    def calibration(self, k):
        check(self.target_train and type(k) is int and k in BUDGETS and len(self.target_train) >= k)
        return self.target_train[:k]


def _check_windows(block):
    """Sweep half-open signal supports on the common 200 Hz grid, within one recording."""
    intervals = set()
    for t in block.trials:
        jitter = TRAIN_JITTER if t.split == "train" else 0
        for k in t.key_abs:
            # Include every possible raw augmentation, clipped at the recording edges.
            lo = max(0, k + RAW_BEGIN - jitter)
            hi = min(block.n_times, k + RAW_END + jitter)
            intervals.add((2 * lo, 2 * hi, t.split))
            # Attention sees the full logical window after trial edge repetition.
            origin = (2 * k // STRIDE) * STRIDE
            intervals.add((max(origin, 2 * t.start), min(origin + WINDOW, 2 * t.end), t.split))
    ends = {}
    for lo, hi, split in sorted(intervals):
        check(all(end <= lo for other, end in ends.items() if other != split))
        ends[split] = max(hi, ends.get(split, 0))


def folds(index, manifest: tuple[Block, ...]) -> tuple[Fold, tuple[Fold, ...]]:
    """Bind SDK index order to a separate roster. No signal, transcript or key label access."""
    rows = index["blocks"]
    check(index["schema"] == 1 and type(manifest) is tuple and len(rows) == len(manifest) == 80)
    names = [block.npz for block in manifest]
    check(names == sorted(set(names)))
    subjects, people = set(), set()
    roles = {"train": [], "val": [], "test": []}
    for ordinal, (row, block) in enumerate(zip(rows, manifest, strict=True)):
        s, session, name = row["subject"], row["session"], row["block"]
        check(re.fullmatch(r"S[1-9][0-9]?", s) and int(s[1:]) <= 25 and int(s[1:]) not in EXCLUDED_SUBJECTS)
        check(session in ("ses1", "ses2") and name in ("block1", "block2"))
        stem = f"{s}/{session}_{name}"
        person = participant_id(int(s[1:]))
        check(row["participant"] == person and row["npz"] == block.npz == stem + ".npz")
        check(row["sidecar"] == stem + ".json" and row["sfreq"] == 100)
        check(type(block.n_times) is int and block.n_times == row["n_times"] and block.n_times >= 800)
        check(type(block.ch_types) is tuple and len(block.ch_types) == CHANNELS)
        check(block.ch_types.count("mag") == 102 and block.ch_types.count("grad") == 204)
        # SDK counts include practice and other trials filtered by KeySentences.
        counts = row.get("split_counts")
        check(type(counts) is dict and counts.keys() == roles.keys())
        check(all(type(n) is int and n >= 0 for n in counts.values()))
        check(type(row["n_segments"]) is int and sum(counts.values()) == row["n_segments"])
        check(type(block.trials) is tuple and 0 < len(block.trials) <= row["n_segments"])
        remaining = counts.copy()
        subjects.add(s)
        people.add(person)
        last = N_TRAINING_TRIALS - 1
        for t in block.trials:
            check(type(t.trial_idx) is int and t.trial_idx > last and t.split in roles)
            check(type(t.start) is type(t.end) is int and 0 <= t.start < t.end <= block.n_times)
            check(type(t.key_abs) is tuple and t.key_abs and t.key_abs == tuple(sorted(t.key_abs)))
            check(all(type(k) is int and t.start <= k < t.end for k in t.key_abs))
            check(remaining[t.split] > 0)
            remaining[t.split] -= 1
            roles[t.split].append(Item(ordinal, person, block, t))
            last = t.trial_idx
        _check_windows(block)
    check(len(subjects) == 23 and len(people) == 19)
    u1 = Fold(tuple(roles["train"]), tuple(roles["val"]), tuple(roles["test"]))
    u2 = []
    for p in sorted(people):
        train = tuple(x for x in u1.train if x.person != p)
        val = tuple(x for x in u1.val if x.person != p)
        test = tuple(x for x in u1.test if x.person == p)
        personal = tuple(x for x in u1.train if x.person == p)
        check(test and val and len(personal) >= max(BUDGETS))
        u2.append(Fold(train, val, test, personal))
    return u1, tuple(u2)


def bind_role(items, segments):
    """Verify an entire released SDK role before use, returning its private dataset indices.

    Use a separate KeySentences dataset per role. For U2, release the full
    target training roster first and slice the returned indices at the budget.
    """
    check(items and len(items) == len(segments))
    by_key = {(s.npz, s.trial_idx): i for i, s in enumerate(segments)}
    check(len(by_key) == len(items))
    order = []
    for item in items:
        i = by_key.pop((item.block.npz, item.trial.trial_idx), None)
        check(i is not None)
        item.verify(segments[i])
        order.append(i)
    return tuple(order)


def raw_windows(item: Item, *, signal=None, timing=False):
    """Unaugmented KeySentences input. The null never takes a real signal."""
    n = item.block.n_times
    check(type(timing) is bool and (signal is None) == timing)
    centres = np.asarray(item.trial.key_abs, dtype=np.int64)
    indices = np.clip(centres[:, None] + np.arange(RAW_BEGIN, RAW_END), 0, n - 1)
    if timing:
        lo, hi = int(indices.min()), int(indices.max()) + 1
        samples = noise_samples(item.ordinal, lo, hi, CHANNELS, seed=0)
        x = samples[indices - lo].transpose(0, 2, 1)
    else:
        check(signal.shape == (CHANNELS, n) and signal.dtype in (np.float16, np.float32))
        x = signal[:, indices].transpose(1, 0, 2)
    check(np.isfinite(x).all())
    return np.ascontiguousarray(x, dtype=np.float32)


def _numpy(tensor):
    # Real processor / encoder tensors or generated NumPy doubles.
    if isinstance(tensor, np.ndarray):
        return tensor
    check(not tensor.requires_grad)
    return tensor.detach().float().cpu().numpy()


def _pool(tokens, mag, patches):
    values = _numpy(tokens)
    check(values.shape == (1, CHANNELS * PATCHES, WIDTH) and values.dtype.kind == "f")
    check(np.isfinite(values).all())
    grid = values.reshape(CHANNELS, PATCHES, WIDTH)
    # Keep simultaneous keys, including two in the same patch, in original order.
    rows = []
    for patch in patches:
        parts = [grid[mask, t].mean(axis=0, dtype=np.float32)
                 for t in (patch, patch + 1) for mask in (mag, ~mag)]
        rows.append(np.concatenate(parts))
    with np.errstate(over="raise", invalid="raise"):
        return np.asarray(rows, dtype=np.float16)


def pooled_keys(item: Item, n200: int, positions, encode, *, processor=None, recording=None, timing=False):
    """Use an already verified MEG processor and encoder, one window at a time.

    Supply the separately checked channel_positions in processor order to both arms.
    The null accepts geometry only, without access to a recording or processor.
    """
    check(type(timing) is bool and type(n200) is int and n200 >= WINDOW)
    check((processor is None) == (recording is None) == timing)
    check(abs(n200 - 2 * item.block.n_times) <= 1)
    trial = item.trial
    mag = np.asarray(item.block.ch_types) == "mag"
    expected = np.stack((mag, ~mag), axis=1)
    groups = {}
    for tick in trial.key_abs:
        centre = 2 * tick
        check(centre < n200)
        grid_start, within = divmod(centre, STRIDE)
        groups.setdefault(grid_start * STRIDE, []).append(within // PATCH)
    outputs = []
    pos = _numpy(positions)
    check(pos.shape == (1, CHANNELS, 8) and pos.dtype == np.float32 and np.isfinite(pos).all())
    check(np.array_equal(pos[0, :, 6:], expected))
    for origin, patches in groups.items():
        # Shift the physical read at EOF, keeping the logical patch clock fixed.
        start = min(origin, n200 - WINDOW)
        # Bound attention to this trial after the processor's block-wide transforms.
        ticks = np.clip(origin + np.arange(WINDOW), 2 * trial.start, min(2 * trial.end, n200) - 1)
        if timing:
            x = noise_samples(item.ordinal, start, start + WINDOW, CHANNELS, seed=0).T[None]
        else:
            batch = processor(recording, starts=[start / 200], duration=8)
            check(np.array_equal(_numpy(batch["channel_positions"]), pos))
            x = _numpy(batch["x"])
            check(x.shape == (1, CHANNELS, WINDOW) and x.dtype.kind == "f")
        x = np.ascontiguousarray(np.take(x, ticks - start, axis=2), dtype=np.float32)
        check(np.isfinite(x).all())
        outputs.append(_pool(encode(x=x, channel_positions=pos), mag, patches))
    return np.concatenate(outputs)


def decoder_input(features):
    """Adapt [K, 3072] to KeySentences layout and the three changed full-r1 config fields."""
    check(features.ndim == 2 and features.shape[1] == 4 * WIDTH and len(features) > 0)
    check(features.dtype == np.float16 and np.isfinite(features).all())
    x = features.reshape(-1, 2, 2 * WIDTH).transpose(0, 2, 1)
    return np.ascontiguousarray(x, dtype=np.float32), dict(n_channels=2 * WIDTH, window_samples=2, time_bins=2)


def frozen_encoder(model, torch):
    """Bind an already verified local MEG encoder. No import, load or download."""
    check(not model.training and all(not p.requires_grad for p in model.parameters()))

    def encode(*, x, channel_positions):
        check(not model.training and all(not p.requires_grad for p in model.parameters()))
        with torch.inference_mode():
            return model(x=torch.from_numpy(x), channel_positions=torch.from_numpy(channel_positions))

    return encode
