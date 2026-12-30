"""Offline research bridge for emg2qwerty (Sivakumar et al., CC BY-NC-SA 4.0).

Use replay(Roster(profile, names, held), open_session). Independently freeze
two tuples, the setup name followed by later names, and one positive count per
later session. open_session(i) returns a fresh SDK Session by zero-based ordinal
and transfers ownership. The caller verifies immutable local files, physical
identity, alignment, gain, split eligibility, rights and OS network isolation.
Keep inputs private. Derived results retain the research-only licence.

Onsets are supplied. Known keys simulate complete corrections on the fit
prefix, including editing keys as separate events. No live feedback or onset
detection. The SDK parses metadata up front per session, including key logs
and sample times. Only selected windows enter memory, on demand. The existing
budget of 600 CPU seconds per setup or adaptation includes this work as used.
Returns decoder aggregates, never an enrollment, deployment or safety claim.
"""
from collections.abc import Callable, Iterator
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import json

import numpy as np

from fidetype.adapters import emg2qwerty as sdk
from . import decoder as d
from .replay import unique


@dataclass(frozen=True, repr=False)
class Roster:
    profile: str
    names: tuple[str, ...]
    held: tuple[int, ...]


def _timeline(session: sdk.Session, previous: float) -> None:
    # Session checks rate and channel shapes but sorts keys on load. Check
    # original chronology before the SDK can silently drop tied onsets.
    dataset = session._ds
    attrs = dataset.parent.attrs
    d.require(session.condition == "on_keyboard" and attrs["daq_channels"] in ("16", b"16")
              and dataset.file.id == session._f.id and not dataset.is_virtual and not dataset.external
              and dataset.dtype["time"] == np.float64 and session.n_samples >= d.FRAMES)
    raw = json.loads(attrs["keystrokes"], object_pairs_hook=unique)
    last = -np.inf
    for item, key in zip(raw, session.keystrokes, strict=True):
        d.require(item["start"] == key.start and last < key.start <= key.end and bool(key.key))
        last = key.start
    times = session.times
    gaps = np.diff(times)
    # SDK's observed 0.45-0.55 ms range, allowing one timestamp ULP.
    tol = float(np.spacing(max(abs(times[0]), abs(times[-1]))))
    d.require(tol < 1e-6 and times[0] - previous >= 1 / sdk.SAMPLE_RATE_HZ - tol
              and gaps.min() >= .00045 - tol and gaps.max() <= .00055 + tol)


def _rows(roster: Roster, open_session: Callable[[int], sdk.Session]) -> Iterator[d.Row]:
    d.require(type(roster) is Roster)
    profile, names, held = roster.profile, roster.names, roster.held
    d.require(type(names) is tuple and type(held) is tuple and held and len(names) == len(held) + 1
              and all(type(n) is int and n > 0 for n in held)
              and all(type(s) is str and s and s == s.strip() for s in (profile, *names))
              and len({s.casefold() for s in names}) == len(names))
    yield dict(schema=d.SCHEMA, rate_hz=sdk.SAMPLE_RATE_HZ, channels=sdk.N_CHANNELS, held=list(held))
    previous = -np.inf
    pre = round(d.WINDOW_PRE_S * sdk.SAMPLE_RATE_HZ)
    for day, name in enumerate(names):
        limit = d.FIT if not day else d.FIT + d.CHECK + held[day - 1]
        with open_session(day) as session:
            d.require(type(session) is sdk.Session and session.user == profile and session.name == name)
            _timeline(session, previous)
            previous = float(session.times[-1])
            end = index = 0
            # SDK nearest-sample onset, ties to the left. Greedy, half-open,
            # no edge padding, no selection by signal quality or prediction.
            for event in sdk.key_events(session):
                start = event.sample - pre
                code = sdk.key_code(event.key)
                if start < end or start + d.FRAMES > session.n_samples or code not in d.KEY_VOCAB:
                    continue
                end = start + d.FRAMES
                if index < d.FIT:
                    role = "fit" if day else "base"
                else:
                    role = "check" if index < d.FIT + d.CHECK else "evaluate"
                unit = sha256(json.dumps([profile, name, event.sample]).encode()).hexdigest()
                yield dict(session=day, index=index, start=start, role=role, unit=unit,
                           key=code, window=session.read_emg(start, end).tolist(),
                           label_source="correction" if role == "fit" else "reference")
                index += 1
                if index == limit:
                    break
            d.require(index == limit)


def replay(roster: Roster, open_session: Callable[[int], sdk.Session]) -> d.Row:
    """Replay once in memory. Fail without partial scores or source diagnostics."""
    try:
        with closing(_rows(roster, open_session)) as rows, np.errstate(over="raise", divide="raise", invalid="raise"):
            result = d.replay(rows)
        return dict(result, research_only=True, licence=sdk.LICENCE, oracle_onsets=True,
                    feedback="simulated corrections from known keys")
    except Exception:
        # SDK and provider errors can include private identifiers or paths.
        pass
    raise ValueError("incomplete key session replay")
