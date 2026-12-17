"""Coverage labels for future F3 plans. Inputs are registered decisions, never scores."""

from dataclasses import dataclass
from itertools import product
from typing import NamedTuple


@dataclass(frozen=True)
class Scope:
    """Ordered names of transfer arms, H rules and required C2 checks."""

    arms: tuple[str, ...]
    hypotheses: tuple[str, ...]
    controls: tuple[str, ...]

    def __post_init__(self):
        for names in (self.arms, self.hypotheses, self.controls):
            if not isinstance(names, tuple) or not all(isinstance(name, str) for name in names):
                raise TypeError("each scope field must be an ordered tuple of strings")
            if len(set(names)) != len(names) or any(not name.isidentifier() for name in names):
                raise ValueError("use unique identifiers within each list")
        if not self.arms:
            raise ValueError("a scope needs at least one transfer arm")


class Outcome(NamedTuple):
    label: str
    d_core: bool
    d_all: bool


def outcome(core: Scope, tested: Scope, h: set[str], neg: set[str], c2_pass: set[str]) -> Outcome:
    """Return one ordered label. A false C2 decision is a failed check."""
    for required, names, passed in (
        (core.hypotheses, tested.hypotheses, h),
        (core.arms, tested.arms, neg),
        (core.controls, tested.controls, c2_pass),
    ):
        if not set(required).issubset(names) or not passed.issubset(names):
            raise ValueError("core and decision names must belong to the tested scope")

    reasons = [f"H({name})" for name in tested.hypotheses if name in h]
    reasons.extend(f"neg({arm})" for arm in tested.arms if arm in neg)
    reasons.extend(f"C2-fail({name})" for name in tested.controls if name not in c2_pass)
    d_core = (h.isdisjoint(core.hypotheses) and neg.isdisjoint(core.arms)
              and c2_pass.issuperset(core.controls))
    if not reasons:
        return Outcome("D", d_core, True)
    if d_core:
        reasons.insert(0, "D-core-only")
    return Outcome(" + ".join(reasons), d_core, False)


def check_table(core: Scope, tested: Scope, classify=outcome) -> int:
    """Check the plan's coverage function on the full independent Boolean product."""
    flags = ([("H", name) for name in tested.hypotheses]
             + [("neg", arm) for arm in tested.arms]
             + [("C2-fail", name) for name in tested.controls])
    core_flags = ({("H", name) for name in core.hypotheses}
                  | {("neg", arm) for arm in core.arms}
                  | {("C2-fail", name) for name in core.controls})
    if not core_flags.issubset(flags):
        raise ValueError("core must belong to the tested scope")
    count = 0
    for bits in product((False, True), repeat=len(flags)):
        active = [flag for flag, bit in zip(flags, bits) if bit]
        h = {name for kind, name in active if kind == "H"}
        neg = {name for kind, name in active if kind == "neg"}
        passed = set(tested.controls) - {name for kind, name in active if kind == "C2-fail"}
        d_core = core_flags.isdisjoint(active)
        parts = [f"{kind}({name})" for kind, name in active]
        if d_core:
            parts.insert(0, "D-core-only" if active else "D")
        expected = Outcome(" + ".join(parts), d_core, not active)
        actual = classify(core, tested, h, neg, passed)
        if (not isinstance(actual, Outcome) or not isinstance(actual.label, str)
                or type(actual.d_core) is not bool or type(actual.d_all) is not bool):
            raise TypeError(f"{active!r}: expected Outcome with a string label and two bool flags")
        if actual != expected:
            raise AssertionError(f"{active!r}: expected {expected!r}, got {actual!r}")
        count += 1
    return count
