"""The local web server of the typing page (Python standard library only).

Routes (bound to 127.0.0.1 by default):

- ``GET /``                    the page (``web/index.html`` in this package; no external files)
- ``GET /api/state?since=N``   the session state as JSON; waits up to 20 s for a version newer than N
- ``POST /api/action``         ``{"op": "accept|correct|delete|restore", "id": 3, "text": ..., "choice": ...}``
- ``POST /api/control``        ``{"op": "pause|resume|clear|skip_check"}``
- ``GET /api/text``            the user's text as plain text
- ``GET /api/log``             the user's actions (entry id, action, time; no text) as JSON

A request with an ``Origin`` header from another site gets 403, so a web
page on the internet cannot send actions to this server. Every request
must also have a ``Host`` header with an allowed name (against DNS
rebinding, on every bind address): the loopback names, the bound address,
the names in ``allowed_hosts``, and, for a server bound to all interfaces
(``0.0.0.0`` or ``::``), the computer's own host name and addresses.

A request that the server refuses before it reads the body (a bad
``Content-Length``, a wrong ``Content-Type``, a refused origin) gets its
error response with ``Connection: close``, so the unread body bytes are
never read as a next request.
"""

from __future__ import annotations

import json
import socket
import threading
import time
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from typing import TYPE_CHECKING, Any, Callable, Iterable
from urllib.parse import parse_qs, urlsplit

from fidetype.typing_ui.session import ActionError, TypingSession

if TYPE_CHECKING:
    from fidetype.typing_ui.profile import ProfilePage

__all__ = ["TypingServer", "page_html"]

MAX_BODY = 64 * 1024
LONG_POLL_S = 20.0
_LOOPBACK_NAMES = ("127.0.0.1", "localhost", "::1")
_ALL_INTERFACES = ("0.0.0.0", "::", "")


def _host_name(name: str) -> str:
    """A host name or address in the form that ``urlsplit(...).hostname`` gives (lower case, no brackets)."""
    return name.strip().strip("[]").lower().rstrip(".")


def _own_names() -> set[str]:
    """This computer's host names and addresses (for a server bound to all interfaces)."""
    names: set[str] = set()
    for n in (socket.gethostname(), socket.getfqdn()):
        if n:
            names.add(_host_name(n))
            try:
                for info in socket.getaddrinfo(n, None):
                    names.add(_host_name(str(info[4][0]).split("%")[0]))
            except OSError:
                pass
    return names


def page_html() -> bytes:
    """The page (``web/index.html``)."""
    return resources.files("fidetype.typing_ui").joinpath("web", "index.html").read_bytes()


class _Handler(BaseHTTPRequestHandler):
    server: "_HTTPServer"
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - stdlib signature
        if self.server.app.profile is None:
            self.server.app.log(f"{self.address_string()} {format % args}")

    # --- helpers --------------------------------------------------------------------------

    def _send(self, code: int, body: bytes, ctype: str, close: bool = False) -> None:
        self.send_response(code)
        if close:
            self.send_header("Connection", "close")  # also sets close_connection: unread body bytes are dropped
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

    def _json(self, code: int, obj: Any, close: bool = False) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8",
                   close)

    def _origin_ok(self) -> bool:
        host = self.headers.get("Host", "")
        try:
            name = urlsplit(f"//{host}").hostname
        except ValueError:
            return False
        if not name or _host_name(name) not in self.server.app.allowed_hosts:
            return False  # DNS rebinding: answer only to the names of this server
        origin = self.headers.get("Origin")
        if not origin:
            return True
        return urlsplit(origin).netloc == host

    # --- routes ---------------------------------------------------------------------------

    def _finish_denied_post(self) -> None:
        # Leave the receive side open briefly after the 403. On Windows closing
        # while the client is still sending a normal POST can reset its connection.
        try:
            remaining = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return
        if self.headers.get("Transfer-Encoding") or not 0 < remaining <= MAX_BODY:
            return
        deadline = time.monotonic() + 1
        try:
            while remaining:
                timeout = deadline - time.monotonic()
                if timeout <= 0:
                    break
                self.connection.settimeout(timeout)
                chunk = self.rfile.read1(remaining)
                if not chunk:
                    break
                remaining -= len(chunk)
        except OSError:
            pass  # The peer closed or the deadline expired. This connection ends here.

    def _route(self) -> str | None:
        path = urlsplit(self.path).path
        profile = self.server.app.profile
        if profile is None:
            return path
        if not path.startswith(profile.route + "/"):
            self._json(HTTPStatus.FORBIDDEN, {"error": "open the page from this profile's launcher"}, close=True)
            if self.command == "POST":
                self._finish_denied_post()
            return None
        return path[len(profile.route):]

    def do_HEAD(self) -> None:  # noqa: N802 - stdlib name
        self.do_GET()

    def do_GET(self) -> None:  # noqa: N802 - stdlib name
        url = urlsplit(self.path)
        app = self.server.app
        if not self._origin_ok():
            return self._json(HTTPStatus.FORBIDDEN, {"error": "cross-site request refused"})
        path = self._route()
        if path is None:
            return
        if path in ("/", "/index.html"):
            return self._send(HTTPStatus.OK, page_html(), "text/html; charset=utf-8")
        if path == "/api/state":
            q = parse_qs(url.query)
            try:
                since = int(q.get("since", ["-1"])[0])
            except ValueError:
                since = -1
            st = app.session.wait_state(since, app.long_poll_s if since >= 0 else 0.0)
            st["source"]["pausable"] = app.pausable
            if app.profile is not None:
                st["profile_label"] = app.profile.label
            return self._json(HTTPStatus.OK, st)
        if path == "/api/text":
            return self._send(HTTPStatus.OK, (app.session.text() + "\n").encode("utf-8"),
                              "text/plain; charset=utf-8")
        if path == "/api/log":
            return self._json(HTTPStatus.OK, {"actions": list(app.session.actions)})
        if path == "/favicon.ico":
            return self._send(HTTPStatus.NO_CONTENT, b"", "image/x-icon")
        return self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def _body(self) -> dict[str, Any] | None:
        # Any refusal before the body is read closes the connection (Connection: close): with HTTP/1.1
        # keep-alive, unread body bytes would otherwise be parsed as the next request.
        try:
            n = int((self.headers.get("Content-Length") or "0").strip())
        except ValueError:
            n = -1
        if n <= 0 or n > MAX_BODY or self.headers.get("Transfer-Encoding"):
            self._json(HTTPStatus.BAD_REQUEST, {"error": "a JSON body with a Content-Length is needed (at most 64 KiB)"},
                       close=True)
            return None
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Content-Type must be application/json"},
                       close=True)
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
        app = self.server.app
        if not self._origin_ok():
            return self._json(HTTPStatus.FORBIDDEN, {"error": "cross-site request refused"}, close=True)
        path = self._route()
        if path is None:
            return
        if path not in ("/api/action", "/api/control"):
            return self._json(HTTPStatus.NOT_FOUND, {"error": "not found"}, close=True)
        body = self._body()
        if body is None:
            return None
        op = body.get("op")
        if path == "/api/control":
            if op in ("pause", "resume"):
                if not app.pausable:
                    return self._json(HTTPStatus.CONFLICT, {"error": "a live source cannot be paused"})
                app.session.set_paused(op == "pause")
            elif op == "clear":
                app.session.clear()
            elif op == "skip_check":
                app.session.skip_check()
            elif op == "disable_offer_ranking":
                app.session.disable_offer_ranking()
            else:
                return self._json(HTTPStatus.BAD_REQUEST, {"error": "op must be pause, resume, clear or skip_check"})
            return self._json(HTTPStatus.OK, {"ok": True, "version": app.session.version})
        try:
            e = app.session.act(str(op), body.get("id"), text=body.get("text"), choice=body.get("choice"))
        except ActionError as err:
            return self._json(HTTPStatus.BAD_REQUEST, {"error": str(err)})
        return self._json(HTTPStatus.OK, {"ok": True, "entry": e.to_dict(), "version": app.session.version})


class _HTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    app: "TypingServer"

    def handle_error(self, request: Any, client_address: Any) -> None:
        """A browser that closes the page during a long poll is normal: log it, print no traceback."""
        import sys

        if isinstance(sys.exc_info()[1], ConnectionError):
            self.app.log(f"{client_address[0]} closed the connection")
            return
        super().handle_error(request, client_address)


class TypingServer:
    """Serve the page for ``session`` and run ``source`` (if given) in a thread.

    ``allowed_hosts``: more host names that a request may give in its ``Host`` header (for example the
    name of this computer on your network). The loopback names and the bound address are always
    allowed; a server bound to all interfaces also allows this computer's own names and addresses.

    Check items need a source that can react to a prompt (``source.reacts_to_prompts``: a live signal with a
    person behind it). With check items on and another source (demo, decision log, stream, a recording), it
    raises :class:`ValueError`. ``check_test_override=True`` allows it for tests: every check-item link is then
    ``uncertain``, so the accept audit cannot use the items. ``source=None`` (decisions only through the Python
    API) is allowed: the caller gives the input times that the link rule needs.
    """

    def __init__(self, session: TypingSession, source: Any = None, host: str = "127.0.0.1", port: int = 8780,
                 log: Callable[[str], None] | None = None, long_poll_s: float = LONG_POLL_S,
                 allowed_hosts: Iterable[str] = (), check_test_override: bool = False,
                 profile: ProfilePage | None = None) -> None:
        if profile is not None and (host != "127.0.0.1" or allowed_hosts):
            raise ValueError("profile pages require 127.0.0.1 without additional host names")
        self.profile = profile
        if session.check_items is not None and source is not None and not getattr(source, "reacts_to_prompts", False):
            if not check_test_override:
                raise ValueError(f"check items need a source that can react to a prompt (a live signal); the "
                                 f"source {getattr(source, 'name', 'source')!r} cannot")
            session.untrusted_checks("the source cannot react to a prompt (test override)")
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
        #: The names that the ``Host`` header of a request may give (DNS rebinding protection).
        names = {_host_name(n) for n in (*_LOOPBACK_NAMES, host, str(self.httpd.server_address[0]), *allowed_hosts)}
        if _host_name(host) in _ALL_INTERFACES:
            names |= _own_names()
        names.discard("")
        names -= {_host_name(n) for n in _ALL_INTERFACES if n}  # "0.0.0.0" is never a valid Host name
        self.allowed_hosts = frozenset(names)
        self._threads: list[threading.Thread] = []
        self.source_error: str | None = None

    @property
    def url(self) -> str:
        host, port = self.httpd.server_address[:2]
        prefix = self.profile.route if self.profile is not None else ""
        return f"http://{host}:{port}{prefix}/"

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
        self.session.disable_offer_ranking()
        self.stop_event.set()
        self.session.set_paused(False)
        self.httpd.shutdown()
        self.httpd.server_close()
        for t in self._threads:
            t.join(timeout=2.0)
