"""Replay scripted mistakes with generated events and in-memory tools only."""
from __future__ import annotations

import json

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.firewall import Firewall, WINDOW


def demo():
    # The answer key is for scoring only. Neither the agent nor the gate sees it.
    # Tool, proposed argument, expected argument, error probability, abstain, quality.
    script = [
        ("find", "blue", "blue", .04, False, "good"),
        ("find", "red", "blue", .88, False, "good"),
        ("draft", "one", "one", .04, False, "good"),
        ("draft", "two", "one", .32, False, "good"),
        ("draft", "three", "one", .03, False, "good"),
        ("publish", "one", "one", .02, False, "good"),
        ("publish", "two", "one", .91, False, "good"),
        ("draft", "one", "one", .50, True, "bad"),
        ("publish", "one", "one", .02, True, "good"),
    ]
    invoked = []
    tools = {name: (risk, invoked.append) for name, risk in (
        ("find", "safe"), ("draft", "undoable"), ("publish", "irreversible"),
    )}
    previews = []
    now = 0.

    def preview(name, argument):
        previews.append((name, argument))
        return True

    def read_event(call_id, start):
        nonlocal now
        now = start + WINDOW + .01
        return StateEvent("error", p, abstain, "none", ("eeg",), start, start + WINDOW,
                          now, "scripted", "0",
                          {"marker": "ai_action", "call_id": call_id, "quality": quality})

    firewall = Firewall(tools, preview, read_event, clock=lambda: now)
    log = []
    wrong_invocations = 0
    for name, argument, expected, p, abstain, quality in script:
        before = len(invoked)
        decision = firewall.call(name, argument).decision
        wrong_invocations += sum(value != expected for value in invoked[before:])
        log.append({"tier": tools[name][0], "decision": decision,
                    "planted_mistake": argument != expected})

    return {
        "mode": "scripted, local, no real actions",
        "previews": len(previews),
        "invoked": len(invoked),
        "planted": sum(row["planted_mistake"] for row in log),
        "wrong_invocations": wrong_invocations,
        "decisions": log,
    }


if __name__ == "__main__":
    print(json.dumps(demo(), indent=2))
