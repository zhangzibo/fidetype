"""In-memory output audit shared by the standalone IBus and IMK adapters."""

from dataclasses import dataclass
import json


@dataclass(frozen=True, slots=True, repr=False)
class AuditEntry:
    stream: str
    typed: str
    decision_json: bytes
    status: str

    @property
    def decision(self):
        """Decode a private copy. Changes cannot affect the retained bytes."""
        return json.loads(self.decision_json)


def _detach(value, remaining):
    # Copy only plain JSON trees, without calling user-defined copy methods.
    # Bound the work even for shared subtrees. Check exact bytes at insertion.
    remaining -= 1
    if remaining < 0:
        raise ValueError
    if type(value) is dict:
        result = {}
        for key, item in value.items():
            if type(key) is not str:
                raise ValueError
            result[key], remaining = _detach(item, remaining - len(key))
        return result, remaining
    elif type(value) is list:
        result = []
        for item in value:
            copy, remaining = _detach(item, remaining)
            result.append(copy)
        return result, remaining
    elif type(value) is str:
        remaining -= len(value)
    elif type(value) is int:
        remaining -= value.bit_length() // 4
    elif value is not None and type(value) is not float and type(value) is not bool:
        raise ValueError
    if remaining < 0:
        raise ValueError
    return value, remaining


class FieldAudit:
    """One authorized field. Never evict a previous attempt to admit another."""

    MAX_ENTRIES = 128
    MAX_BYTES = 1 << 20

    def __init__(self):
        self.clear()

    def clear(self):
        self._rows = []
        self._size = 0

    def snapshot(self):
        return tuple(AuditEntry(*row) for row in self._rows)

    @staticmethod
    def _capture(items):
        batch = []
        remaining = 1 << 20
        try:
            for source, event in items:
                if type(source) is not str or type(event) is not dict:
                    raise ValueError
                copy, remaining = _detach(event, remaining - len(source))
                batch.append((source, copy))
        except (ValueError, TypeError, RecursionError, OverflowError):
            raise RuntimeError("field audit unavailable") from None
        return batch

    def submissions(self, items, active, revoke, check_visit=None):
        """Protect materialized batches without reading ahead on a live source."""
        def authorized():
            if not active():
                return False
            if check_visit is not None and check_visit() is not True:
                revoke()
                return False
            return active()

        try:
            fixed = type(items) in (list, tuple, type(iter([])), type(iter(())))
            if fixed:
                items = self._capture(items)
            # The visit can end even on an empty delivery. For live sources
            # check before advancing, then check each yield (including holds).
            if not authorized():
                return
            for pair in items:
                if not active():
                    return
                if not fixed:
                    pair, = self._capture((pair,))
                if not authorized():
                    return
                yield pair
                if not active():
                    return
        except Exception:
            # An unreadable submission could contain a final. Do not resume it.
            revoke()
            raise

    def invoke(self, stream, text, event, resolve):
        # Freeze before selector lookup and consent checks can mutate the source.
        try:
            if len(self._rows) >= self.MAX_ENTRIES or type(text) is not str or type(event) is not dict:
                raise ValueError
            raw = json.dumps(event, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
            size = self._size + len(raw) + len(text.encode()) + len(stream.encode())
            if size > self.MAX_BYTES:
                raise ValueError
        except (ValueError, TypeError, RecursionError, OverflowError):
            raise RuntimeError("field audit unavailable") from None

        target = resolve()
        if target is None:
            return
        callback, args = target
        # Reserve before crossing into native code. A callback may raise after
        # insertion or tear down this field. Never append again on return.
        row = [stream, text, raw, "uncertain"]
        self._rows.append(row)
        self._size = size
        result = callback(*args)
        if result is True:
            row[3] = "accepted"
        elif result is False:
            row[3] = "failed"
