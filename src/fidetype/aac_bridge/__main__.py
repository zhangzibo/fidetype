"""Command line of the AAC bridge: ``fidetype aac-bridge`` (same as ``python -m fidetype.aac_bridge``).

Examples::

    fidetype aac-bridge --decisions run.decisions.jsonl --follow
    fidetype aac-bridge --ws ws://127.0.0.1:8766/decisions

Then point the AAC app at ``http://127.0.0.1:8790/text`` (docs/aac-bridge.md).
"""

from __future__ import annotations

import argparse
import os
import sys
import threading
import time
from typing import Sequence

from fidetype.aac_bridge.core import DEFAULT_PARTIAL_MARKER, BridgeState, Segment
from fidetype.aac_bridge.server import DEFAULT_ORIGINS, DEFAULT_PORT, AACServer
from fidetype.aac_bridge.sources import DecisionFileSource, DecisionsWebSocketSource, RemoteRefused


def build_parser(prog: str = "python -m fidetype.aac_bridge") -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=prog,
        description="Serve committed text (only final COMMIT decisions) to an AAC app on a local HTTP endpoint.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--decisions", metavar="FILE", help="a decision log (JSON Lines of trust_decision events)")
    src.add_argument("--ws", metavar="URL", help="a /decisions WebSocket channel, e.g. ws://127.0.0.1:8766/decisions")
    ap.add_argument("--follow", action="store_true", help="with --decisions: wait for new lines (like tail -f)")
    ap.add_argument("--new-only", action="store_true",
                    help="skip the decisions that exist when the bridge starts (file with --follow, or WebSocket)")
    ap.add_argument("--token-env", metavar="NAME", help="with --ws: environment variable that holds a bearer token")
    ap.add_argument("--host", default="127.0.0.1", help="listen address (default 127.0.0.1)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"listen port (default {DEFAULT_PORT}; 0 = free)")
    ap.add_argument("--allow-remote", action="store_true",
                    help="allow a remote address and require HTTPS and bearer authentication for the AAC endpoint")
    ap.add_argument("--serve-token-env", metavar="NAME", help="environment variable holding the AAC reader token")
    ap.add_argument("--tls-cert", metavar="FILE", help="PEM certificate chain for the AAC HTTPS server")
    ap.add_argument("--tls-key", metavar="FILE", help="PEM private key matching --tls-cert")
    ap.add_argument("--allow-origin", action="append", default=[], metavar="ORIGIN",
                    help="one more browser origin that may read the text, e.g. http://localhost:9095 (repeat)")
    ap.add_argument("--no-default-origins", action="store_true",
                    help="do not allow the hosted Asterics Grid origins")
    ap.add_argument("--allow-host", action="append", default=[], metavar="NAME",
                    help="one more Host name that the server answers to (repeat)")
    ap.add_argument("--partial-marker", default=DEFAULT_PARTIAL_MARKER,
                    help="added to 'shown' for a partial sentence (default ' …')")
    ap.add_argument("--refuse-research-only", action="store_true",
                    help="drop decisions whose input.research_only is true")
    ap.add_argument("--unknown-licence", choices=("pass", "refuse"), default="pass",
                    help="with --refuse-research-only: what to do with a decision without the key (default pass)")
    ap.add_argument("--echo", action="store_true", help="print each committed text that goes out (personal data)")
    ap.add_argument("--windows-text", metavar="PID", type=int,
                    help="also insert new commits into a selected Windows edit field in process PID "
                         "(live input only; select by focusing the field at startup)")
    ap.add_argument("--exit-when-done", action="store_true",
                    help="stop when the source ends (a file without --follow), after --linger seconds")
    ap.add_argument("--linger", type=float, default=0.0, metavar="S",
                    help="with --exit-when-done: keep serving S seconds after the source ends")
    return ap


def _log(msg: str) -> None:
    print(f"aac-bridge: {msg}", file=sys.stderr, flush=True)


def main(argv: Sequence[str] | None = None, prog: str = "python -m fidetype.aac_bridge") -> int:
    a = build_parser(prog).parse_args(argv)
    if a.follow and not a.decisions:
        _log("--follow needs --decisions")
        return 2
    windows_output = None
    selecting = a.windows_text is not None
    if selecting and a.decisions and not a.follow:
        _log("--windows-text needs a live source: use --follow or --ws")
        return 2
    try:
        token = os.environ.get(a.serve_token_env) if a.serve_token_env else None
        if a.serve_token_env is not None and not token:
            raise ValueError("--serve-token-env must name a nonempty environment variable")
        if a.decisions:
            source = DecisionFileSource(a.decisions, follow=a.follow, new_only=a.new_only or selecting, log=_log)
        else:
            source = DecisionsWebSocketSource(a.ws, new_only=a.new_only or selecting, token_env=a.token_env,
                                              allow_remote=a.allow_remote, log=_log)
        if selecting:
            from fidetype.aac_bridge.windows_text import select_target

            windows_output = select_target(a.windows_text, _log)
        state = BridgeState(refuse_research_only=a.refuse_research_only, unknown_licence=a.unknown_licence,
                            marker=a.partial_marker, on_commit=windows_output.offer if windows_output else None)
        origins = ([] if a.no_default_origins else list(DEFAULT_ORIGINS)) + list(a.allow_origin)
        server = AACServer(state, host=a.host, port=a.port, allow_remote=a.allow_remote, origins=origins,
                           allowed_hosts=a.allow_host, token=token, certfile=a.tls_cert, keyfile=a.tls_key)
    except (RemoteRefused, ValueError, OSError) as e:
        if windows_output:
            windows_output.close()
        _log(f"refused: {e}")
        return 2
    if a.echo:
        def echo(seg: Segment) -> None:
            kind = "partial" if seg.partial else "full"
            print(f"sent {seg.seq} ({kind}): {seg.shown(state.marker)}", flush=True)

        state.listeners.append(echo)

    server.start()
    _log(f"serving {server.url}/text  (source: {source.describe()}; Ctrl+C stops)")
    stop = threading.Event()
    failure: list[BaseException] = []

    def run_source() -> None:
        try:
            source.run(state, stop)
        except BaseException as e:  # noqa: BLE001 - reported below
            failure.append(e)

    th = threading.Thread(target=run_source, name="aac-bridge-source", daemon=True)
    th.start()
    code = 0
    try:
        while th.is_alive():
            th.join(timeout=0.2)
        if failure:
            _log(f"source failed: {failure[0]}")
            code = 1
        elif a.exit_when_done:
            time.sleep(max(0.0, a.linger))
        else:
            _log("the source ended; still serving the last text (Ctrl+C stops)")
            while True:
                time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        if windows_output:
            windows_output.close()
        th.join(timeout=3)
        server.stop()
        c = state.counts
        _log(f"done: {c['sent_full']} full and {c['sent_partial']} partial commits sent; "
             f"{c['not_committed']} decisions not sent (offers, abstentions, previews)")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
