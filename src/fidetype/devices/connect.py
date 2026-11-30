"""Use a device profile with the existing BrainFlow and LSL code of Fidetype.

Nothing here changes the adapters. The functions only pick the right
parameters for :class:`fidetype.live.sources.BrainFlowSource`,
:class:`fidetype.live.sources.LSLSource` and the ``fidetype live`` command
line. ``brainflow`` and ``pylsl`` stay optional: they load only inside the
functions that need them.

- :func:`board_id`: the BrainFlow board id of a profile (from the installed
  BrainFlow, by enum name, so new BrainFlow releases keep working).
- :func:`check_board`: compare the profile with BrainFlow's own board
  description (rate, channel count, channel names).
- :func:`match_stream` / :func:`find_stream`: which profile fits an LSL
  stream, and the one stream that fits a profile.
- :func:`open_source`: a ``fidetype live`` source for a profile.
- :func:`live_args`: the ``fidetype live`` arguments for a profile.

Our own code (Apache-2.0).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Sequence

from fidetype.devices.profiles import PROFILES, DeviceProfile, get_profile

__all__ = ["BoardCheck", "StreamMatch", "board_id", "check_board", "match_stream", "find_stream", "open_source",
           "live_args", "DeviceNotReachable"]


class DeviceNotReachable(RuntimeError):
    """The profile has no open path (vendor plugin later, or no path at all)."""


def _profile(p: DeviceProfile | str) -> DeviceProfile:
    return get_profile(p) if isinstance(p, str) else p


def _not_reachable(p: DeviceProfile) -> DeviceNotReachable:
    if p.path == "plugin":
        return DeviceNotReachable(f"{p.device}: no open path. It needs {p.bridge} ({p.bridge_cost}; "
                                  f"{p.notes}) A vendor plugin can come later.")
    return DeviceNotReachable(f"{p.device}: no known path gives its raw signal to a third-party program.")


# --- BrainFlow --------------------------------------------------------------------------------


def board_id(p: DeviceProfile | str) -> int:
    """The BrainFlow board id of a ``brainflow`` profile (needs the ``[brainflow]`` extra)."""
    p = _profile(p)
    if p.path != "brainflow":
        raise ValueError(f"profile {p.id!r} is not a BrainFlow profile (path {p.path!r})")
    from fidetype.adapters.brainflow_bridge import require_brainflow

    bs = require_brainflow()
    if p.brainflow_board not in bs.BoardIds.__members__:
        raise ValueError(f"the installed BrainFlow has no board {p.brainflow_board} ({p.device}); "
                         "update brainflow (pip install -U brainflow)")
    return int(bs.BoardIds[p.brainflow_board].value)


@dataclass
class BoardCheck:
    """The result of :func:`check_board`."""

    profile: str
    board_id: int
    board_name: str
    sample_rate: float
    channels: int
    labels: list[str]
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def _labels(descr: dict[str, Any], kind: str) -> list[str]:
    return [s.strip() for s in str(descr.get(f"{kind}_names", "")).split(",") if s.strip()]


def check_board(p: DeviceProfile | str, descr: dict[str, Any] | None = None) -> BoardCheck:
    """Compare a profile with BrainFlow's board description.

    ``descr``: a board description dict (default: ``BoardShim.get_board_descr``
    of the installed BrainFlow). A problem is a different rate, no channels of
    the profile's kind, or channel names that differ from the profile's.
    """
    p = _profile(p)
    bid = board_id(p) if descr is None else -999
    if descr is None:
        from fidetype.adapters.brainflow_bridge import require_brainflow

        descr = dict(require_brainflow().BoardShim.get_board_descr(bid))
    rows = list(descr.get(f"{p.brainflow_kind}_channels") or [])
    labels = _labels(descr, p.brainflow_kind)
    rate = float(descr.get("sampling_rate", 0) or 0)
    chk = BoardCheck(p.id, bid, str(descr.get("name", "")), rate, len(rows), labels)
    if not rows:
        chk.problems.append(f"the board has no {p.brainflow_kind} channels")
    if p.sample_rate and abs(rate - p.sample_rate) > 1e-6:
        chk.problems.append(f"sample rate: profile {p.sample_rate:g} Hz, BrainFlow {rate:g} Hz")
    if p.channel_count and p.channel_count != len(rows):
        chk.problems.append(f"channel count: profile {p.channel_count}, BrainFlow {len(rows)}")
    elif p.channels and labels and list(p.channels) != labels:
        chk.problems.append(f"channel names: profile {list(p.channels)}, BrainFlow {labels}")
    return chk


# --- LSL --------------------------------------------------------------------------------------


@dataclass
class StreamMatch:
    """One profile that fits one LSL stream, with the warnings of the fit."""

    profile: DeviceProfile
    stream: Any  # fidetype.adapters.lsl.LSLStreamInfo
    warnings: list[str] = field(default_factory=list)


def _fits(p: DeviceProfile, si: Any) -> list[str] | None:
    """None when the stream does not fit the profile; else the warnings (may be empty)."""
    if p.path != "lsl" or getattr(si, "is_string", False):
        return None
    if p.lsl_type and (si.type or "").lower() != p.lsl_type.lower():
        return None
    if p.lsl_name and not re.search(p.lsl_name, si.name or ""):
        return None
    if p.lsl_channels and int(si.channel_count) not in p.lsl_channels:
        return None
    warn: list[str] = []
    if p.sample_rate and si.nominal_srate and abs(float(si.nominal_srate) - p.sample_rate) > 1e-6:
        warn.append(f"rate {float(si.nominal_srate):g} Hz, the profile expects {p.sample_rate:g} Hz")
    if si.nominal_srate <= 0:
        warn.append("irregular rate (nominal_srate 0): fixed timing needs a regular rate")
    units = {u.lower() for u in getattr(si, "channel_units", []) if u}
    if units and p.unit and not units <= {p.unit.lower(), "uv", "µv", "microvolt"}:
        warn.append(f"channel units {sorted(units)}, the profile expects {p.unit}")
    if p.channels and getattr(si, "channel_labels", None):
        got = [lab for lab in si.channel_labels if lab]
        if got and got[:len(p.channels)] != list(p.channels)[:len(got)]:
            warn.append(f"channel labels {got}, the profile expects {list(p.channels)}")
    return warn


def match_stream(si: Any, profiles: Iterable[DeviceProfile] = PROFILES) -> list[StreamMatch]:
    """The LSL profiles that fit stream ``si``, most specific first (generic profiles last)."""
    out = []
    for p in profiles:
        w = _fits(p, si)
        if w is not None:
            out.append(StreamMatch(p, si, w))
    out.sort(key=lambda m: (m.profile.id.startswith("generic-"), not m.profile.lsl_name))
    return out


def find_stream(p: DeviceProfile | str, streams: Sequence[Any] | None = None, name: str | None = None,
                wait_s: float = 2.0) -> StreamMatch:
    """The one visible LSL stream that fits profile ``p``.

    ``streams``: stream infos to pick from (default: all visible streams,
    :func:`fidetype.adapters.lsl.list_streams`). ``name``: an exact stream
    name, when more than one stream fits.
    """
    p = _profile(p)
    if p.path != "lsl":
        raise ValueError(f"profile {p.id!r} is not an LSL profile (path {p.path!r})")
    if streams is None:
        from fidetype.adapters.lsl import list_streams

        streams = list_streams(wait_s)
    fit = []
    for si in streams:
        w = _fits(p, si)
        if w is not None and (name is None or si.name == name):
            fit.append(StreamMatch(p, si, w))
    if not fit:
        seen = ", ".join(f"{s.name!r} ({s.type}, {s.channel_count} ch)" for s in streams) or "none"
        raise LookupError(f"no LSL stream fits profile {p.id!r} (type {p.lsl_type or 'any'}, name "
                          f"/{p.lsl_name or '.*'}/). Is {p.bridge} running? Visible streams: {seen}")
    uids = {m.stream.uid or id(m.stream) for m in fit}
    if len(uids) > 1:
        names = ", ".join(sorted(f"{m.stream.name!r} / {m.stream.source_id!r}" for m in fit))
        raise LookupError(f"{len(fit)} LSL streams fit profile {p.id!r}: {names}. Give the stream name.")
    return fit[0]


# --- sources and command line -------------------------------------------------------------------


def open_source(p: DeviceProfile | str, *, trial_s: float | None = None, stream_name: str | None = None,
                timeout: float = 10.0, **connect: Any) -> Any:
    """A ``fidetype live`` source for profile ``p``.

    BrainFlow profiles: a :class:`~fidetype.live.sources.BrainFlowSource`
    (``connect``: ``serial_port``, ``mac_address``, ``ip_address``,
    ``ip_port``, ``serial_number``, ``other``; or ``board`` and ``descr``
    for tests). LSL profiles: a :class:`~fidetype.live.sources.LSLSource`
    on the one stream that fits (``connect`` may give ``inlet`` and other
    test hooks; then nothing is resolved). Third-party LSL bridges send no
    Fidetype marker stream, so ``markers`` is ``"none"``.
    """
    p = _profile(p)
    if not p.reachable:
        raise _not_reachable(p)
    from fidetype.live import sources as S

    ts = p.trial_s if trial_s is None else trial_s
    if p.path == "brainflow":
        bid = board_id(p) if "board" not in connect else int(connect.pop("board_id", -1))
        src = S.BrainFlowSource(bid, p.brainflow_kind, ts, **connect)
    else:
        if "inlet" in connect:
            src = S.LSLSource(markers="none", modality=p.modality, **connect)
        else:
            m = find_stream(p, name=stream_name, wait_s=min(timeout, 2.0))
            sid = m.stream.source_id or None
            src = S.LSLSource(None if sid else m.stream.name, None if sid else (m.stream.type or None), sid,
                              markers="none", timeout=timeout, modality=p.modality)
    src.info.setdefault("meta", {})["fidetype.device_profile"] = p.id
    return src


def live_args(p: DeviceProfile | str, stream_name: str | None = None) -> list[str]:
    """The ``fidetype live`` arguments that read profile ``p``.

    BrainFlow: ``--source brainflow --board-id N --kind K --trial-s S``
    (needs the ``[brainflow]`` extra to look up N). LSL: ``--source lsl
    --stream-type T [--stream-name NAME] --markers none --timing fixed``.
    Add the connection options (``--serial-port`` ...) and the model and
    guard after them.
    """
    p = _profile(p)
    if not p.reachable:
        raise _not_reachable(p)
    if p.path == "brainflow":
        return ["--source", "brainflow", "--board-id", str(board_id(p)), "--kind", p.brainflow_kind,
                "--trial-s", f"{p.trial_s:g}"]
    a = ["--source", "lsl"]
    if p.lsl_type:
        a += ["--stream-type", p.lsl_type]
    if stream_name:
        a += ["--stream-name", stream_name]
    return a + ["--markers", "none", "--timing", "fixed"]
