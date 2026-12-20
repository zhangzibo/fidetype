"""Receive one machine-local webcam session on the UI polling thread."""

from contextlib import ExitStack
from functools import cache
import math
import re
import time

from fidetype.ghost.io.webcam import MARKERS, WIDTH, local_lsl

_KINDS = ("ai_action", "screen_change")
_WINDOW = 0.8
_HISTORY = 2.0


@cache
def _local_lsl():
    # The bridge sets the machine-only configuration before the first import.
    return local_lsl()


def _session(lsl):
    # Wait for a possible fifth outlet instead of selecting the first four
    # replies. A second device or a duplicate outlet makes discovery ambiguous.
    query = " or ".join(f"name='ghost-{name}'" for name in WIDTH)
    # Allow the second loopback discovery pass observed after 0.5 s on Windows.
    infos = lsl.resolve_bypred(query, minimum=len(WIDTH) + 1, timeout=0.8)
    streams = {}
    sessions = set()
    for info in infos:
        name = info.name().removeprefix("ghost-")
        marker = name == "marker"
        prefix, _, suffix = info.source_id().rpartition("-")
        if (name not in WIDTH or name in streams or info.name() != "ghost-" + name
                or suffix != name or not re.fullmatch("[0-9a-f]{32}", prefix)
                or info.type() != ("Markers" if marker else "Features")
                or info.channel_count() != WIDTH[name] or info.nominal_srate() != 0
                or info.channel_format() != (lsl.cf_string if marker else lsl.cf_float32)):
            raise RuntimeError("Expected one unambiguous webcam bridge")
        sessions.add((prefix, info.hostname()))
        streams[name] = info
    if streams.keys() != WIDTH.keys() or len(sessions) != 1:
        raise RuntimeError("Start one local webcam bridge with all required streams")
    return streams


def _allowed(consent):
    consent.require("synthetic", "gaze", "face")
    kinds = {kind for kind in _KINDS if MARKERS[kind] in consent.signals}
    if not kinds:
        raise PermissionError("Enable AI actions or screen changes")
    return kinds


def _window(ordered, stamp):
    """Join only exact timestamps. Require four frames and no gap over 250 ms."""
    end = stamp + _WINDOW
    frames = []
    previous = stamp
    for t, row in ordered:
        if not stamp <= t < end or len(row) != 3:
            continue
        if t - previous > 0.25:
            return []
        frames.append((t, row["gaze"] + row["blink"] + row["face"]))
        previous = t
    return frames if len(frames) >= 4 and end - previous <= 0.25 else []


class Listener:
    """Call start once, poll every 250 ms, and stop before changing logs."""

    def __init__(self, log):
        self.log = log
        self._stack = ExitStack()
        self._inlets = {}
        self._parts = {}
        self._markers = {}

    def start(self):
        self.stop()
        self._kinds = _allowed(self.log.consent)
        lsl = _local_lsl()
        streams = _session(lsl)
        self._clock = lsl.local_clock
        started = time.monotonic()
        with ExitStack() as stack:
            inlets = {}
            for name, info in streams.items():
                inlet = lsl.StreamInlet(info, max_buflen=2, recover=False, processing_flags=0)
                stack.callback(inlet.close_stream)
                remaining = 0.2 - (time.monotonic() - started)
                if remaining <= 0:
                    raise TimeoutError("Opening the local webcam streams timed out")
                inlet.open_stream(timeout=remaining)
                inlets[name] = inlet
            self._stack = stack.pop_all()
            self._inlets = inlets

    def stop(self):
        self._inlets.clear()
        self._parts.clear()
        self._markers.clear()
        self._stack.close()

    def poll(self) -> str:
        if not self._inlets:
            return ""
        try:
            return self._poll()
        except Exception:
            self.stop()
            raise

    def _poll(self):
        self._kinds &= _allowed(self.log.consent)
        if not self._kinds:
            raise PermissionError("Reconnect after changing marker permissions")
        chunks = {name: inlet.pull_chunk(timeout=0.0, max_samples=200)
                  for name, inlet in self._inlets.items()}
        now = self._clock()
        cutoff = now - _HISTORY
        self._parts = {t: row for t, row in self._parts.items() if t >= cutoff}
        self._markers = {key: pending for key, pending in self._markers.items()
                         if key[0] >= cutoff and key[1] in self._kinds}
        for name, (rows, stamps) in chunks.items():
            for row, stamp in zip(rows, stamps, strict=True):
                if not cutoff <= stamp <= now or len(row) != WIDTH[name]:
                    continue
                if name == "marker":
                    if row[0] in self._kinds:
                        self._markers.setdefault((stamp, row[0]), True)
                elif all(math.isfinite(x) and -100 <= x <= 100 for x in row):
                    if name != "blink" or row[0] in (0, 1):
                        self._parts.setdefault(stamp, {})[name] = row

        ready = sorted(key for key, pending in self._markers.items() if pending and now >= key[0] + _WINDOW)
        if not ready:
            return ""
        ordered = sorted(self._parts.items())
        saved = 0
        # Bound synchronous vault writes per UI tick. Leave bursts queued until
        # the next poll, subject to the same short history limit.
        for stamp, kind in ready[:8]:
            # Keep the completed key until expiry so a retransmission cannot
            # create another entry. No titles or free text leave this listener.
            self._markers[stamp, kind] = False
            frames = _window(ordered, stamp)
            if frames:
                self.log.consent.require("synthetic", "gaze", "face", MARKERS[kind])
                self.log.record(kind, stamp, frames)
                saved += 1
        if not saved:
            return ""
        noun = "moment" if saved == 1 else "moments"
        return f"Recorded {saved} {noun}. Stub abstained."
