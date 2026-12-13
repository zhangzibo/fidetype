"""The bridge's local HTTP endpoint for AAC apps (Python standard library only).

Routes (read-only, bound to ``127.0.0.1`` by default):

- ``GET /text``                    the newest committed segment as JSON (for a polling app, for example a
                                   live element of Asterics Grid with "Extract from JSON")
- ``GET /history``                 the five most recent committed segments in one display field
- ``GET /segments?after=N&wait=S`` every kept segment with ``seq > N``; waits up to ``S`` seconds (max 20)
                                   for a new one
- ``GET /healthz``                 status and counters, no text
- ``OPTIONS`` (any route)          CORS preflight for an allowed origin, with
                                   ``Access-Control-Allow-Private-Network``

Protection:

- Remote serving requires TLS and a bearer token. Preflight has no text.
- ``Host`` header check against DNS rebinding: the loopback names, the bound
  address and ``allowed_hosts``.
- ``Origin`` check: a request without ``Origin`` (a native app, ``curl``)
  is allowed. A browser request must come from one of ``origins`` (default:
  the two hosted addresses of Asterics Grid); the answer then carries
  ``Access-Control-Allow-Origin`` for that origin only. Other origins get 403.
"""

from __future__ import annotations

import hmac
import json
import re
import ssl
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Iterable
from urllib.parse import parse_qs, urlsplit

from fidetype.aac_bridge.core import BridgeState, is_loopback
from fidetype.aac_bridge.sources import RemoteRefused

__all__ = ["AACServer", "DEFAULT_ORIGINS", "DEFAULT_PORT"]

DEFAULT_PORT = 8790
#: Browser origins allowed by default: the hosted Asterics Grid (HTTPS, and the plain-HTTP mirror that its
#: README gives for HTTP requests to local devices).
DEFAULT_ORIGINS = ("https://grid.asterics.eu", "http://grid.asterics-foundation.org")
MAX_WAIT_S = 20.0
_LOOPBACK_NAMES = ("127.0.0.1", "localhost", "::1")


def _host_name(name: str) -> str:
    return name.strip().strip("[]").lower().rstrip(".")


def _norm_origin(origin: str) -> str:
    o = origin.strip().rstrip("/").lower()
    parts = urlsplit(o)
    if (parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None
            or parts.path or parts.query or parts.fragment):
        raise ValueError("expected an origin (scheme://host[:port])")
    return f"{parts.scheme}://{parts.netloc}"


class _Handler(BaseHTTPRequestHandler):
    server: "_HTTPServer"
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - stdlib signature
        # The stdlib includes raw request lines in access logs and parse errors.
        pass

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        self.server.app.log(f"http status {code}")

    def _host_ok(self) -> bool:
        hosts = self.headers.get_all("Host", [])
        if len(hosts) != 1:
            return False
        try:
            authority = urlsplit(f"//{hosts[0]}")
            name = authority.hostname
        except ValueError:
            return False
        return (authority.username is None and not (authority.path or authority.query or authority.fragment)
                and bool(name) and _host_name(name) in self.server.app.allowed_hosts)

    def _origin(self) -> tuple[bool, str | None]:
        """(allowed, origin to echo in Access-Control-Allow-Origin)."""
        origins = self.headers.get_all("Origin", [])
        if not origins:
            return True, None
        if len(origins) != 1:
            return False, None
        try:
            o = _norm_origin(origins[0])
        except ValueError:
            return False, None
        if self.server.app.scheme == "https" and not o.startswith("https://"):
            return False, None
        if o in self.server.app.origins:
            return True, o
        host = self.headers.get("Host", "")
        if o == f"{self.server.app.scheme}://{host.lower()}":
            return True, None  # same origin
        return False, None

    def _send(self, code: int, obj: Any, cors: str | None, extra: dict[str, str] | None = None) -> None:
        body = b"" if obj is None else json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        if obj is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if cors:
            self.send_header("Access-Control-Allow-Origin", cors)
            self.send_header("Vary", "Origin")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def _check(self) -> tuple[bool, str | None]:
        if not self._host_ok():
            self._send(HTTPStatus.FORBIDDEN, {"error": "host name not allowed"}, None)
            return False, None
        ok, cors = self._origin()
        if not ok:
            self._send(HTTPStatus.FORBIDDEN, {"error": "origin not allowed"}, None)
            return False, None
        token = self.server.app._token
        if token is not None and self.command != "OPTIONS":
            headers = self.headers.get_all("Authorization", [])
            scheme, _, value = headers[0].partition(" ") if len(headers) == 1 else ("", "", "")
            if scheme.lower() != "bearer" or not value.isascii() or not hmac.compare_digest(value, token):
                self._send(HTTPStatus.UNAUTHORIZED, {"error": "bearer token required"}, cors,
                           {"WWW-Authenticate": "Bearer"})
                return False, None
        return True, cors

    def do_OPTIONS(self) -> None:  # noqa: N802 - stdlib name
        ok, cors = self._check()
        if not ok:
            return
        extra = {"Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
                 "Access-Control-Allow-Headers": "Accept, Content-Type",
                 "Access-Control-Max-Age": "600"}
        if self.server.app._token is not None:
            extra["Access-Control-Allow-Headers"] += ", Authorization"
        if self.headers.get("Access-Control-Request-Private-Network", "").lower() == "true":
            extra["Access-Control-Allow-Private-Network"] = "true"
        self._send(HTTPStatus.NO_CONTENT, None, cors, extra)

    def do_HEAD(self) -> None:  # noqa: N802 - stdlib name
        self.do_GET()

    def do_GET(self) -> None:  # noqa: N802 - stdlib name
        ok, cors = self._check()
        if not ok:
            return
        url = urlsplit(self.path)
        st = self.server.app.state
        if url.path == "/text":
            return self._send(HTTPStatus.OK, st.latest(), cors)
        if url.path == "/history":
            return self._send(HTTPStatus.OK, st.recent(), cors)
        if url.path == "/segments":
            q = parse_qs(url.query)
            try:
                after = max(0, int(q.get("after", ["0"])[0]))
                wait = min(MAX_WAIT_S, max(0.0, float(q.get("wait", ["0"])[0])))
            except ValueError:
                return self._send(HTTPStatus.BAD_REQUEST, {"error": "after and wait must be numbers"}, cors)
            return self._send(HTTPStatus.OK, st.since(after, wait), cors)
        if url.path == "/healthz":
            return self._send(HTTPStatus.OK, st.health(), cors)
        self._send(HTTPStatus.NOT_FOUND, {"error": "not found"}, cors)

    def _read_only(self) -> None:
        if self._check()[0]:
            self._send(HTTPStatus.METHOD_NOT_ALLOWED, {"error": "read-only"}, None, {"Allow": "GET, HEAD, OPTIONS"})

    do_POST = do_PUT = do_DELETE = do_PATCH = _read_only  # noqa: N815


class _HTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, addr: tuple[str, int], app: "AACServer") -> None:
        self.app = app
        if ":" in addr[0]:
            import socket

            self.address_family = socket.AF_INET6
        super().__init__(addr, _Handler)

    def server_bind(self) -> None:
        # HTTPServer.server_bind calls socket.getfqdn(host), a reverse DNS lookup that can block for
        # about 30 s on macOS. The bridge never uses server_name, so skip the lookup.
        import socketserver

        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class AACServer:
    """Serve a :class:`BridgeState` to AAC apps (module docstring). ``port = 0``: a free port."""

    def __init__(self, state: BridgeState, host: str = "127.0.0.1", port: int = DEFAULT_PORT,
                 allow_remote: bool = False, origins: Iterable[str] = DEFAULT_ORIGINS,
                 allowed_hosts: Iterable[str] = (), log: Callable[[str], None] | None = None, *,
                 token: str | None = None, certfile: str | None = None, keyfile: str | None = None) -> None:
        if not is_loopback(host) and not allow_remote:
            raise RemoteRefused(f"{host!r} is not a loopback address; the bridge serves this computer only "
                                "unless you give --allow-remote")
        context = None
        if allow_remote or any(v is not None for v in (token, certfile, keyfile)):
            if not token or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
                raise ValueError("authenticated serving requires a bearer token from --serve-token-env")
            if not certfile or not keyfile:
                raise ValueError("authenticated serving requires --tls-cert and --tls-key")
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(certfile, keyfile, password=b"")
        self._token = token
        self.scheme = "https" if context else "http"
        self.state = state
        self.host = host
        self.origins = frozenset(_norm_origin(o) for o in origins)
        self.allowed_hosts = frozenset({*_LOOPBACK_NAMES, _host_name(host), *(_host_name(h) for h in allowed_hosts)})
        self.log = log or (lambda m: None)
        self._httpd = _HTTPServer((host, int(port)), self)
        if context:
            try:
                # The worker handling each connection performs its TLS handshake.
                self._httpd.socket = context.wrap_socket(self._httpd.socket, server_side=True,
                                                         do_handshake_on_connect=False)
            except BaseException:
                self._httpd.server_close()
                raise
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        return int(self._httpd.server_address[1])

    @property
    def url(self) -> str:
        h = f"[{self.host}]" if ":" in self.host else self.host
        return f"{self.scheme}://{h}:{self.port}"

    def start(self) -> "AACServer":
        self._thread = threading.Thread(target=self._httpd.serve_forever, kwargs={"poll_interval": 0.2},
                                        name="aac-bridge-http", daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
