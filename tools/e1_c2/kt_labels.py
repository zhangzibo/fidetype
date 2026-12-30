"""Generated KT training targets only, in P11-01 order (10cfa34a).

The KT adapter documents typed characters per press. Its 32 W3C classes
lose case and omit digits and punctuation. Even a known code cannot tell
us the typed character or establish key-down timing. Require independent
confirmation of *each* typed key-down, including repeats, before pinning
the whole training session. Supply (Unix microseconds, logged character)
in source order, joining split CRLF Enter records into one CR upstream.
Do not use parse_keys/key_events as evidence of completeness: they can
skip, reorder, crop or deduplicate. No layout inference or text editing.

The verifier must bind source identity, eligible training split, complete
events, clock units, unique UTC offset, start, continuity and drift. Use
digest on independently resolved evidence, never on the candidate as
its own authority. Agreement cannot prove those facts or usage rights.
No signals, inference, admission or real KT access here.
"""

from bisect import bisect_left
from dataclasses import dataclass
from hashlib import sha256
import json
import re


VOCAB = ("<blank>", *map(chr, range(32, 127)), "⌫", "⏎")
_TOKEN = {ch: i for i, ch in enumerate(VOCAB) if 1 <= i <= 95}
_TOKEN.update({"\x08": 96, "\r": 97})


@dataclass(frozen=True, repr=False)
class Session:
    source_sha256: str
    role: str
    semantics: str
    rate_hz: int
    origin_us: int
    n_samples: int
    events: tuple[tuple[int, str], ...]


def digest(session: Session) -> str:
    """Private commitment to exact ordered metadata and the mapping version."""
    fields = ("kt-p11-labels-v1", session.source_sha256, session.role, session.semantics,
              session.rate_hz, session.origin_us, session.n_samples, session.events)
    return sha256(json.dumps(fields, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()


@dataclass(frozen=True, repr=False)
class Labels:
    n_frames: int
    key_frame: tuple[int, ...]
    key_tok: tuple[int, ...]

    def window(self, start: int, stop: int) -> tuple[int, ...]:
        """P11-01 emgdec.py uses the unjittered [start, stop) frame range."""
        if type(start) is not int or type(stop) is not int or not 0 <= start < stop <= self.n_frames:
            raise ValueError("invalid training window")
        ids = self.key_tok[bisect_left(self.key_frame, start):bisect_left(self.key_frame, stop)]
        if len(ids) + sum(a == b for a, b in zip(ids, ids[1:])) > stop - start:
            raise ValueError("infeasible CTC training target")
        return ids


def labels(session: Session, *, expected_sha256: str) -> Labels:
    """Check the entire recording before slicing. Reject even one unmappable press."""
    if (type(session) is not Session or type(session.source_sha256) is not str
            or not re.fullmatch("[0-9a-f]{64}", session.source_sha256)
            or type(expected_sha256) is not str or not re.fullmatch("[0-9a-f]{64}", expected_sha256)
            or type(session.role) is not str or session.role != "train"
            or type(session.semantics) is not str or session.semantics != "typed-key-down"
            or type(session.rate_hz) is not int or session.rate_hz != 2000
            or type(session.origin_us) is not int or session.origin_us < 0
            or type(session.n_samples) is not int or session.n_samples < 64
            or type(session.events) is not tuple or not session.events):
        raise ValueError("invalid KT training evidence")

    frames, ids = [], []
    count = (session.n_samples - 64) // 20 + 1
    previous = -1
    for event in session.events:
        if (type(event) is not tuple or len(event) != 2 or type(event[0]) is not int
                or type(event[1]) is not str or event[1] not in _TOKEN):
            raise ValueError("unsupported KT press")
        # kt_clock.py half-open sample bins, not emg2qwerty's nearest-sample search.
        sample = (event[0] - session.origin_us) // 500
        # P11-01 prep.sample_to_frame compares the integer index to the
        # exclusive end: sample 64 still labels frame 0, sample 65 labels 1.
        frame = max(0, (sample - 64 + 19) // 20)
        if not previous < sample < session.n_samples or frame >= count:
            raise ValueError("uncovered or unordered KT press")
        frames.append(frame)
        ids.append(_TOKEN[event[1]])
        previous = sample

    if digest(session) != expected_sha256:
        raise ValueError("KT training evidence mismatch")
    result = Labels(count, tuple(frames), tuple(ids))
    result.window(0, count)
    return result
