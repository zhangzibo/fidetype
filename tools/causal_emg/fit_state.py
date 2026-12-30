"""Private in-memory ConvCTC Adam checkpoints. No model import, clock or I/O.

Pass the same channels, steps, ordered frame_counts and independent
identity_sha256 to capture and restore. The caller binds arm, ordered inputs,
seed, recipe and code, retains the latest byte digest separately, and owns
admission and progress checks against that head. A digest cannot prove a fit.

Capture only between recordings or after a complete update. cursor counts
recordings accumulated for update completed + 1. At len(frame_counts) apply
Adam next, without another forward. After updating, clear cursor, total_frames
and grads together. At completed == steps no work remains. No random draws
follow initialization. Array order is kernel, bias, head, offset in each group.
"""
from hashlib import sha256
import json
import re
from struct import Struct
from typing import NamedTuple

import numpy as np

_HEADER = Struct("<32sQQQ")
_MAX = 2**63 - 1


class State(NamedTuple):
    completed: int
    cursor: int
    total_frames: int
    params: tuple
    m: list
    v: list
    grads: list


def _require(ok):
    if not ok:
        raise ValueError("invalid ConvCTC fit checkpoint")


def _layout(identity_sha256, channels, steps, frame_counts):
    _require(type(identity_sha256) is str and re.fullmatch("[0-9a-f]{64}", identity_sha256)
             and type(channels) is int and channels in (16, 32)
             and type(steps) is int and 1 <= steps <= _MAX
             and type(frame_counts) in (tuple, list) and frame_counts
             and all(type(n) is int and n > 0 for n in frame_counts) and sum(frame_counts) <= _MAX)
    recipe = ["convctc-adam-v1", identity_sha256, channels, steps, frame_counts]
    binding = sha256(json.dumps(recipe, separators=(",", ":")).encode("ascii")).digest()
    return binding, ((3 * channels, 32), (32,), (32, 28), (28,))


def _validate(state, shapes, steps, counts):
    _require(type(state) is State)
    done, cursor, frames, *groups = state
    _require(type(done) is type(cursor) is type(frames) is int and 0 <= done <= steps
             and 0 <= cursor <= len(counts) and (done < steps or cursor == 0)
             and frames == sum(counts[:cursor]))
    seen = []
    for group in groups:
        _require(type(group) in (tuple, list) and len(group) == len(shapes))
        for a, shape in zip(group, shapes):
            _require(type(a) is np.ndarray and a.shape == shape and a.dtype == np.float64
                     and a.flags.c_contiguous and np.isfinite(a).all()
                     and not any(np.shares_memory(a, b) for b in seen))
            seen.append(a)
    if not cursor:
        _require(all(not g.any() for g in state.grads))
    for m, v in zip(state.m, state.v):
        _require((v >= 0).all())
        if not done:
            _require(not m.any() and not v.any())
        else:
            # Match fit's float64 rounding at the bias-correction limit.
            with np.errstate(over="ignore", under="ignore"):
                _require(np.isfinite(v / (1 - 0.999**done)).all())
            # Weighted Cauchy bound before bias correction. Equality after
            # one update. Allow float64 roundoff, including subnormal v.
            ratio = .81 / .999
            bound = 10 * (1 - ratio**done) / (1 - ratio)
            limit = np.sqrt(v) * np.sqrt(bound)
            tol = 1e-12 * limit + 1e-159
            _require((np.abs(m) <= limit + tol).all())
            if done == 1:
                _require((np.abs(m) >= limit - tol).all())


def capture(state, *, identity_sha256, channels, steps, frame_counts):
    """Return immutable bytes and their SHA-256 hex digest."""
    binding, shapes = _layout(identity_sha256, channels, steps, frame_counts)
    _validate(state, shapes, steps, frame_counts)
    header = _HEADER.pack(binding, *state[:3])
    data = header + b"".join(a.astype("<f8", copy=False).tobytes() for group in state[3:] for a in group)
    return data, sha256(data).hexdigest()


def restore(payload, *, expected_sha256, identity_sha256, channels, steps, frame_counts):
    """Authenticate before decoding. Return detached, writable float64 arrays."""
    binding, shapes = _layout(identity_sha256, channels, steps, frame_counts)
    _require(type(payload) is bytes and type(expected_sha256) is str
             and len(payload) == _HEADER.size + 4 * 8 * sum(int(np.prod(s)) for s in shapes)
             and sha256(payload).hexdigest() == expected_sha256)
    tag, done, cursor, frames = _HEADER.unpack_from(payload)
    _require(tag == binding)
    offset = _HEADER.size
    groups = []
    for _ in range(4):
        group = []
        for shape in shapes:
            x = np.frombuffer(payload, "<f8", count=int(np.prod(shape)), offset=offset).reshape(shape)
            group.append(x.astype(np.float64, copy=True))
            offset += x.nbytes
        groups.append(group)
    state = State(done, cursor, frames, tuple(groups[0]), *groups[1:])
    _validate(state, shapes, steps, frame_counts)
    return state
