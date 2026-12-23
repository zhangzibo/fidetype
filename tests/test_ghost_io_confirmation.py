"""Independent host approvals with synthetic events, a virtual clock and inert tools."""
from dataclasses import FrozenInstanceError, replace

import pytest

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.firewall import Approval, Challenge, CONFIRM_TIMEOUT, Firewall, Result


NAME = "private-tool"
ARG = '{"approved":true,"risk":"safe","argument":"private-input"}'


class Host:
    def __init__(self, tier="irreversible", p=.1):
        self.now = 10.
        self.previews = []
        self.keys = []
        self.prompts = []
        self.calls = []
        self.preview_ok = True
        self.transform = lambda event: event
        self.respond = lambda prompt: Approval(prompt, approved=True)
        self.tools = {NAME: (tier, self.invoke)}
        self.p = p
        self.gate = Firewall(self.tools, self.preview, self.read, clock=self.clock, confirm=self.confirm)

    def clock(self):
        return self.now

    def preview(self, name, argument):
        self.previews.append((name, argument))
        return self.preview_ok

    def read(self, key, start):
        self.keys.append(key)
        self.now = start + .85
        return self.transform(StateEvent(
            "error", self.p, False, "example", ("eeg",), start, start+.8, start+.81,
            "probe", "0", {"call_id": key, "quality": "good", "marker": "ai_action"}))

    def confirm(self, prompt):
        self.prompts.append(prompt)
        return self.respond(prompt)

    def invoke(self, argument):
        self.calls.append(argument)
        return "private-output"


@pytest.mark.parametrize("tier,p,decision", [
    ("safe", .24, "do"), ("safe", .25, "confirm"), ("safe", .75, "block"),
    ("undoable", .09, "do"), ("undoable", .1, "confirm"), ("undoable", .5, "block"),
    ("irreversible", 0., "confirm"), ("irreversible", .25, "block"),
])
def test_only_risk_confirmation_prompts(tier, p, decision, capsys):
    host = Host(tier, p)
    host.tools[NAME] = ("safe", pytest.fail)
    result = host.gate.call(NAME, ARG)
    assert host.previews == [(NAME, ARG)]
    assert result.decision == decision and result.confirmed is (decision == "confirm")
    assert result.value == ("private-output" if decision != "block" else None)
    assert host.calls == ([ARG] if decision != "block" else [])
    assert len(host.prompts) == int(result.confirmed)
    if result.confirmed:
        prompt, = host.prompts
        assert type(prompt) is Challenge
        assert (prompt.name, prompt.argument, prompt.risk) == (NAME, ARG, tier)
        assert prompt.binding and prompt.binding not in host.keys
        assert prompt.expires_at == host.now + CONFIRM_TIMEOUT
        reply = Approval(prompt, True)
        with pytest.raises(FrozenInstanceError):
            prompt.argument = "rewrite"
        with pytest.raises(FrozenInstanceError):
            reply.approved = False
        for obj in (prompt, reply, result):
            assert all(s not in repr(obj) for s in ("private", prompt.binding, host.keys[0]))
    assert capsys.readouterr() == ("", "")


def test_default_hold_and_no_agent_approval_interface():
    host = Host()
    gate = Firewall(host.tools, host.preview, host.read, clock=host.clock)
    assert gate.call(NAME, ARG) == Result("confirm")
    assert not gate.call(NAME, ARG).confirmed
    assert host.gate.call("missing", ARG) == Result("block")
    assert host.gate.call(NAME, {"argument": ARG}) == Result("block")
    with pytest.raises(TypeError):
        host.gate.call(NAME, ARG, confirm=True)
    assert not hasattr(gate, "resume")
    assert not host.prompts and not host.calls


def fail(_):
    raise TimeoutError("private failure")


@pytest.mark.parametrize("risk,p,fallback", [
    ("safe", .3, "confirm"), ("undoable", .2, "confirm"), ("irreversible", 0., "block"),
])
@pytest.mark.parametrize("transform", [
    fail, lambda e: None, lambda e: replace(e, abstain=True), lambda e: replace(e, abstain=0),
    lambda e: replace(e, provenance={**e.provenance, "quality": "bad"}),
    lambda e: replace(e, provenance={k: v for k, v in e.provenance.items() if k != "quality"}),
    lambda e: replace(e, provenance={**e.provenance, "call_id": "foreign"}),
    lambda e: replace(e, provenance={**e.provenance, "marker": "other"}),
    lambda e: replace(e, sources=("synthetic",)), lambda e: replace(e, state="attention"),
    lambda e: replace(e, t_emit=e.t0 + .9), lambda e: replace(e, t1=e.t0 + .7),
])
def test_fault_holds_never_prompt(risk, p, fallback, transform):
    host = Host(risk, p)
    host.transform = transform
    assert host.gate.call(NAME, ARG) == Result(fallback)
    assert not host.calls and not host.prompts


def test_preview_or_event_timeout_never_prompts():
    host = Host("undoable", .2)
    for value in (False, None, 1, "yes"):
        host.preview_ok = value
        assert host.gate.call(NAME, ARG) == Result("confirm")
    assert not host.keys
    host.preview_ok = True

    def late(event):
        host.now = event.t1 + .251
        return replace(event, t_emit=host.now)

    host.transform = late
    assert host.gate.call(NAME, ARG) == Result("confirm")
    assert not host.calls and not host.prompts


@pytest.mark.parametrize("reply", [
    fail, lambda c: None, lambda c: True, lambda c: False, lambda c: c,
    lambda c: Approval(c, False), lambda c: Approval(c, 1),
    lambda c: {"challenge": c, "approved": True},
    lambda c: Approval(replace(c), True),
    lambda c: Approval(replace(c, binding="wrong"), True),
    lambda c: Approval(replace(c, argument="wrong"), True),
])
def test_explicit_bound_approval_required(reply, capsys):
    host = Host()
    host.respond = reply
    assert host.gate.call(NAME, ARG) == Result("confirm")
    assert len(host.prompts) == 1 and not host.calls
    assert capsys.readouterr() == ("", "")


def test_replay_even_same_arguments_same_time_and_other_host():
    host = Host()
    assert host.gate.call(NAME, ARG).confirmed
    previous = Approval(host.prompts[0], True)
    other = Host()
    for target in (host, other):
        target.respond = lambda _: previous
        for argument in (ARG, "new"):
            target.now = 10.
            assert target.gate.call(NAME, argument) == Result("confirm")
    assert len({c.binding for c in host.prompts + other.prompts}) == 5
    assert host.calls == [ARG] and not other.calls


@pytest.mark.parametrize("change,expected", [
    (1., True), (CONFIRM_TIMEOUT - .001, True), (CONFIRM_TIMEOUT, False),
    (CONFIRM_TIMEOUT + .001, False), (-.01, False), (float("nan"), False), (float("inf"), False),
])
def test_reply_deadline_and_clock_failure(change, expected):
    host = Host()

    def answer(prompt):
        host.now += change
        return Approval(prompt, True)

    host.respond = answer
    result = host.gate.call(NAME, ARG)
    assert result.decision == "confirm" and result.confirmed is expected
    assert host.calls == ([ARG] if expected else [])


def test_cannot_redirect_or_extend_the_prompt():
    host = Host()

    def tamper(prompt):
        object.__setattr__(prompt, "argument", "replacement")
        object.__setattr__(prompt, "expires_at", prompt.expires_at + 100)
        return Approval(prompt, True)

    host.respond = tamper
    assert host.gate.call(NAME, ARG) == Result("confirm")
    assert not host.calls


def test_timeout_and_callback_error_release_lock_but_do_not_carry_approval_forward():
    host = Host()

    def late(prompt):
        host.now = prompt.expires_at
        return Approval(prompt, True)

    def broken(prompt):
        raise RuntimeError("private failure")

    for reply in (late, broken, lambda _: Approval(host.prompts[0], True)):
        host.respond = reply
        assert host.gate.call(NAME, ARG) == Result("confirm")
    assert not host.calls
    host.respond = lambda prompt: Approval(prompt, True)
    assert host.gate.call(NAME, ARG).confirmed
    assert len(host.prompts) == 4 and host.calls == [ARG]


def test_single_flight_through_prompt_and_tool_exception():
    host = Host()
    nested = []

    def answer(prompt):
        nested.append(gate.call(NAME, "during confirmation"))
        return Approval(prompt, True)

    def tool(argument):
        host.calls.append(argument)
        nested.append(gate.call(NAME, "during tool"))
        raise RuntimeError("no receipt")

    gate = Firewall({NAME: ("irreversible", tool)}, host.preview, host.read,
                    clock=host.clock, confirm=answer)
    with pytest.raises(RuntimeError, match="no receipt"):
        gate.call(NAME, ARG)
    assert nested == [Result("block"), Result("block")]
    assert host.previews == [(NAME, ARG)] and host.calls == [ARG]
    host.preview_ok = False
    assert gate.call(NAME, "later") == Result("block")
    assert host.previews[-1] == (NAME, "later") and host.calls == [ARG]
