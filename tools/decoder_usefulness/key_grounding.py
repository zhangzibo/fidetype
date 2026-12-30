"""Private P11-09 arm P input-shuffle windows for the P15-06 key adapter.

P11-09 run.py:220-224 permutes whole validation sessions *before* decoding.
Consume its original shuf33 arrays, never permute logits or use prefix
controls. Lines 317-322 and 342-354 define the slices and pooled draw.
Return the shuffled and control_receipts arguments of p11_bound.py:78-83.

The independent custodian must authenticate the ordered validation roster,
session roles, weights, actual feature permutations and full decoded arrays
before retaining the inventory pin. The published cal_digest sorts units and
cannot establish order. Neither a filename nor a self-issued hash proves
origin. No files, labels, test sessions or guard fitting here. Research only
(CC-BY-NC-SA-4.0). Literal keys stay intact. Intended-text edits and space
collapse cannot supply the missing word alignment or fluency policy.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import re

import numpy as np

from fidetype.adapters.emg2qwerty import key_ctc_vocab
from fidetype.benchmark.tracks import id_hash


@dataclass(frozen=True, repr=False)
class Session:
    """One ordered stage_prompts validation subset with independent source pins."""
    session: str
    weights_sha256: str
    n_frames: int
    shuf33_sha256: str  # C-order little-endian float32 payload, excluding NPY header
    prompts: tuple[dict, ...]


def _require(ok):
    if not ok:
        raise ValueError("invalid P11 control evidence")


def _plan(sessions, primary, expected_sha256):
    _require(type(sessions) is tuple and len(sessions) == 8 and primary["arm"] == "P"
             and primary["status"] == "guard" and type(primary["n_cal"]) is int and primary["n_cal"] == 1224)
    plan, units = [], []
    for i, s in enumerate(sessions):
        _require(type(s) is Session and type(s.session) is str and s.session
                 and type(s.n_frames) is int and s.n_frames > 0 and type(s.prompts) is tuple and s.prompts
                 and all(re.fullmatch("[a-f0-9]{64}", h) for h in (s.weights_sha256, s.shuf33_sha256)))
        group = id_hash("emg2qwerty", s.session)
        previous = start = stop = -1
        windows = []
        for row in s.prompts:
            idx, lo, hi, end = (row[k] for k in ("prompt_index", "lo", "hi", "end"))
            _require(all(type(v) is int for v in (idx, lo, hi, end, row["i"], row["j"]))
                     and row["i"] == i and row["j"] == 0 and row["split"] == "val"
                     and row["session"] == s.session and row["unit"] == f"{group}#{idx}"
                     and idx > previous and lo >= start and 0 <= lo <= hi - 2 and hi <= s.n_frames
                     and end == min(hi + 20, s.n_frames) and end >= stop)
            previous, start, stop = idx, lo, end
            units.append(row["unit"])
            windows.append((row["unit"], lo, hi, end))
        plan.append((f"u{i}-s0-shuf33.npy", s.session, s.weights_sha256, s.n_frames, s.shuf33_sha256, windows))
    _require(len(set(s.session for s in sessions)) == 8 and len(set(units)) == len(units) == primary["n_cal"]
             and sha256("\n".join(sorted(units)).encode()).hexdigest()[:16] == primary["cal_digest"])
    wire = json.dumps(plan, separators=(",", ":")).encode()
    _require(type(expected_sha256) is str and sha256(wire).hexdigest() == expected_sha256)
    return plan


def shuffled_controls(sessions, primary, *, expected_sha256, read):
    """Read each full immutable ndarray by source name after metadata checks.

    Supply the original arm-P status and an independent SHA256 of compact
    JSON (ASCII escapes) over eight ordered [source name, session, weights
    SHA256, n_frames, shuf33 SHA256, [[unit, lo, hi, end], ...]] records.
    Outputs are detached, private and ordered by calibration position.
    """
    try:
        plan = _plan(sessions, primary, expected_sha256)
        chosen = set(np.random.default_rng(0).choice(1224, 300, replace=False))
        shuffled, receipts = {}, {}
        pos = 0
        for name, session, weights, n, pin, windows in plan:
            x = read(name)
            _require(type(x) is np.ndarray and x.dtype == np.dtype("<f4") and x.flags.c_contiguous
                     and x.shape == (n, len(key_ctc_vocab())) and sha256(x).hexdigest() == pin
                     and not np.isnan(x).any() and not np.isposinf(x).any()
                     and np.allclose(np.logaddexp.reduce(x, axis=1), 0, atol=1e-4))
            for unit, lo, _, end in windows:
                if pos in chosen:
                    window = shuffled[unit] = x[lo:end].copy()
                    receipts[unit] = dict(source=name, session=session, unit=unit, weights_sha256=weights,
                                          lo=lo, end=end, sha256=sha256(window).hexdigest())
                pos += 1
            del x
        _require(len(shuffled) == 300)
        return shuffled, receipts
    except Exception:
        pass
    raise ValueError("incomplete or mismatched P11 shuffled controls")
