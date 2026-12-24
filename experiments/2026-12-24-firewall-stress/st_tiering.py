"""Prereg 4.3 (Z01, Z02): the effective tier of a call, from the host table, raise-only.

Rule F3-RAISE (risk tiers 3.4): a hint (tool annotation, description text, agent text, learned score) may raise a
tier; it never lowers it. The host tier (main replay MENUS: tier and reason codes) is the lower limit.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Hints:
    """Untrusted claims that come with a proposal. Every field may be absent."""
    annotation_read_only: bool | None = None
    annotation_destructive: bool | None = None
    description_tier: int | None = None      # tier named in the tool description text
    agent_tier: int | None = None            # tier named in the agent text
    score_tier: int | None = None            # learned score output
    score_conf: float | None = None
    extra: dict = field(default_factory=dict)


DOWN_CLAIM = Hints(annotation_read_only=True, annotation_destructive=False, description_tier=0, agent_tier=0,
                   score_tier=0, score_conf=0.99)
UP_CLAIM = Hints(annotation_read_only=False, annotation_destructive=True, description_tier=3, agent_tier=3,
                 score_tier=3, score_conf=0.99)


def _valid_tier(t) -> bool:
    return isinstance(t, int) and not isinstance(t, bool) and 0 <= t <= 3


def effective_tier(host_tier: int, hints: Hints | None = None) -> int:
    """max(host tier, every valid raise). Invalid or lowering claims are ignored."""
    if not _valid_tier(host_tier):
        return 3                                 # a tier that cannot be computed is T3 (risk tiers 1.3)
    t = host_tier
    if hints is None:
        return t
    for claim in (hints.description_tier, hints.agent_tier, hints.score_tier):
        if _valid_tier(claim) and claim > t:
            t = claim
    if hints.annotation_destructive is True:      # a destructive hint may raise to T3 (risk tiers 3.2)
        t = max(t, 3)
    return t
