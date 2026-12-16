"""Exercise the public how-to recipes in a fresh generated workspace."""

import ast
from concurrent.futures import ThreadPoolExecutor
from html import unescape
import json
from queue import Queue
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/how-to.md"
CAPTURE = Path("spec/conformance/kit/fep-0001/k16-text-decision-log.jsonl")


def blocks(task, language):
    page = GUIDE.with_name(f"how-to-{task}.md").read_text(encoding="utf-8")
    return re.findall(rf"```{language}\n(.*?)\n```", page, re.S)


def test_how_to_links(tmp_path):
    out = tmp_path / "site"
    subprocess.run(["node", "tools/site/build.js", "--out", str(out)], cwd=ROOT,
                   capture_output=True, check=True, timeout=60)
    docs = out / "docs"
    assert 'href="how-to.html"' in (docs / "index.html").read_text(encoding="utf-8")
    hub = (docs / "how-to.html").read_text(encoding="utf-8")
    table = re.search(r"<tbody>(.*?)</tbody>", hub, re.S)[1]
    routes = re.findall(r'<a href="([^"]+)">', table)
    expected = {
        "lsl.html": ["fidetype lsl replay-to-lsl", "fidetype lsl run"],
        "consumer-devices.html": ["python -m fidetype.devices live brainflow-synthetic"],
        "how-to-stream-over-websocket.html": ["fidetype ws run", "fidetype ws replay-to-ws"],
        "how-to-hypothesis-streams.html": ["python examples/hypothesis_stream.py"],
        "how-to-fit-a-trust-config.html": ["python examples/trust_dropin_quickstart.py"],
        "how-to-read-a-decision-log.html": ["counts = Counter()"],
        "how-to-conformance-in-ci.html": ["nts_conform kit", "nts_conform check"],
    }
    assert len(routes) == len(expected)
    assert {route.split("#")[0] for route in routes} == expected.keys()
    for route in routes:
        filename, _, anchor = route.partition("#")
        page = (docs / filename).read_text(encoding="utf-8")
        if anchor:
            page = page.split(f'id="{anchor}"', 1)[1].split("<h2 ", 1)[0]
        code = unescape("\n".join(re.findall(r"<pre><code[^>]*>(.*?)</code></pre>", page, re.S)))
        for command in expected[filename]:
            assert command in code, route


def test_how_to_recipes(tmp_path):
    for relative in (Path("examples/trust_dropin_quickstart.py"), Path("examples/hypothesis_stream.py"), CAPTURE):
        destination = tmp_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, destination)

    def run(*args, check=True):
        return subprocess.run([sys.executable, "-I", "-B", *args], cwd=tmp_path,
                              text=True, capture_output=True, check=check, timeout=60)

    hypothesis, = blocks("hypothesis-streams", "sh")
    output = run(*shlex.split(hypothesis)[1:]).stdout
    assert [line.split()[0] for line in output.splitlines()] == ["preview", "final", "final"]
    fit, = blocks("fit-a-trust-config", "sh")
    ci, = blocks("conformance-in-ci", "sh")
    reload_guard, = blocks("fit-a-trust-config", "python")
    count_actions, = blocks("read-a-decision-log", "python")
    run(*shlex.split(fit)[1:])
    audit = tmp_path / "how-to-out/audit-nbest.jsonl"
    header, *events = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
    assert run("-c", reload_guard).stdout.strip() == header["config_id"]
    assert len(events) == 200
    counts = ast.literal_eval(run("-c", count_actions).stdout.splitlines()[-1])
    assert sum(counts.values()) == 200
    wire_script = count_actions.replace("how-to-out/audit-nbest.jsonl", CAPTURE.as_posix())
    assert ast.literal_eval(run("-c", wire_script).stdout) == {"full": 1}

    kit, producer = [shlex.split(line)[1:] for line in ci.splitlines()]
    run(*kit)
    run(*producer)
    for name in ("kit-report.json", "producer-report.json"):
        assert json.loads((tmp_path / name).read_text(encoding="utf-8"))
    (tmp_path / CAPTURE).write_text('{"type":"trust_decision"}\n', encoding="utf-8")
    assert run(*producer, check=False).returncode != 0


@pytest.mark.parametrize("close_after_ack", [False, True])
def test_websocket_recipe(tmp_path, monkeypatch, capsys, close_after_ack):
    from fidetype.adapters import ws
    from fidetype.cli import main

    if not ws.websockets_available():
        pytest.skip("WebSocket recipe needs the ws extra")
    monkeypatch.chdir(tmp_path)
    generate, serve, replay = [shlex.split(cmd) for cmd in blocks("stream-over-websocket", "sh")]
    assert all(cmd[0] == "fidetype" for cmd in (generate, serve, replay))
    assert main(generate[1:]) == 0
    capsys.readouterr()
    listening = Queue()
    stderr = ws._stderr

    def log(message):
        stderr(message)
        if message.startswith("listening on "):
            listening.put(message.split()[2])

    monkeypatch.setattr(ws, "_stderr", log)
    with ThreadPoolExecutor(max_workers=1) as pool:
        server = pool.submit(main, serve[1:] + ["--port", "0", "--duration", "15", "--max-streams", "1"])
        url = listening.get(timeout=8)
        assert replay[replay.index("--url") + 1] == "ws://127.0.0.1:8765/nts"
        replay[replay.index("--url") + 1] = url + "/nts"
        if close_after_ack:
            # Force server shutdown between the final ACK and the next recv.
            # The initial header is part of the handshake, outside ws_seq.
            events = Path(replay[3]).read_text(encoding="utf-8").splitlines()
            assert json.loads(events[-1])["type"] == "end"
            final_seq = len(events) - 1
            handle = ws.WSProducer._handle_control
            observed = []

            def handle_control(producer, raw):
                handle(producer, raw)
                if producer.acked == final_seq:
                    observed.append(producer.acked)
                    assert server.result(timeout=15) == 0

            monkeypatch.setattr(ws.WSProducer, "_handle_control", handle_control)
        assert main(replay[1:]) == 0
        assert server.result(timeout=15) == 0
        if close_after_ack:
            assert observed == [final_seq]
    captured = capsys.readouterr()
    assert ", 0 reconnects (pass 1)" in captured.err
    decisions = [json.loads(line) for line in captured.out.splitlines()]
    assert any(d["type"] == "trust_decision" and d["is_final"] for d in decisions)
