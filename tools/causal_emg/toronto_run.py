"""Generated Toronto integration only. No launcher, admission or watchdog.

Create one Runner(study_sha256=..., **meter) per externally admitted Budget
activation, starting before setup. On restart supply the attested history,
same study identity and latest independent heads, never a fresh allocation.
The caller owns exclusive private stores, provenance, metering through exit
and watchdog stops between checks. Use runner.budget.usage for reconciliation.

run takes the three toronto_fit inputs and two separate Store authorities.
reserve_test(study_sha256, signal_head, clock_head) must independently verify
the completed fits, atomically reserve the single evaluation and return
Evaluation with the custodian's toronto_paired.pins_digest. Never derive this
pin from candidate outputs. No automatic retry after reservation. A supervisor
may raise model.FitInterrupted from after_save(role, completed, cursor).
"""
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import model, toronto_budget, toronto_paired, toronto_store


@dataclass(frozen=True, repr=False)
class Store:
    root: Path
    head: str | None
    latest: Callable
    advance: Callable


@dataclass(frozen=True, repr=False)
class Evaluation:
    pins: tuple
    read_recording: Callable
    read_events: Callable
    expected_sha256: str


class Runner:
    def __init__(self, *, study_sha256, **meter):
        self.budget = toronto_budget.Budget(study_sha256=study_sha256, **meter)
        self._study = study_sha256
        self._used = False

    def _checked(self, operation, *args, **kwargs):
        self.budget.guard()
        try:
            return operation(*args, **kwargs)
        finally:
            self.budget.guard()

    def _reader(self, read):
        return lambda key: self._checked(read, key)

    def run(self, pins, read_recording, read_events, *, signal, clock, reserve_test, after_save=None):
        """Return only the complete paired aggregate, or raise without a result."""
        if self._used:
            raise ValueError("activation already used")
        self._used = True
        try:
            return self._checked(self._run, pins, read_recording, read_events, signal, clock,
                                 reserve_test, after_save)
        except model.FitInterrupted:
            failure = model.FitInterrupted("Toronto fit interrupted")
        except Exception:
            failure = ValueError("Toronto run incomplete")
        raise failure

    def _run(self, pins, read_recording, read_events, signal, clock, reserve_test, after_save):
        if (type(signal) is not Store or type(clock) is not Store or not callable(reserve_test)
                or (after_save is not None and not callable(after_save))):
            raise ValueError
        stores = {"signal": signal, "clock": clock}
        heads = {role: slot.head for role, slot in stores.items()}
        recipe = dict(steps=20, seed=0)

        def verify(role, terminal):
            slot = stores[role]
            # Recheck disk and independent custody against the exact head
            # accepted by this invocation, even after the other fit ran.
            store = toronto_store._Store(slot.root, role, self._study, pins, **recipe,
                                         head=heads[role], latest=slot.latest, advance=slot.advance)
            store.resume(terminal=terminal)

        def train(role):
            slot = stores[role]

            def advance(old, new):
                if old != heads[role]:
                    raise ValueError
                ack = slot.advance(old, new)
                if type(ack) is not str or ack != new:
                    raise ValueError
                heads[role] = new
                return ack

            def saved(done, cursor):
                self.budget.after_save(done, cursor)
                if after_save is not None:
                    self._checked(after_save, role, done, cursor)

            decoder, _ = toronto_store.fit(
                pins, self._reader(read_recording), self._reader(read_events),
                root=slot.root, role=role, identity_sha256=self._study, head=heads[role],
                latest=slot.latest, advance=advance, checkpoint_due=self.budget.checkpoint_due,
                after_save=saved, **recipe)
            return decoder

        def sealed():
            for role in stores:
                self._checked(verify, role, True)

        # A clock checkpoint implies the signal fit already finished.
        self._checked(verify, "signal", clock.head is not None)
        self._checked(verify, "clock", False)
        if Path(signal.root).samefile(clock.root):
            raise ValueError
        models = tuple(self._checked(train, role) for role in stores)
        sealed()
        try:
            test = self._checked(reserve_test, self._study, heads["signal"], heads["clock"])
        except model.FitInterrupted:
            raise ValueError from None
        if type(test) is not Evaluation:
            raise ValueError
        sealed()
        first_reference = True

        def events(key):
            nonlocal first_reference
            if first_reference:
                sealed()
                first_reference = False
            return self._checked(test.read_events, key)

        result = self._checked(toronto_paired.evaluate, *models, test.pins,
                               self._reader(test.read_recording), events,
                               expected_sha256=test.expected_sha256)
        sealed()
        return result
