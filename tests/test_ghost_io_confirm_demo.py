"""No terminal, network or user interaction."""
from pathlib import Path
import runpy

import pytest

from fidetype.ghost.io.firewall import Approval

api = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/ghost/confirm_demo.py"))


def test_full_hold_and_independent_confirmation():
    now = [1.]

    def wait(dt):
        now[0] += dt

    def respond(challenge):
        assert (challenge.name, challenge.argument, challenge.risk) == ("draft", "sample", "undoable")
        return Approval(challenge, approved=True)

    for answer, expected in [(None, False), (lambda _: True, False), (respond, True)]:
        assert api["trial"](answer, clock=lambda: now[0], wait=wait) is expected


def test_cli_default_and_no_approval_flag(monkeypatch, capsys):
    main = api["main"]
    calls = []
    monkeypatch.setitem(main.__globals__, "trial", lambda *args: calls.append(args))
    assert main([]) == 0
    assert calls == [()]
    assert "Zero invocations" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["--approve"])


def test_operator_child_requires_non_terminal_streams(monkeypatch):
    import ctypes
    import io
    from types import SimpleNamespace

    app = api["main"].__globals__
    shell = SimpleNamespace(platform="win32", executable="python")
    monkeypatch.setitem(app, "sys", shell)
    events = []
    kernel = SimpleNamespace(FreeConsole=lambda: events.append("detach"),
                             AllocConsole=lambda: events.append("allocate") or 1)
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(kernel32=kernel), raising=False)
    monkeypatch.setitem(app, "trial", lambda fn: events.append(fn) or True)

    def run(command, *, creationflags, input, capture_output, timeout, check):
        assert command[-1] == "--child" and creationflags == 8
        assert input == b"" and capture_output and timeout == 40
        shell.stdin, shell.stdout, shell.stderr = io.BytesIO(), io.BytesIO(), io.BytesIO()
        return SimpleNamespace(returncode=api["main"](["--child"]))

    monkeypatch.setitem(app, "subprocess", SimpleNamespace(run=run, DETACHED_PROCESS=8))
    assert api["main"](["--interactive"]) == 0
    assert events == ["detach", "allocate", api["terminal_confirm"]]
    shell.stderr = SimpleNamespace(isatty=lambda: True)
    assert api["main"](["--child"]) == 2
    assert len(events) == 3
