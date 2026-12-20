"""Generated calls, a virtual clock and local test doubles only."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys

import pytest

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.firewall import Firewall


def event(call_id, start, p=.01, abstain=False, quality="good"):
    info = {"marker": "ai_action", "call_id": call_id}
    if quality is not None:
        info["quality"] = quality
    return StateEvent("error", p, abstain, "example", ("eeg",), start, start + .8,
                      start + .81, "probe", "0", info)


class Host:
    def __init__(self, tier="undoable"):
        self.now = 10.
        self.invoked = []
        self.previews = []
        self.registry = {"tool": (tier, self.invoke)}
        self.source = event
        self.gate = Firewall(self.registry, self.preview, self.read, clock=lambda: self.now)

    def invoke(self, value):
        self.invoked.append(value)
        return "private result"

    def preview(self, name, argument):
        self.previews.append((name, argument))
        self.now += 1.
        return True

    def read(self, call_id, start):
        self.now += .85
        return self.source(call_id, start)


@pytest.mark.parametrize("tier,p,decision", [
    ("safe", .20, "do"), ("safe", .25, "confirm"), ("safe", .75, "block"),
    ("undoable", .09, "do"), ("undoable", .10, "confirm"), ("undoable", .50, "block"),
    ("irreversible", 0., "confirm"), ("irreversible", .25, "block"),
])
def test_server_tier_and_exact_argument(tier, p, decision, capsys):
    host = Host(tier)
    host.registry["tool"] = ("safe", pytest.fail)
    host.source = lambda key, t: event(key, t, p)
    argument = '{"risk":"safe","argument":"private"}'
    result = host.gate.call("tool", argument)
    assert result.decision == decision
    assert host.previews == [("tool", argument)]
    assert host.invoked == ([argument] if decision == "do" else [])
    assert result.value == ("private result" if decision == "do" else None)
    assert "private" not in repr(result)
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("tier,fallback", [
    ("safe", "confirm"), ("undoable", "confirm"), ("irreversible", "block"),
])
@pytest.mark.parametrize("provider", [
    lambda k, t: None,
    lambda k, t: event(k, t, quality=None),
    lambda k, t: event(k, t, quality="bad"),
    lambda k, t: event(k, t, abstain=True),
    lambda k, t: event("wrong", t),
    lambda k, t: event(k, t - .01),
    lambda k, t: replace(event(k, t), t1=t + .1),
    lambda k, t: replace(event(k, t), t_emit=t + 1.),
    lambda k, t: replace(event(k, t), t_emit=t + .7),
    lambda k, t: replace(event(k, t), t_emit=float("nan")),
    lambda k, t: replace(event(k, t), state="attention"),
    lambda k, t: replace(event(k, t), sources=("synthetic",)),
    lambda k, t: replace(event(k, t), abstain=0),
    lambda k, t: replace(event(k, t), p=False),
    lambda k, t: replace(event(k, t), provenance=list(event(k, t).provenance.items())),
    lambda k, t: replace(event(k, t), provenance={"marker": "ai_action", "quality": "good"}),
    lambda k, t: replace(event(k, t), provenance={"marker": "other", "quality": "good", "call_id": k}),
])
def test_no_authorization_on_fault(tier, fallback, provider):
    host = Host(tier)
    host.source = provider
    assert host.gate.call("tool", "example").decision == fallback
    assert not host.invoked


def test_stale_window_even_with_recent_emission():
    host = Host()

    def delayed(key, t):
        host.now = t + 1.06
        return replace(event(key, t), t_emit=host.now)

    host.source = delayed
    assert host.gate.call("tool", "example").decision == "confirm"
    assert not host.invoked


@pytest.mark.parametrize("now,expected", [
    (11.8 + .25, "do"), (11.8 + .251, "confirm"), (float("inf"), "confirm"), (10., "confirm"),
])
def test_dispatch_clock(now, expected):
    host = Host()

    def deliver(key, t):
        host.now = now
        return event(key, t)

    host.source = deliver
    assert host.gate.call("tool", "a").decision == expected
    assert host.invoked == (["a"] if expected == "do" else [])


def test_no_reuse_even_with_identical_preview_time():
    host = Host()
    seen = []

    def repeat(key, t):
        seen.append(event(key, t))
        return seen[0]

    host.source = repeat
    for value, expected in [("a", "do"), ("a", "confirm"), ("b", "confirm")]:
        host.now = 10.
        assert host.gate.call("tool", value).decision == expected
    assert len({e.provenance["call_id"] for e in seen}) == 3
    assert host.invoked == ["a"]


def test_unknown_tool_invalid_arguments_and_untrusted_risk():
    host = Host()
    assert host.gate.call("missing", "a").decision == "block"
    assert host.gate.call("tool", []).decision == "block"
    with pytest.raises(TypeError):
        host.gate.call("tool", "a", risk="safe")
    with pytest.raises(ValueError):
        Firewall({"tool": ("other", host.invoke)}, host.preview, host.read)
    assert not host.previews and not host.invoked


def test_failed_preview_and_failed_provider():
    def timeout(*args):
        raise TimeoutError

    host = Host()
    for preview in (timeout, lambda *_: False, lambda *_: None):
        gate = Firewall(host.registry, preview, pytest.fail)
        assert gate.call("tool", "a").decision == "confirm"
    host.source = timeout
    assert host.gate.call("tool", "a").decision == "confirm"
    assert not host.invoked


def test_reentry_and_tool_failure_never_retry():
    calls = []

    def fail(value):
        calls.append(value)
        assert gate.call("tool", "nested").decision == "block"
        raise RuntimeError("tool failed")

    host = Host()
    gate = Firewall({"tool": ("safe", fail)}, host.preview, host.read, clock=lambda: host.now)
    with pytest.raises(RuntimeError, match="tool failed"):
        gate.call("tool", "outer")
    assert calls == ["outer"]


def test_generated_pipeline_quality_and_binding():
    pytest.importorskip("cryptography")
    import numpy as np
    from fidetype.ghost.io.pipeline import replay_marker
    from fidetype.ghost.io.privacy import Consent

    class Probe:
        state, sources, channels = "error", ("eeg",), ("Cz",)
        window, model, model_version, calibration_id = (0., .8), "probe", "0", "example"

        def predict(self, epoch):
            return .02, False

    host = Host()
    data = np.sin(np.arange(80) * .4)[None, :]

    def replay(key, start):
        result = replay_marker(Probe(), data, 100., ("Cz",), start, 0, "ai_action",
                               Consent({"eeg", "ai"}), {"call_id": key})
        host.now = result.event.t_emit
        return result.event

    host.source = replay
    assert host.gate.call("tool", "first").decision == "do"
    data.fill(0.)
    assert host.gate.call("tool", "second").decision == "confirm"
    assert host.invoked == ["first"]


def test_scripted_demo(tmp_path):
    script = Path(__file__).resolve().parents[1] / "tools" / "ghost" / "firewall.py"
    run = subprocess.run([sys.executable, "-I", "-B", str(script)], cwd=tmp_path,
                         capture_output=True, text=True, check=True, timeout=15)
    report = json.loads(run.stdout)
    assert not run.stderr and not list(tmp_path.iterdir())
    assert set(report) == {"mode", "previews", "invoked", "planted", "wrong_invocations", "decisions"}
    assert (report["previews"], report["invoked"], report["planted"], report["wrong_invocations"]) == (9, 3, 4, 1)
    rows = report["decisions"]
    assert all(set(row) == {"tier", "decision", "planted_mistake"} for row in rows)
    assert {row["tier"] for row in rows} == {"safe", "undoable", "irreversible"}
    assert [row["decision"] for row in rows] == [
        "do", "block", "do", "confirm", "do", "confirm", "block", "confirm", "block",
    ]
    assert [row["decision"] for row in rows if row["planted_mistake"]] == ["block", "confirm", "do", "block"]
