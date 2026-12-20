"""Offline action routing only. No execution or request for human input."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Literal

from fidetype.ghost.contract import StateEvent

Decision = Literal["do", "confirm", "block"]
# Exclusive automatic threshold, inclusive block threshold. No automatic
# execution for irreversible actions, even with zero estimated error.
THRESHOLDS = {"safe": (.25, .75), "undoable": (.10, .50), "irreversible": (0., .25)}


def route(event: StateEvent, risk: str) -> Decision:
    """Simulate routing a pending action after its preview. Confirm means hold."""
    if (event.state != "error" or event.provenance.get("marker") != "ai_action"
            or event.sources != ("eeg",) or type(event.abstain) is not bool
            or type(event.p) not in (int, float) or not 0 <= event.p <= 1
            or not all(math.isfinite(t) for t in (event.t0, event.t1, event.t_emit))
            or not event.t0 < event.t1 <= event.t_emit):
        raise ValueError("expected a completed error window for an AI action")
    if risk not in THRESHOLDS:
        raise ValueError("unknown risk tier")
    # Only an explicit good-quality assessment permits probability routing.
    if event.abstain or event.provenance.get("quality") != "good":
        return "block" if risk == "irreversible" else "confirm"
    automatic, block = THRESHOLDS[risk]
    if event.p >= block:
        return "block"
    return "do" if event.p < automatic else "confirm"


@dataclass
class Outcomes:
    """Rows are ground truth. Columns are hypothetical decisions."""
    do_wrong: int = 0
    do_correct: int = 0
    confirm_wrong: int = 0
    confirm_correct: int = 0
    block_wrong: int = 0
    block_correct: int = 0

    def add(self, decision: Decision, wrong: bool) -> None:
        if decision not in ("do", "confirm", "block") or type(wrong) is not bool:
            raise ValueError("expected a decision and a Boolean label")
        key = decision + ("_wrong" if wrong else "_correct")
        setattr(self, key, getattr(self, key) + 1)

    def report(self):
        wrong = self.do_wrong + self.confirm_wrong + self.block_wrong
        correct = self.do_correct + self.confirm_correct + self.block_correct
        total = wrong + correct
        return {
            **vars(self),
            "wrong_without_gate": [wrong, total],
            "wrong_with_gate": [self.do_wrong, total],
            "wrong_among_automatic": [self.do_wrong, self.do_correct + self.do_wrong],
            "false_block": [self.block_correct, correct],
            "confirmation": [self.confirm_correct + self.confirm_wrong, total],
        }
