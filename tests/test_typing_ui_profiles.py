"""Start the normal page for generated trust profiles in disposable account directories."""
import html
import json
import queue
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, url2pathname, urlopen

import pytest

from fidetype.trust.personal import UserProfile
from fidetype.typing_ui import __main__ as cli
from fidetype.typing_ui import profile as profiles


def request(url, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = Request(url, data=data, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=4) as response:
        return response.read()


@pytest.mark.parametrize("separate_logins", [False, True])
def test_profile_launch_actions_and_files(tmp_path, monkeypatch, capsys, separate_logins):
    account = threading.local()
    monkeypatch.setattr(profiles, "account_directory", lambda: account.directory)
    opened = queue.Queue()
    release = threading.Event()

    def browser(uri):
        file = Path(url2pathname(urlsplit(uri).path))
        href = re.search(r'<a href="([^"]+)"', file.read_text(encoding="utf-8"))
        opened.put((file, html.unescape(href[1])))
        release.wait()

    monkeypatch.setattr(cli.webbrowser, "open", browser)
    directories = []

    def start(name):
        account.directory = tmp_path / (name if separate_logins else "one-account")
        account.directory.mkdir(exist_ok=True)
        saved = tmp_path / (name + ".json")
        UserProfile.new("same" if separate_logins else name).save(saved)
        with profiles.select_profile(str(saved)) as p:
            room = p.directory
            decision = dict(type="trust_decision", is_final=True, action="COMMIT", p_top1=0.95,
                            score_semantics="calibrated_prob", shown=[name], complete=True)
            Path(p.data_file("streams", "replay.jsonl")).write_text(json.dumps(decision) + "\n", encoding="utf-8")
        directories.append(room)
        return cli.main(["--profile", str(saved), "--decisions", "replay.jsonl", "--speed", "0",
                         "--save-feedback", "actions.jsonl", "--port", "0", "--duration", "0", "--verbose"])

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = []
        sessions = []
        try:
            for name in ("blue", "green"):
                jobs.append(pool.submit(start, name))
                file, url = opened.get(timeout=6)
                sessions.append((file, url))
                assert b'id="active-profile"' in request(url)
                until = time.monotonic() + 3
                while True:
                    state = json.loads(request(url + "api/state"))
                    if state["entries"] and state["source"]["status"] == "finished":
                        break
                    assert time.monotonic() < until
                assert state["profile_label"] == name
                entry, = state["entries"]
                request(url + "api/action", {"op": "correct", "id": entry["id"], "text": name + " edited"})
            def evidence(i):
                url = sessions[i][1]
                state = json.loads(request(url + "api/state"))
                return (state["entries"], state["version"], request(url + "api/text"), request(url + "api/log"),
                        (directories[i] / "feedback/actions.jsonl").read_bytes())

            before = [evidence(i) for i in range(2)]
            for i, name in enumerate(("blue", "green")):
                _, url = sessions[i]
                assert request(url + "api/text").strip().decode() == name + " edited"
                other = urlsplit(sessions[1-i][1])
                for base in ("http://" + other.netloc + "/", "http://" + other.netloc + urlsplit(url).path):
                    for route, body in (("api/state", None), ("api/text", None), ("api/log", None),
                                        ("api/control", {"op": "clear"}), ("api/action", {"op": "delete", "id": 0})):
                        with pytest.raises(HTTPError) as denied:
                            request(base + route, body)
                        with denied.value as response:
                            assert response.code == 403
                            assert "launcher" in json.load(response)["error"]
            assert [evidence(i) for i in range(2)] == before
        finally:
            release.set()
        assert [j.result() for j in jobs] == [0, 0]
    assert directories[0] != directories[1]
    logs = capsys.readouterr().err
    for i, (name, other_name) in enumerate((("blue", "green"), ("green", "blue"))):
        feedback = (directories[i] / "feedback/actions.jsonl").read_text(encoding="utf-8")
        assert name + " edited" in feedback and other_name + " edited" not in feedback
        assert not sessions[i][0].exists()
        assert urlsplit(sessions[i][1]).path not in logs


def test_profile_admission_before_start(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "account_directory", lambda: tmp_path)
    saved = tmp_path / "generated.json"
    UserProfile.new("generated").save(saved)
    args = ["--profile", str(saved), "--no-browser", "--duration", "0"]
    for extra in (["--allow-host", "extra"], ["--host", "0.0.0.0"], ["--save-feedback", "../other.jsonl"],
                  ["--guard", "different.json"], ["--stream", "recording.jsonl"]):
        assert cli.main(args + extra) == 2
    assert not list(tmp_path.rglob("session-*"))


def test_profile_live_guard_and_recording(tmp_path, monkeypatch):
    from fidetype.live.model import resolve_asset

    monkeypatch.setattr(profiles, "account_directory", lambda: tmp_path)
    guard = json.loads(resolve_asset("builtin:synthetic-keys", ".guard.json").read_bytes())
    guard["config"]["name"] = "generated profile guard"
    profile = UserProfile.new("synthetic", guard=guard)
    saved = profile.save(tmp_path / "synth.json")
    with profiles.select_profile(str(saved)) as p:
        streams = p.directory / "streams"
        feedback = p.directory / "feedback"
    args = ["--profile", str(saved), "--no-browser", "--duration", "1", "--port", "0", "--live",
            "--source", "synthetic", "--utterances", "2", "--speed", "0"]
    assert cli.main(args + ["--out", "../outside.jsonl"]) == 2
    assert cli.main(args + ["--out", "run.jsonl"]) == 0
    events = [json.loads(line) for line in (streams / "run.jsonl").read_bytes().splitlines()]
    assert events[0]["meta"]["fidetype.live"]["trust_config_id"] == profile.config_id
    assert (streams / "run.decisions.jsonl").stat().st_size > 0
    assert not list(feedback.iterdir())
    assert cli.main(["--profile", str(saved), "--no-browser", "--duration", "0.5", "--port", "0",
                     "--stream", "run.jsonl", "--speed", "0"]) == 0
