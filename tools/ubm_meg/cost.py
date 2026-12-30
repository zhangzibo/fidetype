"""Draft P19-10 GPU planning arithmetic only (cost.md, 'Before U2').

Supply independently verified aggregate counts and completed U1 fits, with
steady training time and the matching number of instance visits per arm.
Include all billed U1 time once in u1_ns. Exclude CPU Base sizing. Supply an
explicit shared budget, not an assumed allocation from D-53.

U2 overhead_ns totals cover all arms and folds for each named charge.
Scoring includes k=0. adaptation_ns[k] covers all 76 adaptations at that k.
Use None for each unresolved amount and zero only for known zero GPU cost.
Avoid double counting. All times are integer nanoseconds.

The projection assumes U1 rates and epoch counts carry over by visit count.
An overrun calls for a prospective decision. No estimate proves capacity,
infeasibility, input provenance or permission to run.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import ceil

from .score import ARMS
from .study import BUDGETS

PEOPLE = 19
POSITIVE = BUDGETS[1:]
OVERHEAD = ("startup", "validation", "checkpoint", "scoring")


@dataclass(frozen=True, slots=True)
class U1:
    arm: str
    epochs: int
    steps: int
    stop_reason: str
    steady_ns: int
    steady_visits: int


def _positive(x):
    return type(x) is int and x > 0


def project(fits, *, budget_ns, u1_ns, train_count, val_count, overhead_ns, adaptation_ns):
    """Return aggregate counts, conditional costs and remaining time. No I/O."""
    if not (_positive(budget_ns) and _positive(u1_ns) and _positive(train_count)
            and _positive(val_count) and (train_count, val_count) == (4026, 437)):
        raise ValueError("require full-r1 counts and positive budget and U1 time")
    if not (type(overhead_ns) is dict and overhead_ns.keys() == set(OVERHEAD)
            and all(type(key) is str for key in overhead_ns)
            and type(adaptation_ns) is dict and adaptation_ns.keys() == set(POSITIVE)
            and all(type(k) is int for k in adaptation_ns)):
        raise ValueError("supply every U2 charge, using None for unknown amounts")
    charges = {name: overhead_ns[name] for name in OVERHEAD}
    charges.update({f"adaptation_{k}": adaptation_ns[k] for k in POSITIVE})
    if any(x is not None and (type(x) is not int or x < 0) for x in charges.values()):
        raise ValueError("expected nonnegative GPU time or None")

    if type(fits) not in (tuple, list) or len(fits) != len(ARMS):
        raise ValueError("require all four U1 arms")
    training = {}
    epochs = observed = 0
    for fit in fits:
        if not (type(fit) is U1 and type(fit.arm) is str and fit.arm in ARMS and fit.arm not in training
                and _positive(fit.epochs) and 13 <= fit.epochs <= 2000
                and _positive(fit.steps) and fit.steps == fit.epochs * ((train_count + 15) // 16)
                and type(fit.stop_reason) is str and (fit.stop_reason == "early_stop" or
                                                      fit.stop_reason == "epochs_done" and fit.epochs == 2000)
                and _positive(fit.steady_ns) and _positive(fit.steady_visits)
                and fit.steady_visits <= train_count * fit.epochs):
            raise ValueError("invalid or incomplete full-r1 U1 arm")
        observed += fit.steady_ns
        epochs += fit.epochs
        visits = (PEOPLE - 1) * train_count * fit.epochs
        training[fit.arm] = Fraction(fit.steady_ns * visits, fit.steady_visits)
    if observed > u1_ns:
        raise ValueError("steady training alone exceeds billed U1 time")

    # Round the exact sum up once. Individual display ceilings may sum higher.
    train_ns = ceil(sum(training.values()))
    known = train_ns + sum(x for x in charges.values() if x is not None)
    missing = tuple(name for name, x in charges.items() if x is None)
    balance = budget_ns - u1_ns
    n = PEOPLE * len(ARMS)
    return {
        "source_fits": n, "source_visits": (PEOPLE - 1) * train_count * epochs,
        "validation_visits": (PEOPLE - 1) * val_count * epochs,
        "adaptation_fits": n * len(POSITIVE), "adaptation_visits": n * 10 * sum(POSITIVE),
        "adaptation_steps": n * 10 * sum((k + 15) // 16 for k in POSITIVE),
        "scoring_roles": n * len(BUDGETS),
        "budget_ns": budget_ns, "u1_ns": u1_ns, "after_u1_ns": balance,
        "training_by_arm_ns": {a: ceil(training[a]) for a in ARMS}, "training_ns": train_ns,
        "charges_ns": charges, "unresolved": missing, "known_u2_ns": known,
        "projected_u2_ns": None if missing else known,
        "projected_margin_ns": None if missing else balance - known,
        "status": ("projected_overrun" if known > balance else "unresolved" if missing
                   else "at_budget" if known == balance else "below_budget"),
    }
