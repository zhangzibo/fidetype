"""P11-06 Toronto recording conversion only. No release or training authority.

Upstream must authenticate the full recording, original counters, ordered
electrode map and matching complete keylog and lag evidence. Verify that
keylog time minus file start plus lag is relative to the first ADC sample.
Stop on uncertain clock origin, channel order, event ownership or missing
evidence. Exclude only events proven outside the recording, never a press
in the discarded suffix. Do not filter by the trial letter or fill gaps.

Supply SDK lowercase characters and literal spaces in acquisition order.
Use recording.n_samples for labels, count discarded samples separately
and keep all key information out of inference.
"""
import numpy as np
from fidetype.adapters import toronto_semg as sdk

from . import model, replay

_SAMPLE_US = 500  # 2 kHz


def samples(recording: sdk.RhdRecording) -> np.ndarray:
    """Return owned, sample-major float32 microvolts over complete RMS blocks."""
    if (type(recording) is not sdk.RhdRecording or type(recording.sample_rate) not in (float, int)
            or recording.sample_rate != sdk.SAMPLE_RATE_HZ):
        raise ValueError("expected a 2 kHz Toronto recording")
    names = recording.channel_names
    if (type(names) is not list or len(names) != sdk.N_CHANNELS
            or any(type(s) is not str or not s or s.strip() != s or not s.isprintable()
                   or "\ufffd" in s for s in names)
            or len({s.casefold() for s in names}) != sdk.N_CHANNELS):
        raise ValueError("missing or ambiguous amplifier channels")
    uv, ticks = recording.amplifier_uv, recording.timestamps
    if (type(uv) is not np.ndarray or uv.dtype != np.float32 or uv.ndim != 2
            or uv.shape[0] != sdk.N_CHANNELS or uv.shape[1] < replay.BLOCK
            or not np.isfinite(uv).all()):
        raise ValueError("invalid amplifier samples")
    n = recording.n_samples
    # Check the suffix too. Python integer subtraction catches int64 wrap.
    if (type(ticks) is not np.ndarray or ticks.dtype != np.int64 or ticks.shape != (n,)
            or int(ticks[-1]) - int(ticks[0]) != n - 1 or not np.all(np.diff(ticks) == 1)):
        raise ValueError("invalid ADC sample counters")
    return uv[:, :n - n % replay.BLOCK].T.copy(order="C")


def labels(events: tuple[tuple[int, str], ...], n_samples: int) -> tuple[int, ...]:
    """Map observed presses to nonblank CTC IDs. Counts and times are Python ints."""
    if type(n_samples) is not int or n_samples < replay.BLOCK or type(events) is not tuple or not events:
        raise ValueError("expected a full sample count and nonempty event tuple")
    frames = n_samples // replay.BLOCK
    previous = -1
    ids = []
    for event in events:
        if type(event) is not tuple or len(event) != 2:
            raise ValueError("invalid event")
        us, char = event
        if type(us) is not int or not previous < us < n_samples * _SAMPLE_US:
            raise ValueError("unordered or out-of-recording event")
        if us >= frames * replay.BLOCK * _SAMPLE_US:
            raise ValueError("event in discarded suffix")
        if type(char) is not str or char not in sdk.KEY_CHARS:
            raise ValueError("unsupported key")
        ids.append(model.TOKENS.index(char))
        previous = us
    if len(ids) + sum(a == b for a, b in zip(ids, ids[1:])) > frames:
        raise ValueError("impossible CTC alignment")
    return tuple(ids)
