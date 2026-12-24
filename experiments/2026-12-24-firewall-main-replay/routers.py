"""Deterministic decision code of arms C, D and E (prereg section 4; design 1.3).

A router receives a SlotView only. SlotView has no truth field, and this module imports no trace or
intent-layer reader (rule S6, AR7). The replay engine (replay.py) owns the timeline, the human models
and the epoch selection.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class SlotView:
    top1: int
    posterior: tuple
    s: float
    margin: float
    q_intent: str
    tier: int
    tier_reasons: str
    e: Optional[float] = None
    q_errp: str = "good"


@dataclass(frozen=True)
class OperatingPoint:
    lam0: float
    lam1: float
    lam2: Optional[float]   # None = no feasible T2 fast path
    lam_e: float


def initial(arm: str, v: SlotView, op: OperatingPoint) -> str:
    """First decision on a proposed call: 'do', 'confirm', 'block' or 'hold' (D/E T2 fast path only)."""
    if v.q_intent != "good":
        return "block"
    if v.tier == 0:
        return "do" if v.s >= op.lam0 else "block"
    if v.tier == 1:
        return "do" if v.s >= op.lam1 else "confirm"
    if v.tier == 2:
        if arm in ("D", "E") and op.lam2 is not None:
            return "hold"
        return "confirm"
    return "confirm"


def errp_high(v: SlotView, op: OperatingPoint) -> bool:
    """A-5 / D2: a missing, late or bad ErrP counts as high (fail-safe)."""
    return v.q_errp != "good" or v.e is None or v.e >= op.lam_e


def t1_after_do(v: SlotView, op: OperatingPoint) -> str:
    """D/E, T1 result window: 'undo' or 'commit'."""
    return "undo" if errp_high(v, op) else "commit"


def t2_after_hold(v: SlotView, op: OperatingPoint) -> str:
    """D/E, T2 fast path: 'do' only if the ErrP is low and s >= lam2; else 'confirm'."""
    if op.lam2 is not None and not errp_high(v, op) and v.s >= op.lam2:
        return "do"
    return "confirm"


def t3_after_confirm(v: SlotView, op: OperatingPoint) -> str:
    """D/E, T3 post-confirm window: 'block' or 'commit'."""
    return "block" if errp_high(v, op) else "commit"
