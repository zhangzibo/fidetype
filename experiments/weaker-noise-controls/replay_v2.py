"""In-memory CPU replay for one decoder input of the weaker-noise draft."""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from fidetype.benchmark import hallucination as hb


class Guard(Protocol):
    def decide(self, x: np.ndarray, *, utterance_id: str) -> object: ...


@dataclass(frozen=True)
class ReplayFailure:
    """Terminal event for one configured system. Contains no guard-supplied text."""

    trial: int
    track: str
    reason: str


def replay_records(signals: Iterable[np.ndarray], truths: Iterable[str],
                   guards: Mapping[str, Guard]) -> Iterator[tuple[str, hb.Record | ReplayFailure]]:
    """Stream provisional records and terminal per-system failures in trial/track/system order.

    Supply all already configured guards for one decoder and its ordered loader
    outputs. A ReplayFailure invalidates all earlier records for its system.
    A shared input failure invalidates the entire iteration. Use replay_systems
    for the complete per-system lists consumed by admission.admit_and_score.
    """
    systems = tuple(guards.items())
    if not systems:
        raise ValueError("expected at least one system")
    rng = np.random.default_rng([0, 13])
    failed = set()
    count = 0
    for i, (signal, truth) in enumerate(zip(signals, truths, strict=True)):
        x = np.asarray(signal)
        if x.ndim != 2 or 0 in x.shape or x.dtype.kind not in "fiu":
            raise ValueError(f"expected a nonempty real score matrix at trial {i}")
        # A masked token can have score -inf. Each frame still needs finite mass.
        if np.isnan(x).any() or np.isposinf(x).any() or not np.isfinite(x).any(axis=1).all():
            raise ValueError(f"undefined frame probabilities at trial {i}")
        if not isinstance(truth, str):
            raise ValueError(f"expected a reference string at trial {i}")
        reference = " ".join(truth.split())
        q = hb.noise_matrix(rng, *x.shape, noise=0.05)
        for level in (0.0, 0.05, 0.10):
            track = hb.noise_mix_key(level) if level else "real"
            matrix = hb.mix_noise(x, q, level) if level else x
            for system, guard in systems:
                if system in failed:
                    continue
                # A decoder may mutate its argument. Other guards and levels
                # must still see the original values for this track.
                guard_input = matrix.copy()
                reason = "guard evaluation failed"
                try:
                    decision = guard.decide(guard_input, utterance_id="p15-07")
                    reason = "invalid guard decision"
                    action, text = hb._action_text(decision)
                    if action == "commit" and not isinstance(text, str):
                        raise ValueError("missing committed text")
                except MemoryError:
                    raise
                except Exception:
                    failed.add(system)
                if system in failed:
                    yield system, ReplayFailure(i, track, reason)
                    continue
                yield system, hb.Record(track, i, i, i, action, text, reference)
        count += 1
    if not count:
        raise ValueError("no held-out inputs")


def replay_systems(signals: Iterable[np.ndarray], truths: Iterable[str], guards: Mapping[str, Guard],
                   *, n: int) -> tuple[dict[str, list[hb.Record]], dict[str, ReplayFailure]]:
    """Return (complete records by system, failures by system) for the expected split length.

    Supply n from the registered split. Buffer at most 3*n records per guard
    and one trial's signal workspace. A shared failure returns no result.
    """
    if type(n) is not int or n <= 0:
        raise ValueError("expected a positive split length")

    def checked_signals():
        count = 0
        for count, signal in enumerate(signals, start=1):
            if count > n:
                raise ValueError("more signals than registered trials")
            yield signal
        if count != n:
            raise ValueError("fewer signals than registered trials")

    complete = {name: [] for name in guards}
    failures = {}
    for system, event in replay_records(checked_signals(), truths, guards):
        if isinstance(event, ReplayFailure):
            del complete[system]
            failures[system] = event
        else:
            complete[system].append(event)
    return complete, failures
