"""Exercise the served example with generated decisions and an installed headless Edge."""

import argparse
from contextlib import suppress
from http.client import HTTPConnection
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time

from websockets.exceptions import ConnectionClosed
from websockets.protocol import State
from websockets.sync.client import connect

from fidetype.adapters.ws import ServerSettings, WSServer, example_static_routes


def wait_for(probe, description, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = probe()
        if result:
            return result
        time.sleep(0.05)
    raise TimeoutError(description)


def page_endpoint(profile, process):
    if process.poll() is not None:
        raise RuntimeError(f"Edge exited during startup ({process.returncode})")
    try:
        port = int((profile / "DevToolsActivePort").read_text().splitlines()[0])
    except (OSError, ValueError, IndexError):
        return None
    http = HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        http.request("GET", "/json/list")
        pages = json.load(http.getresponse())
        return next((p["webSocketDebuggerUrl"] for p in pages if p["type"] == "page"
                     and p["url"].startswith("http://127.0.0.1:")), None)
    finally:
        http.close()


def evaluate(page, expression):
    page.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                          "params": {"expression": expression, "returnByValue": True}}))
    while True:
        reply = json.loads(page.recv(timeout=3))
        if reply.get("id") == 1:
            return reply["result"]["result"]["value"]


def check_page(server, page):
    wait_for(lambda: server.decisions.has_subscribers and server.events.has_subscribers,
             "page did not subscribe to both WebSocket channels")
    server.events.publish(dict(type="segment_end", stream_id="generated"))
    cases = [
        ("COMMIT", False, ["preview"], {}),
        ("OFFER", True, ["choice", "alternative"], {}),
        ("COMMIT", True, ["alpha"], {}),
        ("COMMIT", True, ["beta remainder"], {"n_words_committed": 1, "n_words_top1": 2}),
        ("COMMIT", True, ["invalid"], {"n_words_committed": "1"}),
    ]
    for seq, (action, final, shown, fields) in enumerate(cases, 1):
        server.decisions.publish(dict(type="trust_decision", session="generated", utterance=seq,
                                      seq=seq, action=action, is_final=final, shown=shown,
                                      p_top1=None, score_semantics="none", **fields))
    wait_for(lambda: evaluate(page, "document.querySelector('#count').textContent === '5'"),
             "five decisions did not render")
    rows = evaluate(page, "Array.from(document.querySelectorAll('#rows tr'),"
                    " r => [r.cells[0].textContent, r.cells[4].textContent, r.cells[5].textContent])")
    labels = ["COMMIT", "OFFER", "COMMIT", "COMMIT (prefix)", "COMMIT (withheld)"]
    assert rows == [[str(seq), labels[seq - 1], " | ".join(shown)]
                    for seq, (_, _, shown, _) in reversed(list(enumerate(cases, 1)))]
    assert evaluate(page, "document.querySelector('#committed').textContent") == "alpha beta"
    wait_for(lambda: evaluate(page, "document.querySelector('#hyp').textContent"
                              " === 'generated: (end of utterance)'"), "event tap did not render")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edge", type=Path, help="installed Edge executable")
    args = parser.parse_args()
    routes = example_static_routes()
    if not (Path(routes["/sdk/"]) / "index.js").is_file():
        parser.error("the local TypeScript SDK build is required")
    with WSServer(settings=ServerSettings(port=0, static=routes)) as server:
        port = server.port
        with tempfile.TemporaryDirectory() as directory:
            args_edge = [args.edge, "--headless=new", "--disable-gpu", "--no-first-run",
                         "--disable-extensions", "--disable-sync", "--disable-background-networking",
                         "--disable-component-update", "--remote-debugging-port=0",
                         "--proxy-server=http://127.0.0.1:9", "--proxy-bypass-list=127.0.0.1",
                         "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                         f"--user-data-dir={directory}", f"http://127.0.0.1:{port}/"]
            with subprocess.Popen(args_edge, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as edge:
                try:
                    endpoint = wait_for(lambda: page_endpoint(Path(directory), edge), "Edge startup", 20)
                    with connect(endpoint, proxy=None, open_timeout=3, close_timeout=2) as page:
                        try:
                            check_page(server, page)
                        finally:
                            if page.state is State.OPEN:
                                # Edge can disconnect between the state check and the send.
                                with suppress(ConnectionClosed):
                                    page.send('{"id":2,"method":"Browser.close"}')
                    if edge.wait(timeout=5) != 0:
                        raise RuntimeError("Edge shutdown failed")
                finally:
                    if edge.poll() is None:
                        edge.kill()
    with socket.socket() as probe:
        probe.settimeout(1)
        assert probe.connect_ex(("127.0.0.1", port)) != 0, "server still listening"
    print("Five ordered decision rows, committed text and event tap verified. Edge and server closed.")


if __name__ == "__main__":
    main()
