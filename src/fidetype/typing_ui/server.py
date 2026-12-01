"""The local web server of the typing page (Python standard library only).

Routes (bound to 127.0.0.1 by default):

- ``GET /``                    the page (``web/index.html`` in this package; no external files)
- ``GET /api/state?since=N``   the session state as JSON; waits up to 20 s for a version newer than N
- ``POST /api/action``         ``{"op": "accept|correct|delete|restore", "id": 3, "text": ..., "choice": ...}``
- ``POST /api/control``        ``{"op": "pause|resume|clear"}``
- ``GET /api/text``            the user's text as plain text
- ``GET /api/log``             the user's actions (entry id, action, time; no text) as JSON

A request with an ``Origin`` header from another site gets 403, so a web
page on the internet cannot send actions to this server. A server on a
loopback address also refuses a ``Host`` header that is not a loopback
name (DNS rebinding).
"""

from __future__ import annotations

import json
import threading
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

from fidetype.typing_ui.session import ActionError, TypingSession

__all__ = ["TypingServer", "page_html"]

MAX_BODY = 64 * 1024
LONG_POLL_S = 20.0
_LOOPBACK_NAMES = ("127.0.0.1", "localhost", "::1")


def page_html() -> bytes:
    """The page (``web/index.html``)."""
    return resources.files("fidetype.typing_ui").joinpath("web", "index.html").read_bytes()


class _Handler(BaseHTTPRequestHandler):
    server: "_HTTPServer"
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - stdlib signature
        self.server.app.log(f"{self.address_string()} {format % args}")

    # --- helpers --------------------------------------------------------------------------

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if ctype.startswith("text/html"):
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                             "connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code: int, obj: Any) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _origin_ok(self) -> bool:
        host = self.headers.get("Host", "")
        if self.server.app.loopback and urlsplit(f"//{host}").hostname not in _LOOPBACK_NAMES:
            return False  # DNS rebinding: a loopback server answers only to loopback host names
        origin = self.headers.get("Origin")
        if not origin:
            return True
        return urlsplit(origin).netloc == host

    # --- routes ---------------------------------------------------------------------------

    def do_HEAD(self) -> None:  # noqa: N802 - stdlib name
        self.do_GET()

    def do_GET(self) -> None:  # noqa: N802 - stdlib name
        url = urlsplit(self.path)
        app = self.server.app
        if not self._origin_ok():
            return self._json(HTTPStatus.FORBIDDEN, {"error": "cross-site request refused"})
        if url.path in ("/", "/index.html"):
            return self._send(HTTPStatus.OK, page_html(), "text/html; charset=utf-8")
        if url.path == "/api/state":
            q = parse_qs(url.query)
            try:
                since = int(q.get("since", ["-1"])[0])
            except ValueError:
                since = -1
            st = app.session.wait_state(since, app.long_poll_s if since >= 0 else 0.0)
            st["source"]["pausable"] = app.pausable
            return self._json(HTTPStatus.OK, st)
        if url.path == "/api/text":
            return self._send(HTTPStatus.OK, (app.session.text() + "\n").encode("utf-8"),
                              "text/plain; charset=utf-8")
        if url.path == "/api/log":
            return self._json(HTTPStatus.OK, {"actions": list(app.session.actions)})
        if url.path == "/favicon.ico":
            return self._send(HTTPStatus.NO_CONTENT, b"", "image/x-icon")
        return self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def _body(self) -> dict[str, Any] | None:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > MAX_BODY:
            self._json(HTTPStatus.BAD_REQUEST, {"error": "a JSON body is needed (at most 64 KiB)"})
            return None
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Content-Type must be application/json"})
            return None
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._json(HTTPStatus.BAD_REQUEST, {"error": "the body is not JSON"})
            return None
        if not isinstance(body, dict):
            self._json(HTTPStatus.BAD_REQUEST, {"error": "the body must be a JSON object"})
            return None
        return body

    def do_POST(self) -> None:  # noqa: N802 - stdlib name
        url = urlsplit(self.path)
        app = self.server.app
        if not self._origin_ok():
            return self._json(HTTPStatus.FORBIDDEN, {"error": "cross-site request refused"})
        if url.path not in ("/api/action", "/api/control"):
            return self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        body = self._body()
        if body is None:
            return None
        op = body.get("op")
        if url.path == "/api/control":
            if op in ("pause", "resume"):
                if not app.pausable:
                    return self._json(HTTPStatus.CONFLICT, {"error": "a live source cannot be paused"})
                app.session.set_paused(op == "pause")
            elif op == "clear":
                app.session.clear()
            else:
                return self._json(HTTPStatus.BAD_REQUEST, {"error": "op must be pause, resume or clear"})
            return self._json(HTTPStatus.OK, {"ok": True, "version": app.session.version})
        try:
            e = app.session.act(str(op), body.get("id"), text=body.get("text"), choice=body.get("choice"))
        except ActionError as err:
            return self._json(HTTPStatus.BAD_REQUEST, {"error": str(err)})
        return self._json(HTTPStatus.OK, {"ok": True, "entry": e.to_dict(), "version": app.session.version})


class _HTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    app: "TypingServer"


class TypingServer:
    """Serve the page for ``session`` and run ``source`` (if given) in a thread."""

    def __init__(self, session: TypingSession, source: Any = None, host: str = "127.0.0.1", port: int = 8780,
                 log: Callable[[str], None] | None = None, long_poll_s: float = LONG_POLL_S) -> None:
        self.session = session
        self.source = source
        self.pausable = bool(getattr(source, "pausable", False))
        self.log = log or (lambda m: None)
        self.long_poll_s = float(long_poll_s)
        self.loopback = host in _LOOPBACK_NAMES
        self.stop_event = threading.Event()
        try:
            self.httpd = _HTTPServer((host, port), _Handler)
        except OSError:
            if not port:
                raise
            self.httpd = _HTTPServer((host, 0), _Handler)  # the port is taken: let the OS pick one
        self.httpd.app = self
        self._threads: list[threading.Thread] = []
        self.source_error: str | None = None

    @property
    def url(self) -> str:
        host, port = self.httpd.server_address[:2]
        return f"http://{host}:{port}/"

    def _run_source(self) -> None:
        try:
            self.source.run(self.session, self.stop_event)
        except Exception as e:  # noqa: BLE001 - show the error on the page and in the log
            self.source_error = f"{type(e).__name__}: {e}"
            self.log(traceback.format_exc())
            self.session.set_source(status="error", detail=f"The source stopped: {self.source_error}")

    def start(self) -> "TypingServer":
        """Start the server (and the source) in background threads."""
        t = threading.Thread(target=self.httpd.serve_forever, name="typing-ui-http", daemon=True)
        t.start()
        self._threads.append(t)
        if self.source is not None:
            self.session.set_source(getattr(self.source, "name", "source"), "starting", "")
            s = threading.Thread(target=self._run_source, name="typing-ui-source", daemon=True)
            s.start()
            self._threads.append(s)
        else:
            self.session.set_source("none", "finished", "No source: decisions come only through the Python API.")
        return self

    def stop(self) -> None:
        self.stop_event.set()
        self.session.set_paused(False)
        self.httpd.shutdown()
        self.httpd.server_close()
        for t in self._threads:
            t.join(timeout=2.0)
