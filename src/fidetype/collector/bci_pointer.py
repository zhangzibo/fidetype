"""One-shot relative pointer reports for an explicitly attached local application."""

from copy import deepcopy
from fractions import Fraction
from math import hypot, isfinite, trunc, ulp
import re
import struct
from threading import current_thread

from fidetype.collector.bci_hid import _index, _valid_timing
from fidetype.collector.exporters import Exporter
from fidetype.conformance.profiles.fep0005 import NO_MOTION_REASONS, SPEED_TOL, td_control_format_errors
from fidetype.trust.control import validate_control_declaration


def _positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


class BciPointerExporter(Exporter):
    """Deliver (relative report bytes, private decision copy) on the host thread."""

    type = "bci_pointer"

    def __init__(self, name, log, *, stream, session, config_id, declaration, counts_per_px,
                 max_age_s, clock, sink):
        super().__init__(name, log)
        if not all(isinstance(key, str) and key.strip() for key in (stream, session, config_id)):
            raise ValueError("trusted stream, session and configuration required")
        if validate_control_declaration(declaration):
            raise ValueError("invalid host control declaration")
        dims = declaration["dims"]
        axes = ["x", "y"][:dims]
        if declaration.get("uncertainty") != "std":
            raise ValueError("a scored control declaration is required")
        if (dims > 2 or declaration["frame"] != "screen" or declaration["quantity"] != "velocity"
                or declaration["units"] != "px/s" or declaration.get("axes", axes) != axes):
            raise ValueError("relative screen x or x/y pixel velocity required")
        if not (_positive(counts_per_px) and _positive(max_age_s) and callable(clock) and callable(sink)):
            raise ValueError("positive scale, age limit, stream clock and local sink required")
        self._stream, self._session, self._config = stream, session, config_id
        self._dims, self._scale = dims, counts_per_px
        self._period, self._max_age = 1 / declaration["rate_hz"], max_age_s
        self._nominal_interval = 1 / Fraction(declaration["rate_hz"])
        self._clock, self._sink = clock, sink
        self._owner = current_thread()
        self._busy = self._closed = False
        self._enabled = False
        self._generation = 0
        self._engagement = 0
        self._seq = self._tick = -1
        self._time = self._last_now = float("-inf")
        self._reserved_until = None

    def enable(self, engagement):
        """The independent host enable channel supplies the new trust-layer counter."""
        if (current_thread() is not self._owner or self._closed or not _index(engagement)
                or engagement <= self._engagement):
            raise ValueError("fresh authorized engagement required")
        self.disable()
        self._engagement = engagement
        generation = self._generation
        now = self._clock()
        if (type(now) not in (int, float) or not isfinite(now) or now < self._last_now
                or self._generation != generation):
            self.stop()
            raise ValueError("current stream clock required")
        self._enabled_at = self._last_now = now
        self._enabled = True

    def disable(self):
        self._generation += 1
        self._enabled = False

    def stop(self):
        self.disable()
        self._closed = True

    def deliver(self, items):
        # Observe stops and consume identities even when the optional licence gate refuses.
        self.export(items)

    def export(self, items):
        if self._closed or current_thread() is not self._owner:
            return
        if self._busy:
            # A callback may synchronously deliver a STOP. Nested batches cannot
            # be ordered safely against the interrupted batch.
            for source, event in items:
                if source == self._stream and (
                    not isinstance(event, dict) or
                    (event.get("session") == self._session and event.get("profile") == "control"
                     and event.get("type") == "trust_decision")
                ):
                    self.stop()
                    break
            return
        self._busy = True
        try:
            for source, event in items:
                if self._closed:
                    break
                if source != self._stream:
                    continue
                if not isinstance(event, dict):
                    self.stop()
                    break
                if event.get("session") == self._session and event.get("type") == "trust_decision":
                    self._decision(source, event)
        except Exception:
            self.stop()
            raise
        finally:
            self._busy = False

    def _decision(self, source, event):
        seq = event.get("seq")
        if not _index(seq) or seq <= self._seq:
            self.stop()
            return
        self._seq = seq
        if event.get("profile") != "control":
            return
        tick, engagement = event.get("tick"), event.get("engagement")
        if (not _index(tick) or tick < self._tick or not _index(engagement)
                or event.get("config_id") != self._config):
            self.stop()
            return
        fresh = tick > self._tick
        self._tick = tick
        state = event.get("state")
        if state == "stop":
            self.disable()
            self._engagement = max(self._engagement, engagement)
            return
        if state == "hold":
            reasons = event.get("reasons", [])
            if (not isinstance(reasons, list) or engagement == 0
                    or "disengaged" in reasons or "not_engaged" in reasons):
                self.disable()
            held_at = event.get("t")
            if type(held_at) in (int, float):
                self._time = max(self._time, held_at)
            return
        if state not in ("act", "attenuate") or event.get("action") != "COMMIT":
            self.disable()
            return
        if not fresh or not self._enabled or engagement != self._engagement:
            return
        try:
            if (td_control_format_errors(event) or not _valid_timing(event)
                    or ("set_size" in event and not _index(event["set_size"]))):
                return
        except (TypeError, ValueError, OverflowError):
            return
        t = event.get("t")
        velocity = event["velocity"]
        ref = event.get("input", {})
        if (t is None or t < self._enabled_at or t <= self._time
                or event["units"] != "px/s" or len(velocity) != self._dims
                or event["p_top1"] is not None or event["score_semantics"] != "calibrated_prob"
                or "radius" not in event or not event["gain"]
                or ref.get("kind") != "control" or not _index(ref.get("tick")) or ref["tick"] != tick
                or not isinstance(ref.get("sha256"), str) or not re.fullmatch("[0-9a-f]{64}", ref["sha256"])
                or any(reason in NO_MOTION_REASONS for reason in event.get("reasons", ()))):
            return
        speed = hypot(*velocity)
        bound = event["v_max"]
        if "raw" in event and event.get("authority", 1) == 1:
            bound = min(bound, hypot(*event["raw"]))
        if not isfinite(speed) or speed <= 0 or bound <= 0 or speed > bound * (1 + SPEED_TOL) + SPEED_TOL:
            return
        factor = min(1.0, bound / speed)
        self._time = t
        if self.licence_gate and not self.licence_gate.admit([(source, event)]):
            return
        record = deepcopy(event)
        now = self._clock()
        if type(now) not in (int, float) or not isfinite(now) or now < self._last_now:
            self.stop()
            return
        self._last_now = now
        age = now - t
        limit = min(record["ttl_s"], self._max_age)
        if not 0 <= age < limit:
            return
        duration = min(self._period, limit - age)
        start = Fraction(now)
        if self._reserved_until is not None and start < self._reserved_until:
            # Admit a clock rounding difference, capped for coarse clock epochs.
            tolerance = min(ulp(now), duration / 1024)
            if self._reserved_until - start > tolerance:
                return
            start = self._reserved_until
        counts = [trunc(max(-127, min(127, v * factor * duration * self._scale))) for v in record["velocity"]]
        if any(counts) and self._enabled and engagement == self._engagement and not self._closed:
            report = struct.pack("Bbbb", 3, *(counts + [-128] * (3 - self._dims)))
            # Carry the full interval forward without rounding each deadline or
            # moving it backward when a boundary tick arrived one ULP early.
            self._reserved_until = start + min(self._nominal_interval, Fraction(limit - age))
            self._sink(report, record)
            self.counts["exported"] += 1
