"""Where the AAC bridge reads the trust decisions from.

- :class:`DecisionFileSource`: a decision log (JSON Lines of
  ``trust_decision`` events), for example from ``fidetype live
  --decisions-out`` or the Collector's ``jsonl`` exporter. ``follow``
  waits for new lines, like ``tail -f``.
- :class:`DecisionsWebSocketSource`: the ``/decisions`` channel of the
  WebSocket binding (``nts-ws/0.1``), for example ``fidetype live
  --publish ws://127.0.0.1:8766/decisions`` or the Collector's
  ``websocket`` exporter. It connects again after a lost connection and
  resumes with ``from_seq``, so it reads no decision twice and skips none
  that the server still has.

Every source gives each event to :meth:`BridgeState.offer
<fidetype.aac_bridge.core.BridgeState.offer>`. The state decides what may
go out; a source never filters or changes an event.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from fidetype.aac_bridge.core import BridgeState, is_loopback

__all__ = ["DecisionFileSource", "DecisionsWebSocketSource", "RemoteRefused"]


class RemoteRefused(ValueError):
    """A network address beyond this computer, without the explicit opt-in."""


def _parse(line: str) -> Any:
    try:
        return json.loads(line)
    except ValueError:
        return None


class DecisionFileSource:
    """Read a decision log; ``follow``: then wait for new lines (module docstring).

    ``new_only`` (with ``follow``): skip the lines that are in the file when
    the bridge starts. If the file gets shorter (a new run wrote it again),
    the source reads it again from the start.
    """

    name = "file"

    def __init__(self, path: str | Path, follow: bool = False, new_only: bool = False, poll_s: float = 0.2,
                 log: Callable[[str], None] | None = None) -> None:
        self.path = Path(path)
        self.follow = bool(follow)
        self.new_only = bool(new_only)
        self.poll_s = float(poll_s)
        self.log = log or (lambda m: None)

    def describe(self) -> str:
        return f"decision log {self.path.name}" + (" (follow)" if self.follow else "")

    def run(self, state: BridgeState, stop: threading.Event) -> None:
        try:
            initial_size = self.path.stat().st_size
        except FileNotFoundError:
            initial_size = None
        state.set_source_status("waiting for the file" if initial_size is None else "reading")
        while not self.path.exists():
            if not self.follow:
                state.set_source_status("file not found")
                raise FileNotFoundError(str(self.path))
            if stop.wait(self.poll_s):
                return
        pos = (initial_size or 0) if (self.follow and self.new_only) else 0
        buf = b""
        state.set_source_status("following" if self.follow else "reading")
        while not stop.is_set():
            try:
                size = self.path.stat().st_size
            except FileNotFoundError:
                size = 0
            if size < pos:
                self.log("the decision log got shorter: reading it again from the start")
                pos, buf = 0, b""
            if size > pos:
                with open(self.path, "rb") as fh:
                    fh.seek(pos)
                    chunk = fh.read(size - pos)
                pos += len(chunk)
                buf += chunk
                *lines, buf = buf.split(b"\n")
                for raw in lines:
                    self._line(state, raw)
                continue
            if not self.follow:
                break
            stop.wait(self.poll_s)
        if not self.follow and buf.strip():
            self._line(state, buf)  # a last line without a newline
        state.set_source_status("finished" if not stop.is_set() else "stopped")

    @staticmethod
    def _line(state: BridgeState, raw: bytes) -> None:
        text = raw.decode("utf-8", errors="replace").strip()
        if not text:
            return
        ev = _parse(text)
        if not isinstance(ev, dict):
            state.bad_input()
            return
        state.offer(ev)


class DecisionsWebSocketSource:
    """Subscribe to a ``/decisions`` channel; connect again after a lost connection (module docstring).

    ``new_only``: start at the server's current ``ws_seq`` instead of its
    oldest kept decision. ``token_env``: the name of an environment variable
    that holds a bearer token; the token is never logged. A URL with a host
    beyond this computer is refused unless ``allow_remote`` is true.
    """

    name = "websocket"

    def __init__(self, url: str, new_only: bool = False, token_env: str | None = None, allow_remote: bool = False,
                 backoff_s: tuple[float, float] = (0.5, 5.0), open_timeout_s: float = 5.0,
                 log: Callable[[str], None] | None = None) -> None:
        parts = urlsplit(url)
        if parts.scheme not in ("ws", "wss") or not parts.hostname:
            raise ValueError(f"not a ws:// or wss:// URL: {url!r}")
        if not is_loopback(parts.hostname) and not allow_remote:
            raise RemoteRefused(f"{parts.hostname} is not this computer; the bridge reads decisions from "
                                "localhost only unless you give --allow-remote")
        self.url = url
        self.new_only = bool(new_only)
        self.token_env = token_env
        self.backoff_s = (float(backoff_s[0]), float(backoff_s[1]))
        self.open_timeout_s = float(open_timeout_s)
        self.log = log or (lambda m: None)
        self.last_seq = 0
        self.connects = 0
        self.missed = 0
        self.duplicates = 0
        self.restarts = 0

    def describe(self) -> str:
        return f"WebSocket {urlsplit(self.url).path or '/'}"

    def _token(self) -> str | None:
        if not self.token_env:
            return None
        tok = os.environ.get(self.token_env)
        if not tok:
            raise ValueError(f"environment variable {self.token_env} is not set")
        return tok

    def run(self, state: BridgeState, stop: threading.Event) -> None:
        from fidetype.adapters import ws as W

        W.require_websockets()
        from websockets.exceptions import ConnectionClosed, InvalidHandshake
        from websockets.sync.client import connect

        token = self._token()
        headers = {"Authorization": f"Bearer {token}"} if token else None
        delay = self.backoff_s[0]
        first = True
        while not stop.is_set():
            try:
                with connect(self.url, subprotocols=[W.SUBPROTOCOL], additional_headers=headers,
                             open_timeout=self.open_timeout_s) as conn:
                    self.connects += 1
                    req: dict[str, Any] = {"type": W.WS_SUBSCRIBE, "binding": W.BINDING_VERSION,
                                           "types": ["trust_decision"]}
                    if not (first and self.new_only) or self.last_seq:
                        req["from_seq"] = self.last_seq + 1
                    conn.send(json.dumps(req))
                    state.set_source_status("connected")
                    self.log("connected" if first else f"connected again; resume at decision {self.last_seq + 1}")
                    first = False
                    delay = self.backoff_s[0]
                    if self._read(conn, state, stop, W, ConnectionClosed):
                        return
            except (OSError, TimeoutError, ConnectionClosed, InvalidHandshake) as e:
                state.set_source_status("disconnected")
                self.log(f"no connection ({type(e).__name__}); trying again in {delay:.1f} s")
            if stop.wait(delay):
                return
            delay = min(self.backoff_s[1], delay * 2)

    def _read(self, conn: Any, state: BridgeState, stop: threading.Event, W: Any, closed: type) -> bool:
        """Read until the connection closes (False) or ``stop`` is set (True)."""
        welcomed = False
        while not stop.is_set():
            try:
                raw = conn.recv(timeout=0.25)
            except TimeoutError:
                continue
            except closed:
                state.set_source_status("disconnected")
                return False
            msg = _parse(raw) if isinstance(raw, str) else None
            if not isinstance(msg, dict):
                state.bad_input()
                continue
            typ = msg.get("type")
            if typ == W.WS_WELCOME:
                welcomed = True
                seq, missed = msg.get("seq"), msg.get("missed")
                if isinstance(seq, int) and seq < self.last_seq:
                    # the server started again (a new run): its numbers start at 1 again
                    self.log("the server started again; reading its decisions from the start")
                    self.last_seq = 0
                    self.restarts += 1
                    conn.close()
                    return False
                if isinstance(missed, int) and missed > 0:
                    self.missed += missed
                    self.log(f"{missed} decisions are no longer on the server; going on without them")
                    first_av = msg.get("first_available")
                    if isinstance(first_av, int):
                        self.last_seq = max(self.last_seq, first_av - 1)
                if self.new_only and self.last_seq == 0 and isinstance(seq, int):
                    self.last_seq = seq
                continue
            if typ == W.WS_ERROR:
                self.log(f"server error: {msg.get('code')}")
                continue
            if not welcomed or typ != "trust_decision":
                continue
            ws_seq = msg.get("ws_seq")
            if not isinstance(ws_seq, int) or isinstance(ws_seq, bool):
                state.bad_input()
                continue
            if ws_seq <= self.last_seq:
                self.duplicates += 1
                continue
            if ws_seq > self.last_seq + 1:
                # a gap: connect again and ask for the missing decisions
                self.log(f"gap before decision {ws_seq}; asking again from {self.last_seq + 1}")
                conn.close()
                return False
            self.last_seq = ws_seq
            state.offer(msg)
        conn.close()
        return True

