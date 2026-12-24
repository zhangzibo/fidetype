"""P15-09. Paired, in-memory transfer baselines. No data discovery or file I/O."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from itertools import groupby, islice
from typing import NamedTuple

import numpy as np
from fidetype.eval.metrics import edit_distance
from tools.causal_emg.model import TOKENS, ctc_loss_grad


MINUTES = (2, 5, 10)
SEEDS = (0, 1)
WIDTH = 16
CHANNELS = {"willett": 192, "t15": 512, "kt": 32, "emg2qwerty": 32}
CONFOUND = (
    "Cross-person vs cross-modality: E1b changes people, task and sensor together. "
    "A same-sensor new-user comparison cannot isolate a modality effect."
)


class Key(NamedTuple):
    dataset: str
    split: str
    person: int
    session: int
    index: int


@dataclass(frozen=True)
class Plan:
    """Independently frozen roster. Session entries give ordinal and full 4 s windows."""
    source: tuple[Key, ...]
    target: str
    person: int
    adapt: tuple[tuple[int, int], ...]
    test: tuple[tuple[int, int], ...]


class Example(NamedTuple):
    key: Key
    frames: np.ndarray
    labels: tuple[int, ...]


Reader = Callable[[Key], Example]


def _check(plan):
    if plan.target not in ("kt", "emg2qwerty") or type(plan.person) is not int or plan.person < 0:
        raise ValueError("invalid target")
    research = plan.target == "emg2qwerty"
    required = {"willett", "t15"} | ({"emg2qwerty"} if research else set())
    if not all(type(group) is tuple and group for group in (plan.source, plan.adapt, plan.test)):
        raise ValueError("need immutable source, adaptation and evaluation rosters")
    for key in plan.source:
        if (not isinstance(key, Key) or key.dataset not in required
                or any(type(i) is not int or i < 0 for i in key[2:])
                or key.split != ("generic_train" if key.dataset == "emg2qwerty" else "train")
                or (key.dataset == "emg2qwerty" and key.person == plan.person)):
            raise ValueError("inadmissible source")
    if set(k.dataset for k in plan.source) != required or len(set(plan.source)) != len(plan.source):
        raise ValueError("missing source or duplicate key")
    previous = -1
    for pair in plan.adapt + plan.test:
        if (type(pair) is not tuple or len(pair) != 2 or any(type(i) is not int for i in pair)
                or pair[0] <= previous or pair[1] <= 0):
            raise ValueError("need disjoint chronological sessions with positive window counts")
        previous = pair[0]
    if research:
        # Zero-based P11-01 session ordinals, with the middle two left unopened.
        n = len(plan.adapt)
        if (n < 4 or [s for s, _ in plan.adapt] != list(range(n))
                or [s for s, _ in plan.test] != [n + 2, n + 3]):
            raise ValueError("reserve the two validation sessions before both test sessions")
    if sum(count for _, count in plan.adapt) < 150:
        raise ValueError("insufficient training duration")


def _windows(plan, split):
    sessions = plan.adapt if split == "personal_train" else plan.test
    for session, count in sessions:
        for i in range(count):
            yield Key(plan.target, split, plan.person, session, i)


def _read(reader, key):
    got, x, y = reader(key)
    if not isinstance(got, Key) or got != key:
        raise ValueError("unexpected example")
    emg = key.dataset in ("emg2qwerty", "kt")
    if (not isinstance(x, np.ndarray) or x.ndim != 2 or x.shape[1] != CHANNELS[key.dataset]
            or not len(x) or x.dtype.kind not in "fiu" or not np.isfinite(x).all()
            or (emg and (len(x) != 200 or (x < 0).any()))):
        raise ValueError("invalid 20 ms frames")
    if (type(y) is not tuple or any(type(i) is not int or not 0 < i < len(TOKENS) for i in y)
            or len(y) + sum(a == b for a, b in zip(y, y[1:])) > len(x)):
        raise ValueError("invalid CTC labels")
    # Own the data even when a streaming reader reuses its buffer.
    x = x.astype(np.float64)
    return Example(key, np.sign(x) * np.log1p(np.abs(x)), y)


def _derange(items, seed):
    # Rotate groups by the largest multiplicity. Leave silence in place.
    rng = np.random.default_rng(seed)
    indices = [i for i in rng.permutation(len(items)) if items[i].labels]
    indices.sort(key=lambda i: items[i].labels)
    counts = Counter(items[i].labels for i in indices)
    step = max(counts.values(), default=0)
    if not step or 2 * step > len(indices):
        raise ValueError("cannot derange all nonempty target sequences")
    result = list(items)
    for i, j in zip(indices, indices[step:] + indices[:step]):
        result[i] = items[i]._replace(labels=items[j].labels)
    return result


def _initial(datasets, seed, trunk=None):
    rng = np.random.default_rng(seed)
    w = WIDTH
    params = {
        "kernel": rng.normal(0, (3 * w)**-0.5, (3 * w, w)),
        "bias": np.zeros(w),
        "head": rng.normal(0, 0.01, (w, len(TOKENS))),
        "offset": np.zeros(len(TOKENS)),
    }
    params["offset"][0] = -1
    for name in sorted(datasets):
        c = CHANNELS[name]
        params[name] = rng.normal(0, c**-0.5, (c, w))
    if trunk is not None:
        for name in ("kernel", "bias"):
            params[name] = trunk[name].copy()
    return params


def _forward(p, dataset, x):
    stem = np.tanh(x @ p[dataset])
    padded = np.pad(stem, ((2, 0), (0, 0)))
    windows = np.concatenate([padded[i:i+len(x)] for i in range(3)], axis=1)
    hidden = np.tanh(windows @ p["kernel"] + p["bias"])
    logits = hidden @ p["head"] + p["offset"]
    if not np.isfinite(logits).all():
        raise ValueError("nonfinite predictions")
    return stem, windows, hidden, logits


def _grad(p, example):
    key, x, labels = example
    stem, windows, h, logits = _forward(p, key.dataset, x)
    _, dz = ctc_loss_grad(logits, labels)
    dz /= len(x)
    dh = (dz @ p["head"].T) * (1 - h*h)
    dw = dh @ p["kernel"].T
    # Each stem frame contributes to up to three overlapping temporal windows.
    ds = np.zeros((len(x) + 2, WIDTH))
    for i, part in enumerate(np.split(dw, 3, axis=1)):
        ds[i:i+len(x)] += part
    return {"kernel": windows.T @ dh, "bias": dh.sum(0), "head": h.T @ dz,
            "offset": dz.sum(0), key.dataset: x.T @ (ds[2:] * (1 - stem*stem))}


def _fit(items, seed, trunk=None):
    datasets = {item.key.dataset for item in items}
    if {item.key.dataset for item in items if item.labels} != datasets:
        raise ValueError("each training domain requires supervision")
    p = _initial(datasets, seed, trunk)
    # Each source stem has its own Adam clock. The trunk updates on every example.
    state = {k: (np.zeros_like(v), np.zeros_like(v), 0) for k, v in p.items()}
    rng = np.random.default_rng(seed)
    for _ in range(3):
        for i in rng.permutation(len(items)):
            for name, g in _grad(p, items[i]).items():
                m, v, t = state[name]
                t += 1
                m = 0.9 * m + 0.1 * g
                v = 0.999 * v + 0.001 * g**2
                state[name] = m, v, t
                rms = np.sqrt(v / (1 - 0.999**t))
                p[name] -= 0.003 * (m / (1 - 0.9**t)) / (rms + 1e-8)
    return p


def _models(plan, train):
    source = [_read(train, key) for key in plan.source]
    pools = {"e1b": [e for e in source if e.key.dataset in ("willett", "t15")]}
    if plan.target == "emg2qwerty":
        pools["new_user"] = [e for e in source if e.key.dataset == plan.target]
    target = [_read(train, k) for k in islice(_windows(plan, "personal_train"), 150)]
    models = {}
    for seed in SEEDS:
        trunks = {"scratch": None}
        for arm, items in pools.items():
            trunks[arm] = _fit(items, seed)
        for minutes in MINUTES:
            prefix = target[:minutes * 15]
            control = _derange(prefix, seed)
            for arm, trunk in trunks.items():
                models[seed, minutes, arm] = (
                    _fit(prefix, seed, trunk), _fit(control, seed, trunk)
                )
    exposure = {arm: sum(len(e.frames) for e in items) / 50 for arm, items in pools.items()}
    return models, {"scratch": 0, **exposure}


def _errors(p, dataset, frames, ref):
    logits = _forward(p, dataset, frames)[-1]
    hyp = "".join(TOKENS[i] for i, _ in groupby(logits.argmax(1)) if i)
    return edit_distance(ref, hyp)


def benchmark(plan: Plan, train: Reader, heldout: Reader) -> list[dict]:
    """Fit all arms, then stream the approved evaluation roster once. No validation."""
    _check(plan)
    models, seconds = _models(plan, train)
    errors = {key: [0, 0, 0] for key in models}
    chars = 0
    rng = np.random.default_rng(42)
    for key in _windows(plan, "test"):
        _, x, labels = _read(heldout, key)
        ref = "".join(TOKENS[i] for i in labels)
        chars += len(ref)
        shuffled = x[rng.permutation(len(x))]
        for index, (normal, deranged) in models.items():
            counts = errors[index]
            for i, (p, frames) in enumerate(((normal, x), (normal, shuffled), (deranged, x))):
                counts[i] += _errors(p, plan.target, frames, ref)
    if not chars:
        raise ValueError("no evaluation characters")
    rows = []
    for (seed, minutes, arm), (edits, c1, c2) in errors.items():
        base, base_c1, base_c2 = errors[seed, minutes, "scratch"]
        arm_pass = edits < min(c1, c2)
        paired_pass = None if arm == "scratch" else arm_pass and base < min(base_c1, base_c2)
        rows.append(dict(
            lane="clean" if plan.target == "kt" else "research_only",
            target=plan.target, minutes=minutes, seed=seed, arm=arm,
            source_seconds=seconds[arm], confound=CONFOUND, reference_chars=chars, edits=edits,
            cer=edits / chars, scratch_minus_arm=(base - edits) / chars,
            c1_shuffled_cer=c1 / chars, c2_deranged_cer=c2 / chars,
            controls_pass=arm_pass, paired_controls_pass=paired_pass,
        ))
    return rows
